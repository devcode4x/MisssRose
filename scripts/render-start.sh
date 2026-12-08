#!/usr/bin/env bash

set -Eeuo pipefail

echo "ROSE X: checking Python syntax"
python -m compileall -q src migrations

echo "ROSE X: checking database driver"
python - <<'PY'
import os

from sqlalchemy.engine import make_url

from rosex.database_url import normalize_database_url


raw_url = (
    os.environ.get("DATABASE_URL")
    or os.environ.get("ROSEX_DATABASE_URL")
)

if not raw_url or not raw_url.strip():
    raise RuntimeError(
        "PostgreSQL is not configured. Add DATABASE_URL or "
        "ROSEX_DATABASE_URL to the Render service environment."
    )

normalized_url = normalize_database_url(raw_url)
parsed_url = make_url(normalized_url)

if parsed_url.drivername != "postgresql+asyncpg":
    raise RuntimeError(
        f"Incorrect database driver: {parsed_url.drivername}. "
        "Expected postgresql+asyncpg."
    )

if "sslmode" in parsed_url.query:
    raise RuntimeError(
        "Database URL validation failed: sslmode was not converted "
        "to asyncpg's ssl argument."
    )

if "channel_binding" in parsed_url.query:
    raise RuntimeError(
        "Database URL validation failed: unsupported channel_binding "
        "was not removed."
    )

print(f"ROSE X database driver: {parsed_url.drivername}")
print("ROSE X database URL validation passed")
PY

echo "ROSE X: checking Redis configuration"
python - <<'PY'
import os
from urllib.parse import urlsplit


raw_url = (
    os.environ.get("REDIS_URL")
    or os.environ.get("ROSEX_REDIS_URL")
)

if not raw_url or not raw_url.strip():
    raise RuntimeError(
        "Redis is not configured. Add REDIS_URL or ROSEX_REDIS_URL "
        "to the Render service environment."
    )

raw_url = raw_url.strip()
scheme = urlsplit(raw_url).scheme.casefold()

if scheme not in {"redis", "rediss", "unix"}:
    raise RuntimeError(
        f"Unsupported Redis URL scheme: {scheme!r}. "
        "Expected redis://, rediss:// or unix://."
    )

print("ROSE X Redis configuration passed")
PY

echo "ROSE X: checking application imports"
python - <<'PY'
from rosex.app import main
from rosex.database import Database
from rosex.dispatcher import Dispatcher
from rosex.web.server import WebServer


assert callable(main)
assert Database is not None
assert Dispatcher is not None
assert WebServer is not None

print("ROSE X application import check passed")
PY

echo "ROSE X: running database migrations"
alembic upgrade head

echo "ROSE X: starting application"
exec python -m rosex
