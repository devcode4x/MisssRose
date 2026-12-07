from __future__ import annotations

import asyncio
import importlib
import importlib.util
import os
from logging.config import fileConfig
from pathlib import Path
import sys

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine


# Make the src-layout package importable even before `pip install .`.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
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


# Import every model module that exists so its tables are registered in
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


def normalize_database_url(value: str | None) -> str:
    """Convert Render PostgreSQL URLs to SQLAlchemy's asyncpg format."""

    if value is None or not value.strip():
        raise RuntimeError(
            "DATABASE_URL is missing. Add the Render PostgreSQL internal "
            "connection URL under the service Environment settings."
        )

    url = value.strip()

    if url.startswith("postgresql+asyncpg://"):
        return url

    supported_prefixes = (
        "postgres://",
        "postgresql://",
        "postgresql+psycopg://",
        "postgresql+psycopg2://",
        "postgresql+pg8000://",
    )

    for prefix in supported_prefixes:
        if url.startswith(prefix):
            return "postgresql+asyncpg://" + url[len(prefix) :]

    raise RuntimeError(
        "DATABASE_URL must start with postgres://, postgresql://, "
        "postgresql+psycopg://, postgresql+psycopg2://, "
        "postgresql+pg8000:// or postgresql+asyncpg://."
    )


def get_database_url() -> str:
    """Read and normalise the configured database URL."""

    raw_url = (
        os.getenv("DATABASE_URL")
        or os.getenv("ROSEX_DATABASE_URL")
        or config.get_main_option("sqlalchemy.url")
    )

    return normalize_database_url(raw_url)


def run_migrations_offline() -> None:
    """Run migrations without opening a database connection."""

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
    """Configure Alembic using a synchronous connection facade."""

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
    """Create an asyncpg engine and run Alembic migrations."""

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
