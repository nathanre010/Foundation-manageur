from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
import logging
import time
from typing import Awaitable, Callable

import discord
from discord import app_commands

from config.settings import Settings
from core.anti_abuse import AntiRaidMonitor, AntiSpamMonitor, MessageSignal, RaidSignal
from core.permissions import has_admin_access

logger = logging.getLogger(__name__)
UpdateCallback = Callable[[], Awaitable[None]]


@dataclass(slots=True)
class MemberCheckSession:
    target_count: int
    duration_minutes: int
    joined_count: int = 0
    running: bool = False
    started_at: float | None = None
    last_signal: RaidSignal | None = None
    update_callback: UpdateCallback | None = field(default=None, repr=False)
    timeout_task: asyncio.Task[None] | None = field(default=None, repr=False)
    last_ui_update: float = 0.0
    simulation_task: asyncio.Task[None] | None = field(default=None, repr=False)
    simulated_count: int = 0
    simulated_members: list["SimulatedMember"] = field(default_factory=list)
    simulated_raid_signal: RaidSignal | None = None
    simulated_spam_signal: MessageSignal | None = None


@dataclass(frozen=True, slots=True)
class SimulatedMember:
    name: str
    status: str
    activity: str
    action: str


class MemberCheckService:
    """Observes real joins or locally simulates anti-abuse inputs."""

    MAX_MEMBERS = 1000
    MAX_DURATION_MINUTES = 30
    UI_UPDATE_INTERVAL_SECONDS = 3
    SIMULATION_INTERVAL_SECONDS = 1

    def __init__(self, settings: Settings | None = None) -> None:
        self.sessions: dict[int, MemberCheckSession] = {}
        self.settings = settings

    def configure(
        self,
        guild_id: int,
        target_count: int,
        duration_minutes: int,
    ) -> MemberCheckSession:
        if not 1 <= target_count <= self.MAX_MEMBERS:
            raise ValueError(f"Le nombre cible doit être compris entre 1 et {self.MAX_MEMBERS}.")
        if not 1 <= duration_minutes <= self.MAX_DURATION_MINUTES:
            raise ValueError(f"La durée doit être comprise entre 1 et {self.MAX_DURATION_MINUTES} minutes.")

        session = self.sessions.get(guild_id)
        if session is not None and (session.running or session.simulation_task is not None):
            raise RuntimeError("Un test est déjà en cours sur ce serveur.")
        session = MemberCheckSession(target_count, duration_minutes)
        self.sessions[guild_id] = session
        return session

    async def start(
        self,
        guild_id: int,
        on_update: UpdateCallback,
        *,
        expected_session: MemberCheckSession | None = None,
    ) -> MemberCheckSession:
        session = self.sessions[guild_id]
        if expected_session is not None and session is not expected_session:
            raise RuntimeError("Ce panneau est expiré. Relancez `/member-check`.")
        if session.running or session.simulation_task is not None:
            raise RuntimeError("Un test est déjà en cours sur ce serveur.")
        session.joined_count = 0
        session.last_signal = None
        session.started_at = time.monotonic()
        session.last_ui_update = session.started_at
        session.running = True
        session.update_callback = on_update
        session.timeout_task = asyncio.create_task(self._expire(guild_id))
        return session

    async def start_simulation(
        self,
        guild_id: int,
        on_update: UpdateCallback,
        *,
        expected_session: MemberCheckSession | None = None,
    ) -> None:
        session = self.sessions[guild_id]
        if expected_session is not None and session is not expected_session:
            raise RuntimeError("Ce panneau est expiré. Relancez `/member-check`.")
        if session.running or session.simulation_task is not None:
            raise RuntimeError("Un test est déjà en cours sur ce serveur.")
        session.simulated_count = 0
        session.simulated_members.clear()
        session.simulated_raid_signal = None
        session.simulated_spam_signal = None
        raid_monitor, spam_monitor = self._create_simulation_monitors()
        session.started_at = time.monotonic()
        session.last_ui_update = session.started_at
        session.update_callback = on_update
        session.simulation_task = asyncio.create_task(
            self._run_simulation(guild_id, raid_monitor, spam_monitor)
        )

    def _create_simulation_monitors(self) -> tuple[AntiRaidMonitor, AntiSpamMonitor]:
        settings = self.settings
        raid_monitor = AntiRaidMonitor(
            settings.anti_raid_window_seconds if settings else 30,
            settings.anti_raid_join_threshold if settings else 8,
        )
        spam_monitor = AntiSpamMonitor(
            settings.anti_spam_window_seconds if settings else 8,
            settings.anti_spam_message_threshold if settings else 6,
            settings.anti_spam_mention_threshold if settings else 5,
        )
        return raid_monitor, spam_monitor

    async def _run_simulation(
        self,
        guild_id: int,
        raid_monitor: AntiRaidMonitor,
        spam_monitor: AntiSpamMonitor,
    ) -> None:
        session = self.sessions[guild_id]
        activities = (
            ("online", "Joue à SCP: Containment Breach", "explore le secteur SCP fictif"),
            ("idle", "Regarde Foundation Protect", "consulte le panneau de sécurité simulé"),
            ("dnd", "Écoute le briefing de la Fondation", "participe à un briefing RP fictif"),
        )
        try:
            deadline = session.started_at + session.duration_minutes * 60
            while session.simulated_count < session.target_count and time.monotonic() < deadline:
                member_number = session.simulated_count + 1
                status, activity, action = activities[(member_number - 1) % len(activities)]
                session.simulated_count = member_number
                session.simulated_members.append(
                    SimulatedMember(
                        name=f"Testeur virtuel {member_number:04d}",
                        status=status,
                        activity=activity,
                        action=action,
                    )
                )
                session.simulated_members[:] = session.simulated_members[-5:]
                raid_signal = raid_monitor.record_join(account_age_seconds=0)
                if raid_signal is not None:
                    session.simulated_raid_signal = raid_signal

                synthetic_user_id = -member_number
                timestamp = time.monotonic()
                spam_signal = None
                for message_index in range(6):
                    spam_signal = spam_monitor.record_message(
                        synthetic_user_id,
                        "test simulé de messages répétés",
                        0,
                        now=timestamp + message_index * 0.1,
                    ) or spam_signal
                if spam_signal is not None:
                    session.simulated_spam_signal = spam_signal

                if (
                    member_number % 10 == 0
                    or member_number == session.target_count
                    or raid_signal is not None
                    or spam_signal is not None
                ):
                    await self._notify_simulation_update(session)
                if member_number < session.target_count:
                    remaining = deadline - time.monotonic()
                    if remaining > 0:
                        await asyncio.sleep(min(self.SIMULATION_INTERVAL_SECONDS, remaining))
        except asyncio.CancelledError:
            raise
        finally:
            session.simulation_task = None
            if session.update_callback is not None:
                await session.update_callback()

    async def _notify_simulation_update(self, session: MemberCheckSession) -> None:
        now = time.monotonic()
        if (
            session.update_callback is not None
            and now - session.last_ui_update >= self.UI_UPDATE_INTERVAL_SECONDS
        ):
            session.last_ui_update = now
            await session.update_callback()

    async def stop_simulation(
        self,
        guild_id: int,
        *,
        notify: bool = True,
        expected_session: MemberCheckSession | None = None,
    ) -> None:
        session = self.sessions.get(guild_id)
        if (
            session is None
            or (expected_session is not None and session is not expected_session)
            or session.simulation_task is None
        ):
            return
        task = session.simulation_task
        if not notify:
            session.update_callback = None
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    async def record_real_join(
        self,
        guild_id: int,
        signal: RaidSignal | None,
    ) -> None:
        session = self.sessions.get(guild_id)
        if session is None or not session.running:
            return
        session.joined_count += 1
        if signal is not None:
            session.last_signal = signal
        if session.joined_count >= session.target_count:
            await self._finish(guild_id)
            return
        now = time.monotonic()
        if (
            session.update_callback is not None
            and now - session.last_ui_update >= self.UI_UPDATE_INTERVAL_SECONDS
        ):
            session.last_ui_update = now
            await session.update_callback()

    async def stop(
        self,
        guild_id: int,
        *,
        notify: bool = True,
        expected_session: MemberCheckSession | None = None,
    ) -> None:
        session = self.sessions.get(guild_id)
        if (
            session is None
            or (expected_session is not None and session is not expected_session)
            or (not session.running and session.simulation_task is None)
        ):
            return
        if session.simulation_task is not None:
            await self.stop_simulation(
                guild_id,
                notify=notify,
                expected_session=expected_session,
            )
        if session.running:
            await self._finish(guild_id, notify=notify)

    async def _expire(self, guild_id: int) -> None:
        session = self.sessions[guild_id]
        try:
            await asyncio.sleep(session.duration_minutes * 60)
        except asyncio.CancelledError:
            return
        if session.running:
            await self._finish(guild_id)

    async def _finish(self, guild_id: int, *, notify: bool = True) -> None:
        session = self.sessions[guild_id]
        session.running = False
        timeout_task = session.timeout_task
        session.timeout_task = None
        if timeout_task is not None and timeout_task is not asyncio.current_task():
            timeout_task.cancel()
            try:
                await timeout_task
            except asyncio.CancelledError:
                pass
        if notify and session.update_callback is not None:
            await session.update_callback()


