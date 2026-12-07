#!/usr/bin/env bash

set -Eeuo pipefail

echo "ROSE X: checking Python syntax"
python -m compileall -q src migrations

echo "ROSE X: checking database driver"
python - <<'PY'
import os

from sqlalchemy.engine import make_url

from rosex.database_url import normalize_database_url

normalized = normalize_database_url(os.environ.get("DATABASE_URL"))
parsed = make_url(normalized)

if parsed.drivername != "postgresql+asyncpg":
    raise RuntimeError(
        f"Incorrect database driver: {parsed.drivername}. "
        "Expected postgresql+asyncpg."
    )

if "sslmode" in parsed.query:
    raise RuntimeError("sslmode was not converted to asyncpg's ssl argument.")

print(f"ROSE X database driver: {parsed.drivername}")
print("ROSE X database URL validation passed")
PY

echo "ROSE X: checking application imports"
python - <<'PY'
from rosex.app import main
from rosex.database import Database
from rosex.dispatcher import Dispatcher

assert callable(main)
assert Database is not None
assert Dispatcher is not None

print("ROSE X application import check passed")
PY

echo "ROSE X: running database migrations"
alembic upgrade head

echo "ROSE X: starting application"
exec python -m rosex
