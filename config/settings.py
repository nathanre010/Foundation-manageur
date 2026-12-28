from functools import lru_cache

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    discord_token: SecretStr | None = Field(default=None, validation_alias="DISCORD_TOKEN")
    database_url: SecretStr = Field(validation_alias="DATABASE_URL")
    bot_owner_id: int | None = Field(default=None, validation_alias="BOT_OWNER_ID")
    embed_banner_url: str | None = Field(default=None, validation_alias="EMBED_BANNER_URL")
    ai_provider: str | None = Field(default=None, validation_alias="AI_PROVIDER")
    ai_enabled: bool = Field(default=False, validation_alias="AI_ENABLED")
    ai_base_url: str | None = Field(default=None, validation_alias="AI_BASE_URL")
    ai_model: str | None = Field(default=None, validation_alias="AI_MODEL")
    log_level: str = Field(default="INFO", validation_alias="LOG_LEVEL")

    @field_validator("database_url")
    @classmethod
    def require_async_postgres(cls, value: SecretStr) -> SecretStr:
        url = value.get_secret_value()
        if not url.startswith("postgresql+asyncpg://"):
            raise ValueError("DATABASE_URL doit utiliser le pilote postgresql+asyncpg")
        return value

    @field_validator("log_level")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        normalized = value.upper()
        if normalized not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError("LOG_LEVEL doit être DEBUG, INFO, WARNING, ERROR ou CRITICAL")
        return normalized


@lru_cache
def get_settings() -> Settings:
    return Settings()
