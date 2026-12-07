from __future__ import annotations

import pytest

from rosex.database_url import normalize_database_url

def test_render_postgres_url_uses_asyncpg_ssl_argument() -> None:
    source = (
        "postgresql://user:password@host.example:5432/database"
        "?sslmode=require"
    )

    result = normalize_database_url(source)

    assert result == (
        "postgresql+asyncpg://user:password@host.example:5432/database"
        "?ssl=require"
    )

def test_render_url_removes_channel_binding() -> None:
    source = (
        "postgresql://user:password@host.example/database"
        "?sslmode=require&channel_binding=require"
    )

    result = normalize_database_url(source)

    assert result == (
        "postgresql+asyncpg://user:password@host.example/database"
        "?ssl=require"
    )

def test_asyncpg_url_is_preserved() -> None:
    source = (
        "postgresql+asyncpg://user:password@host.example/database"
        "?ssl=require"
    )

    assert normalize_database_url(source) == source

def test_url_without_ssl_is_supported() -> None:
    source = "postgresql://user:password@host.example/database"

    assert normalize_database_url(source) == (
        "postgresql+asyncpg://user:password@host.example/database"
    )

@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("true", "require"),
        ("yes", "require"),
        ("on", "require"),
        ("false", "disable"),
        ("no", "disable"),
        ("off", "disable"),
        ("verify-full", "verify-full"),
    ],
)
def test_ssl_aliases(given: str, expected: str) -> None:
    source = (
        "postgresql://user:password@host.example/database"
        f"?sslmode={given}"
    )

    result = normalize_database_url(source)

    assert result.endswith(f"?ssl={expected}")

def test_invalid_ssl_mode_is_rejected() -> None:
    with pytest.raises(RuntimeError, match="Unsupported PostgreSQL SSL mode"):
        normalize_database_url(
            "postgresql://user:password@host.example/database"
            "?sslmode=invalid"
        )

@pytest.mark.parametrize("value", [None, "", "   "])
def test_missing_database_url_is_rejected(value: str | None) -> None:
    with pytest.raises(RuntimeError, match="DATABASE_URL is missing"):
        normalize_database_url(value)
  
