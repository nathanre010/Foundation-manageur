from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    discord_token: SecretStr | None = Field(default=None, validation_alias="DISCORD_TOKEN")
    database_url: SecretStr = Field(validation_alias="DATABASE_URL")
    bot_owner_id: int | None = Field(default=None, validation_alias="BOT_OWNER_ID")
    embed_banner_url: str | None = Field(default=None, validation_alias="EMBED_BANNER_URL")
    protect_guild_id: int | None = Field(default=None, validation_alias="PROTECT_GUILD_ID")
    protect_log_channel_id: int | None = Field(default=None, validation_alias="PROTECT_LOG_CHANNEL_ID")
    ai_provider: str | None = Field(default=None, validation_alias="AI_PROVIDER")
    ai_enabled: bool = Field(default=False, validation_alias="AI_ENABLED")
    ai_base_url: str | None = Field(default=None, validation_alias="AI_BASE_URL")
    ai_model: str | None = Field(default=None, validation_alias="AI_MODEL")
    log_level: str = Field(default="INFO", validation_alias="LOG_LEVEL")

    @field_validator("database_url")
    @classmethod
    def require_async_postgres(cls, value: SecretStr) -> SecretStr:
        try:
            url = make_url(value.get_secret_value())
        except ArgumentError as exc:
            raise ValueError("DATABASE_URL n'est pas une URL PostgreSQL valide") from exc
        if url.drivername != "postgresql+asyncpg":
            raise ValueError("DATABASE_URL doit utiliser le pilote postgresql+asyncpg")
        return value

    @field_validator("log_level")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        normalized = value.upper()
        if normalized not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError("LOG_LEVEL doit être DEBUG, INFO, WARNING, ERROR ou CRITICAL")
        return normalized

    @field_validator("bot_owner_id", "protect_guild_id", "protect_log_channel_id", mode="before")
    @classmethod
    def parse_optional_ids(cls, value: object) -> object:
        return None if value == "" else value


@lru_cache
def get_settings() -> Settings:
    return Settings()
