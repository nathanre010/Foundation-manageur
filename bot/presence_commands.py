from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable

import discord
from discord import app_commands

from config.settings import Settings
from core.permissions import has_admin_access

logger = logging.getLogger(__name__)
PresenceSetter = Callable[..., Awaitable[None]]
Sleep = Callable[[float], Awaitable[None]]
ROTATING_STATUSES = (discord.Status.online, discord.Status.idle, discord.Status.dnd)


class PresenceRotator:
    MIN_INTERVAL_MINUTES = 1
    MAX_INTERVAL_MINUTES = 1440

    def __init__(
        self,
        set_presence: PresenceSetter,
        *,
        sleep: Sleep = asyncio.sleep,
    ) -> None:
        self._set_presence = set_presence
        self._sleep = sleep
        self._task: asyncio.Task[None] | None = None
        self._activity: discord.BaseActivity | None = None
        self._interval_minutes: int | None = None

    @property
    def running(self) -> bool:
        return self._task is not None and not self._task.done()

    @property
    def interval_minutes(self) -> int | None:
        return self._interval_minutes if self.running else None

    async def start(self, activity: discord.BaseActivity, interval_minutes: int) -> None:
        if not self.MIN_INTERVAL_MINUTES <= interval_minutes <= self.MAX_INTERVAL_MINUTES:
            raise ValueError(
                f"L'intervalle doit être entre {self.MIN_INTERVAL_MINUTES} et "
                f"{self.MAX_INTERVAL_MINUTES} minutes."
            )
        await self.stop()
        self._activity = activity
        self._interval_minutes = interval_minutes
        await self._set_presence(status=discord.Status.online, activity=activity)
        self._task = asyncio.create_task(self._rotate(interval_minutes))

    async def _rotate(self, interval_minutes: int) -> None:
        status_index = 0
        try:
            while True:
                await self._sleep(interval_minutes * 60)
                status_index = (status_index + 1) % len(ROTATING_STATUSES)
                await self._set_presence(
                    status=ROTATING_STATUSES[status_index],
                    activity=self._activity,
                )
        except asyncio.CancelledError:
            raise
        except (discord.HTTPException, OSError):
            logger.exception("Échec de la mise à jour automatique de la présence Discord")

    async def stop(self) -> None:
        task = self._task
        self._task = None
        self._interval_minutes = None
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

    async def close(self) -> None:
        await self.stop()

    async def set_once(
        self,
        *,
        status: discord.Status,
        activity: discord.BaseActivity | None,
    ) -> None:
        await self.stop()
        self._activity = activity
        await self._set_presence(status=status, activity=activity)


def _make_activity(kind: str, text: str) -> discord.BaseActivity:
    if kind == "playing":
        return discord.Game(name=text)
    activity_types = {
        "watching": discord.ActivityType.watching,
        "listening": discord.ActivityType.listening,
        "competing": discord.ActivityType.competing,
    }
    return discord.Activity(type=activity_types[kind], name=text)


