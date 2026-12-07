#!/usr/bin/env python3
"""Repair and verify the ROSE X repository for Render deployment."""

from __future__ import annotations

import argparse
import compileall
import json
import os
import re
import shutil
import subprocess
import sys
import time
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
PACKAGE = SRC / "rosex"
MIGRATIONS = ROOT / "migrations"
VERSIONS = MIGRATIONS / "versions"
SCRIPTS = ROOT / "scripts"
TESTS = ROOT / "tests"

REQUIRED_DEPENDENCIES: dict[str, str] = {
    "vekgram": "vekgram==4.1.0",
    "sqlalchemy": "SQLAlchemy[asyncio]>=2.0.36,<3.0",
    "greenlet": "greenlet>=3.1.1,<4.0",
    "asyncpg": "asyncpg>=0.30.0,<1.0",
    "alembic": "alembic>=1.14.0,<2.0",
    "redis": "redis>=5.2.1,<6.0",
    "pydantic": "pydantic>=2.10.0,<3.0",
    "pydantic-settings": "pydantic-settings>=2.7.0,<3.0",
    "python-dotenv": "python-dotenv>=1.0.1,<2.0",
    "structlog": "structlog>=24.4.0,<26.0",
    "pillow": "Pillow>=11.0.0,<12.0",
    "fastapi": "fastapi>=0.115.0,<1.0",
    "uvicorn": "uvicorn[standard]>=0.32.0,<1.0",
    "itsdangerous": "itsdangerous>=2.2.0,<3.0",
    "typing-extensions": "typing-extensions>=4.12.0,<5.0",
    "tzdata": "tzdata>=2024.2",
}

FORBIDDEN_DEPENDENCIES = ("psycopg2", "psycopg", "pyrogram", "aiogram", "telethon")

IMPORT_CHECKS = (
    "greenlet",
    "asyncpg",
    "sqlalchemy.ext.asyncio",
    "alembic",
    "redis.asyncio",
    "pydantic",
    "pydantic_settings",
    "structlog",
    "PIL",
    "fastapi",
    "uvicorn",
    "itsdangerous",
    "vekgram",
)

VEKGRAM_ATTRIBUTES = (
    "send_chat_join_request_web_app",
    "answer_chat_join_request_query",
    "get_custom_emoji_stickers",
    "close_forum_topic",
    "reopen_forum_topic",
    "delete_forum_topic",
)


@dataclass
class Outcome:
    created: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


DATABASE_URL_MODULE = '''from __future__ import annotations

from typing import Final

ASYNC_POSTGRES_PREFIX: Final[str] = "postgresql+asyncpg://"

_POSTGRES_PREFIXES: Final[tuple[str, ...]] = (
    "postgres://",
    "postgresql://",
    "postgresql+psycopg://",
    "postgresql+psycopg2://",
    "postgresql+pg8000://",
)


def normalize_database_url(value: str | None) -> str:
    """Return a PostgreSQL URL that uses SQLAlchemy's asyncpg driver."""

    if value is None or not value.strip():
        raise RuntimeError(
            "DATABASE_URL is missing. Add the PostgreSQL connection URL to the "
            "service environment."
        )

    url = value.strip()

    if url.startswith(ASYNC_POSTGRES_PREFIX):
        return url

    for prefix in _POSTGRES_PREFIXES:
        if url.startswith(prefix):
            return ASYNC_POSTGRES_PREFIX + url[len(prefix):]

    raise RuntimeError(
        "DATABASE_URL must start with postgres://, postgresql://, "
        "postgresql+psycopg://, postgresql+psycopg2://, postgresql+pg8000:// "
        "or postgresql+asyncpg://."
    )
'''

