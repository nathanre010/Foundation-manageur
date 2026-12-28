import logging

import discord
from discord import app_commands
from discord.ext import commands
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from config import Settings
from foundation_protect.database.connection import check_database
from foundation_protect.ui.embeds import foundation_embed

logger = logging.getLogger(__name__)


class FoundationProtectBot(commands.Bot):
    def __init__(self, settings: Settings, engine: AsyncEngine) -> None:
        intents = discord.Intents.none()
        intents.guilds = True
        super().__init__(command_prefix=commands.when_mentioned, intents=intents)
        self.settings = settings
        self.engine = engine
        self.protect_group = app_commands.Group(
            name="protect",
            description="Centre de contrôle Foundation Protect",
        )

        async def status_callback(interaction: discord.Interaction) -> None:
            await self.show_status(interaction)

        self.protect_group.add_command(
            app_commands.Command(
                name="status",
                description="Vérifier l'état du bot et de sa base de données",
                callback=status_callback,
            )
        )
        if settings.guild_id is None:
            raise ValueError("PROTECT_GUILD_ID doit être configuré avant de créer le bot")
        self.tree.add_command(self.protect_group, guild=discord.Object(id=settings.guild_id))

    async def setup_hook(self) -> None:
        await check_database(self.engine)
        logger.info("Connexion à la base Foundation Protect vérifiée")
        await self.tree.sync(guild=discord.Object(id=self.settings.guild_id))

    async def show_status(self, interaction: discord.Interaction) -> None:
        if interaction.guild_id != self.settings.guild_id:
            await interaction.response.send_message(
                "Cette instance n'est pas configurée pour ce serveur.",
                ephemeral=True,
            )
            return
        try:
            await check_database(self.engine)
        except SQLAlchemyError:
            logger.exception("Échec du contrôle de la base Foundation Protect")
            embed = foundation_embed(
                "État du système",
                "La base de données est indisponible.",
                discord.Colour.red(),
            )
        else:
            embed = foundation_embed(
                "État du système",
                "Bot connecté et base de données opérationnelle. Les protections métier ne sont pas encore activées.",
                discord.Colour.green(),
            )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def on_ready(self) -> None:
        if self.user:
            logger.info("Foundation Protect connecté (%s)", self.user.id)

    async def close(self) -> None:
        try:
            await super().close()
        finally:
            await self.engine.dispose()
