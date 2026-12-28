import asyncio
import inspect

from sqlalchemy.ext.asyncio import create_async_engine

from bot.client import FoundationBot
from config.settings import Settings


def test_foundation_status_command_has_valid_callback() -> None:
    settings = Settings(
        DISCORD_TOKEN="token",
        DATABASE_URL="postgresql+asyncpg://user:pass@localhost/db",
    )
    bot = FoundationBot(settings, create_async_engine(settings.database_url.get_secret_value()))

    command = bot.tree.get_command("foundation").get_command("status")
    assert list(inspect.signature(command.callback).parameters) == ["interaction"]

    asyncio.run(bot.close())
