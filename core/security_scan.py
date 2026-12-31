from dataclasses import dataclass
from typing import Iterable

import discord


_SENSITIVE_PERMISSIONS = (
    ("administrator", "Administrateur"),
    ("manage_guild", "Gérer le serveur"),
    ("manage_roles", "Gérer les rôles"),
    ("manage_channels", "Gérer les salons"),
    ("manage_webhooks", "Gérer les webhooks"),
    ("ban_members", "Bannir des membres"),
    ("kick_members", "Expulser des membres"),
)


@dataclass(frozen=True, slots=True)
class RoleFinding:
    role_id: int
    role_name: str
    permissions: tuple[str, ...]


def scan_dangerous_roles(roles: Iterable[discord.Role]) -> list[RoleFinding]:
    """Repère les rôles dotés de permissions sensibles sans modifier le serveur."""
    findings: list[RoleFinding] = []
    for role in roles:
        granted = tuple(
            label
            for permission, label in _SENSITIVE_PERMISSIONS
            if getattr(role.permissions, permission)
        )
        if granted:
            findings.append(RoleFinding(role.id, role.name, granted))
    return findings
