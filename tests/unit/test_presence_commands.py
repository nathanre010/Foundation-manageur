import asyncio

import discord
import pytest
from sqlalchemy.ext.asyncio import create_async_engine

from bot.client import FoundationBot
from bot.presence_commands import PresenceRotator, _make_activity
from config.settings import Settings


def test_presence_rotator_cycles_only_the_bot_presence() -> None:
    statuses: list[discord.Status] = []
    delays: list[float] = []
    sleep_calls = 0

    async def set_presence(*, status: discord.Status, activity: discord.BaseActivity) -> None:
        statuses.append(status)

    async def controlled_sleep(delay: float) -> None:
        nonlocal sleep_calls
        sleep_calls += 1
        delays.append(delay)
        if sleep_calls == 2:
            raise asyncio.CancelledError

    async def run() -> None:
        rotator = PresenceRotator(set_presence, sleep=controlled_sleep)
        await rotator.start(discord.Game(name="Foundation Protect"), interval_minutes=2)
        assert rotator.running
        task = rotator._task
        assert task is not None
        try:
            await task
        except asyncio.CancelledError:
            pass
        await rotator.stop()
        assert not rotator.running

    asyncio.run(run())

    assert statuses == [discord.Status.online, discord.Status.idle]
    assert delays == [120, 120]


def test_presence_rotator_rejects_invalid_intervals() -> None:
    async def set_presence(**_kwargs) -> None:
        return None

    rotator = PresenceRotator(set_presence)

    with pytest.raises(ValueError, match="intervalle"):
        asyncio.run(rotator.start(discord.Game(name="Foundation Protect"), 0))


def test_presence_cycle_defaults_to_watching_secure_contain_protect() -> None:
    settings = Settings(
        _env_file=None,
        DISCORD_TOKEN="test-token",
        PROTECT_GUILD_ID="123456789",
    )
    bot = FoundationBot(settings, create_async_engine(settings.database_url.get_secret_value()))
    cycle = bot.tree.get_command("presence").get_command("cycle")
    options = {option["name"]: option for option in cycle.to_dict(bot.tree)["options"]}
    default_activity = _make_activity("watching", "Secure, Contain, Protect")

    assert options["activity"]["required"] is False
    assert options["activity_type"]["required"] is False
    assert default_activity.type == discord.ActivityType.watching
    assert default_activity.name == "Secure, Contain, Protect"
    asyncio.run(bot.close())
