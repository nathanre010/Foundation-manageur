import asyncio
import inspect

import discord
from sqlalchemy.ext.asyncio import create_async_engine

from config import Settings
from foundation_protect.core.bot import FoundationProtectBot


def test_protect_status_is_guild_scoped_and_has_valid_callback() -> None:
    settings = Settings(
        PROTECT_DISCORD_TOKEN="test-token",
        PROTECT_DATABASE_URL="postgresql+asyncpg://user:pass@localhost/foundation_protect",
        PROTECT_GUILD_ID="123456789",
    )
    bot = FoundationProtectBot(
        settings,
        create_async_engine(settings.database_url.get_secret_value()),
    )

    command = bot.protect_group.get_command("status")
    assert list(inspect.signature(command.callback).parameters) == ["interaction"]
    guild_commands = bot.tree.get_commands(guild=discord.Object(id=settings.guild_id))
    assert any(item.name == "protect" for item in guild_commands)

    asyncio.run(bot.close())
