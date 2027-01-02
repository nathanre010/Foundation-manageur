import logging

import discord
from discord import app_commands
from discord.ext import commands
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from bot.backup_commands import create_backup_group
from bot.dashboard import FoundationDashboard, create_landing_embed
from bot.game_commands import create_game_group
from bot.member_check import MemberCheckService, create_member_check_command
from bot.manager_commands import create_manager_groups
from bot.presence_commands import PresenceRotator, create_presence_group
from bot.records_commands import create_records_groups
from bot.report_commands import create_report_groups
from bot.security_commands import create_security_commands
from bot.training_commands import create_training_group
from config.settings import Settings
from core.anti_abuse import AntiRaidMonitor, AntiSpamMonitor, contains_discord_invite
from core.database import DatabaseUnavailableError, check_database, create_session_factory
from core.embeds import create_embed
from core.permissions import has_admin_access
from core.security_events import notify_security_event, record_security_event
from core.security_scan import scan_dangerous_roles
from models import SecurityEvent

logger = logging.getLogger(__name__)


class FoundationBot(commands.Bot):
    def __init__(self, settings: Settings, engine: AsyncEngine) -> None:
        intents = discord.Intents.none()
        intents.guilds = True
        intents.members = settings.protect_member_intent
        intents.message_content = settings.protect_message_content_intent
        super().__init__(
            command_prefix=commands.when_mentioned,
            intents=intents,
            owner_ids=settings.bot_owner_ids or None,
            application_id=settings.discord_application_id,
        )
        self.settings = settings
        self.engine = engine
        self.member_check = MemberCheckService(settings)
        self.presence_rotator = PresenceRotator(self.change_presence)
        self.anti_raid = AntiRaidMonitor(
            settings.anti_raid_window_seconds,
            settings.anti_raid_join_threshold,
        )
        self.anti_spam = AntiSpamMonitor(
            settings.anti_spam_window_seconds,
            settings.anti_spam_message_threshold,
            settings.anti_spam_mention_threshold,
        )
        self.foundation_group = app_commands.Group(
            name="foundation",
            description="Panneaux Foundation Manager et Foundation Protect",
        )

        async def panel_callback(interaction: discord.Interaction) -> None:
            await interaction.response.send_message(
                embed=create_landing_embed(self),
                view=FoundationDashboard(self, self.settings),
                ephemeral=True,
            )

        async def status_callback(interaction: discord.Interaction) -> None:
            await self.foundation_status(interaction)

        self.foundation_group.add_command(
            app_commands.Command(
                name="panel",
                description="Choisir le panneau Foundation Manager ou Protect",
                callback=panel_callback,
            )
        )
        self.foundation_group.add_command(
            app_commands.Command(
                name="status",
                description="Vérifier l'état du bot et de sa base de données",
                callback=status_callback,
            )
        )
        self.tree.add_command(self.foundation_group)
        self.tree.add_command(create_game_group())
        self.tree.add_command(create_member_check_command(self.member_check, settings))
        self.tree.add_command(create_presence_group(self, settings, self.presence_rotator))
        for group in create_manager_groups(engine, settings):
            self.tree.add_command(group)
        for group in create_records_groups(engine, settings):
            self.tree.add_command(group)
        self.tree.add_command(create_training_group(engine, settings))
        self.tree.add_command(create_backup_group(engine, settings))
        for group in create_report_groups(engine, settings):
            self.tree.add_command(group)
        self.security_group = create_security_commands(
            engine,
            settings.protect_guild_id,
            settings.protect_admin_role_ids,
        )

        async def scan_callback(interaction: discord.Interaction) -> None:
            await self.security_scan(interaction)

        self.security_group.add_command(
            app_commands.Command(
                name="scan",
                description="Analyser les permissions sensibles des rôles du serveur",
                callback=scan_callback,
            )
        )
        self.tree.add_command(self.security_group)

    async def setup_hook(self) -> None:
        await check_database(self.engine)
        logger.info("Connexion à la base de données vérifiée")
        await self.tree.sync()

    async def close(self) -> None:
        try:
            await self.presence_rotator.close()
        finally:
            try:
                await super().close()
            finally:
                await self.engine.dispose()

    async def foundation_status(self, interaction: discord.Interaction) -> None:
        try:
            await check_database(self.engine)
        except DatabaseUnavailableError:
            logger.exception("Échec du contrôle de la base de données")
            embed = create_embed(
                self,
                title="État du système",
                description="La base de données est actuellement indisponible.",
                color=discord.Colour.red(),
            )
        else:
            embed = create_embed(
                self,
                title="État du système",
                description="Bot connecté à Discord et base de données opérationnelle.",
                color=discord.Colour.green(),
            )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def security_scan(self, interaction: discord.Interaction) -> None:
        if (
            self.settings.protect_guild_id is None
            or interaction.guild_id != self.settings.protect_guild_id
            or interaction.guild is None
        ):
            await interaction.response.send_message(
                "Cette analyse est réservée au serveur configuré dans `PROTECT_GUILD_ID`.",
                ephemeral=True,
            )
            return
        if not has_admin_access(
            interaction.user,
            manage_guild=interaction.permissions.manage_guild,
            configured_role_ids=self.settings.protect_admin_role_ids,
        ):
            await interaction.response.send_message(
                "Un rôle Protect configuré ou, à défaut, la permission Discord « Gérer le serveur » est requis.",
                ephemeral=True,
            )
            return

        await interaction.response.defer(ephemeral=True, thinking=True)
        findings = scan_dangerous_roles(interaction.guild.roles)
        session_factory = create_session_factory(self.engine)
        try:
            async with session_factory.begin() as session:
                session.add(
                    SecurityEvent(
                        guild_id=interaction.guild_id,
                        event_type="role_permission_scan",
                        severity="warning" if findings else "info",
                        summary=f"Analyse en lecture seule : {len(findings)} rôle(s) à examiner.",
                        actor_discord_id=interaction.user.id,
                        details={
                            "findings": [
                                {
                                    "role_id": finding.role_id,
                                    "role_name": finding.role_name,
                                    "permissions": list(finding.permissions),
                                }
                                for finding in findings
                            ]
                        },
                    )
                )
        except SQLAlchemyError:
            logger.exception("Impossible d'enregistrer le résultat de l'analyse de sécurité")
            await interaction.followup.send(
                "L'analyse n'a pas pu être enregistrée dans le journal de la base de données. "
                "Aucune modification du serveur n'a été effectuée.",
                ephemeral=True,
            )
            return

        description = (
            "Aucun rôle doté des permissions sensibles surveillées n'a été trouvé."
            if not findings
            else f"{len(findings)} rôle(s) à vérifier manuellement. Cette analyse ne modifie aucun rôle."
        )
        embed = create_embed(
            self,
            title="Analyse des permissions",
            description=description,
            color=discord.Colour.green() if not findings else discord.Colour.orange(),
        )
        for finding in findings[:20]:
            embed.add_field(
                name=f"{finding.role_name[:90]} · {finding.role_id}",
                value=", ".join(finding.permissions),
                inline=False,
            )
        if len(findings) > 20:
            embed.set_footer(
                text=f"{len(findings) - 20} résultat(s) supplémentaire(s) enregistré(s) dans la base de données"
            )
        await interaction.followup.send(embed=embed, ephemeral=True)

    async def on_ready(self) -> None:
        if self.user:
            if (
                self.settings.discord_application_id is not None
                and self.user.id != self.settings.discord_application_id
            ):
                logger.error(
                    "DISCORD_APPLICATION_ID ne correspond pas au bot connecté "
                    "(configuré=%s, connecté=%s).",
                    self.settings.discord_application_id,
                    self.user.id,
                )
            logger.info("Connecté à Discord sous %s (%s)", self.user, self.user.id)

    async def _log_protection_event(
        self,
        *,
        guild_id: int,
        event_type: str,
        severity: str,
        summary: str,
        actor_id: int | None = None,
        details: dict | None = None,
    ) -> None:
        try:
            await record_security_event(
                self.engine,
                guild_id=guild_id,
                event_type=event_type,
                severity=severity,
                summary=summary,
                actor_discord_id=actor_id,
                details=details,
            )
        except SQLAlchemyError:
            logger.exception("Échec de l'enregistrement de l'événement de sécurité %s", event_type)
            return
        await notify_security_event(
            self,
            guild_id=guild_id,
            channel_id=self.settings.protect_log_channel_id,
            event_type=event_type,
            severity=severity,
            summary=summary,
        )

    async def on_member_join(self, member: discord.Member) -> None:
        if member.guild.id != self.settings.protect_guild_id:
            return
        if member.bot:
            await self._log_protection_event(
                guild_id=member.guild.id,
                event_type="bot_join",
                severity="warning",
                summary=f"Nouveau bot rejoint le serveur : {member} ({member.id}).",
                actor_id=member.id,
                details={"bot_id": member.id},
            )
        if not self.settings.protect_member_intent:
            return
        account_age = (discord.utils.utcnow() - member.created_at).total_seconds()
        signal = self.anti_raid.record_join(account_age)
        if not member.bot:
            await self.member_check.record_real_join(member.guild.id, signal)
        if signal is not None:
            await self._log_protection_event(
                guild_id=member.guild.id,
                event_type="join_burst",
                severity="high",
                summary=(
                    f"Arrivées rapides détectées : {signal.arrivals} membres, dont "
                    f"{signal.recently_created_accounts} comptes récents."
                ),
                actor_id=member.id,
                details={
                    "arrivals_in_window": signal.arrivals,
                    "recent_accounts_in_window": signal.recently_created_accounts,
                    "window_seconds": self.settings.anti_raid_window_seconds,
                },
            )

    async def on_message(self, message: discord.Message) -> None:
        if (
            message.author.bot
            or message.guild is None
            or message.guild.id != self.settings.protect_guild_id
            or not self.settings.protect_message_content_intent
        ):
            return
        mention_count = (
            len(message.mentions)
            + len(message.role_mentions)
            + (1 if message.mention_everyone else 0)
        )
        signal = self.anti_spam.record_message(
            message.author.id,
            message.content,
            mention_count,
        )
        if signal is not None:
            await self._log_protection_event(
                guild_id=message.guild.id,
                event_type="spam_pattern",
                severity="warning",
                summary=(
                    f"Comportement potentiellement répétitif détecté chez "
                    f"{message.author} ({message.author.id}) : {', '.join(signal.reasons)}."
                ),
                actor_id=message.author.id,
                details={
                    "reasons": list(signal.reasons),
                    "message_count": signal.message_count,
                    "duplicate_count": signal.duplicate_count,
                    "mention_count": signal.mention_count,
                },
            )
        if contains_discord_invite(message.content):
            deleted = False
            delete_error = None
            if self.settings.protect_delete_invites:
                bot_member = message.guild.me
                permissions = message.channel.permissions_for(bot_member) if bot_member else None
                if permissions and permissions.manage_messages:
                    try:
                        await message.delete()
                        deleted = True
                    except discord.HTTPException as exc:
                        delete_error = type(exc).__name__
                        logger.warning(
                            "Impossible de supprimer l'invitation Discord (%s).",
                            type(exc).__name__,
                        )
                else:
                    delete_error = "missing_manage_messages"
            await self._log_protection_event(
                guild_id=message.guild.id,
                event_type="discord_invite_blocked" if deleted else "discord_invite_link",
                severity="warning",
                summary=(
                    f"Invitation Discord détectée chez {message.author.id}."
                    + (" Le message a été supprimé." if deleted else " Le message n'a pas été supprimé.")
                ),
                actor_id=message.author.id,
                details={
                    "message_id": message.id,
                    "channel_id": message.channel.id,
                    "deleted": deleted,
                    "delete_error": delete_error,
                },
            )

    async def on_guild_channel_delete(self, channel: discord.abc.GuildChannel) -> None:
        if channel.guild.id != self.settings.protect_guild_id:
            return
        await self._log_protection_event(
            guild_id=channel.guild.id,
            event_type="channel_deleted",
            severity="warning",
            summary=(
                f"Salon supprimé : {channel.name} ({channel.id}). "
                "L'auteur n'est pas déduit automatiquement des journaux d'audit."
            ),
            details={"channel_id": channel.id, "channel_name": channel.name},
        )

    async def on_guild_role_delete(self, role: discord.Role) -> None:
        if role.guild.id != self.settings.protect_guild_id:
            return
        await self._log_protection_event(
            guild_id=role.guild.id,
            event_type="role_deleted",
            severity="warning",
            summary=(
                f"Rôle supprimé : {role.name} ({role.id}). "
                "L'auteur n'est pas déduit automatiquement des journaux d'audit."
            ),
            details={"role_id": role.id, "role_name": role.name},
        )

    async def on_webhooks_update(self, channel: discord.abc.GuildChannel) -> None:
        if channel.guild.id != self.settings.protect_guild_id:
            return
        await self._log_protection_event(
            guild_id=channel.guild.id,
            event_type="webhooks_changed",
            severity="info",
            summary=f"Webhooks modifiés dans le salon {channel.name} ({channel.id}).",
            details={"channel_id": channel.id, "channel_name": channel.name},
        )
