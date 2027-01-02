import asyncio

import pytest

from bot.member_check import MemberCheckService
from core.anti_abuse import RaidSignal


def test_real_join_observer_stops_at_target_and_retains_detector_signal() -> None:
    service = MemberCheckService()
    session = service.configure(guild_id=123, target_count=2, duration_minutes=10)
    updates: list[int] = []

    async def record_update() -> None:
        updates.append(session.joined_count)

    async def run() -> None:
        await service.start(123, record_update)
        await service.record_real_join(123, None)
        signal = RaidSignal(arrivals=4, recently_created_accounts=2)
        await service.record_real_join(123, signal)

    asyncio.run(run())

    assert session.joined_count == 2
    assert session.last_signal == RaidSignal(arrivals=4, recently_created_accounts=2)
    assert not session.running
    assert session.timeout_task is None
    assert updates == [2]


def test_stopping_test_only_stops_observation() -> None:
    service = MemberCheckService()
    session = service.configure(guild_id=123, target_count=10, duration_minutes=10)

    async def run() -> None:
        await service.start(123, no_op)
        await service.record_real_join(123, None)
        await service.stop(123)
        await service.record_real_join(123, None)

    async def no_op() -> None:
        return None

    asyncio.run(run())

    assert session.joined_count == 1
    assert not session.running
    assert session.timeout_task is None


def test_stale_panel_cannot_control_a_new_session() -> None:
    service = MemberCheckService()
    old_session = service.configure(123, target_count=2, duration_minutes=10)
    new_session = service.configure(123, target_count=3, duration_minutes=10)

    async def no_op() -> None:
        return None

    async def run() -> None:
        with pytest.raises(RuntimeError, match="panneau est expiré"):
            await service.start(123, no_op, expected_session=old_session)
        await service.start(123, no_op, expected_session=new_session)
        await service.stop(123, expected_session=old_session)
        assert new_session.running
        await service.stop(123, expected_session=new_session)

    asyncio.run(run())

    assert not new_session.running


@pytest.mark.parametrize(
    ("target_count", "duration_minutes"),
    [(0, 1), (1001, 1), (1, 0), (1, 31)],
)
def test_test_session_limits_are_enforced(target_count: int, duration_minutes: int) -> None:
    service = MemberCheckService()

    with pytest.raises(ValueError):
        service.configure(123, target_count, duration_minutes)
