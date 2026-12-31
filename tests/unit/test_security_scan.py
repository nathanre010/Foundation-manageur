from types import SimpleNamespace

import discord

from core.security_scan import scan_dangerous_roles


def test_scan_lists_sensitive_permissions_without_mutating_roles() -> None:
    admin_role = SimpleNamespace(
        id=123,
        name="Admin RP",
        permissions=discord.Permissions(administrator=True, manage_webhooks=True),
    )
    basic_role = SimpleNamespace(
        id=456,
        name="Membre",
        permissions=discord.Permissions(view_channel=True),
    )

    findings = scan_dangerous_roles([admin_role, basic_role])

    assert len(findings) == 1
    assert findings[0].role_id == 123
    assert findings[0].permissions == ("Administrateur", "Gérer les webhooks")
    assert basic_role.permissions.view_channel


def test_scan_handles_no_sensitive_permissions() -> None:
    role = SimpleNamespace(
        id=456,
        name="Membre",
        permissions=discord.Permissions(view_channel=True),
    )

    assert scan_dangerous_roles([role]) == []
