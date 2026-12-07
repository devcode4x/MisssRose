#!/usr/bin/env bash

set -Eeuo pipefail

echo "ROSE X: checking Python syntax"
python -m py_compile \
    migrations/env.py \
    src/rosex/app.py \
    src/rosex/__main__.py

echo "ROSE X: running database migrations"
alembic upgrade head

echo "ROSE X: starting application"
exec python -m rosex
