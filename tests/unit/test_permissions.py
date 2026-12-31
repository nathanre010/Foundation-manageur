from types import SimpleNamespace

from core.permissions import has_admin_access


def test_discord_manage_guild_is_bootstrap_fallback() -> None:
    user = SimpleNamespace(id=123)

    assert has_admin_access(user, manage_guild=True, configured_role_ids=frozenset())
    assert not has_admin_access(user, manage_guild=False, configured_role_ids=frozenset())


def test_configured_rp_roles_override_discord_admin_fallback() -> None:
    user = SimpleNamespace(id=123)

    assert not has_admin_access(user, manage_guild=True, configured_role_ids=frozenset({456}))
