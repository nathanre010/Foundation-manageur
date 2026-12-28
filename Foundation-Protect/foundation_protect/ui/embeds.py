import discord

COLOR_NAVY = discord.Colour.from_rgb(16, 43, 76)


def foundation_embed(
    title: str,
    description: str,
    color: discord.Colour = COLOR_NAVY,
) -> discord.Embed:
    embed = discord.Embed(title=title, description=description, color=color)
    embed.set_author(name="FOUNDATION PROTECT")
    embed.set_footer(text="FOUNDATION ROLEPLAY · SECURITY CONTROL CENTER")
    return embed