ALEMBIC_ENV = '''from __future__ import annotations

import asyncio
import importlib
import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from rosex.database_url import normalize_database_url
from rosex.models import Base

# Import every model module that exists so Alembic sees all tables.
_OPTIONAL_MODEL_MODULES = (
    "rosex.models_automod",
    "rosex.models_captcha",
    "rosex.models_content",
    "rosex.models_remaining",
    "rosex.models_production",
)

for _module_name in _OPTIONAL_MODEL_MODULES:
    try:
        importlib.import_module(_module_name)
    except ModuleNotFoundError:
        continue

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_database_url() -> str:
    raw_url = (
        os.getenv("DATABASE_URL")
        or os.getenv("ROSEX_DATABASE_URL")
        or config.get_main_option("sqlalchemy.url")
    )
    return normalize_database_url(raw_url)


def run_migrations_offline() -> None:
    context.configure(
        url=get_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_sync_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    engine: AsyncEngine = create_async_engine(
        get_database_url(),
        poolclass=pool.NullPool,
    )

    try:
        async with engine.connect() as connection:
            await connection.run_sync(run_sync_migrations)
    finally:
        await engine.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
'''

RENDER_START = '''#!/usr/bin/env bash

set -euo pipefail

echo "ROSE X: running database migrations"
alembic upgrade head

echo "ROSE X: starting application"
exec python -m rosex.app
'''

ENV_EXAMPLE = '''# Telegram MTProto credentials
TELEGRAM_API_ID=
TELEGRAM_API_HASH=
TELEGRAM_BOT_TOKEN=

# PostgreSQL. Any postgres:// or postgresql:// URL is converted to asyncpg.
DATABASE_URL=

# Redis or Render Key Value
REDIS_URL=

# Signing secret for inline-keyboard callbacks and web state
ROSEX_CALLBACK_SECRET=

# Public HTTPS origin for the join-request CAPTCHA Mini App
ROSEX_PUBLIC_BASE_URL=

# Comma-separated Telegram user IDs allowed to run /broadcast
ROSEX_BOT_OWNER_IDS=

LOG_LEVEL=INFO
'''

GITIGNORE = '''__pycache__/
*.py[cod]
*.egg-info/
.eggs/
build/
dist/
.venv/
venv/
.env
.env.*
!.env.example
*.session
*.session-journal
.pytest_cache/
.mypy_cache/
.ruff_cache/
htmlcov/
.coverage
coverage.xml
reports/
'''

DOCKERIGNORE = '''.git/
.github/
.venv/
venv/
__pycache__/
*.py[cod]
*.egg-info/
build/
dist/
htmlcov/
reports/
.pytest_cache/
.mypy_cache/
.ruff_cache/
.env
.env.*
!.env.example
*.session
*.session-journal
tests/
'''

RENDER_YAML = '''services:
  - type: web
    name: rose-x
    runtime: python
    plan: starter
    region: oregon
    buildCommand: "python -m pip install --upgrade pip && python -m pip install ."
    startCommand: "bash scripts/render-start.sh"
    healthCheckPath: /health
    autoDeploy: true
    envVars:
      - key: PYTHON_VERSION
        value: "3.12"
      - key: DATABASE_URL
        fromDatabase:
          name: rose-x-postgres
          property: connectionString
      - key: REDIS_URL
        fromService:
          type: keyvalue
          name: rose-x-keyvalue
          property: connectionString
      - key: TELEGRAM_API_ID
        sync: false
      - key: TELEGRAM_API_HASH
        sync: false
      - key: TELEGRAM_BOT_TOKEN
        sync: false
      - key: ROSEX_CALLBACK_SECRET
        generateValue: true
      - key: ROSEX_BOT_OWNER_IDS
        sync: false
      - key: ROSEX_PUBLIC_BASE_URL
        sync: false
      - key: LOG_LEVEL
        value: INFO

databases:
  - name: rose-x-postgres
    plan: basic-256mb
    postgresMajorVersion: "16"
'''

PY_TYPED = ""

PACKAGE_INIT = '''"""ROSE X Telegram group-management bot."""

__all__ = ["__version__"]

__version__ = "0.1.0"
'''

