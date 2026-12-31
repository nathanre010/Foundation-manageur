import pytest
from pydantic import SecretStr, ValidationError

from config.settings import Settings
from main import format_configuration_error


def test_settings_accept_async_postgres_url() -> None:
    settings = Settings(
        DISCORD_TOKEN="discord-token",
        DATABASE_URL="postgresql+asyncpg://user:pass@localhost/db",
    )

    assert settings.database_url.get_secret_value().endswith("/db")


def test_settings_can_be_loaded_without_discord_token_for_migrations() -> None:
    settings = Settings(DATABASE_URL="postgresql+asyncpg://user:pass@localhost/db")

    assert settings.discord_token is None


def test_settings_reject_sync_postgres_driver() -> None:
    with pytest.raises(ValidationError, match="postgresql\\+asyncpg"):
        Settings(
            DISCORD_TOKEN="discord-token",
            DATABASE_URL="postgresql://user:pass@localhost/db",
        )


def test_settings_secrets_are_redacted() -> None:
    settings = Settings(
        DISCORD_TOKEN="discord-token",
        DATABASE_URL="postgresql+asyncpg://user:pass@localhost/db",
    )

    assert isinstance(settings.discord_token, SecretStr)
    assert "discord-token" not in repr(settings)


def test_settings_accept_empty_optional_ids() -> None:
    settings = Settings(
        DISCORD_TOKEN="discord-token",
        DATABASE_URL="postgresql+asyncpg://user:pass@localhost/db",
        BOT_OWNER_ID="",
        PROTECT_GUILD_ID="",
    )

    assert settings.bot_owner_ids == frozenset()
    assert settings.protect_guild_id is None


def test_settings_reject_invalid_database_url() -> None:
    with pytest.raises(ValidationError, match="postgresql\\+asyncpg"):
        Settings(
            DISCORD_TOKEN="discord-token",
            DATABASE_URL="postgresql://user:pass@localhost/db",
        )


def test_settings_parse_role_ids_as_discord_snowflakes() -> None:
    settings = Settings(
        DISCORD_TOKEN="discord-token",
        DATABASE_URL="postgresql+asyncpg://user:pass@localhost/db",
        MANAGER_ADMIN_ROLE_IDS="123, 456",
    )

    assert settings.manager_admin_role_ids == frozenset({123, 456})


def test_settings_reject_non_numeric_role_ids() -> None:
    with pytest.raises(ValidationError, match="IDs Discord"):
        Settings(
            DISCORD_TOKEN="discord-token",
            DATABASE_URL="postgresql+asyncpg://user:pass@localhost/db",
            MANAGER_ADMIN_ROLE_IDS="Direction",
        )


def test_settings_accept_multiple_bot_owner_ids() -> None:
    settings = Settings(
        DISCORD_TOKEN="discord-token",
        DATABASE_URL="postgresql+asyncpg://user:pass@localhost/db",
        BOT_OWNER_ID="123, 456",
    )

    assert settings.bot_owner_ids == frozenset({123, 456})


def test_settings_reject_invalid_bot_owner_ids() -> None:
    with pytest.raises(ValidationError, match="IDs Discord"):
        Settings(
            DISCORD_TOKEN="discord-token",
            DATABASE_URL="postgresql+asyncpg://user:pass@localhost/db",
            BOT_OWNER_ID="123, owner",
        )


def test_missing_database_url_has_hosting_configuration_instructions() -> None:
    with pytest.raises(ValidationError) as exc_info:
        Settings(DISCORD_TOKEN="discord-token")

    message = format_configuration_error(exc_info.value)

    assert "DATABASE_URL" in message
    assert "panneau d'hébergement" in message
    assert "postgresql+asyncpg://" in message
