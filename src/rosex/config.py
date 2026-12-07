from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from rosex.database_url import normalize_database_url


ALLOWED_PREFIX_CHARACTERS = frozenset("/!.#$%^&*?~")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="ROSEX_",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        populate_by_name=True,
    )

    telegram_api_id: int = Field(
        gt=0,
        validation_alias=AliasChoices("ROSEX_TELEGRAM_API_ID", "TELEGRAM_API_ID"),
    )
    telegram_api_hash: str = Field(
        min_length=32,
        validation_alias=AliasChoices("ROSEX_TELEGRAM_API_HASH", "TELEGRAM_API_HASH"),
    )
    telegram_bot_token: str = Field(
        min_length=20,
        validation_alias=AliasChoices("ROSEX_TELEGRAM_BOT_TOKEN", "TELEGRAM_BOT_TOKEN"),
    )

    session_name: str = Field(
        default="rose_x",
        validation_alias=AliasChoices("ROSEX_SESSION_NAME", "SESSION_NAME"),
    )
    session_directory: Path = Field(
        default=Path("/data"),
        validation_alias=AliasChoices("ROSEX_SESSION_DIRECTORY", "SESSION_DIRECTORY"),
    )

    database_url: str = Field(
        validation_alias=AliasChoices("ROSEX_DATABASE_URL", "DATABASE_URL"),
    )
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        validation_alias=AliasChoices("ROSEX_REDIS_URL", "REDIS_URL"),
    )

    log_level: str = Field(
        default="INFO",
        validation_alias=AliasChoices("ROSEX_LOG_LEVEL", "LOG_LEVEL"),
    )
    bot_owner_ids: set[int] = Field(
        default_factory=set,
        validation_alias=AliasChoices("ROSEX_BOT_OWNER_IDS", "BOT_OWNER_IDS"),
    )
    default_prefixes: tuple[str, ...] = ("/", "!", ".")
    public_base_url: str | None = Field(
        default=None,
        validation_alias=AliasChoices("ROSEX_PUBLIC_BASE_URL", "PUBLIC_BASE_URL"),
    )
    callback_secret: str | None = Field(
        default=None,
        validation_alias=AliasChoices("ROSEX_CALLBACK_SECRET", "CALLBACK_SECRET"),
    )
    admin_cache_seconds: int = Field(default=30, ge=5, le=300)

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url_setting(cls, value: object) -> str:
        return normalize_database_url(value)

    @field_validator("bot_owner_ids", mode="before")
    @classmethod
    def parse_owner_ids(cls, value: object) -> set[int]:
        if value is None or value == "":
            return set()

        if isinstance(value, str):
            cleaned = value.strip()

            if cleaned.startswith("[") and cleaned.endswith("]"):
                cleaned = cleaned[1:-1]

            return {
                int(item.strip().strip("\"'"))
                for item in cleaned.split(",")
                if item.strip()
            }

        if isinstance(value, (list, tuple, set)):
            return {int(item) for item in value}

        return set()

    @field_validator("default_prefixes")
    @classmethod
    def validate_prefixes(cls, prefixes: tuple[str, ...]) -> tuple[str, ...]:
        unique: list[str] = []

        for prefix in prefixes:
            if not 1 <= len(prefix) <= 3:
                raise ValueError("Each prefix must contain one to three characters.")

            if any(character not in ALLOWED_PREFIX_CHARACTERS for character in prefix):
                raise ValueError("Prefixes may contain punctuation characters only.")

            if prefix not in unique:
                unique.append(prefix)

        if not unique:
            raise ValueError("At least one command prefix is required.")

        return tuple(unique)

    @field_validator("log_level")
    @classmethod
    def normalise_log_level(cls, value: str) -> str:
        return value.upper()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
