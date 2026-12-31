import discord


def has_admin_access(
    member: discord.abc.User,
    *,
    manage_guild: bool,
    configured_role_ids: frozenset[int],
) -> bool:
    if configured_role_ids:
        return isinstance(member, discord.Member) and any(
            role.id in configured_role_ids for role in member.roles
        )
    return manage_guild
