from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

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
    database_url: SecretStr = SecretStr(DEFAULT_DATABASE_URL)
    discord_application_id: int | None = Field(default=None, validation_alias="DISCORD_APPLICATION_ID")
    bot_owner_ids_raw: str = Field(default="", validation_alias="BOT_OWNER_ID")
    embed_banner_url: str | None = Field(default=None, validation_alias="EMBED_BANNER_URL")
    protect_guild_id: int | None = Field(default=None, validation_alias="PROTECT_GUILD_ID")
    protect_log_channel_id: int | None = Field(default=None, validation_alias="PROTECT_LOG_CHANNEL_ID")
    manager_admin_role_ids_raw: str = Field(default="", validation_alias="MANAGER_ADMIN_ROLE_IDS")
    protect_admin_role_ids_raw: str = Field(default="", validation_alias="PROTECT_ADMIN_ROLE_IDS")
    protect_member_intent: bool = Field(default=False, validation_alias="PROTECT_MEMBER_INTENT")
    protect_message_content_intent: bool = Field(default=False, validation_alias="PROTECT_MESSAGE_CONTENT_INTENT")
    protect_delete_invites: bool = Field(default=False, validation_alias="PROTECT_DELETE_INVITES")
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

    @model_validator(mode="after")
    def validate_invite_protection_intent(self) -> "Settings":
        if self.protect_delete_invites and not self.protect_message_content_intent:
            raise ValueError(
                "PROTECT_DELETE_INVITES=true nécessite PROTECT_MESSAGE_CONTENT_INTENT=true"
            )
        return self

    @field_validator("log_level")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        normalized = value.upper()
        if normalized not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError("LOG_LEVEL doit être DEBUG, INFO, WARNING, ERROR ou CRITICAL")
        return normalized

    @field_validator("discord_application_id", "protect_guild_id", "protect_log_channel_id", mode="before")
    @classmethod
    def parse_optional_ids(cls, value: object) -> object:
        if value == "":
            return None
        if value is not None and (not str(value).isdigit() or int(value) <= 0):
            raise ValueError("L'identifiant Discord doit être un nombre positif")
        return value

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
