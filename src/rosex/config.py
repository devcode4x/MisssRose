from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ALLOWED_PREFIX_CHARACTERS = frozenset("/!.#$%^&*?~")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="ROSEX_",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    telegram_api_id: int = Field(gt=0)
    telegram_api_hash: str = Field(min_length=32)
    telegram_bot_token: str = Field(min_length=20)

    session_name: str = "rose_x"
    session_directory: Path = Path("/data")

    database_url: str = (
        "postgresql+asyncpg://rosex:change-me@localhost:5432/rosex"
    )
    redis_url: str = "redis://localhost:6379/0"

    log_level: str = "INFO"
    bot_owner_ids: set[int] = Field(default_factory=set)
    default_prefixes: tuple[str, ...] = ("/", "!", ".")
    public_base_url: str | None = None
    callback_secret: str | None = None
    admin_cache_seconds: int = Field(default=30, ge=5, le=300)

    @field_validator("bot_owner_ids", mode="before")
    @classmethod
    def parse_owner_ids(cls, value: object) -> set[int]:
        if value is None or value == "":
            return set()
        if isinstance(value, str):
            cleaned = value.strip()
            if cleaned.startswith("[") and cleaned.endswith("]"):
                cleaned = cleaned[1:-1]
            return {int(item.strip().strip("\"'")) for item in cleaned.split(",") if item.strip()}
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
                raise ValueError(
                    "Prefixes may contain punctuation characters only."
                )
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
