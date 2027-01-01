import pytest
from pydantic import SecretStr, ValidationError

from config.settings import Settings


def test_settings_accept_async_postgres_url() -> None:
    settings = Settings(
        DISCORD_TOKEN="discord-token",
        DATABASE_URL="postgresql+asyncpg://user:pass@localhost/db",
    )

    assert settings.database_url.get_secret_value().endswith("/db")


def test_settings_can_be_loaded_without_discord_token_for_migrations() -> None:
    settings = Settings(DATABASE_URL="postgresql+asyncpg://user:pass@localhost/db")

    assert settings.discord_token is None


def test_settings_default_to_sqlite_without_database_url() -> None:
    settings = Settings(_env_file=None, DISCORD_TOKEN="discord-token", DATABASE_URL="")

    assert settings.database_url.get_secret_value().startswith("sqlite+aiosqlite:///")


def test_settings_reject_unsupported_database_driver() -> None:
    with pytest.raises(ValidationError, match="sqlite\\+aiosqlite"):
        Settings(
            DISCORD_TOKEN="discord-token",
            DATABASE_URL="mysql://user:pass@localhost/db",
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
    with pytest.raises(ValidationError, match="SQLite ou PostgreSQL"):
        Settings(
            DISCORD_TOKEN="discord-token",
            DATABASE_URL="not-a-database-url",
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
