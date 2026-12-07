from __future__ import annotations

from typing import Final
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

ASYNC_POSTGRES_PREFIX: Final[str] = "postgresql+asyncpg://"

POSTGRES_PREFIXES: Final[tuple[str, ...]] = (
    "postgres://",
    "postgresql://",
    "postgresql+psycopg://",
    "postgresql+psycopg2://",
    "postgresql+pg8000://",
)

VALID_SSL_MODES: Final[frozenset[str]] = frozenset(
    {
        "disable",
        "allow",
        "prefer",
        "require",
        "verify-ca",
        "verify-full",
    }
)

def _normalise_ssl_mode(value: str) -> str:
    """Convert common SSL values to asyncpg-supported SSL modes."""

    mode = value.strip().casefold()

    aliases = {
        "0": "disable",
        "false": "disable",
        "no": "disable",
        "off": "disable",
        "1": "require",
        "true": "require",
        "yes": "require",
        "on": "require",
    }

    mode = aliases.get(mode, mode)

    if mode not in VALID_SSL_MODES:
        allowed = ", ".join(sorted(VALID_SSL_MODES))
        raise RuntimeError(
            f"Unsupported PostgreSQL SSL mode {value!r}. "
            f"Allowed values: {allowed}."
        )

    return mode

def normalize_database_url(value: str | None) -> str:
    """Convert a PostgreSQL URL to SQLAlchemy asyncpg format.

    Render and several managed PostgreSQL providers use the libpq query
    argument `sslmode=require`. SQLAlchemy forwards query parameters as
    driver keyword arguments, but asyncpg expects the keyword `ssl`.

    Therefore:

        postgresql://host/db?sslmode=require

    becomes:

        postgresql+asyncpg://host/db?ssl=require
    """

    if value is None or not value.strip():
        raise RuntimeError(
            "DATABASE_URL is missing. Add the PostgreSQL connection URL "
            "to the service environment."
        )

    url = value.strip()

    if not url.startswith(ASYNC_POSTGRES_PREFIX):
        converted = False

        for prefix in POSTGRES_PREFIXES:
            if url.startswith(prefix):
                url = ASYNC_POSTGRES_PREFIX + url[len(prefix) :]
                converted = True
                break

        if not converted:
            raise RuntimeError(
                "DATABASE_URL must start with postgres://, postgresql://, "
                "postgresql+psycopg://, postgresql+psycopg2://, "
                "postgresql+pg8000:// or postgresql+asyncpg://."
            )

    parts = urlsplit(url)
    query_items = parse_qsl(parts.query, keep_blank_values=True)

    explicit_ssl: str | None = None
    ssl_mode: str | None = None
    filtered_query: list[tuple[str, str]] = []

    for key, query_value in query_items:
        normalised_key = key.casefold()

        if normalised_key == "ssl":
            explicit_ssl = query_value
            continue

        if normalised_key == "sslmode":
            ssl_mode = query_value
            continue

        if normalised_key == "channel_binding":
            # asyncpg.connect() does not accept channel_binding.
            continue

        filtered_query.append((key, query_value))

    selected_ssl = explicit_ssl or ssl_mode

    if selected_ssl:
        filtered_query.append(
            ("ssl", _normalise_ssl_mode(selected_ssl))
        )

    normalised_query = urlencode(filtered_query, doseq=True)

    return urlunsplit(
        (
            parts.scheme,
            parts.netloc,
            parts.path,
            normalised_query,
            parts.fragment,
        )
  )
