import logging
import re
from typing import Literal
from uuid import UUID

import discord
from discord import app_commands
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from bot.confirmations import ask_confirmation
from config.settings import Settings
from core.database import create_session_factory
from core.permissions import has_admin_access
from models import (
    AuditLog,
    Department,
    DepartmentServer,
    Personnel,
    PersonnelHistory,
    Recruitment,
    SCPRecord,
    SCPReport,
)

logger = logging.getLogger(__name__)
_SCP_ID = re.compile(r"^(?:SCP-\d{3,4}|SCP-XXXX)$", re.IGNORECASE)


def create_records_groups(
    engine: AsyncEngine,
    settings: Settings,
) -> tuple[app_commands.Group, app_commands.Group]:
    session_factory = create_session_factory(engine)
    recruitment = app_commands.Group(name="recruitment", description="Candidatures Foundation Roleplay")
    scp = app_commands.Group(name="scp", description="Dossiers SCP fictifs de Foundation Roleplay")

    async def manager_only(interaction: discord.Interaction) -> bool:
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

    @recruitment.command(name="apply", description="Déposer une candidature RP")
    async def recruitment_apply(
        interaction: discord.Interaction,
        department_code: str,
        roleplay_name: str,
        answers: str,
    ) -> None:
        if interaction.guild_id is None:
            await interaction.response.send_message(
                "Les candidatures doivent être déposées depuis un serveur Discord du réseau.",
                ephemeral=True,
            )
            return
        code, name, text = department_code.strip().upper(), roleplay_name.strip(), answers.strip()
        if not name or len(name) > 100 or not text or len(text) > 4000:
            await interaction.response.send_message(
                "Nom RP obligatoire (100 caractères maximum) et réponses obligatoires (4 000 caractères maximum).",
                ephemeral=True,
            )
            return
        try:
            async with session_factory.begin() as session:
                department = await session.get(Department, code)
                if department is None or not department.active:
                    await interaction.response.send_message(
                        "Département introuvable ou désactivé.",
                        ephemeral=True,
                    )
                    return
                server_link = await session.get(DepartmentServer, interaction.guild_id)
                if (
                    server_link is None
                    or not server_link.active
                    or server_link.department_code != code
                ):
                    await interaction.response.send_message(
                        "Ce serveur n'est pas associé à ce département. "
                        "Un responsable doit utiliser `/department link-server`.",
                        ephemeral=True,
                    )
                    return
                application = Recruitment(
                    discord_id=interaction.user.id,
                    department_code=code,
                    roleplay_name=name,
                    answers=text,
                    status="pending",
                )
                session.add(application)
                await session.flush()
                session.add(
                    AuditLog(
                        actor_discord_id=interaction.user.id,
                        action="recruitment_submitted",
                        guild_id=interaction.guild_id,
                        target=str(application.id),
                        reason="Candidature déposée",
                        details={"department_code": code},
                    )
                )
        except IntegrityError:
            await interaction.response.send_message(
                "Vous avez déjà une candidature en attente pour ce département.",
                ephemeral=True,
            )
            return
        except SQLAlchemyError:
            logger.exception("Impossible d'enregistrer une candidature pour %s", interaction.user.id)
            await interaction.response.send_message("Enregistrement dans la base de données impossible.", ephemeral=True)
            return
        await interaction.response.send_message(
            "Candidature enregistrée. La décision sera prise par un responsable.",
            ephemeral=True,
        )

    @recruitment.command(name="list", description="Lister les candidatures en attente")
    async def recruitment_list(interaction: discord.Interaction) -> None:
        if not await manager_only(interaction):
            return
        try:
            async with session_factory() as session:
                rows = (
                    await session.scalars(
                        select(Recruitment)
                        .where(Recruitment.status == "pending")
                        .order_by(Recruitment.created_at)
                        .limit(20)
                    )
                ).all()
        except SQLAlchemyError:
            logger.exception("Impossible de lire les candidatures")
            await interaction.response.send_message("Lecture de la base de données impossible.", ephemeral=True)
            return
        if not rows:
            await interaction.response.send_message("Aucune candidature en attente.", ephemeral=True)
            return
        body = "\n".join(
            f"`{row.id}` · **{row.roleplay_name}** · {row.department_code} · <@{row.discord_id}>"
            for row in rows
        )
        await interaction.response.send_message(
            body[:4000],
            ephemeral=True,
            allowed_mentions=discord.AllowedMentions.none(),
        )

    @recruitment.command(name="decide", description="Accepter ou refuser après confirmation")
    async def recruitment_decide(
        interaction: discord.Interaction,
        application_id: str,
        decision: Literal["accept", "reject"],
        reason: str,
    ) -> None:
        if not await manager_only(interaction):
            return
        try:
            record_id = UUID(application_id)
        except ValueError:
            await interaction.response.send_message("Identifiant de candidature invalide.", ephemeral=True)
            return
        reason = reason.strip()
        if not reason or len(reason) > 500:
            await interaction.response.send_message("Motif obligatoire (500 caractères maximum).", ephemeral=True)
            return

        async def decide() -> str:
            async with session_factory.begin() as session:
                application = await session.scalar(
                    select(Recruitment)
                    .where(Recruitment.id == record_id)
                    .with_for_update()
                )
                if application is None:
                    return "Candidature introuvable."
                if application.status != "pending":
                    return "Cette candidature a déjà été examinée."
                if decision == "accept":
                    if application.discord_id == interaction.user.id:
                        return "Vous ne pouvez pas accepter votre propre candidature."
                    existing = await session.scalar(
                        select(Personnel.id).where(Personnel.discord_id == application.discord_id)
                    )
                    if existing is not None:
                        return "Ce compte possède déjà une fiche. La candidature n'a pas été modifiée."
                    personnel_record = Personnel(
                        discord_id=application.discord_id,
                        roleplay_name=application.roleplay_name,
                        department_code=application.department_code,
                        rank="Recrue",
                        status="active",
                    )
                    session.add(personnel_record)
                    await session.flush()
                    session.add(
                        PersonnelHistory(
                            personnel_id=personnel_record.id,
                            action="created_from_recruitment",
                            new_value=application.department_code,
                            actor_discord_id=interaction.user.id,
                            reason=reason,
                        )
                    )
                    application.status = "accepted"
                    message = f"Acceptée; fiche FR-{personnel_record.id:05d} créée."
                else:
                    application.status = "rejected"
                    message = "Candidature refusée."
                application.reviewer_discord_id = interaction.user.id
                application.decision_reason = reason
                application.reviewed_at = await session.scalar(select(func.now()))
                session.add(
                    AuditLog(
                        actor_discord_id=interaction.user.id,
                        action=f"recruitment_{application.status}",
                        guild_id=interaction.guild_id,
                        target=str(application.id),
                        reason=reason,
                        details={"discord_id": application.discord_id},
                    )
                )
            return message

        await ask_confirmation(
            interaction,
            description=f"Confirmer la décision **{decision}** pour la candidature `{record_id}` ?\nMotif : {reason}",
            action=decide,
            authorize=authorize_confirmation,
        )

    @scp.command(name="create", description="Créer un dossier SCP fictif")
    async def scp_create(
        interaction: discord.Interaction,
        scp_id: str,
        name: str,
        containment_class: str,
        summary: str,
        department_code: str | None = None,
        clearance_level: str = "Niveau 1",
        zone: str = "",
    ) -> None:
        if not await manager_only(interaction):
            return
        code = scp_id.strip().upper()
        name, containment_class = name.strip(), containment_class.strip()
        summary, clearance_level, zone = summary.strip(), clearance_level.strip(), zone.strip()
        department_code = department_code.strip().upper() if department_code else None
        if (
            not _SCP_ID.fullmatch(code)
            or not name
            or len(name) > 120
            or not containment_class
            or len(containment_class) > 40
            or not summary
            or len(summary) > 4000
            or not clearance_level
            or len(clearance_level) > 40
            or len(zone) > 100
        ):
            await interaction.response.send_message(
                "Vérifiez l'identifiant SCP-123, le nom, la classe, le niveau d'accès et le résumé.",
                ephemeral=True,
            )
            return
        try:
            async with session_factory.begin() as session:
                if department_code:
                    department = await session.get(Department, department_code)
                    if department is None or not department.active:
                        await interaction.response.send_message(
                            "Département responsable introuvable ou désactivé.",
                            ephemeral=True,
                        )
                        return
                session.add(
                    SCPRecord(
                        scp_id=code,
                        name=name,
                        containment_class=containment_class,
                        clearance_level=clearance_level,
                        status="Confiné",
                        department_code=department_code,
                        zone=zone or None,
                        summary=summary,
                        created_by=interaction.user.id,
                    )
                )
                session.add(
                    AuditLog(
                        actor_discord_id=interaction.user.id,
                        action="scp_created",
                        guild_id=interaction.guild_id,
                        target=code,
                        reason="Création d'un dossier SCP fictif",
                        details={"department_code": department_code},
                    )
                )
        except IntegrityError:
            await interaction.response.send_message("Ce dossier SCP existe déjà.", ephemeral=True)
            return
        except SQLAlchemyError:
            logger.exception("Impossible de créer le dossier SCP %s", code)
            await interaction.response.send_message("Création dans la base de données impossible.", ephemeral=True)
            return
        await interaction.response.send_message(
            f"Dossier fictif **{code} — {name}** créé.",
            ephemeral=True,
        )

    @scp.command(name="list", description="Lister les dossiers SCP")
    async def scp_list(interaction: discord.Interaction) -> None:
        if not await manager_only(interaction):
            return
        try:
            async with session_factory() as session:
                rows = (
                    await session.scalars(
                        select(SCPRecord).order_by(SCPRecord.scp_id).limit(25)
                    )
                ).all()
        except SQLAlchemyError:
            logger.exception("Impossible de lire les dossiers SCP")
            await interaction.response.send_message("Lecture de la base de données impossible.", ephemeral=True)
            return
        text = (
            "\n".join(
                f"**{row.scp_id}** — {row.name} · {row.containment_class} · {row.status}"
                for row in rows
            )
            if rows
            else "Aucun dossier SCP enregistré."
        )
        await interaction.response.send_message(text[:4000], ephemeral=True)

    @scp.command(name="view", description="Consulter un dossier SCP fictif")
    async def scp_view(interaction: discord.Interaction, scp_id: str) -> None:
        if not await manager_only(interaction):
            return
        code = scp_id.strip().upper()
        if not _SCP_ID.fullmatch(code):
            await interaction.response.send_message("Identifiant attendu : SCP-173.", ephemeral=True)
            return
        try:
            async with session_factory() as session:
                row = await session.get(SCPRecord, code)
        except SQLAlchemyError:
            logger.exception("Impossible de consulter le dossier SCP %s", code)
            await interaction.response.send_message("Lecture de la base de données impossible.", ephemeral=True)
            return
        if row is None:
            await interaction.response.send_message("Dossier introuvable.", ephemeral=True)
            return
        embed = discord.Embed(
            title=f"{row.scp_id} · {row.name}",
            description=row.summary,
            color=discord.Colour.from_rgb(16, 43, 76),
        )
        embed.add_field(name="Classe RP", value=row.containment_class, inline=True)
        embed.add_field(name="Accès", value=row.clearance_level, inline=True)
        embed.add_field(name="Statut RP", value=row.status, inline=True)
        embed.add_field(name="Zone", value=row.zone or "Non définie", inline=True)
        embed.set_footer(text="Données fictives de l'univers Foundation Roleplay")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @scp.command(name="report", description="Ajouter un rapport RP au dossier SCP")
    async def scp_report(
        interaction: discord.Interaction,
        scp_id: str,
        report_type: str,
        description: str,
    ) -> None:
        if not await manager_only(interaction):
            return
        code = scp_id.strip().upper()
        report_type, description = report_type.strip(), description.strip()
        if not _SCP_ID.fullmatch(code) or not report_type or len(report_type) > 40 or not description or len(description) > 4000:
            await interaction.response.send_message(
                "Identifiant SCP, type (40 caractères max) et description obligatoires.",
                ephemeral=True,
            )
            return
        try:
            async with session_factory.begin() as session:
                record = await session.get(SCPRecord, code)
                if record is None:
                    await interaction.response.send_message("Dossier SCP introuvable.", ephemeral=True)
                    return
                session.add(
                    SCPReport(
                        scp_id=code,
                        author_discord_id=interaction.user.id,
                        report_type=report_type,
                        description=description,
                    )
                )
                session.add(
                    AuditLog(
                        actor_discord_id=interaction.user.id,
                        action="scp_report_added",
                        guild_id=interaction.guild_id,
                        target=code,
                        reason=report_type,
                        details={},
                    )
                )
        except SQLAlchemyError:
            logger.exception("Impossible d'enregistrer le rapport SCP %s", code)
            await interaction.response.send_message("Enregistrement dans la base de données impossible.", ephemeral=True)
            return
        await interaction.response.send_message(
            f"Rapport RP ajouté au dossier **{code}**.",
            ephemeral=True,
        )

    return recruitment, scp