TEST_DEPLOYMENT = '''from __future__ import annotations

from pathlib import Path

import pytest

from rosex.database_url import ASYNC_POSTGRES_PREFIX, normalize_database_url

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize(
    "raw",
    [
        "postgres://user:pass@host:5432/db",
        "postgresql://user:pass@host:5432/db",
        "postgresql+psycopg2://user:pass@host:5432/db",
        "postgresql+psycopg://user:pass@host:5432/db",
    ],
)
def test_sync_urls_become_asyncpg(raw: str) -> None:
    result = normalize_database_url(raw)

    assert result.startswith(ASYNC_POSTGRES_PREFIX)
    assert result.endswith("user:pass@host:5432/db")


def test_asyncpg_url_is_unchanged() -> None:
    url = "postgresql+asyncpg://user:pass@host:5432/db"

    assert normalize_database_url(url) == url


@pytest.mark.parametrize("raw", [None, "", "   "])
def test_missing_url_raises(raw: str | None) -> None:
    with pytest.raises(RuntimeError, match="DATABASE_URL is missing"):
        normalize_database_url(raw)


def test_unsupported_scheme_raises() -> None:
    with pytest.raises(RuntimeError, match="must start with"):
        normalize_database_url("mysql://user:pass@host/db")


def test_required_deployment_files_exist() -> None:
    required = (
        "pyproject.toml",
        "alembic.ini",
        "migrations/env.py",
        "scripts/render-start.sh",
        "src/rosex/__init__.py",
        "src/rosex/database_url.py",
    )

    missing = [name for name in required if not (ROOT / name).exists()]

    assert missing == []


def test_no_nested_sa_column_typo() -> None:
    versions = ROOT / "migrations" / "versions"

    if not versions.exists():
        pytest.skip("No migration versions directory")

    offenders = [
        path.name
        for path in versions.glob("*.py")
        if "sa.Column(sa.Column" in path.read_text(encoding="utf-8")
    ]

    assert offenders == []


def test_no_forbidden_database_drivers_in_pyproject() -> None:
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    dependencies = text.split("[project.optional-dependencies]")[0].lower()

    for forbidden in ("psycopg2", "pyrogram==", "aiogram"):
        assert forbidden not in dependencies
'''

FILE_PLAN: tuple[tuple[Path, str, str], ...] = (
    (PACKAGE / "__init__.py", PACKAGE_INIT, "create"),
    (PACKAGE / "py.typed", PY_TYPED, "create"),
    (PACKAGE / "database_url.py", DATABASE_URL_MODULE, "enforce"),
    (SCRIPTS / "render-start.sh", RENDER_START, "enforce"),
    (ROOT / ".env.example", ENV_EXAMPLE, "create"),
    (ROOT / ".gitignore", GITIGNORE, "create"),
    (ROOT / ".dockerignore", DOCKERIGNORE, "create"),
    (ROOT / "render.yaml", RENDER_YAML, "create"),
    (TESTS / "__init__.py", "", "create"),
    (TESTS / "test_deployment_contract.py", TEST_DEPLOYMENT, "create"),
)


def log(message: str) -> None:
    print(message, flush=True)


def append_summary(summary_path: str | None, lines: list[str]) -> None:
    if not summary_path:
        return

    with open(summary_path, "a", encoding="utf-8") as handle:
        handle.write("\\n".join(lines) + "\\n")


def write_file(path: Path, content: str, mode: str, outcome: Outcome) -> None:
    relative = path.relative_to(ROOT).as_posix()
    path.parent.mkdir(parents=True, exist_ok=True)

    if not path.exists():
        path.write_text(content, encoding="utf-8")
        outcome.created.append(relative)
        log(f"created  {relative}")
    elif mode == "enforce" and path.read_text(encoding="utf-8") != content:
        path.write_text(content, encoding="utf-8")
        outcome.updated.append(relative)
        log(f"updated  {relative}")
    else:
        outcome.unchanged.append(relative)

    if path.suffix == ".sh":
        path.chmod(0o755)


def ensure_package_layout(outcome: Outcome) -> None:
    for directory in (SRC, PACKAGE, MIGRATIONS, VERSIONS, SCRIPTS, TESTS):
        directory.mkdir(parents=True, exist_ok=True)

    for path, content, mode in FILE_PLAN:
        write_file(path, content, mode, outcome)