class MemberCheckPanel(discord.ui.View):
    def __init__(
        self,
        service: MemberCheckService,
        guild_id: int,
        owner_id: int,
    ) -> None:
        super().__init__(timeout=600)
        self.service = service
        self.guild_id = guild_id
        self.owner_id = owner_id
        self.session_state = service.sessions[guild_id]
        self.message: discord.InteractionMessage | None = None

    @property
    def session(self) -> MemberCheckSession:
        return self.session_state

    def make_embed(self) -> discord.Embed:
        session = self.session
        elapsed = (
            max(0, int(time.monotonic() - session.started_at))
            if session.started_at is not None
            else 0
        )
        if session.running:
            status = "Collecte des arrivées réelles en cours"
        elif session.simulation_task is not None:
            status = "Simulation locale en cours"
        else:
            status = "Test arrêté"
        embed = discord.Embed(
            title="Test de protection · membre-check",
            description=(
                "**Collecte réelle** observe les personnes qui rejoignent volontairement "
                "le serveur. **Simulation locale** produit des profils de test fictifs "
                "uniquement visibles dans ce panneau et évalués par des détecteurs isolés."
            ),
            colour=discord.Colour.orange() if session.running else discord.Colour.blurple(),
        )
        embed.add_field(name="État", value=status, inline=False)
        embed.add_field(name="Arrivées humaines observées", value=str(session.joined_count), inline=True)
        embed.add_field(name="Objectif", value=str(session.target_count), inline=True)
        embed.add_field(name="Temps écoulé", value=f"{elapsed} s", inline=True)
        signal = session.last_signal
        embed.add_field(
            name="Détecteur anti-raid",
            value=(
                f"Signal détecté : {signal.arrivals} arrivées, "
                f"{signal.recently_created_accounts} comptes récents."
                if signal
                else "Aucun signal anti-raid détecté pendant ce test."
            ),
            inline=False,
        )
        embed.set_footer(
            text="Aucun compte n'est créé ou invité automatiquement. "
            "Le CAPTCHA, les rôles et les membres ne sont pas modifiés. "
            "La simulation est locale et invisible aux autres bots."
        )
        if session.simulation_task is not None or session.simulated_count:
            raid_signal = session.simulated_raid_signal
            spam_signal = session.simulated_spam_signal
            simulation_lines = [
                f"Progression : {session.simulated_count}/{session.target_count}",
                *(
                    f"**{member.name}** · {member.status} · {member.activity} — {member.action}"
                    for member in session.simulated_members[-3:]
                ),
                (
                    f"Anti-raid : {raid_signal.arrivals} arrivées synthétiques détectées."
                    if raid_signal
                    else "Anti-raid : aucun signal."
                ),
            ]
            embed.add_field(
                name="Simulation locale (pas des membres Discord)",
                value="\n".join(simulation_lines)[:1024],
                inline=False,
            )
            embed.add_field(
                name="Anti-spam simulé",
                value=", ".join(spam_signal.reasons) if spam_signal else "Aucun signal.",
                inline=True,
            )
        return embed

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id == self.owner_id:
            return True
        await interaction.response.send_message(
            "Seule la personne ayant ouvert ce panneau peut le contrôler.",
            ephemeral=True,
        )
        return False

    async def refresh(self) -> None:
        if self.message is None:
            return
        try:
            await self.message.edit(embed=self.make_embed(), view=self)
        except discord.HTTPException as exc:
            logger.warning("Impossible d'actualiser le panneau membre (%s).", type(exc).__name__)

    @discord.ui.button(label="Démarrer la collecte", style=discord.ButtonStyle.success)
    async def start_button(
        self,
        interaction: discord.Interaction,
        _button: discord.ui.Button,
    ) -> None:
        try:
            await self.service.start(
                self.guild_id,
                self.refresh,
                expected_session=self.session,
            )
        except RuntimeError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
            return
        await interaction.response.edit_message(embed=self.make_embed(), view=self)

    @discord.ui.button(label="Terminer le test", style=discord.ButtonStyle.danger)
    async def stop_button(
        self,
        interaction: discord.Interaction,
        _button: discord.ui.Button,
    ) -> None:
        await self.service.stop(
            self.guild_id,
            notify=False,
            expected_session=self.session,
        )
        await interaction.response.edit_message(embed=self.make_embed(), view=self)

    @discord.ui.button(label="Simuler des bots (local)", style=discord.ButtonStyle.primary)
    async def simulate_button(
        self,
        interaction: discord.Interaction,
        _button: discord.ui.Button,
    ) -> None:
        try:
            await self.service.start_simulation(
                self.guild_id,
                self.refresh,
                expected_session=self.session,
            )
        except RuntimeError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
            return
        await interaction.response.edit_message(embed=self.make_embed(), view=self)

    async def on_timeout(self) -> None:
        await self.service.stop(self.guild_id, expected_session=self.session)
        for item in self.children:
            if isinstance(item, discord.ui.Button):
                item.disabled = True
        await self.refresh()


