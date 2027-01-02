import asyncio

import pytest

from bot.member_check import MemberCheckPanel, MemberCheckService
from config.settings import Settings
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


def test_local_simulation_exercises_detectors_without_creating_discord_members() -> None:
    settings = Settings(
        _env_file=None,
        DISCORD_TOKEN="test-token",
        ANTI_RAID_JOIN_THRESHOLD=2,
    )
    service = MemberCheckService(settings)
    service.SIMULATION_INTERVAL_SECONDS = 0
    session = service.configure(guild_id=123, target_count=3, duration_minutes=1)
    updates: list[int] = []

    async def record_update() -> None:
        updates.append(session.simulated_count)

    async def run() -> None:
        await service.start_simulation(123, record_update)
        assert session.simulation_task is not None
        await session.simulation_task

    asyncio.run(run())

    assert session.simulated_count == 3
    assert not session.running
    assert session.simulation_task is None
    assert session.simulated_raid_signal is not None
    assert session.simulated_spam_signal is not None
    assert {member.status for member in session.simulated_members} == {"online", "idle", "dnd"}
    assert all(member.name.startswith("Testeur virtuel") for member in session.simulated_members)
    assert updates[-1] == 3
    panel = MemberCheckPanel(service, guild_id=123, owner_id=456)
    simulation_field = next(
        field
        for field in panel.make_embed().fields
        if field.name == "Simulation locale (pas des membres Discord)"
    )
    assert "Testeur virtuel" in simulation_field.value
    assert "Joue à SCP: Containment Breach" in simulation_field.value
    assert "Anti-raid" in simulation_field.value


def test_local_simulation_can_be_cancelled_without_discord_side_effects() -> None:
    service = MemberCheckService()
    service.SIMULATION_INTERVAL_SECONDS = 0
    session = service.configure(guild_id=123, target_count=100, duration_minutes=1)

    async def no_op() -> None:
        return None

    async def run() -> None:
        await service.start_simulation(123, no_op)
        await asyncio.sleep(0)
        await service.stop_simulation(123, notify=False)

    asyncio.run(run())

    assert session.simulation_task is None
    assert session.simulated_count < session.target_count


@pytest.mark.parametrize(
    ("target_count", "duration_minutes"),
    [(0, 1), (1001, 1), (1, 0), (1, 31)],
)
def test_test_session_limits_are_enforced(target_count: int, duration_minutes: int) -> None:
    service = MemberCheckService()

    with pytest.raises(ValueError):
        service.configure(123, target_count, duration_minutes)
