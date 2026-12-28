import logging

from config import get_settings
from foundation_protect.core.bot import FoundationProtectBot
from foundation_protect.database.connection import create_engine


def main() -> None:
    settings = get_settings()
    if settings.discord_token is None or not settings.discord_token.get_secret_value().strip():
        raise ValueError("PROTECT_DISCORD_TOKEN doit être défini dans Foundation-Protect/.env")
    if settings.guild_id is None or settings.guild_id <= 0:
        raise ValueError("PROTECT_GUILD_ID doit être défini dans Foundation-Protect/.env")
    logging.basicConfig(
        level=getattr(logging, settings.log_level),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    engine = create_engine(settings.database_url.get_secret_value())
    bot = FoundationProtectBot(settings, engine)
    bot.run(settings.discord_token.get_secret_value(), log_handler=None)


if __name__ == "__main__":
    main()
