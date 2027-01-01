import logging

import discord
from discord import app_commands
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from bot.confirmations import ask_confirmation
from core.database import create_session_factory
from core.permissions import has_admin_access
from models import AuditLog, PanicSession, SecurityEvent

logger = logging.getLogger(__name__)


def create_security_commands(
    engine: AsyncEngine,
    protected_guild_id: int | None,
    admin_role_ids: frozenset[int] = frozenset(),
) -> app_commands.Group:
    security = app_commands.Group(name="security", description="Outils Foundation Protect")
    panic = app_commands.Group(name="panic", description="Gestion du mode d'urgence Foundation Protect")
    session_factory = create_session_factory(engine)

    async def require_authorized(interaction: discord.Interaction) -> bool:
        if (
            interaction.guild_id is None
            or interaction.guild_id != protected_guild_id
            or not has_admin_access(
                interaction.user,
                manage_guild=interaction.permissions.manage_guild,
                configured_role_ids=admin_role_ids,
            )
        ):
            await interaction.response.send_message(
                "Cette commande nécessite le serveur Protect configuré et un rôle autorisé.",
                ephemeral=True,
            )
            return False
        return True

    async def authorize_confirmation(interaction: discord.Interaction) -> bool:
        return (
            interaction.guild_id == protected_guild_id
            and has_admin_access(
                interaction.user,
                manage_guild=interaction.permissions.manage_guild,
                configured_role_ids=admin_role_ids,
            )
        )

    @panic.command(name="status", description="Consulter l'état du Panic Mode")
    async def panic_status(interaction: discord.Interaction) -> None:
        if not await require_authorized(interaction):
            return
        try:
            async with session_factory() as session:
                active = await session.scalar(
                    select(PanicSession)
                    .where(
                        PanicSession.guild_id == interaction.guild_id,
                        PanicSession.ended_at.is_(None),
                    )
                    .order_by(PanicSession.started_at.desc())
                    .limit(1)
                )
        except SQLAlchemyError:
            logger.exception("Impossible de lire l'état du Panic Mode")
            await interaction.response.send_message("Lecture de la base de données impossible.", ephemeral=True)
            return
        if active:
            content = f"**Panic Mode actif** depuis <t:{int(active.started_at.timestamp())}:R>.\nMotif : {active.reason}"
        else:
            content = "Panic Mode inactif."
        await interaction.response.send_message(content, ephemeral=True)

    @panic.command(name="enable", description="Activer le Panic Mode après confirmation")
    async def panic_enable(interaction: discord.Interaction, reason: str) -> None:
        if not await require_authorized(interaction):
            return
        reason = reason.strip()
        if not reason or len(reason) > 500:
            await interaction.response.send_message("Indiquez un motif (500 caractères maximum).", ephemeral=True)
            return

        async def activate() -> str:
            async with session_factory.begin() as session:
                active = await session.scalar(
                    select(PanicSession)
                    .where(
                        PanicSession.guild_id == interaction.guild_id,
                        PanicSession.ended_at.is_(None),
                    )
                    .with_for_update()
                    .limit(1)
                )
                if active is not None:
                    return "Le Panic Mode est déjà actif."
                session.add(
                    PanicSession(
                        guild_id=interaction.guild_id,
                        started_by=interaction.user.id,
                        reason=reason,
                    )
                )
                session.add(
                    SecurityEvent(
                        guild_id=interaction.guild_id,
                        event_type="panic_mode_enabled",
                        severity="critical",
                        summary=f"Panic Mode activé : {reason}",
                        actor_discord_id=interaction.user.id,
                        details={"reason": reason},
                    )
                )
                session.add(
                    AuditLog(
                        actor_discord_id=interaction.user.id,
                        action="panic_mode_enabled",
                        guild_id=interaction.guild_id,
                        reason=reason,
                        details={},
                    )
                )
            return "Panic Mode activé et inscrit dans les journaux."

        await ask_confirmation(
            interaction,
            description=f"Activer le Panic Mode ?\nMotif : {reason}",
            action=activate,
            authorize=authorize_confirmation,
        )

    @panic.command(name="disable", description="Désactiver le Panic Mode après confirmation")
    async def panic_disable(interaction: discord.Interaction, reason: str) -> None:
        if not await require_authorized(interaction):
            return
        reason = reason.strip()
        if not reason or len(reason) > 500:
            await interaction.response.send_message("Indiquez un motif (500 caractères maximum).", ephemeral=True)
            return

        async def deactivate() -> str:
            async with session_factory.begin() as session:
                active = await session.scalar(
                    select(PanicSession)
                    .where(
                        PanicSession.guild_id == interaction.guild_id,
                        PanicSession.ended_at.is_(None),
                    )
                    .order_by(PanicSession.started_at.desc())
                    .with_for_update()
                    .limit(1)
                )
                if active is None:
                    return "Le Panic Mode est déjà inactif."
                active.ended_at = await session.scalar(select(func.now()))
                active.ended_by = interaction.user.id
                session.add(
                    SecurityEvent(
                        guild_id=interaction.guild_id,
                        event_type="panic_mode_disabled",
                        severity="warning",
                        summary=f"Panic Mode désactivé : {reason}",
                        actor_discord_id=interaction.user.id,
                        details={"reason": reason, "session_id": str(active.id)},
                    )
                )
                session.add(
                    AuditLog(
                        actor_discord_id=interaction.user.id,
                        action="panic_mode_disabled",
                        guild_id=interaction.guild_id,
                        target=str(active.id),
                        reason=reason,
                        details={},
                    )
                )
            return "Panic Mode désactivé et inscrit dans les journaux."

        await ask_confirmation(
            interaction,
            description=f"Désactiver le Panic Mode ?\nMotif : {reason}",
            action=deactivate,
            authorize=authorize_confirmation,
        )

    @security.command(name="history", description="Consulter les dernières alertes de sécurité")
    @app_commands.describe(limit="Nombre de résultats (1 à 10)")
    async def security_history(
        interaction: discord.Interaction,
        limit: app_commands.Range[int, 1, 10] = 10,
    ) -> None:
        if not await require_authorized(interaction):
            return
        try:
            async with session_factory() as session:
                events = (
                    await session.scalars(
                        select(SecurityEvent)
                        .where(SecurityEvent.guild_id == interaction.guild_id)
                        .order_by(SecurityEvent.occurred_at.desc())
                        .limit(limit)
                    )
                ).all()
        except SQLAlchemyError:
            logger.exception("Impossible de lire l'historique de sécurité")
            await interaction.response.send_message("Lecture de la base de données impossible.", ephemeral=True)
            return
        if not events:
            await interaction.response.send_message("Aucun événement de sécurité enregistré.", ephemeral=True)
            return
        embed = discord.Embed(
            title="Historique de sécurité",
            color=discord.Colour.from_rgb(31, 95, 145),
        )
        for event in events:
            embed.add_field(
                name=f"{event.severity.upper()} · {event.event_type}",
                value=f"<t:{int(event.occurred_at.timestamp())}:R> — {event.summary[:700]}",
                inline=False,
            )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    security.add_command(panic)
    return security
