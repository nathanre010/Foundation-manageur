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
from models import AuditLog, Department, Personnel, Training, TrainingEnrollment

logger = logging.getLogger(__name__)
_PERSONNEL_CODE = re.compile(r"^FR-(\d{1,10})$", re.IGNORECASE)


def create_training_group(engine: AsyncEngine, settings: Settings) -> app_commands.Group:
    training = app_commands.Group(name="training", description="Formations RP Foundation Roleplay")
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

    async def authorize_confirmation(interaction: discord.Interaction) -> bool:
        return interaction.guild is not None and has_admin_access(
            interaction.user,
            manage_guild=interaction.permissions.manage_guild,
            configured_role_ids=settings.manager_admin_role_ids,
        )

    @training.command(name="create", description="Créer un parcours de formation RP")
    async def training_create(
        interaction: discord.Interaction,
        department_code: str,
        name: str,
        description: str,
    ) -> None:
        if not await manager_only(interaction):
            return
        code, name, description = department_code.strip().upper(), name.strip(), description.strip()
        if not name or len(name) > 120 or not description or len(description) > 2000:
            await interaction.response.send_message(
                "Nom requis (120 caractères max) et description requise (2 000 caractères max).",
                ephemeral=True,
            )
            return
        try:
            async with session_factory.begin() as session:
                department = await session.get(Department, code)
                if department is None or not department.active:
                    await interaction.response.send_message("Département introuvable ou désactivé.", ephemeral=True)
                    return
                course = Training(
                    department_code=code,
                    name=name,
                    description=description,
                    trainer_discord_id=interaction.user.id,
                    active=True,
                )
                session.add(course)
                await session.flush()
                session.add(
                    AuditLog(
                        actor_discord_id=interaction.user.id,
                        action="training_created",
                        guild_id=interaction.guild_id,
                        target=str(course.id),
                        reason="Création d'une formation RP",
                        details={"department_code": code, "name": name},
                    )
                )
                course_id = course.id
        except SQLAlchemyError:
            logger.exception("Impossible de créer la formation")
            await interaction.response.send_message("Création dans la base de données impossible.", ephemeral=True)
            return
        await interaction.response.send_message(
            f"Formation **{name}** créée pour **{code}**. Référence : `{course_id}`.",
            ephemeral=True,
        )

    @training.command(name="list", description="Lister les formations actives")
    async def training_list(interaction: discord.Interaction) -> None:
        if not await manager_only(interaction):
            return
        try:
            async with session_factory() as session:
                rows = (
                    await session.scalars(
                        select(Training).where(Training.active.is_(True)).order_by(Training.name).limit(20)
                    )
                ).all()
        except SQLAlchemyError:
            logger.exception("Impossible de lire les formations")
            await interaction.response.send_message("Lecture de la base de données impossible.", ephemeral=True)
            return
        if not rows:
            await interaction.response.send_message("Aucune formation active.", ephemeral=True)
            return
        await interaction.response.send_message(
            "\n".join(
                f"`{row.id}` · **{row.name}** · {row.department_code} · formateur <@{row.trainer_discord_id}>"
                for row in rows
            ),
            ephemeral=True,
            allowed_mentions=discord.AllowedMentions.none(),
        )

    @training.command(name="enroll", description="Inscrire un membre à une formation")
    async def training_enroll(
        interaction: discord.Interaction,
        training_id: str,
        personnel_code: str,
    ) -> None:
        if not await manager_only(interaction):
            return
        try:
            course_id = UUID(training_id)
        except ValueError:
            await interaction.response.send_message("Identifiant de formation invalide.", ephemeral=True)
            return
        personnel_match = _PERSONNEL_CODE.fullmatch(personnel_code.strip())
        if personnel_match is None:
            await interaction.response.send_message("Identifiant attendu : FR-00001.", ephemeral=True)
            return
        try:
            async with session_factory.begin() as session:
                course = await session.get(Training, course_id)
                person = await session.get(Personnel, int(personnel_match.group(1)))
                if course is None or not course.active:
                    await interaction.response.send_message("Formation introuvable ou inactive.", ephemeral=True)
                    return
                if person is None or person.status != "active":
                    await interaction.response.send_message("Fiche active introuvable.", ephemeral=True)
                    return
                if person.department_code != course.department_code:
                    await interaction.response.send_message(
                        "Le membre n'appartient pas au département de cette formation.",
                        ephemeral=True,
                    )
                    return
                enrollment = TrainingEnrollment(training_id=course.id, personnel_id=person.id)
                session.add(enrollment)
                await session.flush()
                session.add(
                    AuditLog(
                        actor_discord_id=interaction.user.id,
                        action="training_enrolled",
                        guild_id=interaction.guild_id,
                        target=str(enrollment.id),
                        reason="Inscription à une formation",
                        details={"personnel_code": person.personnel_code, "training_id": str(course.id)},
                    )
                )
                enrollment_id = enrollment.id
        except IntegrityError:
            await interaction.response.send_message(
                "Ce membre possède déjà une inscription en attente à cette formation.",
                ephemeral=True,
            )
            return
        except SQLAlchemyError:
            logger.exception("Impossible d'inscrire le membre à la formation")
            await interaction.response.send_message("Inscription dans la base de données impossible.", ephemeral=True)
            return
        await interaction.response.send_message(
            f"Inscription créée : `{enrollment_id}`.",
            ephemeral=True,
        )

    @training.command(name="validate", description="Valider ou refuser une inscription après confirmation")
    async def training_validate(
        interaction: discord.Interaction,
        enrollment_id: str,
        result: Literal["validated", "failed"],
        note: str,
    ) -> None:
        if not await manager_only(interaction):
            return
        try:
            record_id = UUID(enrollment_id)
        except ValueError:
            await interaction.response.send_message("Identifiant d'inscription invalide.", ephemeral=True)
            return
        note = note.strip()
        if not note or len(note) > 500:
            await interaction.response.send_message("Motif obligatoire (500 caractères maximum).", ephemeral=True)
            return

        async def apply_result() -> str:
            async with session_factory.begin() as session:
                enrollment = await session.scalar(
                    select(TrainingEnrollment)
                    .where(TrainingEnrollment.id == record_id)
                    .with_for_update()
                )
                if enrollment is None:
                    return "Inscription introuvable."
                if enrollment.status != "pending":
                    return "Cette inscription a déjà été examinée."
                enrollment.status = result
                enrollment.result_note = note
                enrollment.reviewed_by = interaction.user.id
                enrollment.reviewed_at = await session.scalar(select(func.now()))
                session.add(
                    AuditLog(
                        actor_discord_id=interaction.user.id,
                        action=f"training_{result}",
                        guild_id=interaction.guild_id,
                        target=str(record_id),
                        reason=note,
                        details={"personnel_id": enrollment.personnel_id},
                    )
                )
            return f"Résultat enregistré : **{result}**. {note}"

        await ask_confirmation(
            interaction,
            description=f"Confirmer le résultat **{result}** pour `{record_id}` ?\nNote : {note}",
            action=apply_result,
            authorize=authorize_confirmation,
        )

    @training.command(name="history", description="Consulter le parcours de formation d'une fiche")
    async def training_history(interaction: discord.Interaction, personnel_code: str) -> None:
        if not await manager_only(interaction):
            return
        match = _PERSONNEL_CODE.fullmatch(personnel_code.strip())
        if match is None:
            await interaction.response.send_message("Identifiant attendu : FR-00001.", ephemeral=True)
            return
        try:
            async with session_factory() as session:
                person = await session.get(Personnel, int(match.group(1)))
                if person is None:
                    rows = []
                else:
                    rows = (
                        await session.scalars(
                            select(TrainingEnrollment)
                            .where(TrainingEnrollment.personnel_id == person.id)
                            .order_by(TrainingEnrollment.created_at.desc())
                            .limit(20)
                        )
                    ).all()
        except SQLAlchemyError:
            logger.exception("Impossible de lire l'historique de formation")
            await interaction.response.send_message("Lecture de la base de données impossible.", ephemeral=True)
            return
        if person is None or not rows:
            await interaction.response.send_message("Aucun historique de formation.", ephemeral=True)
            return
        await interaction.response.send_message(
            "\n".join(
                f"`{row.training_id}` · {row.status} · {row.result_note or 'En attente'}"
                for row in rows
            ),
            ephemeral=True,
        )

    return training
