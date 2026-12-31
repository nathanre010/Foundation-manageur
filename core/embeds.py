import discord

from config.settings import get_settings


def create_embed(
    bot: discord.Client,
    *,
    title: str,
    description: str | None = None,
    color: discord.Colour = discord.Colour.from_rgb(16, 43, 76),
    banner_url: str | None = None,
) -> discord.Embed:
    """Construit un embed Foundation en utilisant l'avatar actuel du bot."""
    embed = discord.Embed(title=title, description=description, color=color)
    avatar_url = bot.user.display_avatar.url if bot.user else None
    embed.set_author(name="FOUNDATION MANAGER")
    embed.set_footer(text="FOUNDATION ROLEPLAY")
    if avatar_url:
        embed.set_thumbnail(url=avatar_url)
    selected_banner = banner_url or get_settings().embed_banner_url
    if selected_banner:
        embed.set_image(url=selected_banner)
    return embed


def create_dashboard_embed(
    bot: discord.Client,
    *,
    title: str,
    description: str,
    fields: list[tuple[str, str, bool]] | None = None,
    color: discord.Colour = discord.Colour.from_rgb(16, 43, 76),
) -> discord.Embed:
    embed = create_embed(bot, title=title, description=description, color=color)
    for name, value, inline in fields or []:
        embed.add_field(name=name, value=value, inline=inline)
    return embed
