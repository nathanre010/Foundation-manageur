import logging
from typing import Any

import discord
from sqlalchemy.ext.asyncio import AsyncEngine

from core.database import create_session_factory
from core.embeds import create_embed
from models import SecurityEvent

logger = logging.getLogger(__name__)


async def record_security_event(
    engine: AsyncEngine,
    *,
    guild_id: int,
    event_type: str,
    severity: str,
    summary: str,
    actor_discord_id: int | None = None,
    details: dict[str, Any] | None = None,
) -> SecurityEvent:
    event = SecurityEvent(
        guild_id=guild_id,
        event_type=event_type,
        severity=severity,
        summary=summary,
        actor_discord_id=actor_discord_id,
        details=details or {},
    )
    session_factory = create_session_factory(engine)
    async with session_factory.begin() as session:
        session.add(event)
        await session.flush()
    return event


async def notify_security_event(
    bot: discord.Client,
    *,
    guild_id: int,
    channel_id: int | None,
    event_type: str,
    severity: str,
    summary: str,
) -> None:
    if channel_id is None:
        return
    channel = bot.get_channel(channel_id)
    if (
        not isinstance(channel, (discord.TextChannel, discord.Thread))
        or channel.guild.id != guild_id
    ):
        logger.warning("Le salon d'alerte configuré est absent ou inaccessible (%s)", channel_id)
        return

    color = discord.Colour.red() if severity in {"critical", "high"} else discord.Colour.orange()
    embed = create_embed(
        bot,
        title=f"Alerte sécurité · {event_type}",
        description=summary,
        color=color,
    )
    embed.add_field(name="Gravité", value=severity.upper(), inline=True)
    try:
        await channel.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())
    except discord.HTTPException:
        logger.exception("Impossible d'envoyer une alerte de sécurité dans le salon configuré")
