# ROSE X Milestone 1 Source Repository

## Delivery status

This milestone implements a tested, executable foundation rather than pretending that every MissRose module is already complete.

### Implemented in this milestone

- Python 3.12 project
- Vekgram 4.1.0
- PostgreSQL persistence
- Redis connectivity and readiness checks
- Alembic migration
- `/`, `!` and `.` prefixes enabled simultaneously
- Per-group prefix storage
- `/command@BotUsername` parsing
- Command aliases
- Reply targeting
- Username targeting
- Numeric Telegram user ID targeting
- MissRose-style time parsing
- Telegram administrator permission checks
- Bot permission checks
- Target hierarchy protection
- `id`
- `info`
- `rules`
- `setrules`
- `privaterules`
- `ban`
- `tban`
- `dban`
- `sban`
- `unban`
- `mute`
- `tmute`
- `dmute`
- `smute`
- `unmute`
- `kick`
- `dkick`
- `skick`
- Persistent moderation audit records
- Unit tests for parser, durations, registry and targeting
- Docker Compose deployment
- Health checks
- Structured application logging

### Explicitly not claimed as complete

The remaining MissRose modules, including warnings, greetings, CAPTCHA, antiflood, antiraid, locks, blocklists, federations, filters, notes, connections, topics, cleaning, logging, import/export and privacy, are not exposed in this milestone.

---

# Repository structure

```text
rose-x/
├── .env.example
├── .gitignore
├── Dockerfile
├── README.md
├── alembic.ini
├── compose.yaml
├── pyproject.toml
├── migrations/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
│       └── 0001_initial.py
├── src/
│   └── rosex/
│       ├── __init__.py
│       ├── __main__.py
│       ├── app.py
│       ├── config.py
│       ├── database.py
│       ├── dispatcher.py
│       ├── models.py
│       ├── repositories.py
│       ├── telegram/
│       │   ├── __init__.py
│       │   ├── context.py
│       │   ├── durations.py
│       │   ├── parser.py
│       │   ├── permissions.py
│       │   ├── registry.py
│       │   └── targets.py
│       └── modules/
│           ├── __init__.py
│           ├── information.py
│           ├── restrictions.py
│           └── rules.py
└── tests/
    ├── conftest.py
    ├── test_durations.py
    ├── test_parser.py
    ├── test_registry.py
    └── test_targets.py
```

# Project files

## `pyproject.toml`

```toml
[build-system]
requires = ["hatchling>=1.27,<2"]
build-backend = "hatchling.build"

[project]
name = "rose-x"
version = "0.1.0"
description = "ROSE X: a modern MissRose-style Telegram group management bot"
readme = "README.md"
requires-python = ">=3.12,<3.14"
license = { text = "Proprietary" }
authors = [
    { name = "ROSE X" }
]
dependencies = [
    "vekgram==4.1.0",
    "SQLAlchemy[asyncio]>=2.0.44,<2.1",
    "asyncpg>=0.30,<1",
    "alembic>=1.17,<2",
    "redis>=7.1,<8",
    "pydantic>=2.12,<3",
    "pydantic-settings>=2.12,<3",
    "structlog>=25.5,<26"
]

[project.optional-dependencies]
test = [
    "aiosqlite>=0.21,<1",
    "pytest>=9.0,<10",
    "pytest-asyncio>=1.3,<2",
    "pytest-cov>=7.0,<8"
]
dev = [
    "rose-x[test]",
    "mypy>=1.19,<2",
    "ruff>=0.14,<1"
]

[project.scripts]
rose-x = "rosex.__main__:run"

[tool.hatch.build.targets.wheel]
packages = ["src/rosex"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
addopts = "-q --strict-markers --disable-warnings"

[tool.coverage.run]
branch = true
source = ["rosex"]

[tool.coverage.report]
show_missing = true
fail_under = 80

[tool.ruff]
target-version = "py312"
line-length = 100
src = ["src", "tests"]

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B", "SIM", "ASYNC", "RUF"]
ignore = ["B008"]

[tool.mypy]
python_version = "3.12"
strict = true
packages = ["rosex"]
```

## `.env.example`

```dotenv
ROSEX_TELEGRAM_API_ID=123456
ROSEX_TELEGRAM_API_HASH=0123456789abcdef0123456789abcdef
ROSEX_TELEGRAM_BOT_TOKEN=1234567890:replace_with_bot_token

ROSEX_SESSION_NAME=rose_x
ROSEX_SESSION_DIRECTORY=/data

ROSEX_DATABASE_URL=postgresql+asyncpg://rosex:change-me@postgres:5432/rosex
ROSEX_REDIS_URL=redis://redis:6379/0

ROSEX_LOG_LEVEL=INFO
ROSEX_BOT_OWNER_IDS=[]
ROSEX_DEFAULT_PREFIXES=["/","!","."]
ROSEX_ADMIN_CACHE_SECONDS=30
```

## `.gitignore`

```gitignore
.env
.venv/
venv/
__pycache__/
*.py[cod]
*.session
*.session-journal
.pytest_cache/
.mypy_cache/
.ruff_cache/
.coverage
htmlcov/
dist/
build/
*.egg-info/
data/
.idea/
.vscode/
```

## `Dockerfile`

```dockerfile
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1

RUN useradd --create-home --uid 10001 rosex

WORKDIR /app

COPY pyproject.toml README.md alembic.ini ./
COPY migrations ./migrations
COPY src ./src

RUN pip install --upgrade pip \
    && pip install .

RUN mkdir -p /data \
    && chown -R rosex:rosex /app /data

USER rosex

CMD ["sh", "-c", "alembic upgrade head && rose-x"]
```

## `compose.yaml`

```yaml
services:
  bot:
    build:
      context: .
    env_file:
      - .env
    restart: unless-stopped
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
    volumes:
      - bot_sessions:/data
    networks:
      - rosex

  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: rosex
      POSTGRES_USER: rosex
      POSTGRES_PASSWORD: change-me
    restart: unless-stopped
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U rosex -d rosex"]
      interval: 5s
      timeout: 5s
      retries: 12
    networks:
      - rosex

  redis:
    image: redis:7-alpine
    command:
      - redis-server
      - --appendonly
      - "yes"
      - --save
      - "60"
      - "1000"
    restart: unless-stopped
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 12
    networks:
      - rosex

volumes:
  bot_sessions:
  postgres_data:
  redis_data:

networks:
  rosex:
    driver: bridge
```

## `README.md`

