import logging

import discord
from discord import app_commands
from discord.ext import commands
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from config.settings import Settings
from core.database import check_database
from core.embeds import create_embed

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
            description="Commandes de diagnostic Foundation Manager",
        )

        async def status_callback(interaction: discord.Interaction) -> None:
            await self.foundation_status(interaction)

        self.foundation_group.add_command(
            app_commands.Command(
                name="status",
                description="Vérifier l'état du bot et de PostgreSQL",
                callback=status_callback,
            )
        )
        self.tree.add_command(self.foundation_group)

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

    async def on_ready(self) -> None:
        if self.user:
            logger.info("Connecté à Discord sous %s (%s)", self.user, self.user.id)
