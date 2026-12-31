import logging

from pydantic import ValidationError

from bot.client import FoundationBot
from config.settings import get_settings
from core.database import DatabaseUnavailableError, create_database_engine


def format_configuration_error(error: ValidationError) -> str:
    missing_fields = {
        str(item)
        for detail in error.errors(include_input=False)
        if detail["type"] == "missing"
        for item in detail["loc"]
    }
    if "DATABASE_URL" in missing_fields or "database_url" in missing_fields:
        return (
            "Configuration manquante : DATABASE_URL. Ajoutez cette variable dans le panneau "
            "d'hébergement avec l'adresse PostgreSQL fournie par votre hébergeur, au format "
            "postgresql+asyncpg://UTILISATEUR:MOT_DE_PASSE@HOTE:PORT/NOM_BASE."
        )

    fields = sorted(
        {
            ".".join(str(part) for part in detail["loc"])
            for detail in error.errors(include_input=False)
        }
    )
    return f"Configuration invalide. Vérifiez ces variables : {', '.join(fields)}."


def main() -> int:
    try:
        settings = get_settings()
    except ValidationError as exc:
        logging.basicConfig(level=logging.ERROR)
        logging.getLogger(__name__).error("%s", format_configuration_error(exc))
        return 1

    token = settings.discord_token.get_secret_value() if settings.discord_token else ""
    if not token.strip() or token.startswith("COLLER_"):
        logging.basicConfig(level=logging.ERROR)
        logging.getLogger(__name__).error(
            "Configuration manquante : remplacez DISCORD_TOKEN dans le panneau d'hébergement ou le fichier .env."
        )
        return 1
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