```markdown
# ROSE X

ROSE X is an asynchronous Telegram group-management bot built with Vekgram.

This repository contains Milestone 1:

- Three simultaneous command prefixes: `/`, `!` and `.`
- Per-group prefix persistence
- Reply, username and numeric user ID targeting
- Telegram administrator permission checks
- Rules and privacy-delivery settings
- User and chat information
- Bans, temporary bans, mutes, temporary mutes and kicks
- Delete-plus-action and silent-action variants
- PostgreSQL audit records
- Redis readiness integration
- Alembic migrations
- Docker deployment
- Automated parser and target tests

The repository does not yet claim complete MissRose command coverage.

## Requirements

- Python 3.12
- PostgreSQL 16
- Redis 7
- Telegram API ID and API hash
- Telegram bot token

Vekgram is an MTProto framework. The API ID and API hash are required in addition to the bot token.

## Docker installation

1. Copy the environment file:

   `cp .env.example .env`

2. Replace all Telegram credentials and database passwords.

3. Keep `ROSEX_DATABASE_URL` consistent with the PostgreSQL password in `compose.yaml`.

4. Build and start:

   `docker compose up --build -d`

5. View logs:

   `docker compose logs -f bot`

## Local installation

Create and activate a Python 3.12 virtual environment, then install:

`pip install -e ".[test]"`

Configure the environment and run migrations:

`alembic upgrade head`

Start ROSE X:

`rose-x`

## Tests

Run:

`pytest --cov=rosex --cov-report=term-missing`

## Bot permissions

For all Milestone 1 features, give ROSE X these administrator rights:

- Delete messages
- Ban users
- Invite users

Configuration commands such as `setrules` and `privaterules` require the invoking administrator to have Telegram's Change Group Info right.

Restriction commands require the invoking administrator and ROSE X to have Ban Users rights.

## Supported commands

Every listed command works with `/`, `!` and `.`.

### Information

- `id`
- `id @username`
- `id 123456789`
- `id` as a reply
- `info`
- `info @username`
- `info 123456789`
- `info` as a reply

### Rules

- `rules`
- `setrules <text>`
- `setrules` as a reply to a text message
- `privaterules on`
- `privaterules off`

Boolean values also accept `yes`, `no`, `true` and `false`.

### Restrictions

- `ban`
- `tban`
- `dban`
- `sban`
- `unban`
- `mute`
- `tmute`
- `dmute`
- `smute`
- `unmute`
- `kick`
- `dkick`
- `skick`

Examples:

- `/ban @username repeated spam`
- `!tban 123456789 3d repeated spam`
- `.mute` as a reply
- `/tmute` as a reply using `2h disruptive behaviour`
- `/dban spam` as a reply
- `/sban @username raid account`

Durations support `m`, `h`, `d` and `w`.
```

# Database and migration files

## `alembic.ini`

```ini
[alembic]
script_location = migrations
prepend_sys_path = src

[loggers]
keys = root,sqlalchemy,alembic

[handlers]
keys = console

[formatters]
keys = generic

[logger_root]
level = WARN
handlers = console
qualname =

[logger_sqlalchemy]
level = WARN
handlers =
qualname = sqlalchemy.engine

[logger_alembic]
level = INFO
handlers =
qualname = alembic

[handler_console]
class = StreamHandler
args = (sys.stderr,)
level = NOTSET
formatter = generic

[formatter_generic]
format = %(levelname)-5.5s [%(name)s] %(message)s
datefmt = %H:%M:%S
```

## `migrations/env.py`

```python
from __future__ import annotations

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import async_engine_from_config

from rosex.config import get_settings
from rosex.models import Base

config = context.config

if config.config_file_name:
    fileConfig(config.config_file_name)

settings = get_settings()
config.set_main_option("sqlalchemy.url", settings.database_url)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=settings.database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: object) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    configuration = config.get_section(config.config_ini_section) or {}
    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
```

## `migrations/script.py.mako`

```mako
"""${message}

Revision ID: ${up_revision}
Revises: ${down_revision | comma,n}
Create Date: ${create_date}
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
${imports if imports else ""}

revision: str = ${repr(up_revision)}
down_revision: Union[str, Sequence[str], None] = ${repr(down_revision)}
branch_labels: Union[str, Sequence[str], None] = ${repr(branch_labels)}
depends_on: Union[str, Sequence[str], None] = ${repr(depends_on)}


def upgrade() -> None:
    ${upgrades if upgrades else "pass"}


def downgrade() -> None:
    ${downgrades if downgrades else "pass"}
```

## `migrations/versions/0001_initial.py`

```python
"""Create Milestone 1 tables.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "chat_settings",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=True),
        sa.Column(
            "prefixes",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("""'["/", "!", "."]'::json"""),
        ),
        sa.Column("rules_text", sa.Text(), nullable=True),
        sa.Column(
            "private_rules",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id"),
    )

    op.create_table(
        "observed_users",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("username", sa.String(length=64), nullable=True),
        sa.Column("first_name", sa.String(length=255), nullable=False),
        sa.Column("last_name", sa.String(length=255), nullable=True),
        sa.Column("is_bot", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("user_id"),
    )
    op.create_index(
        "ix_observed_users_username",
        "observed_users",
        ["username"],
        unique=False,
    )

    op.create_table(
        "moderation_actions",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("actor_id", sa.BigInteger(), nullable=False),
        sa.Column("target_id", sa.BigInteger(), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source_message_id", sa.BigInteger(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_moderation_actions_chat_created",
        "moderation_actions",
        ["chat_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_moderation_actions_target",
        "moderation_actions",
        ["target_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_moderation_actions_target",
        table_name="moderation_actions",
    )
    op.drop_index(
        "ix_moderation_actions_chat_created",
        table_name="moderation_actions",
    )
    op.drop_table("moderation_actions")

    op.drop_index(
        "ix_observed_users_username",
        table_name="observed_users",
    )
    op.drop_table("observed_users")
    op.drop_table("chat_settings")
```

# Application files

## `src/rosex/__init__.py`

```python
"""ROSE X Telegram group-management bot."""

__version__ = "0.1.0"
```

## `src/rosex/__main__.py`

```python
from __future__ import annotations

import asyncio

from rosex.app import main


def run() -> None:
    asyncio.run(main())


if __name__ == "__main__":
    run()
```

## `src/rosex/config.py`

```python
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
    admin_cache_seconds: int = Field(default=30, ge=5, le=300)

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
```

## `src/rosex/database.py`

```python
from __future__ import annotations

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)


class Database:
    def __init__(self, database_url: str) -> None:
        self.engine: AsyncEngine = create_async_engine(
            database_url,
            pool_pre_ping=True,
            pool_recycle=1800,
        )
        self.session_factory = async_sessionmaker(
            self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

    async def session(self) -> AsyncIterator[AsyncSession]:
        async with self.session_factory() as session:
            yield session

    async def dispose(self) -> None:
        await self.engine.dispose()
```

