import logging

import discord
from discord import app_commands
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from config.settings import Settings
from core.database import create_session_factory
from core.permissions import has_admin_access
from models import (
    AuditLog,
    Department,
    Personnel,
    Recruitment,
    SCPRecord,
    SCPReport,
    SecurityEvent,
    Training,
    TrainingEnrollment,
)

logger = logging.getLogger(__name__)


def create_report_groups(
    engine: AsyncEngine,
    settings: Settings,
) -> tuple[app_commands.Group, app_commands.Group]:
    statistics = app_commands.Group(name="statistics", description="Statistiques Foundation Roleplay")
    logs = app_commands.Group(name="logs", description="Journaux administratifs Foundation Manager")
    session_factory = create_session_factory(engine)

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

    @statistics.command(name="global", description="Voir les effectifs et les volumes globaux")
    async def statistics_global(interaction: discord.Interaction) -> None:
        if not await manager_only(interaction):
            return
        try:
            async with session_factory() as session:
                people = (
                    await session.execute(
                        select(Personnel.status, func.count())
                        .group_by(Personnel.status)
                    )
                ).all()
                department_count = await session.scalar(
                    select(func.count()).select_from(Department).where(Department.active.is_(True))
                )
                recruitment_count = await session.scalar(
                    select(func.count()).select_from(Recruitment)
                )
                scp_count = await session.scalar(select(func.count()).select_from(SCPRecord))
                training_count = await session.scalar(select(func.count()).select_from(Training))
        except SQLAlchemyError:
            logger.exception("Impossible de produire les statistiques globales")
            await interaction.response.send_message("Lecture de la base de données impossible.", ephemeral=True)
            return
        status_lines = "\n".join(f"{status} : {count}" for status, count in people) or "Aucune fiche"
        embed = discord.Embed(
            title="Statistiques Foundation Roleplay",
            description="Effectifs enregistrés dans la base de données.",
            color=discord.Colour.from_rgb(16, 43, 76),
        )
        embed.add_field(name="Personnel", value=status_lines, inline=True)
        embed.add_field(name="Départements actifs", value=str(department_count or 0), inline=True)
        embed.add_field(name="Candidatures", value=str(recruitment_count or 0), inline=True)
        embed.add_field(name="Dossiers SCP RP", value=str(scp_count or 0), inline=True)
        embed.add_field(name="Formations", value=str(training_count or 0), inline=True)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @statistics.command(name="department", description="Voir les effectifs par département")
    async def statistics_department(interaction: discord.Interaction) -> None:
        if not await manager_only(interaction):
            return
        try:
            async with session_factory() as session:
                rows = (
                    await session.execute(
                        select(Department.code, Department.name, func.count(Personnel.id))
                        .outerjoin(
                            Personnel,
                            (Personnel.department_code == Department.code)
                            & (Personnel.status == "active"),
                        )
                        .where(Department.active.is_(True))
                        .group_by(Department.code, Department.name)
                        .order_by(Department.code)
                    )
                ).all()
        except SQLAlchemyError:
            logger.exception("Impossible de produire les statistiques par département")
            await interaction.response.send_message("Lecture de la base de données impossible.", ephemeral=True)
            return
        body = "\n".join(f"**{code} — {name}** : {count}" for code, name, count in rows)
        await interaction.response.send_message(body or "Aucun département actif.", ephemeral=True)

    @statistics.command(name="recruitment", description="Voir les candidatures par statut")
    async def statistics_recruitment(interaction: discord.Interaction) -> None:
        if not await manager_only(interaction):
            return
        try:
            async with session_factory() as session:
                rows = (
                    await session.execute(
                        select(Recruitment.status, func.count()).group_by(Recruitment.status)
                    )
                ).all()
        except SQLAlchemyError:
            logger.exception("Impossible de produire les statistiques de recrutement")
            await interaction.response.send_message("Lecture de la base de données impossible.", ephemeral=True)
            return
        body = "\n".join(f"**{status}** : {count}" for status, count in rows)
        await interaction.response.send_message(body or "Aucune candidature.", ephemeral=True)

    @statistics.command(name="security", description="Voir les événements récents par gravité")
    async def statistics_security(interaction: discord.Interaction) -> None:
        if not await manager_only(interaction):
            return
        if interaction.guild_id != settings.protect_guild_id:
            await interaction.response.send_message(
                "Ces statistiques sont réservées au serveur Protect configuré.",
                ephemeral=True,
            )
            return
        try:
            async with session_factory() as session:
                rows = (
                    await session.execute(
                        select(SecurityEvent.severity, func.count())
                        .where(SecurityEvent.guild_id == interaction.guild_id)
                        .group_by(SecurityEvent.severity)
                    )
                ).all()
        except SQLAlchemyError:
            logger.exception("Impossible de produire les statistiques de sécurité")
            await interaction.response.send_message("Lecture de la base de données impossible.", ephemeral=True)
            return
        body = "\n".join(f"**{severity}** : {count}" for severity, count in rows)
        await interaction.response.send_message(body or "Aucun événement de sécurité.", ephemeral=True)

    @statistics.command(name="training", description="Voir les résultats de formation")
    async def statistics_training(interaction: discord.Interaction) -> None:
        if not await manager_only(interaction):
            return
        try:
            async with session_factory() as session:
                rows = (
                    await session.execute(
                        select(TrainingEnrollment.status, func.count())
                        .group_by(TrainingEnrollment.status)
                    )
                ).all()
        except SQLAlchemyError:
            logger.exception("Impossible de produire les statistiques de formation")
            await interaction.response.send_message("Lecture de la base de données impossible.", ephemeral=True)
            return
        body = "\n".join(f"**{status}** : {count}" for status, count in rows)
        await interaction.response.send_message(body or "Aucune inscription.", ephemeral=True)

    @logs.command(name="recent", description="Consulter les dernières opérations administratives")
    @app_commands.describe(personnel_code="Filtrer par identifiant FR-00001 (facultatif)")
    async def logs_recent(
        interaction: discord.Interaction,
        personnel_code: str | None = None,
    ) -> None:
        if not await manager_only(interaction):
            return
        query = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(20)
        if personnel_code:
            target = personnel_code.strip().upper()
            query = query.where(AuditLog.target == target)
        try:
            async with session_factory() as session:
                rows = (await session.scalars(query)).all()
        except SQLAlchemyError:
            logger.exception("Impossible de lire le journal administratif")
            await interaction.response.send_message("Lecture de la base de données impossible.", ephemeral=True)
            return
        if not rows:
            await interaction.response.send_message("Aucune opération enregistrée.", ephemeral=True)
            return
        embed = discord.Embed(
            title="Journal administratif",
            color=discord.Colour.from_rgb(16, 43, 76),
        )
        for row in rows:
            embed.add_field(
                name=f"{row.action} · <t:{int(row.created_at.timestamp())}:R>",
                value=f"Cible : {row.target or '—'} · acteur <@{row.actor_discord_id or 0}>\nMotif : {row.reason or '—'}",
                inline=False,
            )
        await interaction.response.send_message(
            embed=embed,
            ephemeral=True,
            allowed_mentions=discord.AllowedMentions.none(),
        )

    return statistics, logs
