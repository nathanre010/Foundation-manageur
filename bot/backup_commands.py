import logging
from uuid import UUID

import discord
from discord import app_commands
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from config.settings import Settings
from core.backups import compare_snapshots, create_guild_snapshot, snapshot_checksum
from core.database import create_session_factory
from core.permissions import has_admin_access
from models import AuditLog, SecurityEvent, ServerBackup

logger = logging.getLogger(__name__)


def create_backup_group(
    engine: AsyncEngine,
    settings: Settings,
) -> app_commands.Group:
    backup = app_commands.Group(name="backup", description="Instantanés et comparaison de configuration")
    session_factory = create_session_factory(engine)

    async def authorized(interaction: discord.Interaction) -> bool:
        if (
            interaction.guild is None
            or interaction.guild_id != settings.protect_guild_id
            or not has_admin_access(
                interaction.user,
                manage_guild=interaction.permissions.manage_guild,
                configured_role_ids=settings.protect_admin_role_ids,
            )
        ):
            await interaction.response.send_message(
                "Cette commande nécessite le serveur Protect configuré et un rôle autorisé.",
                ephemeral=True,
            )
            return False
        return True

    @backup.command(name="create", description="Sauvegarder la configuration, sans messages ni secrets")
    async def backup_create(interaction: discord.Interaction) -> None:
        if not await authorized(interaction):
            return
        snapshot = create_guild_snapshot(interaction.guild)
        checksum = snapshot_checksum(snapshot)
        try:
            async with session_factory.begin() as session:
                record = ServerBackup(
                    guild_id=interaction.guild_id,
                    created_by=interaction.user.id,
                    checksum=checksum,
                    snapshot=snapshot,
                )
                session.add(record)
                await session.flush()
                session.add(
                    AuditLog(
                        actor_discord_id=interaction.user.id,
                        action="backup_created",
                        guild_id=interaction.guild_id,
                        target=str(record.id),
                        reason="Instantané de configuration créé",
                        details={
                            "role_count": len(snapshot["roles"]),
                            "channel_count": len(snapshot["channels"]),
                            "checksum": checksum,
                        },
                    )
                )
                session.add(
                    SecurityEvent(
                        guild_id=interaction.guild_id,
                        event_type="backup_created",
                        severity="info",
                        summary="Instantané de la configuration du serveur créé.",
                        actor_discord_id=interaction.user.id,
                        details={"backup_id": str(record.id), "checksum": checksum},
                    )
                )
                backup_id = record.id
        except SQLAlchemyError:
            logger.exception("Impossible d'enregistrer l'instantané du serveur")
            await interaction.response.send_message("Sauvegarde dans la base de données impossible.", ephemeral=True)
            return
        await interaction.response.send_message(
            f"Sauvegarde de configuration créée : `{backup_id}`.\n"
            f"SHA-256 : `{checksum}`\n"
            f"{len(snapshot['roles'])} rôles · {len(snapshot['channels'])} salons/catégories. "
            "Aucun message, webhook ou secret n'est sauvegardé.",
            ephemeral=True,
        )

    @backup.command(name="list", description="Lister les instantanés récents")
    async def backup_list(interaction: discord.Interaction) -> None:
        if not await authorized(interaction):
            return
        try:
            async with session_factory() as session:
                records = (
                    await session.scalars(
                        select(ServerBackup)
                        .where(ServerBackup.guild_id == interaction.guild_id)
                        .order_by(ServerBackup.created_at.desc())
                        .limit(20)
                    )
                ).all()
        except SQLAlchemyError:
            logger.exception("Impossible de lister les sauvegardes")
            await interaction.response.send_message("Lecture de la base de données impossible.", ephemeral=True)
            return
        if not records:
            await interaction.response.send_message("Aucune sauvegarde pour ce serveur.", ephemeral=True)
            return
        await interaction.response.send_message(
            "\n".join(
                f"`{row.id}` · <t:{int(row.created_at.timestamp())}:R> · SHA-256 `{row.checksum[:12]}`"
                for row in records
            ),
            ephemeral=True,
        )

    @backup.command(name="compare", description="Comparer une sauvegarde au serveur actuel")
    async def backup_compare(interaction: discord.Interaction, backup_id: str) -> None:
        if not await authorized(interaction):
            return
        try:
            parsed_id = UUID(backup_id)
        except ValueError:
            await interaction.response.send_message("Identifiant de sauvegarde invalide.", ephemeral=True)
            return
        try:
            async with session_factory() as session:
                record = await session.scalar(
                    select(ServerBackup).where(
                        ServerBackup.id == parsed_id,
                        ServerBackup.guild_id == interaction.guild_id,
                    )
                )
        except SQLAlchemyError:
            logger.exception("Impossible de charger la sauvegarde")
            await interaction.response.send_message("Lecture de la base de données impossible.", ephemeral=True)
            return
        if record is None:
            await interaction.response.send_message("Sauvegarde introuvable pour ce serveur.", ephemeral=True)
            return
        if snapshot_checksum(record.snapshot) != record.checksum:
            await interaction.response.send_message(
                "L'empreinte de cette sauvegarde ne correspond plus aux données enregistrées. "
                "La comparaison est annulée.",
                ephemeral=True,
            )
            return
        differences = compare_snapshots(record.snapshot, create_guild_snapshot(interaction.guild))
        embed = discord.Embed(
            title="Comparaison de configuration",
            description=(
                "Comparaison en lecture seule. Aucune restauration ni modification automatique n'est lancée."
            ),
            color=discord.Colour.from_rgb(31, 95, 145),
        )
        for category, items in differences.items():
            excerpt = "\n".join(items[:15]) if items else "Aucune différence détectée."
            if len(items) > 15:
                excerpt += f"\n… et {len(items) - 15} autre(s)"
            embed.add_field(name=category.capitalize(), value=excerpt[:1000], inline=False)
        embed.set_footer(text=f"Sauvegarde {record.id} · empreinte {record.checksum[:16]}")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    return backup