## `src/rosex/models.py`

```python
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Index,
    JSON,
    String,
    Text,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class ChatSettings(Base):
    __tablename__ = "chat_settings"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    title: Mapped[str | None] = mapped_column(String(255))
    prefixes: Mapped[list[str]] = mapped_column(
        JSON,
        default=lambda: ["/", "!", "."],
        nullable=False,
    )
    rules_text: Mapped[str | None] = mapped_column(Text)
    private_rules: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    def as_dict(self) -> dict[str, Any]:
        return {
            "chat_id": self.chat_id,
            "title": self.title,
            "prefixes": list(self.prefixes),
            "rules_text": self.rules_text,
            "private_rules": self.private_rules,
        }


class ObservedUser(Base):
    __tablename__ = "observed_users"

    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    username: Mapped[str | None] = mapped_column(
        String(64),
        index=True,
    )
    first_name: Mapped[str] = mapped_column(String(255))
    last_name: Mapped[str | None] = mapped_column(String(255))
    is_bot: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class ModerationAction(Base):
    __tablename__ = "moderation_actions"
    __table_args__ = (
        Index(
            "ix_moderation_actions_chat_created",
            "chat_id",
            "created_at",
        ),
        Index(
            "ix_moderation_actions_target",
            "target_id",
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )
    chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    actor_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    target_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
    )
    source_message_id: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
```

## `src/rosex/repositories.py`

```python
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from rosex.models import ChatSettings, ModerationAction, ObservedUser


class ChatSettingsRepository:
    def __init__(
        self,
        session: AsyncSession,
        default_prefixes: tuple[str, ...],
    ) -> None:
        self.session = session
        self.default_prefixes = default_prefixes

    async def get_or_create(
        self,
        chat_id: int,
        title: str | None = None,
    ) -> ChatSettings:
        settings = await self.session.get(ChatSettings, chat_id)

        if settings is None:
            settings = ChatSettings(
                chat_id=chat_id,
                title=title,
                prefixes=list(self.default_prefixes),
            )
            self.session.add(settings)
            await self.session.flush()
        elif title and settings.title != title:
            settings.title = title

        return settings

    async def get_prefixes(self, chat_id: int) -> tuple[str, ...]:
        settings = await self.session.get(ChatSettings, chat_id)
        if settings is None:
            return self.default_prefixes
        return tuple(settings.prefixes)

    async def set_prefixes(
        self,
        chat_id: int,
        prefixes: tuple[str, ...],
    ) -> ChatSettings:
        settings = await self.get_or_create(chat_id)
        settings.prefixes = list(prefixes)
        await self.session.flush()
        return settings


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def observe(self, user: Any) -> None:
        if user is None:
            return

        record = await self.session.get(ObservedUser, user.id)

        if record is None:
            record = ObservedUser(
                user_id=user.id,
                username=getattr(user, "username", None),
                first_name=getattr(user, "first_name", "") or "Unknown",
                last_name=getattr(user, "last_name", None),
                is_bot=bool(getattr(user, "is_bot", False)),
            )
            self.session.add(record)
            return

        record.username = getattr(user, "username", None)
        record.first_name = getattr(user, "first_name", "") or "Unknown"
        record.last_name = getattr(user, "last_name", None)
        record.is_bot = bool(getattr(user, "is_bot", False))
        record.last_seen_at = datetime.now(timezone.utc)

    async def find_by_username(
        self,
        username: str,
    ) -> ObservedUser | None:
        normalised = username.removeprefix("@").lower()
        result = await self.session.execute(
            select(ObservedUser).where(
                ObservedUser.username.ilike(normalised)
            )
        )
        return result.scalar_one_or_none()


class ModerationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def record(
        self,
        *,
        chat_id: int,
        actor_id: int,
        target_id: int,
        action: str,
        reason: str | None,
        expires_at: datetime | None,
        source_message_id: int | None,
    ) -> ModerationAction:
        entry = ModerationAction(
            chat_id=chat_id,
            actor_id=actor_id,
            target_id=target_id,
            action=action,
            reason=reason,
            expires_at=expires_at,
            source_message_id=source_message_id,
        )
        self.session.add(entry)
        await self.session.flush()
        return entry
```

# Telegram command framework

## `src/rosex/telegram/__init__.py`

```python
"""ROSE X command parsing and Telegram integration."""
```

## `src/rosex/telegram/parser.py`

```python
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ParsedCommand:
    prefix: str
    name: str
    arguments: str
    addressed_username: str | None

    @property
    def tokens(self) -> tuple[str, ...]:
        if not self.arguments:
            return ()
        return tuple(self.arguments.split())


def parse_command(
    text: str | None,
    prefixes: tuple[str, ...],
    bot_username: str | None,
) -> ParsedCommand | None:
    if not text:
        return None

    prefix = next(
        (
            candidate
            for candidate in sorted(prefixes, key=len, reverse=True)
            if text.startswith(candidate)
        ),
        None,
    )

    if prefix is None:
        return None

    body = text[len(prefix):].lstrip()
    if not body:
        return None

    command_token, separator, arguments = body.partition(" ")
    command_token = command_token.strip()

    if not command_token:
        return None

    raw_name, username_separator, addressed_username = command_token.partition("@")
    name = raw_name.casefold()

    if not name or not all(character.isalnum() or character == "_" for character in name):
        return None

    addressed = addressed_username.casefold() if username_separator else None

    if addressed:
        if not bot_username:
            return None
        if addressed != bot_username.removeprefix("@").casefold():
            return None

    return ParsedCommand(
        prefix=prefix,
        name=name,
        arguments=arguments.strip() if separator else "",
        addressed_username=addressed,
    )
```

## `src/rosex/telegram/durations.py`

```python
from __future__ import annotations

import re
from datetime import timedelta

_DURATION_PATTERN = re.compile(r"^(?P<amount>[1-9][0-9]*)(?P<unit>[mhdw])$", re.I)
_MULTIPLIERS = {
    "m": timedelta(minutes=1),
    "h": timedelta(hours=1),
    "d": timedelta(days=1),
    "w": timedelta(weeks=1),
}
_MAXIMUM_DURATION = timedelta(days=365)


class DurationError(ValueError):
    pass


def parse_duration(value: str) -> timedelta:
    match = _DURATION_PATTERN.fullmatch(value.strip())

    if match is None:
        raise DurationError(
            "Use a duration such as 30m, 2h, 3d or 1w."
        )

    amount = int(match.group("amount"))
    unit = match.group("unit").lower()
    duration = _MULTIPLIERS[unit] * amount

    if duration < timedelta(minutes=1):
        raise DurationError("The minimum duration is one minute.")

    if duration > _MAXIMUM_DURATION:
        raise DurationError("The maximum temporary restriction is 365 days.")

    return duration
```

