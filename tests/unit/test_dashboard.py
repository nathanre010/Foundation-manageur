import asyncio
import inspect

from sqlalchemy.ext.asyncio import create_async_engine

from bot.client import FoundationBot
from bot.dashboard import FoundationDashboard
from config.settings import Settings


def test_both_panels_are_available_from_one_bot() -> None:
    settings = Settings(
        DISCORD_TOKEN="test-token",
        DATABASE_URL="postgresql+asyncpg://user:pass@localhost/foundation_manager",
        PROTECT_GUILD_ID="123456789",
    )
    engine = create_async_engine(settings.database_url.get_secret_value())
    bot = FoundationBot(settings, engine)
    view = FoundationDashboard(bot, settings)

    assert [item.custom_id for item in view.children] == [
        "foundation:open_manager",
        "foundation:open_protect",
    ]
    assert all(
        list(inspect.signature(item.callback).parameters) == ["interaction"]
        for item in view.children
    )

    asyncio.run(bot.close())