def create_presence_group(
    bot: discord.Client,
    settings: Settings,
    rotator: PresenceRotator,
) -> app_commands.Group:
    group = app_commands.Group(
        name="presence",
        description="Gérer le statut public du bot Foundation",
    )

    async def authorized(interaction: discord.Interaction) -> bool:
        if (
            interaction.guild is None
            or interaction.guild_id != settings.protect_guild_id
        ):
            await interaction.response.send_message(
                "Cette commande est réservée au serveur défini dans `PROTECT_GUILD_ID`.",
                ephemeral=True,
            )
            return False
        if not has_admin_access(
            interaction.user,
            manage_guild=interaction.permissions.manage_guild,
            configured_role_ids=settings.protect_admin_role_ids,
        ):
            await interaction.response.send_message(
                "Un rôle Protect autorisé ou la permission Discord « Gérer le serveur » est requis.",
                ephemeral=True,
            )
            return False
        return True

    @group.command(name="cycle", description="Faire tourner le statut du bot à intervalle régulier")
    @app_commands.describe(
        interval_minutes="Délai entre les statuts, de 1 à 1440 minutes",
        activity="Texte public affiché (par défaut : Secure, Contain, Protect)",
        activity_type="Forme d'activité (par défaut : Regarde)",
    )
    @app_commands.choices(
        activity_type=[
            app_commands.Choice(name="Joue à", value="playing"),
            app_commands.Choice(name="Regarde", value="watching"),
            app_commands.Choice(name="Écoute", value="listening"),
            app_commands.Choice(name="Participe à", value="competing"),
        ]
    )
    @app_commands.guild_only()
    async def cycle(
        interaction: discord.Interaction,
        interval_minutes: app_commands.Range[int, 1, PresenceRotator.MAX_INTERVAL_MINUTES],
        activity: str = "Secure, Contain, Protect",
        activity_type: str = "watching",
    ) -> None:
        if not await authorized(interaction):
            return
        activity = activity.strip()
        if not 1 <= len(activity) <= 128:
            await interaction.response.send_message(
                "Le texte d'activité doit contenir entre 1 et 128 caractères.",
                ephemeral=True,
            )
            return
        try:
            await rotator.start(_make_activity(activity_type, activity), interval_minutes)
        except (ValueError, discord.HTTPException) as exc:
            logger.exception("Impossible de démarrer la rotation du statut")
            await interaction.response.send_message(
                f"Impossible de démarrer la rotation : {exc}",
                ephemeral=True,
            )
            return
        await interaction.response.send_message(
            f"Rotation du statut du bot démarrée : **En ligne → Absent → Ne pas déranger**, "
            f"toutes les **{interval_minutes} min**. Activité : **{activity}**. "
            "Ce statut est public et concerne uniquement le bot officiel.",
            ephemeral=True,
        )

    @group.command(name="set", description="Définir le statut public du bot sans rotation")
    @app_commands.describe(
        status="Statut public du bot",
        activity="Texte d'activité affiché (facultatif)",
        activity_type="Forme d'activité affichée",
    )
    @app_commands.choices(
        status=[
            app_commands.Choice(name="En ligne", value="online"),
            app_commands.Choice(name="Absent", value="idle"),
            app_commands.Choice(name="Ne pas déranger", value="dnd"),
        ],
        activity_type=[
            app_commands.Choice(name="Joue à", value="playing"),
            app_commands.Choice(name="Regarde", value="watching"),
            app_commands.Choice(name="Écoute", value="listening"),
            app_commands.Choice(name="Participe à", value="competing"),
        ],
    )
    @app_commands.guild_only()
    async def set_presence(
        interaction: discord.Interaction,
        status: app_commands.Choice[str],
        activity: str | None = None,
        activity_type: app_commands.Choice[str] | None = None,
    ) -> None:
        if not await authorized(interaction):
            return
        if activity is not None:
            activity = activity.strip()
            if not 1 <= len(activity) <= 128:
                await interaction.response.send_message(
                    "Le texte d'activité doit contenir entre 1 et 128 caractères.",
                    ephemeral=True,
                )
                return
        selected_activity = (
            _make_activity(activity_type.value if activity_type else "playing", activity)
            if activity
            else None
        )
        try:
            await rotator.set_once(
                status=discord.Status(status.value),
                activity=selected_activity,
            )
        except discord.HTTPException as exc:
            logger.exception("Impossible de modifier la présence du bot")
            await interaction.response.send_message(
                f"Impossible de modifier la présence : {exc}",
                ephemeral=True,
            )
            return
        await interaction.response.send_message(
            f"Statut du bot défini sur **{status.name}**"
            + (f" · activité **{activity}**." if activity else ".")
            + " Seul le bot officiel est concerné.",
            ephemeral=True,
        )

    @group.command(name="stop", description="Arrêter la rotation du statut")
    @app_commands.guild_only()
    async def stop(interaction: discord.Interaction) -> None:
        if not await authorized(interaction):
            return
        await rotator.stop()
        await interaction.response.send_message(
            "Rotation arrêtée. Le statut actuel du bot est conservé.",
            ephemeral=True,
        )

    return group