## `src/rosex/telegram/registry.py`

```python
from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from rosex.telegram.context import CommandContext

CommandHandler = Callable[["CommandContext"], Awaitable[None]]


class AdminRight(StrEnum):
    NONE = "none"
    CHANGE_INFO = "change_info"
    DELETE_MESSAGES = "delete_messages"
    RESTRICT_MEMBERS = "restrict_members"
    PROMOTE_MEMBERS = "promote_members"
    PIN_MESSAGES = "pin_messages"
    MANAGE_TOPICS = "manage_topics"
    OWNER = "owner"


@dataclass(frozen=True, slots=True)
class CommandSpec:
    name: str
    handler: CommandHandler
    aliases: tuple[str, ...] = ()
    required_right: AdminRight = AdminRight.NONE
    group_only: bool = False
    private_only: bool = False
    disableable: bool = False
    summary: str = ""
    source: str = ""


class CommandRegistry:
    def __init__(self) -> None:
        self._commands: dict[str, CommandSpec] = {}

    def register(self, spec: CommandSpec) -> None:
        keys = (spec.name, *spec.aliases)

        for key in keys:
            normalised = key.casefold()
            if normalised in self._commands:
                raise ValueError(f"Command or alias already registered: {key}")

        for key in keys:
            self._commands[key.casefold()] = spec

    def resolve(self, name: str) -> CommandSpec | None:
        return self._commands.get(name.casefold())

    def canonical_commands(self) -> tuple[CommandSpec, ...]:
        unique = {spec.name: spec for spec in self._commands.values()}
        return tuple(unique[name] for name in sorted(unique))

    def command(
        self,
        name: str,
        *,
        aliases: tuple[str, ...] = (),
        required_right: AdminRight = AdminRight.NONE,
        group_only: bool = False,
        private_only: bool = False,
        disableable: bool = False,
        summary: str = "",
        source: str = "",
    ) -> Callable[[CommandHandler], CommandHandler]:
        def decorator(handler: CommandHandler) -> CommandHandler:
            self.register(
                CommandSpec(
                    name=name,
                    aliases=aliases,
                    handler=handler,
                    required_right=required_right,
                    group_only=group_only,
                    private_only=private_only,
                    disableable=disableable,
                    summary=summary,
                    source=source,
                )
            )
            return handler

        return decorator
```

## `src/rosex/telegram/context.py`

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from rosex.config import Settings
from rosex.repositories import (
    ChatSettingsRepository,
    ModerationRepository,
    UserRepository,
)
from rosex.telegram.parser import ParsedCommand
from rosex.telegram.registry import CommandSpec


@dataclass(slots=True)
class CommandContext:
    client: Any
    message: Any
    parsed: ParsedCommand
    spec: CommandSpec
    session: AsyncSession
    settings: Settings
    bot_user: Any

    @property
    def chat(self) -> Any:
        return self.message.chat

    @property
    def actor(self) -> Any:
        return self.message.from_user

    @property
    def is_private(self) -> bool:
        chat_type = str(getattr(self.chat, "type", "")).lower()
        return "private" in chat_type

    @property
    def is_group(self) -> bool:
        chat_type = str(getattr(self.chat, "type", "")).lower()
        return "group" in chat_type

    @property
    def chat_repository(self) -> ChatSettingsRepository:
        return ChatSettingsRepository(
            self.session,
            self.settings.default_prefixes,
        )

    @property
    def user_repository(self) -> UserRepository:
        return UserRepository(self.session)

    @property
    def moderation_repository(self) -> ModerationRepository:
        return ModerationRepository(self.session)

    async def reply(self, text: str, **kwargs: Any) -> Any:
        return await self.message.reply(text, **kwargs)

    async def delete_command(self) -> None:
        try:
            await self.message.delete()
        except Exception:
            return
```

## `src/rosex/telegram/permissions.py`

```python
from __future__ import annotations

from typing import Any

from vekgram.enums import ChatMemberStatus

from rosex.telegram.registry import AdminRight


class PermissionDenied(RuntimeError):
    pass


_RIGHT_TO_ATTRIBUTE = {
    AdminRight.CHANGE_INFO: "can_change_info",
    AdminRight.DELETE_MESSAGES: "can_delete_messages",
    AdminRight.RESTRICT_MEMBERS: "can_restrict_members",
    AdminRight.PROMOTE_MEMBERS: "can_promote_members",
    AdminRight.PIN_MESSAGES: "can_pin_messages",
    AdminRight.MANAGE_TOPICS: "can_manage_topics",
}


def _status_is(status: Any, expected: ChatMemberStatus) -> bool:
    if status == expected:
        return True
    return str(status).lower().endswith(expected.name.lower())


def member_has_right(member: Any, right: AdminRight) -> bool:
    if right is AdminRight.NONE:
        return True

    status = getattr(member, "status", None)

    if _status_is(status, ChatMemberStatus.OWNER):
        return True

    if right is AdminRight.OWNER:
        return False

    if not _status_is(status, ChatMemberStatus.ADMINISTRATOR):
        return False

    privileges = getattr(member, "privileges", None)
    attribute = _RIGHT_TO_ATTRIBUTE.get(right)

    if privileges is None or attribute is None:
        return False

    return bool(getattr(privileges, attribute, False))


async def require_command_permission(context: Any) -> None:
    right = context.spec.required_right

    if right is AdminRight.NONE:
        return

    if context.actor is None:
        raise PermissionDenied(
            "This command cannot be used through an anonymous sender."
        )

    actor_member = await context.client.get_chat_member(
        context.chat.id,
        context.actor.id,
    )

    if not member_has_right(actor_member, right):
        raise PermissionDenied(
            f"You need the Telegram {right.value.replace('_', ' ')} "
            "permission to use this command."
        )

    bot_member = await context.client.get_chat_member(
        context.chat.id,
        context.bot_user.id,
    )

    if not member_has_right(bot_member, right):
        raise PermissionDenied(
            f"ROSE X needs the Telegram {right.value.replace('_', ' ')} "
            "permission to perform this action."
        )
