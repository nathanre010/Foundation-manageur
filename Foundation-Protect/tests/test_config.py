import pytest
from pydantic import ValidationError

from config import Settings


def make_settings(database_url: str = "postgresql+asyncpg://user:pass@localhost/foundation_protect") -> Settings:
    return Settings(
        PROTECT_DISCORD_TOKEN="test-token",
        PROTECT_DATABASE_URL=database_url,
        PROTECT_GUILD_ID="123456789",
    )


def test_settings_accept_separate_protect_database() -> None:
    settings = make_settings()

    assert settings.guild_id == 123456789
    assert settings.database_url.get_secret_value().endswith("/foundation_protect")


def test_settings_reject_manager_database() -> None:
    with pytest.raises(ValidationError, match="Foundation Manager"):
        make_settings("postgresql+asyncpg://user:pass@localhost/foundation_manager")


def test_settings_reject_non_async_postgres_driver() -> None:
    with pytest.raises(ValidationError, match="postgresql\\+asyncpg"):
        make_settings("postgresql://user:pass@localhost/foundation_protect")


def test_migration_settings_do_not_require_discord_configuration() -> None:
    settings = Settings(
        PROTECT_DATABASE_URL="postgresql+asyncpg://user:pass@localhost/foundation_protect",
        PROTECT_GUILD_ID="",
    )

    assert settings.discord_token is None
    assert settings.guild_id is None
