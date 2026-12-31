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
    assert bot.tree.get_command("department").get_command("create") is not None
    assert bot.tree.get_command("department").get_command("deactivate") is not None
    assert bot.tree.get_command("department").get_command("link-server") is not None
    assert bot.tree.get_command("personnel").get_command("transfer") is not None
    assert bot.tree.get_command("personnel").get_command("archive") is not None
    assert bot.tree.get_command("personnel").get_command("suspend") is not None
    assert bot.tree.get_command("personnel").get_command("history") is not None
    assert bot.tree.get_command("recruitment").get_command("decide") is not None
    assert bot.tree.get_command("scp").get_command("report") is not None
    assert bot.tree.get_command("training").get_command("validate") is not None
    assert bot.tree.get_command("backup").get_command("compare") is not None
    assert bot.tree.get_command("statistics").get_command("global") is not None
    assert bot.tree.get_command("logs").get_command("recent") is not None
    assert bot.tree.get_command("security").get_command("scan") is not None
    assert bot.tree.get_command("security").get_command("history") is not None
    assert bot.tree.get_command("security").get_command("panic").get_command("enable") is not None

    asyncio.run(bot.close())
