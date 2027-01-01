from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATABASE_URL = URL.create(
    "sqlite+aiosqlite",
    database=str(PROJECT_ROOT / "foundation_manager.db"),
).render_as_string(hide_password=False)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    discord_token: SecretStr | None = Field(default=None, validation_alias="DISCORD_TOKEN")
    database_url: SecretStr = Field(
        default=SecretStr(DEFAULT_DATABASE_URL),
        validation_alias="DATABASE_URL",
    )
    bot_owner_ids_raw: str = Field(default="", validation_alias="BOT_OWNER_ID")
    embed_banner_url: str | None = Field(default=None, validation_alias="EMBED_BANNER_URL")
    protect_guild_id: int | None = Field(default=None, validation_alias="PROTECT_GUILD_ID")
    protect_log_channel_id: int | None = Field(default=None, validation_alias="PROTECT_LOG_CHANNEL_ID")
    manager_admin_role_ids_raw: str = Field(default="", validation_alias="MANAGER_ADMIN_ROLE_IDS")
    protect_admin_role_ids_raw: str = Field(default="", validation_alias="PROTECT_ADMIN_ROLE_IDS")
    protect_member_intent: bool = Field(default=False, validation_alias="PROTECT_MEMBER_INTENT")
    protect_message_content_intent: bool = Field(default=False, validation_alias="PROTECT_MESSAGE_CONTENT_INTENT")
    anti_raid_window_seconds: int = Field(default=30, validation_alias="ANTI_RAID_WINDOW_SECONDS", ge=5, le=600)
    anti_raid_join_threshold: int = Field(default=8, validation_alias="ANTI_RAID_JOIN_THRESHOLD", ge=2, le=100)
    anti_spam_window_seconds: int = Field(default=8, validation_alias="ANTI_SPAM_WINDOW_SECONDS", ge=2, le=120)
    anti_spam_message_threshold: int = Field(default=6, validation_alias="ANTI_SPAM_MESSAGE_THRESHOLD", ge=3, le=50)
    anti_spam_mention_threshold: int = Field(default=5, validation_alias="ANTI_SPAM_MENTION_THRESHOLD", ge=2, le=50)
    ai_provider: str | None = Field(default=None, validation_alias="AI_PROVIDER")
    ai_enabled: bool = Field(default=False, validation_alias="AI_ENABLED")
    ai_base_url: str | None = Field(default=None, validation_alias="AI_BASE_URL")
    ai_model: str | None = Field(default=None, validation_alias="AI_MODEL")
    log_level: str = Field(default="INFO", validation_alias="LOG_LEVEL")

    @field_validator("database_url", mode="before")
    @classmethod
    def default_empty_database_url(cls, value: object) -> object:
        if value is None or (isinstance(value, str) and not value.strip()):
            return DEFAULT_DATABASE_URL
        return value

    @field_validator("database_url")
    @classmethod
    def require_async_postgres(cls, value: SecretStr) -> SecretStr:
        try:
            url = make_url(value.get_secret_value())
        except ArgumentError as exc:
            raise ValueError("DATABASE_URL doit être une URL SQLite ou PostgreSQL valide") from exc
        if url.drivername not in {"sqlite+aiosqlite", "postgresql+asyncpg"}:
            raise ValueError("DATABASE_URL doit utiliser sqlite+aiosqlite ou postgresql+asyncpg")
        return value

    @field_validator("log_level")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        normalized = value.upper()
        if normalized not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError("LOG_LEVEL doit être DEBUG, INFO, WARNING, ERROR ou CRITICAL")
        return normalized

    @field_validator("protect_guild_id", "protect_log_channel_id", mode="before")
    @classmethod
    def parse_optional_ids(cls, value: object) -> object:
        return None if value == "" else value

    @field_validator("bot_owner_ids_raw", "manager_admin_role_ids_raw", "protect_admin_role_ids_raw")
    @classmethod
    def validate_discord_ids(cls, value: str) -> str:
        ids = [item.strip() for item in value.split(",") if item.strip()]
        if any(not item.isdigit() or int(item) <= 0 for item in ids):
            raise ValueError("Les IDs Discord doivent être des nombres positifs séparés par des virgules")
        return ",".join(ids)

    @property
    def bot_owner_ids(self) -> frozenset[int]:
        return frozenset(int(item) for item in self.bot_owner_ids_raw.split(",") if item)

    @property
    def manager_admin_role_ids(self) -> frozenset[int]:
        return frozenset(int(item) for item in self.manager_admin_role_ids_raw.split(",") if item)

    @property
    def protect_admin_role_ids(self) -> frozenset[int]:
        return frozenset(int(item) for item in self.protect_admin_role_ids_raw.split(",") if item)


@lru_cache
def get_settings() -> Settings:
    return Settings()
