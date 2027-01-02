import asyncio
import inspect
from types import SimpleNamespace
from unittest.mock import AsyncMock

from sqlalchemy.ext.asyncio import create_async_engine

from bot.client import FoundationBot
from config.settings import Settings


def test_foundation_status_command_has_valid_callback() -> None:
    settings = Settings(
        _env_file=None,
        DISCORD_TOKEN="token",
        DISCORD_APPLICATION_ID="123456789012345678",
    )
    bot = FoundationBot(settings, create_async_engine(settings.database_url.get_secret_value()))

    assert bot.application_id == 123456789012345678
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
    assert bot.tree.get_command("scp-game").get_command("containment") is not None
    assert bot.tree.get_command("scp-game").get_command("quiz") is not None

    asyncio.run(bot.close())


def test_invite_firewall_deletes_messages_with_permission(monkeypatch) -> None:
    settings = Settings(
        _env_file=None,
        DISCORD_TOKEN="token",
        PROTECT_GUILD_ID="123456789",
        PROTECT_MESSAGE_CONTENT_INTENT=True,
        PROTECT_DELETE_INVITES=True,
    )
    bot = FoundationBot(settings, create_async_engine(settings.database_url.get_secret_value()))
    bot._log_protection_event = AsyncMock()
    delete = AsyncMock()
    message = SimpleNamespace(
        author=SimpleNamespace(bot=False, id=456),
        guild=SimpleNamespace(id=123456789, me=object()),
        channel=SimpleNamespace(
            id=789,
            permissions_for=lambda _member: SimpleNamespace(manage_messages=True),
        ),
        content="Join us at https://discord.gg/example",
        mentions=[],
        role_mentions=[],
        mention_everyone=False,
        id=321,
        delete=delete,
    )

    asyncio.run(bot.on_message(message))

    delete.assert_awaited_once()
    assert bot._log_protection_event.await_args.kwargs["event_type"] == "discord_invite_blocked"
    assert bot._log_protection_event.await_args.kwargs["details"]["deleted"] is True
    asyncio.run(bot.close())