def create_member_check_command(
    service: MemberCheckService,
    settings: Settings,
) -> app_commands.Command:
    @app_commands.command(
        name="member-check",
        description="Observer les arrivées de vraies personnes pendant un test de protection",
    )
    @app_commands.describe(
        count="Nombre d'arrivées humaines visé (maximum 1000)",
        duration_minutes="Durée maximale de collecte, en minutes (maximum 30)",
    )
    @app_commands.guild_only()
    async def member_check(
        interaction: discord.Interaction,
        count: app_commands.Range[int, 1, MemberCheckService.MAX_MEMBERS],
        duration_minutes: app_commands.Range[int, 1, MemberCheckService.MAX_DURATION_MINUTES] = 10,
    ) -> None:
        if (
            interaction.guild_id is None
            or interaction.guild_id != settings.protect_guild_id
            or interaction.guild is None
        ):
            await interaction.response.send_message(
                "Le test est réservé au serveur défini dans `PROTECT_GUILD_ID`.",
                ephemeral=True,
            )
            return
        if not settings.protect_member_intent:
            await interaction.response.send_message(
                "Active d'abord `PROTECT_MEMBER_INTENT=true` et l'intent **Server Members** "
                "dans le portail développeur Discord. Aucun contrôle ne sera désactivé.",
                ephemeral=True,
            )
            return
        if not has_admin_access(
            interaction.user,
            manage_guild=interaction.permissions.manage_guild,
            configured_role_ids=settings.protect_admin_role_ids,
        ):
            await interaction.response.send_message(
                "Un rôle Protect autorisé ou la permission Discord « Gérer le serveur » est requis.",
                ephemeral=True,
            )
            return

        try:
            service.configure(interaction.guild_id, count, duration_minutes)
        except (RuntimeError, ValueError) as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
            return
        view = MemberCheckPanel(service, interaction.guild_id, interaction.user.id)
        await interaction.response.send_message(
            embed=view.make_embed(),
            view=view,
            ephemeral=True,
        )
        view.message = await interaction.original_response()

    return member_check
