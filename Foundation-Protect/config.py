from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

PROJECT_ROOT = Path(__file__).resolve().parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    discord_token: SecretStr | None = Field(default=None, validation_alias="PROTECT_DISCORD_TOKEN")
    database_url: SecretStr = Field(validation_alias="PROTECT_DATABASE_URL")
    guild_id: int | None = Field(default=None, validation_alias="PROTECT_GUILD_ID")
    owner_id: int | None = Field(default=None, validation_alias="PROTECT_OWNER_ID", gt=0)
    log_level: str = Field(default="INFO", validation_alias="PROTECT_LOG_LEVEL")

    @field_validator("database_url")
    @classmethod
    def require_protect_database(cls, value: SecretStr) -> SecretStr:
        raw_url = value.get_secret_value()
        try:
            url = make_url(raw_url)
        except ArgumentError as exc:
            raise ValueError("PROTECT_DATABASE_URL n'est pas une URL PostgreSQL valide") from exc
        if url.drivername != "postgresql+asyncpg":
            raise ValueError("PROTECT_DATABASE_URL doit utiliser postgresql+asyncpg")
        if (url.database or "").lower() == "foundation_manager":
            raise ValueError("Foundation Protect ne peut pas utiliser la base Foundation Manager")
        return value

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        normalized = value.upper()
        if normalized not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError("PROTECT_LOG_LEVEL doit être DEBUG, INFO, WARNING, ERROR ou CRITICAL")
        return normalized

    @field_validator("guild_id", "owner_id", mode="before")
    @classmethod
    def parse_optional_ids(cls, value: object) -> object:
        return None if value == "" else value


@lru_cache
def get_settings() -> Settings:
    return Settings()