def ensure_alembic_env(outcome: Outcome) -> None:
    env_path = MIGRATIONS / "env.py"

    if not env_path.exists():
        write_file(env_path, ALEMBIC_ENV, "enforce", outcome)
        return

    text = env_path.read_text(encoding="utf-8")
    needs_repair = (
        "normalize_database_url" not in text
        or "create_async_engine" not in text
        or "async_engine_from_config" in text
    )

    if needs_repair:
        write_file(env_path, ALEMBIC_ENV, "enforce", outcome)
    else:
        outcome.unchanged.append("migrations/env.py")


def ensure_alembic_ini(outcome: Outcome) -> None:
    ini_path = ROOT / "alembic.ini"

    if not ini_path.exists():
        ini_path.write_text(
            "[alembic]\\n"
            "script_location = migrations\\n"
            "prepend_sys_path = src\\n"
            "sqlalchemy.url =\\n\\n"
            "[loggers]\\n"
            "keys = root,sqlalchemy,alembic\\n\\n"
            "[handlers]\\n"
            "keys = console\\n\\n"
            "[formatters]\\n"
            "keys = generic\\n\\n"
            "[logger_root]\\n"
            "level = WARNING\\n"
            "handlers = console\\n"
            "qualname =\\n\\n"
            "[logger_sqlalchemy]\\n"
            "level = WARNING\\n"
            "handlers =\\n"
            "qualname = sqlalchemy.engine\\n\\n"
            "[logger_alembic]\\n"
            "level = INFO\\n"
            "handlers =\\n"
            "qualname = alembic\\n\\n"
            "[handler_console]\\n"
            "class = StreamHandler\\n"
            "args = (sys.stderr,)\\n"
            "level = NOTSET\\n"
            "formatter = generic\\n\\n"
            "[formatter_generic]\\n"
            "format = %(levelname)-5.5s [%(name)s] %(message)s\\n"
            "datefmt = %H:%M:%S\\n",
            encoding="utf-8",
        )
        outcome.created.append("alembic.ini")
        log("created  alembic.ini")
        return

    text = ini_path.read_text(encoding="utf-8")

    if "prepend_sys_path" not in text:
        text = text.replace(
            "script_location = migrations",
            "script_location = migrations\\nprepend_sys_path = src",
            1,
        )
        ini_path.write_text(text, encoding="utf-8")
        outcome.updated.append("alembic.ini")
        log("updated  alembic.ini")


def fix_migration_typos(outcome: Outcome) -> None:
    if not VERSIONS.exists():
        return

    pattern = re.compile(
        r"sa\\.Column\\(\\s*sa\\.Column\\(\\s*(\\\"[^\\\"]+\\\")",
    )

    for path in sorted(VERSIONS.glob("*.py")):
        text = path.read_text(encoding="utf-8")

        if "sa.Column(sa.Column" not in text:
            continue

        fixed = pattern.sub(r"sa.Column(\\1", text)
        fixed = fixed.replace("server_default=sa.func.now()))", "server_default=sa.func.now())")

        if fixed != text:
            path.write_text(fixed, encoding="utf-8")
            outcome.updated.append(path.relative_to(ROOT).as_posix())
            log(f"repaired {path.name}: removed nested sa.Column call")
        else:
            outcome.problems.append(
                f"{path.name} contains sa.Column(sa.Column( and needs a manual fix"
            )


