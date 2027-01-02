import asyncio

import discord
import pytest

from bot.presence_commands import PresenceRotator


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