```

## `src/rosex/telegram/targets.py`

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from vekgram.enums import ChatMemberStatus


class TargetError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class ResolvedTarget:
    user: Any
    remaining_arguments: str
    from_reply: bool


def _reply_user(message: Any) -> Any | None:
    replied = getattr(message, "reply_to_message", None)
    if replied is None:
        return None
    return getattr(replied, "from_user", None)


async def resolve_target(
    client: Any,
    message: Any,
    arguments: str,
    *,
    required: bool = True,
) -> ResolvedTarget | None:
    replied_user = _reply_user(message)

    if replied_user is not None:
        return ResolvedTarget(
            user=replied_user,
            remaining_arguments=arguments.strip(),
            from_reply=True,
        )

    stripped = arguments.strip()

    if not stripped:
        if required:
            raise TargetError(
                "Reply to a user or provide a username or numeric user ID."
            )
        return None

    target_token, separator, remainder = stripped.partition(" ")

    is_numeric_id = target_token.isdigit()
    is_username = target_token.startswith("@") and len(target_token) > 1

    if not is_numeric_id and not is_username:
        if required:
            raise TargetError(
                "Reply to a user or provide a username or numeric user ID."
            )
        return None

    identifier: int | str
    identifier = int(target_token) if is_numeric_id else target_token

    try:
        user = await client.get_users(identifier)
    except (ValueError, KeyError):
        raise TargetError(
            "I could not resolve that user. Use a reply, username or user ID."
        ) from None

    return ResolvedTarget(
        user=user,
        remaining_arguments=remainder.strip() if separator else "",
        from_reply=False,
    )


async def ensure_restrictable_target(
    client: Any,
    chat_id: int,
    target: Any,
    bot_user_id: int,
) -> None:
    if target.id == bot_user_id:
        raise TargetError("ROSE X cannot restrict itself.")

    if bool(getattr(target, "is_bot", False)):
        raise TargetError(
            "Use Telegram's administrator controls to remove another bot."
        )

    member = await client.get_chat_member(chat_id, target.id)
    status = getattr(member, "status", None)
    normalised_status = str(status).lower()

    if (
        status == ChatMemberStatus.OWNER
        or normalised_status.endswith("owner")
    ):
        raise TargetError("The group owner cannot be restricted.")

    if (
        status == ChatMemberStatus.ADMINISTRATOR
        or normalised_status.endswith("administrator")
    ):
        raise TargetError(
            "An administrator must be demoted before being restricted."
        )
```

# Command modules

## `src/rosex/modules/__init__.py`

```python
from rosex.modules.information import register_information_commands
from rosex.modules.restrictions import register_restriction_commands
from rosex.modules.rules import register_rule_commands
from rosex.telegram.registry import CommandRegistry


def register_all_commands(registry: CommandRegistry) -> None:
    register_information_commands(registry)
    register_rule_commands(registry)
    register_restriction_commands(registry)
```

## `src/rosex/modules/information.py`

```python
from __future__ import annotations

from typing import Any

from rosex.telegram.registry import CommandRegistry
from rosex.telegram.targets import TargetError, resolve_target

_SOURCE = "https://missrose.org/docs/basics/info/"


def _display_name(user: Any) -> str:
    first_name = getattr(user, "first_name", "") or ""
    last_name = getattr(user, "last_name", "") or ""
    full_name = f"{first_name} {last_name}".strip()
    return full_name or "Unknown"


def register_information_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "id",
        group_only=False,
        disableable=True,
        summary="Show a user or chat ID.",
        source=_SOURCE,
    )
    async def id_command(context: Any) -> None:
        try:
            target = await resolve_target(
                context.client,
                context.message,
                context.parsed.arguments,
                required=False,
            )
        except TargetError as error:
            await context.reply(str(error))
            return

        if target is not None:
            await context.user_repository.observe(target.user)
            await context.reply(
                f"User: {_display_name(target.user)}\n"
                f"User ID: {target.user.id}"
            )
            return

        await context.reply(
            f"Chat: {getattr(context.chat, 'title', None) or 'Private chat'}\n"
            f"Chat ID: {context.chat.id}"
        )

    @registry.command(
        "info",
        group_only=False,
        disableable=True,
        summary="Show available information about a user.",
        source=_SOURCE,
    )
    async def info_command(context: Any) -> None:
        try:
            target = await resolve_target(
                context.client,
                context.message,
                context.parsed.arguments,
                required=False,
            )
        except TargetError as error:
            await context.reply(str(error))
            return

        user = target.user if target is not None else context.actor

        if user is None:
            await context.reply(
                "I could not identify the user behind this message."
            )
            return

        await context.user_repository.observe(user)

        username = getattr(user, "username", None)
        lines = [
            f"Name: {_display_name(user)}",
            f"User ID: {user.id}",
            f"Username: @{username}" if username else "Username: Not set",
            f"Bot account: {'Yes' if getattr(user, 'is_bot', False) else 'No'}",
        ]

        if context.is_group:
            try:
                member = await context.client.get_chat_member(
                    context.chat.id,
                    user.id,
                )
                lines.append(
                    f"Chat status: {str(member.status).split('.')[-1].title()}"
                )
                custom_title = getattr(member, "custom_title", None)
                if custom_title:
                    lines.append(f"Administrator title: {custom_title}")
            except Exception:
                lines.append("Chat status: Unavailable")

        await context.reply("\n".join(lines))
```

## `src/rosex/modules/rules.py`

```python
from __future__ import annotations

from typing import Any

from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/basics/rules/"
_TRUE_VALUES = {"on", "yes", "true"}
_FALSE_VALUES = {"off", "no", "false"}


def _reply_text(message: Any) -> str | None:
    replied = getattr(message, "reply_to_message", None)
    if replied is None:
        return None
    return getattr(replied, "text", None) or getattr(replied, "caption", None)


def register_rule_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "rules",
        group_only=True,
        disableable=True,
        summary="Show the group's rules.",
        source=_SOURCE,
    )
    async def rules_command(context: Any) -> None:
        settings = await context.chat_repository.get_or_create(
            context.chat.id,
            getattr(context.chat, "title", None),
        )

        if not settings.rules_text:
            await context.reply("No rules have been configured for this group.")
            return

        if settings.private_rules and context.actor is not None:
            try:
                await context.client.send_message(
                    context.actor.id,
                    f"Rules for {getattr(context.chat, 'title', 'this group')}:\n\n"
                    f"{settings.rules_text}",
                )
                await context.reply("I sent the group rules to you privately.")
                return
            except Exception:
                await context.reply(
                    "I could not message you privately. Start the bot in a private "
                    "chat, then request the rules again."
                )
                return

        await context.reply(settings.rules_text)

    @registry.command(
        "setrules",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        summary="Set the group's rules.",
        source=_SOURCE,
    )
    async def set_rules_command(context: Any) -> None:
        rules_text = (
            context.parsed.arguments.strip()
            or (_reply_text(context.message) or "").strip()
        )

        if not rules_text:
            await context.reply(
                "Provide the rules after the command or reply to a text message."
            )
            return

        if len(rules_text) > 4000:
            await context.reply(
                "The rules are too long. Keep them within 4,000 characters."
            )
            return

        settings = await context.chat_repository.get_or_create(
            context.chat.id,
            getattr(context.chat, "title", None),
        )
        settings.rules_text = rules_text

        await context.reply("The group rules have been updated.")

    @registry.command(
        "privaterules",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        summary="Choose whether rules are delivered privately.",
        source=_SOURCE,
    )
    async def private_rules_command(context: Any) -> None:
        value = context.parsed.arguments.strip().casefold()

        settings = await context.chat_repository.get_or_create(
            context.chat.id,
            getattr(context.chat, "title", None),
        )

        if not value:
            state = "enabled" if settings.private_rules else "disabled"
            await context.reply(
                f"Private rule delivery is currently {state}."
            )
            return

        if value in _TRUE_VALUES:
            settings.private_rules = True
            await context.reply(
                "Rules will now be delivered privately."
            )
            return

        if value in _FALSE_VALUES:
            settings.private_rules = False
            await context.reply(
                "Rules will now be sent in the group."
            )
            return

        await context.reply(
            "Use on/off, yes/no or true/false."
        )
```