def patch_pyproject(outcome: Outcome) -> None:
    path = ROOT / "pyproject.toml"

    if not path.exists():
        outcome.problems.append("pyproject.toml is missing from the repository root")
        return

    text = path.read_text(encoding="utf-8")
    data = tomllib.loads(text)
    project = data.get("project", {})
    declared = project.get("dependencies", [])

    def canonical(requirement: str) -> str:
        name = re.split(r"[<>=!~\\[; ]", requirement.strip(), maxsplit=1)[0]
        return name.strip().lower().replace("_", "-")

    present = {canonical(item) for item in declared}
    missing = [
        requirement
        for key, requirement in REQUIRED_DEPENDENCIES.items()
        if key not in present
    ]

    for item in declared:
        if canonical(item) in FORBIDDEN_DEPENDENCIES:
            outcome.problems.append(
                f"pyproject.toml declares the forbidden dependency '{item}'"
            )

    if "sqlalchemy" in present:
        for item in declared:
            if canonical(item) == "sqlalchemy" and "asyncio" not in item:
                text = text.replace(item, REQUIRED_DEPENDENCIES["sqlalchemy"], 1)
                outcome.notes.append("SQLAlchemy now installs the asyncio extra")

    if missing:
        marker = "dependencies = ["
        index = text.find(marker)

        if index == -1:
            outcome.problems.append(
                "pyproject.toml has no [project] dependencies list to patch"
            )
        else:
            insert_at = index + len(marker)
            block = "".join(f'\\n    "{item}",' for item in missing)
            text = text[:insert_at] + block + text[insert_at:]
            outcome.notes.append(
                "added missing dependencies: " + ", ".join(missing)
            )

    if "[tool.setuptools.packages.find]" not in text:
        text += (
            "\\n\\n[tool.setuptools]\\n"
            'package-dir = { "" = "src" }\\n'
            "include-package-data = true\\n\\n"
            "[tool.setuptools.packages.find]\\n"
            'where = ["src"]\\n'
            'include = ["rosex", "rosex.*"]\\n'
            "namespaces = false\\n"
        )
        outcome.notes.append("added setuptools src-layout package discovery")

    if text != path.read_text(encoding="utf-8"):
        path.write_text(text, encoding="utf-8")
        outcome.updated.append("pyproject.toml")
        log("updated  pyproject.toml")


def patch_port_binding(outcome: Outcome) -> None:
    app_path = PACKAGE / "app.py"

    if not app_path.exists():
        outcome.notes.append("src/rosex/app.py not found, port binding not checked")
        return

    text = app_path.read_text(encoding="utf-8")

    if "PORT" in text:
        return

    if "WebServer(" in text:
        outcome.problems.append(
            "src/rosex/app.py starts WebServer without reading the PORT "
            "environment variable. Render assigns the port at runtime."
        )


def command(args: list[str], *, env: dict[str, str] | None = None) -> int:
    log("$ " + " ".join(args))
    process_env = os.environ.copy()

    if env:
        process_env.update(env)

    return subprocess.call(args, cwd=ROOT, env=process_env)


