from __future__ import annotations

import asyncio
import importlib
import importlib.util
import os
from logging.config import fileConfig
from pathlib import Path
import sys
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

# Make the src-layout package importable before or after `pip install .`.
PROJECT_ROOT = Path(__file__).resolve().parents[1](https://docs.sqlalchemy.org/en/latest/orm/)
SOURCE_DIRECTORY = PROJECT_ROOT / "src"

if str(SOURCE_DIRECTORY) not in sys.path:
    sys.path.insert(0, str(SOURCE_DIRECTORY))

from rosex.models import Base  # noqa: E402

config = context.config

if config.config_file_name is not None:
    fileConfig(
        config.config_file_name,
        disable_existing_loggers=False,
    )

# Import model modules that exist so their tables are registered in
# Base.metadata before Alembic runs.
MODEL_MODULES = (
    "rosex.models_automod",
    "rosex.models_captcha",
    "rosex.models_content",
    "rosex.models_remaining",
    "rosex.models_production",
)

for module_name in MODEL_MODULES:
    if importlib.util.find_spec(module_name) is not None:
        importlib.import_module(module_name)

target_metadata = Base.metadata

ASYNC_POSTGRES_PREFIX = "postgresql+asyncpg://"

POSTGRES_PREFIXES = (
    "postgres://",
    "postgresql://",
    "postgresql+psycopg://",
    "postgresql+psycopg2://",
    "postgresql+pg8000://",
)

VALID_SSL_MODES = frozenset(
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
    """Return a SQLAlchemy asyncpg URL compatible with Render.

    The function performs three changes:

    1. Converts postgres:// and synchronous SQLAlchemy schemes to
       postgresql+asyncpg://.
    2. Converts the libpq query parameter sslmode=... to ssl=... because
       SQLAlchemy forwards URL query parameters as asyncpg keyword arguments.
    3. Removes channel_binding because asyncpg.connect() does not accept it.
    """

    if value is None or not value.strip():
        raise RuntimeError(
            "DATABASE_URL is missing. Add the Render PostgreSQL internal "
            "or external connection URL to the service environment."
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
            # asyncpg.connect() has no channel_binding argument.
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

def get_database_url() -> str:
    """Read and normalise the configured PostgreSQL URL."""

    raw_url = (
        os.getenv("DATABASE_URL")
        or os.getenv("ROSEX_DATABASE_URL")
        or config.get_main_option("sqlalchemy.url")
    )

    return normalize_database_url(raw_url)

def run_migrations_offline() -> None:
    """Run migrations without opening a live database connection."""

    context.configure(
        url=get_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
        include_schemas=False,
    )

    with context.begin_transaction():
        context.run_migrations()

def configure_and_run_migrations(connection: Connection) -> None:
    """Configure Alembic using SQLAlchemy's synchronous facade."""

    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
        include_schemas=False,
    )

    with context.begin_transaction():
        context.run_migrations()

async def run_async_migrations() -> None:
    """Create an asyncpg engine and run all pending migrations."""

    engine: AsyncEngine = create_async_engine(
        get_database_url(),
        poolclass=pool.NullPool,
    )

    try:
        async with engine.connect() as connection:
            await connection.run_sync(configure_and_run_migrations)
    finally:
        await engine.dispose()

def run_migrations_online() -> None:
    """Run online migrations through asyncio."""

    asyncio.run(run_async_migrations())

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