## `src/rosex/modules/restrictions.py`

```python
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Literal

from vekgram.types import ChatPermissions

from rosex.telegram.durations import DurationError, parse_duration
from rosex.telegram.registry import AdminRight, CommandRegistry
from rosex.telegram.targets import (
    TargetError,
    ensure_restrictable_target,
    resolve_target,
)

_SOURCE = "https://missrose.org/docs/moderation/restrictions/"


@dataclass(frozen=True, slots=True)
class RestrictionMode:
    action: Literal["ban", "mute", "kick", "unban", "unmute"]
    timed: bool = False
    delete_replied: bool = False
    silent: bool = False


MODES: dict[str, RestrictionMode] = {
    "ban": RestrictionMode("ban"),
    "tban": RestrictionMode("ban", timed=True),
    "dban": RestrictionMode("ban", delete_replied=True),
    "sban": RestrictionMode("ban", delete_replied=True, silent=True),
    "unban": RestrictionMode("unban"),
    "mute": RestrictionMode("mute"),
    "tmute": RestrictionMode("mute", timed=True),
    "dmute": RestrictionMode("mute", delete_replied=True),
    "smute": RestrictionMode("mute", delete_replied=True, silent=True),
    "unmute": RestrictionMode("unmute"),
    "kick": RestrictionMode("kick"),
    "dkick": RestrictionMode("kick", delete_replied=True),
    "skick": RestrictionMode("kick", delete_replied=True, silent=True),
}


def _full_permissions() -> ChatPermissions:
    return ChatPermissions(
        can_send_messages=True,
        can_send_audios=True,
        can_send_documents=True,
        can_send_photos=True,
        can_send_videos=True,
        can_send_video_notes=True,
        can_send_voice_notes=True,
        can_send_polls=True,
        can_send_other_messages=True,
        can_add_web_page_previews=True,
        can_react_to_messages=True,
        can_edit_tag=True,
        can_change_info=True,
        can_invite_users=True,
        can_pin_messages=True,
        can_manage_topics=True,
        can_manage_linked_peers=True,
    )


def _name(user: Any) -> str:
    first_name = getattr(user, "first_name", "") or ""
    last_name = getattr(user, "last_name", "") or ""
    return f"{first_name} {last_name}".strip() or str(user.id)


async def _delete_replied_message(context: Any) -> None:
    replied = getattr(context.message, "reply_to_message", None)
    if replied is None:
        raise TargetError(
            "This command must be used as a reply to the message being removed."
        )
    await replied.delete()


async def _apply_restriction(
    context: Any,
    mode: RestrictionMode,
    target: Any,
    expires_at: datetime | None,
) -> None:
    chat_id = context.chat.id

    if mode.action == "ban":
        await context.client.ban_chat_member(
            chat_id,
            target.id,
            until_date=expires_at,
        )
        return

    if mode.action == "unban":
        await context.client.unban_chat_member(chat_id, target.id)
        return

    if mode.action == "mute":
        await context.client.restrict_chat_member(
            chat_id,
            target.id,
            ChatPermissions(),
            until_date=expires_at,
        )
        return

    if mode.action == "unmute":
        await context.client.restrict_chat_member(
            chat_id,
            target.id,
            _full_permissions(),
        )
        return

    if mode.action == "kick":
        await context.client.ban_chat_member(chat_id, target.id)
        await context.client.unban_chat_member(chat_id, target.id)
        return

    raise RuntimeError(f"Unsupported restriction action: {mode.action}")


def _success_text(
    mode: RestrictionMode,
    target: Any,
    expires_at: datetime | None,
    reason: str | None,
) -> str:
    verb = {
        "ban": "banned",
        "unban": "unbanned",
        "mute": "muted",
        "unmute": "unmuted",
        "kick": "removed",
    }[mode.action]

    lines = [
        f"{_name(target)} was {verb}.",
        f"User ID: {target.id}",
    ]

    if expires_at is not None:
        lines.append(
            "Until: "
            + expires_at.astimezone(timezone.utc).strftime(
                "%Y-%m-%d %H:%M:%S UTC"
            )
        )

    if reason:
        lines.append(f"Reason: {reason}")

    return "\n".join(lines)


async def restriction_handler(context: Any) -> None:
    mode = MODES[context.spec.name]

    try:
        target_result = await resolve_target(
            context.client,
            context.message,
            context.parsed.arguments,
            required=True,
        )
        assert target_result is not None

        if mode.action not in {"unban", "unmute"}:
            await ensure_restrictable_target(
                context.client,
                context.chat.id,
                target_result.user,
                context.bot_user.id,
            )

        remainder = target_result.remaining_arguments
        expires_at: datetime | None = None

        if mode.timed:
            duration_token, separator, reason = remainder.partition(" ")
            if not duration_token:
                raise DurationError(
                    "Provide a duration such as 30m, 2h, 3d or 1w."
                )
            duration = parse_duration(duration_token)
            expires_at = datetime.now(timezone.utc) + duration
            remainder = reason.strip() if separator else ""

        if mode.delete_replied:
            await _delete_replied_message(context)

        await _apply_restriction(
            context,
            mode,
            target_result.user,
            expires_at,
        )

        reason = remainder or None

        await context.moderation_repository.record(
            chat_id=context.chat.id,
            actor_id=context.actor.id,
            target_id=target_result.user.id,
            action=context.spec.name,
            reason=reason,
            expires_at=expires_at,
            source_message_id=getattr(context.message, "id", None),
        )

        if mode.silent:
            await context.delete_command()
            return

        await context.reply(
            _success_text(
                mode,
                target_result.user,
                expires_at,
                reason,
            )
        )

    except (TargetError, DurationError) as error:
        await context.reply(str(error))


def register_restriction_commands(registry: CommandRegistry) -> None:
    for command_name in MODES:
        registry.register(
            spec=_build_spec(command_name)
        )


def _build_spec(command_name: str) -> Any:
    from rosex.telegram.registry import CommandSpec

    return CommandSpec(
        name=command_name,
        handler=restriction_handler,
        required_right=AdminRight.RESTRICT_MEMBERS,
        group_only=True,
        summary=f"Apply the documented {command_name} moderation action.",
        source=_SOURCE,
    )
```

