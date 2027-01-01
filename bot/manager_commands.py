import logging
import re

import discord
from discord import app_commands
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from bot.confirmations import ask_confirmation
from config.settings import Settings
from core.database import create_session_factory
from core.permissions import has_admin_access
from models import AuditLog, Department, DepartmentServer, Personnel, PersonnelHistory

logger = logging.getLogger(__name__)
_DEPARTMENT_CODE = re.compile(r"^[A-Z][A-Z0-9]{1,11}$")
_PERSONNEL_CODE = re.compile(r"^FR-(\d{1,10})$", re.IGNORECASE)


def create_manager_groups(
    engine: AsyncEngine,
    settings: Settings,
) -> tuple[app_commands.Group, app_commands.Group]:
    departments = app_commands.Group(name="department", description="Gestion des départements RP")
    personnel = app_commands.Group(name="personnel", description="Registre central du personnel")
    session_factory = create_session_factory(engine)

    async def require_manager(interaction: discord.Interaction) -> bool:
        if interaction.guild is None or not has_admin_access(
            interaction.user,
            manage_guild=interaction.permissions.manage_guild,
            configured_role_ids=settings.manager_admin_role_ids,
        ):
            await interaction.response.send_message(
                "Cette commande nécessite un rôle d'administration configuré ou, à défaut, "
                "la permission Discord « Gérer le serveur ».",
                ephemeral=True,
            )
            return False
        return True

    async def authorize_confirmation(interaction: discord.Interaction) -> bool:
        return interaction.guild is not None and has_admin_access(
            interaction.user,
            manage_guild=interaction.permissions.manage_guild,
            configured_role_ids=settings.manager_admin_role_ids,
        )

    @departments.command(name="list", description="Lister les départements")
    async def department_list(interaction: discord.Interaction) -> None:
        if not await require_manager(interaction):
            return
        try:
            async with session_factory() as session:
                rows = (
                    await session.scalars(
                        select(Department).order_by(Department.code)
                    )
                ).all()
        except SQLAlchemyError:
            logger.exception("Impossible de lire les départements")
            await interaction.response.send_message("Lecture de la base de données impossible.", ephemeral=True)
            return
        description = (
            "\n".join(
                f"**{row.code}** — {row.name} ({'actif' if row.active else 'désactivé'})"
                for row in rows
            )
            if rows
            else "Aucun département n'est enregistré."
        )
        await interaction.response.send_message(description[:4000], ephemeral=True)

    @departments.command(name="create", description="Créer un département")
    @app_commands.describe(code="Code unique, par exemple SEC", name="Nom du département")
    async def department_create(
        interaction: discord.Interaction,
        code: str,
        name: str,
        description: str = "",
    ) -> None:
        if not await require_manager(interaction):
            return
        code = code.strip().upper()
        name = name.strip()
        description = description.strip()
        if not _DEPARTMENT_CODE.fullmatch(code) or not name or len(name) > 100 or len(description) > 500:
            await interaction.response.send_message(
                "Code invalide (2–12 lettres/chiffres), nom obligatoire (100 caractères max), "
                "description limitée à 500 caractères.",
                ephemeral=True,
            )
            return
        try:
            async with session_factory.begin() as session:
                session.add(Department(code=code, name=name, description=description or None))
                session.add(
                    AuditLog(
                        actor_discord_id=interaction.user.id,
                        action="department_created",
                        guild_id=interaction.guild_id,
                        target=code,
                        reason="Création d'un département",
                        details={"name": name},
                    )
                )
                await session.flush()
        except IntegrityError:
            await interaction.response.send_message(
                "Ce code ou ce nom de département existe déjà.",
                ephemeral=True,
            )
            return
        except SQLAlchemyError:
            logger.exception("Impossible de créer le département %s", code)
            await interaction.response.send_message("Création dans la base de données impossible.", ephemeral=True)
            return
        await interaction.response.send_message(
            f"Département **{code} — {name}** créé.",
            ephemeral=True,
        )

    @departments.command(name="link-server", description="Associer ce serveur Discord à un département")
    async def department_link_server(interaction: discord.Interaction, code: str) -> None:
        if not await require_manager(interaction):
            return
        code = code.strip().upper()
        if not _DEPARTMENT_CODE.fullmatch(code):
            await interaction.response.send_message("Code de département invalide.", ephemeral=True)
            return
        try:
            async with session_factory() as session:
                department = await session.get(Department, code)
                if department is None or not department.active:
                    await interaction.response.send_message("Département introuvable ou désactivé.", ephemeral=True)
                    return
        except SQLAlchemyError:
            logger.exception("Impossible de valider le département %s", code)
            await interaction.response.send_message("Lecture de la base de données impossible.", ephemeral=True)
            return

        async def link_server() -> str:
            async with session_factory.begin() as session:
                department = await session.get(Department, code)
                if department is None or not department.active:
                    return "Le département n'est plus actif; association annulée."
                association = await session.get(DepartmentServer, interaction.guild.id, with_for_update=True)
                old_code = association.department_code if association else None
                if association is None:
                    association = DepartmentServer(
                        guild_id=interaction.guild.id,
                        department_code=code,
                        name=interaction.guild.name[:100],
                        active=True,
                    )
                    session.add(association)
                else:
                    association.department_code = code
                    association.name = interaction.guild.name[:100]
                    association.active = True
                session.add(
                    AuditLog(
                        actor_discord_id=interaction.user.id,
                        action="department_server_linked",
                        guild_id=interaction.guild.id,
                        target=code,
                        reason="Association de serveur confirmée",
                        details={"previous_department_code": old_code},
                    )
                )
            return f"Ce serveur est maintenant associé au département **{code}**."

        await ask_confirmation(
            interaction,
            description=f"Associer le serveur **{interaction.guild.name}** au département **{code}** ?",
            action=link_server,
            authorize=authorize_confirmation,
        )

    @departments.command(name="deactivate", description="Désactiver un département sans supprimer son historique")
    async def department_deactivate(interaction: discord.Interaction, code: str) -> None:
        if not await require_manager(interaction):
            return
        code = code.strip().upper()
        if not _DEPARTMENT_CODE.fullmatch(code):
            await interaction.response.send_message("Code de département invalide.", ephemeral=True)
            return

        async def deactivate() -> str:
            async with session_factory.begin() as session:
                department = await session.get(Department, code, with_for_update=True)
                if department is None:
                    return "Département introuvable."
                if not department.active:
                    return "Ce département est déjà désactivé."
                department.active = False
                session.add(
                    AuditLog(
                        actor_discord_id=interaction.user.id,
                        action="department_deactivated",
                        guild_id=interaction.guild_id,
                        target=code,
                        reason="Désactivation confirmée depuis Discord",
                        details={"name": department.name},
                    )
                )
            return f"Département **{code}** désactivé. Son historique reste conservé."

        await ask_confirmation(
            interaction,
            description=f"Désactiver le département **{code}** ? Aucun historique ne sera supprimé.",
            action=deactivate,
            authorize=authorize_confirmation,
        )

    @departments.command(name="activate", description="Réactiver un département")
    async def department_activate(interaction: discord.Interaction, code: str) -> None:
        if not await require_manager(interaction):
            return
        code = code.strip().upper()
        if not _DEPARTMENT_CODE.fullmatch(code):
            await interaction.response.send_message("Code de département invalide.", ephemeral=True)
            return
        try:
            async with session_factory.begin() as session:
                department = await session.get(Department, code, with_for_update=True)
                if department is None:
                    await interaction.response.send_message("Département introuvable.", ephemeral=True)
                    return
                department.active = True
                session.add(
                    AuditLog(
                        actor_discord_id=interaction.user.id,
                        action="department_activated",
                        guild_id=interaction.guild_id,
                        target=code,
                        reason="Réactivation du département",
                        details={"name": department.name},
                    )
                )
        except SQLAlchemyError:
            logger.exception("Impossible de réactiver le département %s", code)
            await interaction.response.send_message("Modification de la base de données impossible.", ephemeral=True)
            return
        await interaction.response.send_message(f"Département **{code}** actif.", ephemeral=True)

    @personnel.command(name="create", description="Créer une fiche de personnel")
    async def personnel_create(
        interaction: discord.Interaction,
        member: discord.Member,
        roleplay_name: str,
        department_code: str | None = None,
        rank: str = "Recrue",
    ) -> None:
        if not await require_manager(interaction):
            return
        if member.id == interaction.user.id:
            await interaction.response.send_message(
                "Vous ne pouvez pas créer votre propre fiche depuis cette commande.",
                ephemeral=True,
            )
            return
        rp_name, rank = roleplay_name.strip(), rank.strip()
        department_code = department_code.strip().upper() if department_code else None
        if not rp_name or len(rp_name) > 100 or not rank or len(rank) > 80:
            await interaction.response.send_message(
                "Le nom RP et le grade doivent être renseignés (100 et 80 caractères maximum).",
                ephemeral=True,
            )
            return
        try:
            async with session_factory.begin() as session:
                if department_code:
                    department = await session.get(Department, department_code)
                    if department is None or not department.active:
                        await interaction.response.send_message(
                            "Le département n'existe pas ou est désactivé.",
                            ephemeral=True,
                        )
                        return
                record = Personnel(
                    discord_id=member.id,
                    roleplay_name=rp_name,
                    department_code=department_code,
                    rank=rank,
                    status="active",
                )
                session.add(record)
                await session.flush()
                session.add(
                    PersonnelHistory(
                        personnel_id=record.id,
                        action="created",
                        old_value=None,
                        new_value=f"{rp_name}; {department_code or 'sans département'}; {rank}",
                        actor_discord_id=interaction.user.id,
                        reason="Création de la fiche de personnel",
                    )
                )
                personnel_code = record.personnel_code
                session.add(
                    AuditLog(
                        actor_discord_id=interaction.user.id,
                        action="personnel_created",
                        guild_id=interaction.guild_id,
                        target=personnel_code,
                        reason="Création d'une fiche de personnel",
                        details={"discord_id": member.id, "department_code": department_code},
                    )
                )
        except IntegrityError:
            await interaction.response.send_message(
                "Une fiche existe déjà pour ce compte Discord.",
                ephemeral=True,
            )
            return
        except SQLAlchemyError:
            logger.exception("Impossible de créer la fiche pour le membre %s", member.id)
            await interaction.response.send_message("Création dans la base de données impossible.", ephemeral=True)
            return
        await interaction.response.send_message(
            f"Fiche **{personnel_code}** créée pour {member.mention}.",
            ephemeral=True,
            allowed_mentions=discord.AllowedMentions.none(),
        )

    @personnel.command(name="list", description="Lister les fiches du personnel")
    async def personnel_list(interaction: discord.Interaction) -> None:
        if not await require_manager(interaction):
            return
        try:
            async with session_factory() as session:
                rows = (
                    await session.scalars(
                        select(Personnel)
                        .where(Personnel.status != "archived")
                        .order_by(Personnel.id.desc())
                        .limit(25)
                    )
                ).all()
                departments_by_code = {
                    row.code: row.name
                    for row in (
                        await session.scalars(select(Department))
                    ).all()
                }
        except SQLAlchemyError:
            logger.exception("Impossible de lire le personnel")
            await interaction.response.send_message("Lecture de la base de données impossible.", ephemeral=True)
            return
        lines = [
            f"**FR-{row.id:05d}** — {row.roleplay_name} · {row.rank} · "
            f"{departments_by_code.get(row.department_code, 'Sans département')}"
            for row in rows
        ]
        await interaction.response.send_message(
            "\n".join(lines) if lines else "Aucune fiche active.",
            ephemeral=True,
        )

    @personnel.command(name="view", description="Consulter une fiche de personnel")
    async def personnel_view(interaction: discord.Interaction, personnel_code: str) -> None:
        if not await require_manager(interaction):
            return
        match = _PERSONNEL_CODE.fullmatch(personnel_code.strip())
        if match is None:
            await interaction.response.send_message("Identifiant attendu : FR-00001.", ephemeral=True)
            return
        try:
            async with session_factory() as session:
                record = await session.get(Personnel, int(match.group(1)))
                department = (
                    await session.get(Department, record.department_code)
                    if record and record.department_code
                    else None
                )
        except SQLAlchemyError:
            logger.exception("Impossible de consulter la fiche %s", personnel_code)
            await interaction.response.send_message("Lecture de la base de données impossible.", ephemeral=True)
            return
        if record is None:
            await interaction.response.send_message("Fiche introuvable.", ephemeral=True)
            return
        embed = discord.Embed(
            title=f"Fiche FR-{record.id:05d}",
            description=record.roleplay_name,
            color=discord.Colour.from_rgb(16, 43, 76),
        )
        embed.add_field(name="Discord", value=f"<@{record.discord_id}>", inline=True)
        embed.add_field(name="Département", value=department.name if department else "Aucun", inline=True)
        embed.add_field(name="Grade", value=record.rank, inline=True)
        embed.add_field(name="Statut", value=record.status, inline=True)
        await interaction.response.send_message(
            embed=embed,
            ephemeral=True,
            allowed_mentions=discord.AllowedMentions.none(),
        )

    @personnel.command(name="history", description="Consulter l'historique administratif d'une fiche")
    async def personnel_history(interaction: discord.Interaction, personnel_code: str) -> None:
        if not await require_manager(interaction):
            return
        match = _PERSONNEL_CODE.fullmatch(personnel_code.strip())
        if match is None:
            await interaction.response.send_message("Identifiant attendu : FR-00001.", ephemeral=True)
            return
        try:
            async with session_factory() as session:
                record = await session.get(Personnel, int(match.group(1)))
                if record is None:
                    history = []
                else:
                    history = (
                        await session.scalars(
                            select(PersonnelHistory)
                            .where(PersonnelHistory.personnel_id == record.id)
                            .order_by(PersonnelHistory.created_at.desc())
                            .limit(20)
                        )
                    ).all()
        except SQLAlchemyError:
            logger.exception("Impossible de lire l'historique du personnel %s", personnel_code)
            await interaction.response.send_message("Lecture de la base de données impossible.", ephemeral=True)
            return
        if record is None or not history:
            await interaction.response.send_message("Aucun historique enregistré.", ephemeral=True)
            return
        embed = discord.Embed(
            title=f"Historique FR-{record.id:05d}",
            color=discord.Colour.from_rgb(16, 43, 76),
        )
        for change in history:
            values = f"{change.old_value or '—'} → {change.new_value or '—'}"
            embed.add_field(
                name=f"{change.action} · <t:{int(change.created_at.timestamp())}:R>",
                value=f"{values}\nMotif : {change.reason[:500]}",
                inline=False,
            )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def request_change(
        interaction: discord.Interaction,
        *,
        personnel_code: str,
        action_name: str,
        new_value: str,
        reason: str,
        confirmation: str,
    ) -> None:
        if not await require_manager(interaction):
            return
        match = _PERSONNEL_CODE.fullmatch(personnel_code.strip())
        reason = reason.strip()
        if match is None or not reason or len(reason) > 500:
            await interaction.response.send_message(
                "Identifiant FR-00001 et motif obligatoire (500 caractères maximum).",
                ephemeral=True,
            )
            return
        record_id = int(match.group(1))

        async def apply_change() -> str:
            async with session_factory.begin() as session:
                record = await session.get(Personnel, record_id, with_for_update=True)
                if record is None:
                    return "Fiche introuvable; aucune modification effectuée."
                if action_name == "rank_changed" and record.discord_id == interaction.user.id:
                    return "Vous ne pouvez pas modifier votre propre grade."
                if action_name in {"rank_changed", "department_transferred"} and record.status != "active":
                    return "La fiche n'est pas active; réactivez-la avant cette modification."
                if action_name == "rank_changed":
                    old_value = record.rank
                    record.rank = new_value
                elif action_name == "department_transferred":
                    department = await session.get(Department, new_value)
                    if department is None or not department.active:
                        return "Département introuvable ou désactivé; aucune modification effectuée."
                    old_value = record.department_code or "Aucun département"
                    record.department_code = new_value
                elif action_name == "archived":
                    old_value = record.status
                    record.status = "archived"
                elif action_name == "suspended":
                    old_value = record.status
                    record.status = "suspended"
                else:
                    old_value = record.status
                    record.status = "active"
                session.add(
                    PersonnelHistory(
                        personnel_id=record.id,
                        action=action_name,
                        old_value=old_value,
                        new_value=new_value,
                        actor_discord_id=interaction.user.id,
                        reason=reason,
                    )
                )
                session.add(
                    AuditLog(
                        actor_discord_id=interaction.user.id,
                        action=f"personnel_{action_name}",
                        guild_id=interaction.guild_id,
                        target=f"FR-{record_id:05d}",
                        reason=reason,
                        details={"old_value": old_value, "new_value": new_value},
                    )
                )
            return f"Fiche **FR-{record_id:05d}** mise à jour. Motif enregistré : {reason}"

        await ask_confirmation(
            interaction,
            description=confirmation,
            action=apply_change,
            authorize=authorize_confirmation,
        )

    @personnel.command(name="promote", description="Modifier le grade après confirmation")
    async def personnel_promote(
        interaction: discord.Interaction,
        personnel_code: str,
        new_rank: str,
        reason: str,
    ) -> None:
        new_rank = new_rank.strip()
        if not new_rank or len(new_rank) > 80:
            await interaction.response.send_message("Grade invalide (80 caractères maximum).", ephemeral=True)
            return
        await request_change(
            interaction,
            personnel_code=personnel_code,
            action_name="rank_changed",
            new_value=new_rank,
            reason=reason,
            confirmation=f"Confirmer le changement de grade de **{personnel_code}** vers **{new_rank}** ?",
        )

    @personnel.command(name="transfer", description="Transférer un membre après confirmation")
    async def personnel_transfer(
        interaction: discord.Interaction,
        personnel_code: str,
        department_code: str,
        reason: str,
    ) -> None:
        await request_change(
            interaction,
            personnel_code=personnel_code,
            action_name="department_transferred",
            new_value=department_code.strip().upper(),
            reason=reason,
            confirmation=(
                f"Confirmer le transfert de **{personnel_code}** vers "
                f"**{department_code.strip().upper()}** ?"
            ),
        )

    @personnel.command(name="archive", description="Archiver une fiche après confirmation")
    async def personnel_archive(
        interaction: discord.Interaction,
        personnel_code: str,
        reason: str,
    ) -> None:
        await request_change(
            interaction,
            personnel_code=personnel_code,
            action_name="archived",
            new_value="archived",
            reason=reason,
            confirmation=f"Archiver la fiche **{personnel_code}** ? L'historique sera conservé.",
        )

    @personnel.command(name="reinstate", description="Réactiver une fiche après confirmation")
    async def personnel_reinstate(
        interaction: discord.Interaction,
        personnel_code: str,
        reason: str,
    ) -> None:
        await request_change(
            interaction,
            personnel_code=personnel_code,
            action_name="reinstated",
            new_value="active",
            reason=reason,
            confirmation=f"Réactiver la fiche **{personnel_code}** ?",
        )

    @personnel.command(name="suspend", description="Suspendre une fiche après confirmation")
    async def personnel_suspend(
        interaction: discord.Interaction,
        personnel_code: str,
        reason: str,
    ) -> None:
        await request_change(
            interaction,
            personnel_code=personnel_code,
            action_name="suspended",
            new_value="suspended",
            reason=reason,
            confirmation=f"Suspendre la fiche **{personnel_code}** ?",
        )

    return departments, personnel
