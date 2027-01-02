import pytest
from pydantic import SecretStr, ValidationError

from config.settings import Settings


def test_settings_ignore_legacy_database_url_and_default_to_sqlite() -> None:
    settings = Settings(
        _env_file=None,
        DISCORD_TOKEN="discord-token",
        DATABASE_URL="postgresql+asyncpg://ignored:ignored@localhost/ignored",
    )

    assert settings.database_url.get_secret_value().startswith("sqlite+aiosqlite:///")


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


def test_settings_accept_application_id_and_invite_firewall_flag() -> None:
    settings = Settings(
        _env_file=None,
        DISCORD_TOKEN="discord-token",
        DISCORD_APPLICATION_ID="123456789",
        PROTECT_MESSAGE_CONTENT_INTENT=True,
        PROTECT_DELETE_INVITES="true",
    )

    assert settings.discord_application_id == 123456789
    assert settings.protect_delete_invites is True


def test_settings_reject_non_numeric_application_id() -> None:
    with pytest.raises(ValidationError, match="identifiant Discord"):
        Settings(
            _env_file=None,
            DISCORD_TOKEN="discord-token",
            DISCORD_APPLICATION_ID="not-an-id",
        )


def test_invite_deletion_requires_message_content_intent() -> None:
    with pytest.raises(ValidationError, match="PROTECT_MESSAGE_CONTENT_INTENT"):
        Settings(
            _env_file=None,
            DISCORD_TOKEN="discord-token",
            PROTECT_DELETE_INVITES=True,
        )