# Dispatcher and runtime

## `src/rosex/dispatcher.py`

```python
from __future__ import annotations

import structlog
from sqlalchemy.ext.asyncio import async_sessionmaker

from rosex.config import Settings
from rosex.models import ObservedUser
from rosex.repositories import ChatSettingsRepository, UserRepository
from rosex.telegram.context import CommandContext
from rosex.telegram.parser import parse_command
from rosex.telegram.permissions import (
    PermissionDenied,
    require_command_permission,
)
from rosex.telegram.registry import CommandRegistry

logger = structlog.get_logger(__name__)


class Dispatcher:
    def __init__(
        self,
        *,
        registry: CommandRegistry,
        session_factory: async_sessionmaker,
        settings: Settings,
    ) -> None:
        self.registry = registry
        self.session_factory = session_factory
        self.settings = settings
        self.bot_user = None
        self.bot_username: str | None = None

    async def on_message(self, client: object, message: object) -> None:
        text = getattr(message, "text", None)
        if not text:
            return

        chat = getattr(message, "chat", None)
        if chat is None:
            return

        actor = getattr(message, "from_user", None)

        async with self.session_factory() as session:
            user_repository = UserRepository(session)
            await user_repository.observe(actor)

            replied = getattr(message, "reply_to_message", None)
            if replied is not None:
                await user_repository.observe(
                    getattr(replied, "from_user", None)
                )

            chat_type = str(getattr(chat, "type", "")).lower()
            is_group = "group" in chat_type

            chat_repository = ChatSettingsRepository(
                session,
                self.settings.default_prefixes,
            )

            if is_group:
                chat_settings = await chat_repository.get_or_create(
                    chat.id,
                    getattr(chat, "title", None),
                )
                prefixes = tuple(chat_settings.prefixes)
            else:
                prefixes = self.settings.default_prefixes

            parsed = parse_command(
                text,
                prefixes,
                self.bot_username,
            )

            if parsed is None:
                await session.commit()
                return

            spec = self.registry.resolve(parsed.name)
            if spec is None:
                await session.commit()
                return

            if spec.group_only and not is_group:
                await message.reply(
                    "This command can only be used in a group."
                )
                await session.commit()
                return

            if spec.private_only and is_group:
                await message.reply(
                    "This command can only be used in a private chat."
                )
                await session.commit()
                return

            if actor is None:
                await message.reply(
                    "I cannot safely process this command from an anonymous sender."
                )
                await session.commit()
                return

            context = CommandContext(
                client=client,
                message=message,
                parsed=parsed,
                spec=spec,
                session=session,
                settings=self.settings,
                bot_user=self.bot_user,
            )

            try:
                await require_command_permission(context)
                await spec.handler(context)
                await session.commit()
            except PermissionDenied as error:
                await session.rollback()
                await message.reply(str(error))
            except Exception:
                await session.rollback()
                logger.exception(
                    "command_failed",
                    command=spec.name,
                    chat_id=getattr(chat, "id", None),
                    actor_id=getattr(actor, "id", None),
                )
                await message.reply(
                    "The action could not be completed. "
                    "The error has been recorded."
                )
```

## `src/rosex/app.py`

```python
from __future__ import annotations

import logging
import sys

import structlog
from redis.asyncio import Redis
from vekgram import Client, idle
from vekgram.handlers import MessageHandler

from rosex.config import get_settings
from rosex.database import Database
from rosex.dispatcher import Dispatcher
from rosex.modules import register_all_commands
from rosex.telegram.registry import CommandRegistry


def configure_logging(level: str) -> None:
    logging.basicConfig(
        level=level,
        stream=sys.stdout,
        format="%(message)s",
    )

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, level, logging.INFO)
        ),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


async def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    logger = structlog.get_logger("rosex")

    settings.session_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    database = Database(settings.database_url)
    redis = Redis.from_url(
        settings.redis_url,
        decode_responses=True,
    )

    await redis.ping()

    registry = CommandRegistry()
    register_all_commands(registry)

    dispatcher = Dispatcher(
        registry=registry,
        session_factory=database.session_factory,
        settings=settings,
    )

    client = Client(
        settings.session_name,
        api_id=settings.telegram_api_id,
        api_hash=settings.telegram_api_hash,
        bot_token=settings.telegram_bot_token,
        workdir=str(settings.session_directory),
    )
    client.add_handler(MessageHandler(dispatcher.on_message))

    try:
        await client.start()

        dispatcher.bot_user = await client.get_me()
        dispatcher.bot_username = dispatcher.bot_user.username

        logger.info(
            "rose_x_started",
            bot_id=dispatcher.bot_user.id,
            username=dispatcher.bot_username,
            command_count=len(registry.canonical_commands()),
            prefixes=settings.default_prefixes,
        )

        await idle()
    finally:
        try:
            await client.stop()
        finally:
            await redis.aclose()
            await database.dispose()
            logger.info("rose_x_stopped")
```

# Automated tests

## `tests/conftest.py`

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest


@dataclass
class FakeUser:
    id: int
    first_name: str = "Test"
    last_name: str | None = None
    username: str | None = None
    is_bot: bool = False


@dataclass
class FakeMessage:
    text: str
    from_user: FakeUser | None = None
    reply_to_message: Any | None = None


@pytest.fixture
def user() -> FakeUser:
    return FakeUser(
        id=1001,
        first_name="Ada",
        last_name="Lovelace",
        username="ada",
    )
```

## `tests/test_parser.py`

```python
from rosex.telegram.parser import parse_command

PREFIXES = ("/", "!", ".")


def test_parses_slash_command() -> None:
    result = parse_command(
        "/ban @spammer repeated spam",
        PREFIXES,
        "RoseXBot",
    )

    assert result is not None
    assert result.prefix == "/"
    assert result.name == "ban"
    assert result.arguments == "@spammer repeated spam"


def test_parses_exclamation_command() -> None:
    result = parse_command(
        "!rules",
        PREFIXES,
        "RoseXBot",
    )

    assert result is not None
    assert result.prefix == "!"
    assert result.name == "rules"


