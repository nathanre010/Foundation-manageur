import logging

import discord
from discord import app_commands
from discord.ext import commands
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from bot.dashboard import FoundationDashboard, create_landing_embed
from config.settings import Settings
from core.database import check_database, create_session_factory
from core.embeds import create_embed
from core.security_scan import scan_dangerous_roles
from models import SecurityEvent

logger = logging.getLogger(__name__)


class FoundationBot(commands.Bot):
    def __init__(self, settings: Settings, engine: AsyncEngine) -> None:
        intents = discord.Intents.none()
        intents.guilds = True
        super().__init__(command_prefix=commands.when_mentioned, intents=intents)
        self.settings = settings
        self.engine = engine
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
                description="Vérifier l'état du bot et de PostgreSQL",
                callback=status_callback,
            )
        )
        self.tree.add_command(self.foundation_group)
        self.security_group = app_commands.Group(
            name="security",
            description="Vérifications en lecture seule Foundation Protect",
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
        logger.info("Connexion PostgreSQL vérifiée")
        await self.tree.sync()

    async def close(self) -> None:
        try:
            await super().close()
        finally:
            await self.engine.dispose()

    async def foundation_status(self, interaction: discord.Interaction) -> None:
        try:
            await check_database(self.engine)
        except SQLAlchemyError:
            logger.exception("Échec du contrôle PostgreSQL")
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
                description="Bot connecté à Discord et PostgreSQL opérationnel.",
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
        if not interaction.permissions.manage_guild:
            await interaction.response.send_message(
                "La permission Discord « Gérer le serveur » est requise pour lancer cette analyse.",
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
                "L'analyse n'a pas pu être enregistrée dans le journal PostgreSQL. "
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
            embed.set_footer(text=f"{len(findings) - 20} résultat(s) supplémentaire(s) enregistré(s) dans PostgreSQL")
        await interaction.followup.send(embed=embed, ephemeral=True)

    async def on_ready(self) -> None:
        if self.user:
            logger.info("Connecté à Discord sous %s (%s)", self.user, self.user.id)
