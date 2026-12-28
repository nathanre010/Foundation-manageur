import logging

from bot.client import FoundationBot
from config.settings import get_settings
from core.database import create_database_engine


def main() -> None:
    settings = get_settings()
    if settings.discord_token is None or not settings.discord_token.get_secret_value():
        raise ValueError("DISCORD_TOKEN doit être défini dans le fichier .env")
    logging.basicConfig(
        level=getattr(logging, settings.log_level),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    engine = create_database_engine(settings.database_url.get_secret_value())
    bot = FoundationBot(settings=settings, engine=engine)
    bot.run(settings.discord_token.get_secret_value(), log_handler=None)


if __name__ == "__main__":
    main()
