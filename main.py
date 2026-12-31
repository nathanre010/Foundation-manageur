import logging

from bot.client import FoundationBot
from config.settings import get_settings
from core.database import DatabaseUnavailableError, create_database_engine


def main() -> int:
    settings = get_settings()
    token = settings.discord_token.get_secret_value() if settings.discord_token else ""
    if not token.strip() or token.startswith("COLLER_"):
        raise ValueError("Remplacez DISCORD_TOKEN dans le fichier .env par le token de votre bot.")
    logging.basicConfig(
        level=getattr(logging, settings.log_level),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    engine = create_database_engine(settings.database_url.get_secret_value())
    bot = FoundationBot(settings=settings, engine=engine)
    try:
        bot.run(token, log_handler=None)
    except DatabaseUnavailableError as exc:
        logging.getLogger(__name__).error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