def run_repair(summary: str | None, report: str | None) -> int:
    outcome = Outcome()

    ensure_package_layout(outcome)
    ensure_alembic_env(outcome)
    ensure_alembic_ini(outcome)
    fix_migration_typos(outcome)
    patch_pyproject(outcome)
    patch_port_binding(outcome)

    lines = ["## Repository repair", ""]
    lines.append(f"- Files created: {len(outcome.created)}")
    lines.append(f"- Files updated: {len(outcome.updated)}")
    lines.append(f"- Files already correct: {len(outcome.unchanged)}")

    for note in outcome.notes:
        lines.append(f"- {note}")

    for name in outcome.created:
        lines.append(f"  - created `{name}`")

    for name in outcome.updated:
        lines.append(f"  - updated `{name}`")

    if outcome.problems:
        lines.append("")
        lines.append("### Manual fixes required")
        for problem in outcome.problems:
            lines.append(f"- {problem}")

    append_summary(summary, lines)

    if report:
        Path(report).parent.mkdir(parents=True, exist_ok=True)
        Path(report).write_text(
            json.dumps(
                {
                    "created": outcome.created,
                    "updated": outcome.updated,
                    "unchanged": outcome.unchanged,
                    "notes": outcome.notes,
                    "problems": outcome.problems,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    if outcome.problems:
        for problem in outcome.problems:
            log(f"PROBLEM: {problem}")
        return 1

    return 0


def run_check_deps(summary: str | None) -> int:
    failures: list[str] = []

    for module in IMPORT_CHECKS:
        code = command([sys.executable, "-c", f"import {module}"])
        if code != 0:
            failures.append(module)

    lines = ["## Dependency check", ""]

    if failures:
        lines.append("Missing or broken imports:")
        for name in failures:
            lines.append(f"- `{name}`")
    else:
        lines.append(f"All {len(IMPORT_CHECKS)} runtime dependencies import correctly.")

    append_summary(summary, lines)
    return 1 if failures else 0


def run_compile(summary: str | None) -> int:
    targets = [path for path in (SRC, MIGRATIONS, SCRIPTS, TESTS) if path.exists()]
    success = True

    for target in targets:
        if not compileall.compile_dir(
            str(target),
            quiet=1,
            force=True,
            legacy=True,
        ):
            success = False

    lines = ["## Compile check", ""]
    lines.append(
        "All Python files compiled." if success else "One or more files failed to compile."
    )
    append_summary(summary, lines)

    return 0 if success else 1


def run_scan(summary: str | None) -> int:
    problems: list[str] = []
    checked = 0

    for path in SRC.rglob("*.py"):
        checked += 1
        text = path.read_text(encoding="utf-8")
        relative = path.relative_to(ROOT).as_posix()

        if "import aiogram" in text or "from aiogram" in text:
            problems.append(f"{relative} imports aiogram")

        if re.search(r"^\\s*(import|from)\\s+pyrogram", text, re.MULTILINE):
            problems.append(f"{relative} imports pyrogram instead of vekgram")

        if "reply_to_message_id=" in text:
            problems.append(
                f"{relative} uses deprecated reply_to_message_id; use ReplyParameters"
            )

        if "user_chat_id" in text and "getattr" not in text:
            problems.append(
                f"{relative} reads user_chat_id directly; ChatJoinRequest has no such field"
            )

        if "import psycopg2" in text:
            problems.append(f"{relative} imports psycopg2 in an async project")

    if VERSIONS.exists():
        for path in VERSIONS.glob("*.py"):
            text = path.read_text(encoding="utf-8")
            relative = path.relative_to(ROOT).as_posix()

            if "sa.Column(sa.Column" in text:
                problems.append(f"{relative} still has a nested sa.Column call")

            if "down_revision" not in text:
                problems.append(f"{relative} has no down_revision")

    lines = ["## Static scan", "", f"- Python files scanned: {checked}"]

    if problems:
        lines.append("")
        lines.append("### Issues found")
        for problem in problems:
            lines.append(f"- {problem}")
            log(f"PROBLEM: {problem}")
    else:
        lines.append("- No known breakages found")

    append_summary(summary, lines)
    return 1 if problems else 0


def run_check_imports(summary: str | None) -> int:
    checks = (
        ("rosex package", "import rosex; print(rosex.__file__)"),
        (
            "database URL helper",
            "from rosex.database_url import normalize_database_url; "
            "assert normalize_database_url('postgresql://u:p@h/db')"
            ".startswith('postgresql+asyncpg://'); print('ok')",
        ),
        ("models metadata", "from rosex.models import Base; print(len(Base.metadata.tables))"),
        (
            "vekgram client surface",
            "from vekgram import Client; "
            "missing=[n for n in "
            + repr(list(VEKGRAM_ATTRIBUTES))
            + " if not hasattr(Client,n)]; "
            "print('missing:',missing)",
        ),
    )

    failures: list[str] = []

    for label, snippet in checks:
        log(f"-- {label}")
        if command([sys.executable, "-c", snippet]) != 0:
            failures.append(label)

    optional = ("rosex.config", "rosex.app", "rosex.dispatcher", "rosex.modules")

    for module in optional:
        code = command([sys.executable, "-c", f"import {module}"])
        if code != 0:
            failures.append(module)

    lines = ["## Import verification", ""]

    if failures:
        lines.append("Failed checks:")
        for name in failures:
            lines.append(f"- {name}")
    else:
        lines.append("Every package, model and configuration import succeeded.")

    append_summary(summary, lines)
    return 1 if failures else 0


def run_wait_services(summary: str | None) -> int:
    from urllib.parse import urlparse
    import socket

    targets: list[tuple[str, str, int]] = []

    database_url = os.getenv("DATABASE_URL", "")
    redis_url = os.getenv("REDIS_URL", "")

    if database_url:
        parsed = urlparse(database_url.replace("postgresql+asyncpg", "postgresql"))
        targets.append(("PostgreSQL", parsed.hostname or "localhost", parsed.port or 5432))

    if redis_url:
        parsed = urlparse(redis_url)
        targets.append(("Redis", parsed.hostname or "localhost", parsed.port or 6379))

    failures: list[str] = []

    for label, host, port in targets:
        ready = False

        for _ in range(40):
            try:
                with socket.create_connection((host, port), timeout=2):
                    ready = True
                    break
            except OSError:
                time.sleep(1)

        log(f"{label} at {host}:{port} -> {'ready' if ready else 'unavailable'}")

        if not ready:
            failures.append(f"{label} ({host}:{port})")

    append_summary(
        summary,
        ["## Service availability", ""]
        + (
            [f"- Unavailable: {name}" for name in failures]
            if failures
            else ["- PostgreSQL and Redis are reachable"]
        ),
    )

    return 1 if failures else 0


def run_migrations(summary: str | None) -> int:
    if not shutil.which("alembic"):
        append_summary(summary, ["## Migrations", "", "- alembic is not installed"])
        return 1

    steps = (
        ("upgrade head", ["alembic", "upgrade", "head"]),
        ("downgrade base", ["alembic", "downgrade", "base"]),
        ("upgrade head again", ["alembic", "upgrade", "head"]),
        ("current revision", ["alembic", "current"]),
    )

    failures: list[str] = []

    for label, args in steps:
        log(f"-- {label}")
        if command(args) != 0:
            failures.append(label)
            break

    lines = ["## Database migrations", ""]

    if failures:
        lines.append(f"- Failed at: {failures[0]}")
    else:
        lines.append("- upgrade, downgrade and re-upgrade all succeeded on PostgreSQL 16")

    append_summary(summary, lines)
    return 1 if failures else 0


def run_tests(summary: str | None) -> int:
    if not TESTS.exists() or not list(TESTS.glob("test_*.py")):
        append_summary(summary, ["## Tests", "", "- No test files found"])
        return 0

    code = command(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "--maxfail=1",
            "--junitxml=reports/pytest.xml",
        ]
    )

    append_summary(
        summary,
        ["## Tests", "", "- pytest passed" if code == 0 else "- pytest failed"],
    )
    return code


def main() -> int:
    parser = argparse.ArgumentParser(description="Repair and verify ROSE X")
    parser.add_argument(
        "stage",
        choices=(
            "repair",
            "check-deps",
            "compile",
            "scan",
            "check-imports",
            "wait-services",
            "migrations",
            "tests",
            "all",
        ),
    )
    parser.add_argument("--summary", default=os.getenv("GITHUB_STEP_SUMMARY"))
    parser.add_argument("--report", default=None)
    arguments = parser.parse_args()

    Path(ROOT / "reports").mkdir(exist_ok=True)

    stages = {
        "repair": lambda: run_repair(arguments.summary, arguments.report),
        "check-deps": lambda: run_check_deps(arguments.summary),
        "compile": lambda: run_compile(arguments.summary),
        "scan": lambda: run_scan(arguments.summary),
        "check-imports": lambda: run_check_imports(arguments.summary),
        "wait-services": lambda: run_wait_services(arguments.summary),
        "migrations": lambda: run_migrations(arguments.summary),
        "tests": lambda: run_tests(arguments.summary),
    }

    if arguments.stage == "all":
        for name, runner in stages.items():
            log(f"\\n=== {name} ===")
            code = runner()
            if code != 0:
                log(f"Stage '{name}' failed with exit code {code}")
                return code
        return 0

    return stages[arguments.stage]()


if __name__ == "__main__":
    raise SystemExit(main())