def test_parses_dot_command() -> None:
    result = parse_command(
        ".tmute 123456 2h flooding",
        PREFIXES,
        "RoseXBot",
    )

    assert result is not None
    assert result.prefix == "."
    assert result.name == "tmute"
    assert result.tokens == ("123456", "2h", "flooding")


def test_accepts_matching_bot_username() -> None:
    result = parse_command(
        "/rules@RoseXBot",
        PREFIXES,
        "rosexbot",
    )

    assert result is not None
    assert result.name == "rules"
    assert result.addressed_username == "rosexbot"


def test_rejects_other_bot_username() -> None:
    result = parse_command(
        "/rules@AnotherBot",
        PREFIXES,
        "RoseXBot",
    )

    assert result is None


def test_uses_longest_prefix_first() -> None:
    result = parse_command(
        "!!rules",
        ("!", "!!"),
        "RoseXBot",
    )

    assert result is not None
    assert result.prefix == "!!"


def test_rejects_plain_text() -> None:
    assert parse_command(
        "ban @user",
        PREFIXES,
        "RoseXBot",
    ) is None
```

## `tests/test_durations.py`

```python
from datetime import timedelta

import pytest

from rosex.telegram.durations import DurationError, parse_duration


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("30m", timedelta(minutes=30)),
        ("2h", timedelta(hours=2)),
        ("3d", timedelta(days=3)),
        ("1w", timedelta(weeks=1)),
        ("2H", timedelta(hours=2)),
    ],
)
def test_parses_supported_durations(
    value: str,
    expected: timedelta,
) -> None:
    assert parse_duration(value) == expected


@pytest.mark.parametrize(
    "value",
    ["", "0m", "-1h", "2y", "hour", "1.5h", "366d"],
)
def test_rejects_invalid_durations(value: str) -> None:
    with pytest.raises(DurationError):
        parse_duration(value)
```

## `tests/test_registry.py`

```python
from typing import Any

import pytest

from rosex.telegram.registry import (
    CommandRegistry,
    CommandSpec,
)


async def handler(context: Any) -> None:
    return None


def test_resolves_command_and_alias() -> None:
    registry = CommandRegistry()
    registry.register(
        CommandSpec(
            name="information",
            aliases=("info",),
            handler=handler,
        )
    )

    assert registry.resolve("information") is not None
    assert registry.resolve("INFO") is not None
    assert registry.resolve("info").name == "information"


def test_rejects_duplicate_alias() -> None:
    registry = CommandRegistry()
    registry.register(
        CommandSpec(
            name="first",
            aliases=("shared",),
            handler=handler,
        )
    )

    with pytest.raises(ValueError):
        registry.register(
            CommandSpec(
                name="second",
                aliases=("shared",),
                handler=handler,
            )
        )
```

## `tests/test_targets.py`

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest

from rosex.telegram.targets import TargetError, resolve_target


@dataclass
class User:
    id: int
    username: str | None = None
    first_name: str = "User"


@dataclass
class RepliedMessage:
    from_user: User


@dataclass
class Message:
    reply_to_message: RepliedMessage | None = None


class Client:
    def __init__(self) -> None:
        self.requested: Any = None

    async def get_users(self, identifier: Any) -> User:
        self.requested = identifier
        if identifier == "@missing":
            raise ValueError("not found")
        return User(
            id=identifier if isinstance(identifier, int) else 9001,
            username=identifier.removeprefix("@")
            if isinstance(identifier, str)
            else None,
        )


@pytest.mark.asyncio
async def test_reply_target_has_priority() -> None:
    client = Client()
    replied_user = User(id=42)

    result = await resolve_target(
        client,
        Message(RepliedMessage(replied_user)),
        "@ignored reason",
    )

    assert result is not None
    assert result.user.id == 42
    assert result.remaining_arguments == "@ignored reason"
    assert result.from_reply is True


@pytest.mark.asyncio
async def test_numeric_user_id() -> None:
    client = Client()

    result = await resolve_target(
        client,
        Message(),
        "123456 reason",
    )

    assert result is not None
    assert client.requested == 123456
    assert result.remaining_arguments == "reason"


@pytest.mark.asyncio
async def test_username() -> None:
    client = Client()

    result = await resolve_target(
        client,
        Message(),
        "@alice repeated spam",
    )

    assert result is not None
    assert client.requested == "@alice"
    assert result.user.username == "alice"
    assert result.remaining_arguments == "repeated spam"


@pytest.mark.asyncio
async def test_rejects_missing_target() -> None:
    with pytest.raises(TargetError):
        await resolve_target(
            Client(),
            Message(),
            "",
        )


@pytest.mark.asyncio
async def test_rejects_unresolved_username() -> None:
    with pytest.raises(TargetError):
        await resolve_target(
            Client(),
            Message(),
            "@missing reason",
        )
```

# Verification notes

The framework setup follows Vekgram’s documented bot client pattern, which requires the bot token and Telegram API credentials. The runtime uses Vekgram’s `Client`, `MessageHandler`, `start`, `idle` and `stop` interfaces [1][2][3].

The moderation implementation uses verified Vekgram methods:

- `get_chat_member` for permission and hierarchy checks [4]
- `ban_chat_member` for bans [5]
- `unban_chat_member` for unbans and kick completion [6]
- `restrict_chat_member` with `ChatPermissions` for mutes [7][8]

The code uses individual media permissions instead of the deprecated `can_send_media_messages` compatibility field [8].

MissRose’s official restrictions page establishes the implemented command families, target syntax, timed-action syntax, delete-plus-action behaviour and silent-action behaviour [9]. Its official administrator documentation requires restriction commands to follow Telegram’s Ban Users permission rather than a generic administrator check [10].

## Sources

[1] https://vekgram.com/start/setup  
[2] https://vekgram.com/start/auth  
[3] https://vekgram.com/api/methods/idle  
[4] https://vekgram.com/api/methods/get_chat_member  
[5] https://vekgram.com/api/methods/ban_chat_member  
[6] https://vekgram.com/api/methods/unban_chat_member  
[7] https://vekgram.com/api/methods/restrict_chat_member  
[8] https://vekgram.com/api/types/ChatPermissions  
[9] https://missrose.org/docs/moderation/restrictions  
[10] https://missrose.org/docs/moderation/admins  

# Next implementation milestone

The next repository update should add these complete modules in dependency order:

1. Connections
2. Approvals
3. Command disabling
4. Warnings
5. Reports
6. Purges
7. Pins
8. Admin promotion and demotion
9. Admin logging
10. Corresponding migrations, permission tests and integration tests

These modules should be added only with their documented MissRose names, arguments, aliases and permissions.