import hashlib
import json
from typing import Any

import discord


def create_guild_snapshot(guild: discord.Guild) -> dict[str, Any]:
    roles = [
        {
            "id": str(role.id),
            "name": role.name,
            "permissions": role.permissions.value,
            "color": role.color.value,
            "hoist": role.hoist,
            "mentionable": role.mentionable,
            "position": role.position,
        }
        for role in guild.roles
        if not role.is_default() and not role.managed
    ]
    channels: list[dict[str, Any]] = []
    for channel in guild.channels:
        overwrites: list[dict[str, Any]] = []
        for target, overwrite in channel.overwrites.items():
            allow, deny = overwrite.pair()
            overwrites.append(
                {
                    "target_type": "role" if isinstance(target, discord.Role) else "member",
                    "target_id": str(target.id),
                    "allow": allow.value,
                    "deny": deny.value,
                }
            )
        channels.append(
            {
                "id": str(channel.id),
                "name": channel.name,
                "type": channel.type.name,
                "position": channel.position,
                "category_id": str(channel.category_id) if channel.category_id else None,
                "topic": getattr(channel, "topic", None),
                "nsfw": getattr(channel, "nsfw", False),
                "slowmode_delay": getattr(channel, "slowmode_delay", 0),
                "bitrate": getattr(channel, "bitrate", None),
                "user_limit": getattr(channel, "user_limit", None),
                "overwrites": overwrites,
            }
        )
    return {
        "schema_version": 1,
        "guild_id": str(guild.id),
        "roles": roles,
        "channels": channels,
    }


def snapshot_checksum(snapshot: dict[str, Any]) -> str:
    canonical = json.dumps(snapshot, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def compare_snapshots(
    saved: dict[str, Any],
    current: dict[str, Any],
) -> dict[str, list[str]]:
    differences: dict[str, list[str]] = {}
    for collection in ("roles", "channels"):
        old_items = {item["id"]: item for item in saved.get(collection, [])}
        new_items = {item["id"]: item for item in current.get(collection, [])}
        missing = sorted(set(old_items) - set(new_items))
        added = sorted(set(new_items) - set(old_items))
        changed = sorted(
            item_id
            for item_id in set(old_items) & set(new_items)
            if old_items[item_id] != new_items[item_id]
        )
        differences[collection] = [
            *[f"missing:{item_id}" for item_id in missing],
            *[f"added:{item_id}" for item_id in added],
            *[f"changed:{item_id}" for item_id in changed],
        ]
    return differences
