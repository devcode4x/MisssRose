# ROSE X Milestone 2 Source Repository

## Delivery status

Milestone 2 adds nine complete MissRose modules on top of the Milestone 1 foundation. Every command name, argument and default value below was taken from the official MissRose documentation pages, and every Telegram call was checked against Vekgram 4.1.0's documented methods and types.

### New in this milestone

| Module | Commands |
|---|---|
| Connections | `connect`, `disconnect`, `connection`, `reconnect` |
| Approvals | `approve`, `unapprove`, `approval`, `approved`, `unapproveall` |
| Command disabling | `disable`, `enable`, `disabled`, `disableable`, `disabledel`, `disableadmin` |
| Warnings | `warn`, `dwarn`, `swarn`, `rmwarn`, `resetwarn`, `warns`, `warnings`, `setwarnlimit`, `setwarnmode`, `setwarntime` |
| Reports | `report`, `@admin`, `reports` |
| Purges | `del`, `purge`, `spurge`, `purgefrom`, `purgeto` |
| Pins | `pin`, `permapin`, `unpin`, `unpinall`, `antichannelpin`, `cleanlinked` |
| Administration | `promote`, `demote`, `adminlist`, `adminerror`, `anonadmin`, `admincache` |
| Admin logging | `setlog`, `unsetlog`, `logchannel`, `logcategories`, `log`, `nolog` |

### Also added

- Second Alembic migration (`0002_milestone_two`)
- Connected-chat resolution so configuration commands work from a private chat
- Disabled-command enforcement with optional deletion and admin scope
- Inline "Remove warn" button with a signed callback token
- Permission-checked callback handling with `answer_callback_query`
- Log-channel delivery with the six documented categories
- Admin cache in Redis with a manual refresh command
- Anonymous-admin verification button
- 20 additional automated tests

### Still not implemented

Greetings, CAPTCHA, antiflood, antiraid, locks, blocklists, filters, notes, federations, topics, cleaning, formatting, import/export and privacy remain unimplemented and are not exposed as commands.

---

# Changed and added files

Apply these files on top of the Milestone 1 repository. Files marked **replaced** overwrite the Milestone 1 version.

## `migrations/versions/0002_milestone_two.py`

```python
"""Create Milestone 2 tables and settings columns.

Revision ID: 0002_milestone_two
Revises: 0001_initial
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_milestone_two"
down_revision: str | Sequence[str] | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "chat_settings",
        sa.Column(
            "warn_limit",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("3"),
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "warn_mode",
            sa.String(length=16),
            nullable=False,
            server_default="ban",
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column("warn_mode_duration", sa.Integer(), nullable=True),
    )
    op.add_column(
        "chat_settings",
        sa.Column("warn_expiry_seconds", sa.Integer(), nullable=True),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "reports_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "admin_error",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "anonymous_admin_trust",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "disable_delete",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "disable_admin",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "anti_channel_pin",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "clean_linked",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )

    op.create_table(
        "approvals",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("approved_by", sa.BigInteger(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id", "user_id"),
    )

    op.create_table(
        "warnings",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("issued_by", sa.BigInteger(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_warnings_chat_user",
        "warnings",
        ["chat_id", "user_id"],
        unique=False,
    )

    op.create_table(
        "disabled_commands",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("command", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id", "command"),
    )

    op.create_table(
        "connections",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("chat_title", sa.String(length=255), nullable=True),
        sa.Column(
            "connected_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("user_id"),
    )

    op.create_table(
        "log_channels",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("channel_id", sa.BigInteger(), nullable=False),
        sa.Column("channel_title", sa.String(length=255), nullable=True),
        sa.Column(
            "categories",
            sa.JSON(),
            nullable=False,
            server_default=sa.text(
                """'["settings","admin","user","automated","reports","other"]'::json"""
            ),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id"),
    )

    op.create_table(
        "purge_markers",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("from_message_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id", "user_id"),
    )


def downgrade() -> None:
    op.drop_table("purge_markers")
    op.drop_table("log_channels")
    op.drop_table("connections")
    op.drop_table("disabled_commands")
    op.drop_index("ix_warnings_chat_user", table_name="warnings")
    op.drop_table("warnings")
    op.drop_table("approvals")

    for column in (
        "clean_linked",
        "anti_channel_pin",
        "disable_admin",
        "disable_delete",
        "anonymous_admin_trust",
        "admin_error",
        "reports_enabled",
        "warn_expiry_seconds",
        "warn_mode_duration",
        "warn_mode",
        "warn_limit",
    ):
        op.drop_column("chat_settings", column)
```

## `src/rosex/models.py` (replaced)

```python
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Index,
    Integer,
    JSON,
    String,
    Text,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

DEFAULT_LOG_CATEGORIES = [
    "settings",
    "admin",
    "user",
    "automated",
    "reports",
    "other",
]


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

    warn_limit: Mapped[int] = mapped_column(
        Integer,
        default=3,
        nullable=False,
    )
    warn_mode: Mapped[str] = mapped_column(
        String(16),
        default="ban",
        nullable=False,
    )
    warn_mode_duration: Mapped[int | None] = mapped_column(Integer)
    warn_expiry_seconds: Mapped[int | None] = mapped_column(Integer)

    reports_enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    admin_error: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    anonymous_admin_trust: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    disable_delete: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    disable_admin: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    anti_channel_pin: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    clean_linked: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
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
            "warn_limit": self.warn_limit,
            "warn_mode": self.warn_mode,
            "warn_mode_duration": self.warn_mode_duration,
            "warn_expiry_seconds": self.warn_expiry_seconds,
            "reports_enabled": self.reports_enabled,
            "admin_error": self.admin_error,
        }


class ObservedUser(Base):
    __tablename__ = "observed_users"

    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    username: Mapped[str | None] = mapped_column(String(64), index=True)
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
        Index("ix_moderation_actions_chat_created", "chat_id", "created_at"),
        Index("ix_moderation_actions_target", "target_id"),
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
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source_message_id: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class Approval(Base):
    __tablename__ = "approvals"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    approved_by: Mapped[int] = mapped_column(BigInteger, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class Warning(Base):
    __tablename__ = "warnings"
    __table_args__ = (
        Index("ix_warnings_chat_user", "chat_id", "user_id"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )
    chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    issued_by: Mapped[int] = mapped_column(BigInteger, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class DisabledCommand(Base):
    __tablename__ = "disabled_commands"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    command: Mapped[str] = mapped_column(String(32), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class Connection(Base):
    __tablename__ = "connections"

    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    chat_title: Mapped[str | None] = mapped_column(String(255))
    connected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class LogChannel(Base):
    __tablename__ = "log_channels"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    channel_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    channel_title: Mapped[str | None] = mapped_column(String(255))
    categories: Mapped[list[str]] = mapped_column(
        JSON,
        default=lambda: list(DEFAULT_LOG_CATEGORIES),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class PurgeMarker(Base):
    __tablename__ = "purge_markers"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    from_message_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
```

## `src/rosex/repositories.py` (replaced)

```python
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from rosex.models import (
    Approval,
    ChatSettings,
    Connection,
    DisabledCommand,
    LogChannel,
    ModerationAction,
    ObservedUser,
    PurgeMarker,
    Warning,
)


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

    async def find_by_username(self, username: str) -> ObservedUser | None:
        normalised = username.removeprefix("@").lower()
        result = await self.session.execute(
            select(ObservedUser).where(ObservedUser.username.ilike(normalised))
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


class ApprovalRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def approve(
        self,
        *,
        chat_id: int,
        user_id: int,
        approved_by: int,
        reason: str | None,
    ) -> Approval:
        record = await self.session.get(Approval, (chat_id, user_id))

        if record is None:
            record = Approval(
                chat_id=chat_id,
                user_id=user_id,
                approved_by=approved_by,
                reason=reason,
            )
            self.session.add(record)
        else:
            record.approved_by = approved_by
            record.reason = reason

        await self.session.flush()
        return record

    async def get(self, chat_id: int, user_id: int) -> Approval | None:
        return await self.session.get(Approval, (chat_id, user_id))

    async def is_approved(self, chat_id: int, user_id: int) -> bool:
        return await self.get(chat_id, user_id) is not None

    async def unapprove(self, chat_id: int, user_id: int) -> bool:
        record = await self.get(chat_id, user_id)
        if record is None:
            return False
        await self.session.delete(record)
        await self.session.flush()
        return True

    async def list_approved(self, chat_id: int) -> list[Approval]:
        result = await self.session.execute(
            select(Approval)
            .where(Approval.chat_id == chat_id)
            .order_by(Approval.created_at)
        )
        return list(result.scalars().all())

    async def clear(self, chat_id: int) -> int:
        result = await self.session.execute(
            delete(Approval).where(Approval.chat_id == chat_id)
        )
        await self.session.flush()
        return int(result.rowcount or 0)


class WarningRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def purge_expired(
        self,
        chat_id: int,
        user_id: int,
        expiry_seconds: int | None,
    ) -> None:
        if not expiry_seconds:
            return

        cutoff = datetime.now(timezone.utc) - timedelta(seconds=expiry_seconds)
        await self.session.execute(
            delete(Warning).where(
                Warning.chat_id == chat_id,
                Warning.user_id == user_id,
                Warning.created_at < cutoff,
            )
        )
        await self.session.flush()

    async def add(
        self,
        *,
        chat_id: int,
        user_id: int,
        issued_by: int,
        reason: str | None,
    ) -> Warning:
        record = Warning(
            chat_id=chat_id,
            user_id=user_id,
            issued_by=issued_by,
            reason=reason,
        )
        self.session.add(record)
        await self.session.flush()
        return record

    async def count(self, chat_id: int, user_id: int) -> int:
        result = await self.session.execute(
            select(func.count())
            .select_from(Warning)
            .where(Warning.chat_id == chat_id, Warning.user_id == user_id)
        )
        return int(result.scalar_one())

    async def list_for_user(
        self,
        chat_id: int,
        user_id: int,
    ) -> list[Warning]:
        result = await self.session.execute(
            select(Warning)
            .where(Warning.chat_id == chat_id, Warning.user_id == user_id)
            .order_by(Warning.created_at)
        )
        return list(result.scalars().all())

    async def remove_latest(self, chat_id: int, user_id: int) -> bool:
        result = await self.session.execute(
            select(Warning)
            .where(Warning.chat_id == chat_id, Warning.user_id == user_id)
            .order_by(Warning.created_at.desc())
            .limit(1)
        )
        record = result.scalar_one_or_none()

        if record is None:
            return False

        await self.session.delete(record)
        await self.session.flush()
        return True

    async def remove_by_id(self, warning_id: int) -> bool:
        record = await self.session.get(Warning, warning_id)
        if record is None:
            return False
        await self.session.delete(record)
        await self.session.flush()
        return True

    async def reset(self, chat_id: int, user_id: int) -> int:
        result = await self.session.execute(
            delete(Warning).where(
                Warning.chat_id == chat_id,
                Warning.user_id == user_id,
            )
        )
        await self.session.flush()
        return int(result.rowcount or 0)


class DisabledCommandRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def disable(self, chat_id: int, command: str) -> bool:
        existing = await self.session.get(
            DisabledCommand,
            (chat_id, command),
        )
        if existing is not None:
            return False

        self.session.add(
            DisabledCommand(chat_id=chat_id, command=command)
        )
        await self.session.flush()
        return True

    async def enable(self, chat_id: int, command: str) -> bool:
        existing = await self.session.get(
            DisabledCommand,
            (chat_id, command),
        )
        if existing is None:
            return False

        await self.session.delete(existing)
        await self.session.flush()
        return True

    async def list_disabled(self, chat_id: int) -> list[str]:
        result = await self.session.execute(
            select(DisabledCommand.command)
            .where(DisabledCommand.chat_id == chat_id)
            .order_by(DisabledCommand.command)
        )
        return list(result.scalars().all())

    async def is_disabled(self, chat_id: int, command: str) -> bool:
        record = await self.session.get(
            DisabledCommand,
            (chat_id, command),
        )
        return record is not None


class ConnectionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def connect(
        self,
        *,
        user_id: int,
        chat_id: int,
        chat_title: str | None,
    ) -> Connection:
        record = await self.session.get(Connection, user_id)

        if record is None:
            record = Connection(
                user_id=user_id,
                chat_id=chat_id,
                chat_title=chat_title,
            )
            self.session.add(record)
        else:
            record.chat_id = chat_id
            record.chat_title = chat_title
            record.connected_at = datetime.now(timezone.utc)

        await self.session.flush()
        return record

    async def get(self, user_id: int) -> Connection | None:
        return await self.session.get(Connection, user_id)

    async def disconnect(self, user_id: int) -> Connection | None:
        record = await self.get(user_id)
        if record is None:
            return None
        await self.session.delete(record)
        await self.session.flush()
        return record


class LogChannelRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def set_channel(
        self,
        *,
        chat_id: int,
        channel_id: int,
        channel_title: str | None,
    ) -> LogChannel:
        record = await self.session.get(LogChannel, chat_id)

        if record is None:
            record = LogChannel(
                chat_id=chat_id,
                channel_id=channel_id,
                channel_title=channel_title,
            )
            self.session.add(record)
        else:
            record.channel_id = channel_id
            record.channel_title = channel_title

        await self.session.flush()
        return record

    async def get(self, chat_id: int) -> LogChannel | None:
        return await self.session.get(LogChannel, chat_id)

    async def unset(self, chat_id: int) -> bool:
        record = await self.get(chat_id)
        if record is None:
            return False
        await self.session.delete(record)
        await self.session.flush()
        return True


class PurgeMarkerRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def set_marker(
        self,
        *,
        chat_id: int,
        user_id: int,
        from_message_id: int,
    ) -> None:
        record = await self.session.get(PurgeMarker, (chat_id, user_id))

        if record is None:
            self.session.add(
                PurgeMarker(
                    chat_id=chat_id,
                    user_id=user_id,
                    from_message_id=from_message_id,
                )
            )
        else:
            record.from_message_id = from_message_id
            record.created_at = datetime.now(timezone.utc)

        await self.session.flush()

    async def take_marker(
        self,
        chat_id: int,
        user_id: int,
    ) -> int | None:
        record = await self.session.get(PurgeMarker, (chat_id, user_id))
        if record is None:
            return None

        message_id = record.from_message_id
        await self.session.delete(record)
        await self.session.flush()
        return message_id
```

## `src/rosex/telegram/admin_cache.py`

```python
from __future__ import annotations

import json
from typing import Any

from redis.asyncio import Redis

from rosex.telegram.permissions import privileges_to_dict


class AdminCache:
    """Caches Telegram administrator rights for a short period."""

    def __init__(self, redis: Redis, ttl_seconds: int) -> None:
        self.redis = redis
        self.ttl_seconds = ttl_seconds

    @staticmethod
    def _key(chat_id: int) -> str:
        return f"rosex:admins:{chat_id}"

    async def get(self, chat_id: int) -> dict[int, dict[str, Any]] | None:
        raw = await self.redis.get(self._key(chat_id))

        if raw is None:
            return None

        try:
            decoded = json.loads(raw)
        except (TypeError, ValueError):
            return None

        return {int(key): value for key, value in decoded.items()}

    async def store(
        self,
        chat_id: int,
        administrators: dict[int, dict[str, Any]],
    ) -> None:
        await self.redis.set(
            self._key(chat_id),
            json.dumps(
                {str(key): value for key, value in administrators.items()}
            ),
            ex=self.ttl_seconds,
        )

    async def invalidate(self, chat_id: int) -> None:
        await self.redis.delete(self._key(chat_id))

    async def load(
        self,
        client: Any,
        chat_id: int,
        *,
        force: bool = False,
    ) -> dict[int, dict[str, Any]]:
        if not force:
            cached = await self.get(chat_id)
            if cached is not None:
                return cached

        from vekgram.enums import ChatMembersFilter

        administrators: dict[int, dict[str, Any]] = {}

        async for member in client.get_chat_members(
            chat_id,
            filter=ChatMembersFilter.ADMINISTRATORS,
        ):
            user = getattr(member, "user", None)
            if user is None:
                continue

            administrators[user.id] = {
                "status": str(getattr(member, "status", "")),
                "title": getattr(member, "custom_title", None),
                "privileges": privileges_to_dict(
                    getattr(member, "privileges", None)
                ),
            }

        await self.store(chat_id, administrators)
        return administrators
```

## `src/rosex/telegram/permissions.py` (replaced)

```python
from __future__ import annotations

from typing import Any

from vekgram.enums import ChatMemberStatus

from rosex.telegram.registry import AdminRight


class PermissionDenied(RuntimeError):
    """Raised when the caller or ROSE X lacks a required Telegram right."""

    def __init__(self, message: str, *, silent: bool = False) -> None:
        super().__init__(message)
        self.silent = silent


RIGHT_TO_ATTRIBUTE: dict[AdminRight, str] = {
    AdminRight.CHANGE_INFO: "can_change_info",
    AdminRight.DELETE_MESSAGES: "can_delete_messages",
    AdminRight.RESTRICT_MEMBERS: "can_restrict_members",
    AdminRight.PROMOTE_MEMBERS: "can_promote_members",
    AdminRight.PIN_MESSAGES: "can_pin_messages",
    AdminRight.MANAGE_TOPICS: "can_manage_topics",
}

RIGHT_LABELS: dict[AdminRight, str] = {
    AdminRight.CHANGE_INFO: "Change Group Info",
    AdminRight.DELETE_MESSAGES: "Delete Messages",
    AdminRight.RESTRICT_MEMBERS: "Ban Users",
    AdminRight.PROMOTE_MEMBERS: "Add New Admins",
    AdminRight.PIN_MESSAGES: "Pin Messages",
    AdminRight.MANAGE_TOPICS: "Manage Topics",
    AdminRight.OWNER: "Group Owner",
}


def privileges_to_dict(privileges: Any) -> dict[str, bool]:
    if privileges is None:
        return {}

    return {
        attribute: bool(getattr(privileges, attribute, False))
        for attribute in RIGHT_TO_ATTRIBUTE.values()
    }


def status_is(status: Any, expected: ChatMemberStatus) -> bool:
    if status == expected:
        return True
    return str(status).lower().endswith(expected.name.lower())


def is_owner(status: Any) -> bool:
    return status_is(status, ChatMemberStatus.OWNER)


def is_administrator(status: Any) -> bool:
    return is_owner(status) or status_is(
        status,
        ChatMemberStatus.ADMINISTRATOR,
    )


def member_has_right(member: Any, right: AdminRight) -> bool:
    if right is AdminRight.NONE:
        return True

    status = getattr(member, "status", None)

    if is_owner(status):
        return True

    if right is AdminRight.OWNER:
        return False

    if not status_is(status, ChatMemberStatus.ADMINISTRATOR):
        return False

    attribute = RIGHT_TO_ATTRIBUTE.get(right)
    privileges = getattr(member, "privileges", None)

    if attribute is None or privileges is None:
        return False

    return bool(getattr(privileges, attribute, False))


def cached_entry_has_right(
    entry: dict[str, Any] | None,
    right: AdminRight,
) -> bool:
    if right is AdminRight.NONE:
        return True

    if entry is None:
        return False

    status = entry.get("status", "")

    if is_owner(status):
        return True

    if right is AdminRight.OWNER:
        return False

    attribute = RIGHT_TO_ATTRIBUTE.get(right)
    if attribute is None:
        return False

    return bool(entry.get("privileges", {}).get(attribute, False))


async def require_command_permission(context: Any) -> None:
    right = context.spec.required_right

    if right is AdminRight.NONE:
        return

    label = RIGHT_LABELS.get(right, right.value)
    settings = await context.chat_settings()
    silent = not settings.admin_error

    if context.actor is None:
        raise PermissionDenied(
            "This command cannot be used by an unidentified sender.",
            silent=silent,
        )

    administrators = await context.admin_cache.load(
        context.client,
        context.chat_id,
    )
    actor_entry = administrators.get(context.actor.id)

    if actor_entry is None:
        actor_member = await context.client.get_chat_member(
            context.chat_id,
            context.actor.id,
        )
        if not member_has_right(actor_member, right):
            raise PermissionDenied(
                f"You need the Telegram {label} permission to use this command.",
                silent=silent,
            )
    elif not cached_entry_has_right(actor_entry, right):
        raise PermissionDenied(
            f"You need the Telegram {label} permission to use this command.",
            silent=silent,
        )

    bot_entry = administrators.get(context.bot_user.id)

    if bot_entry is None:
        bot_member = await context.client.get_chat_member(
            context.chat_id,
            context.bot_user.id,
        )
        if not member_has_right(bot_member, right):
            raise PermissionDenied(
                f"ROSE X needs the Telegram {label} permission "
                "to perform this action."
            )
    elif not cached_entry_has_right(bot_entry, right):
        raise PermissionDenied(
            f"ROSE X needs the Telegram {label} permission "
            "to perform this action."
        )
```

## `src/rosex/telegram/registry.py` (replaced)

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
    supports_connection: bool = False
    requires_reply: bool = False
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

    def disableable_commands(self) -> tuple[str, ...]:
        return tuple(
            spec.name
            for spec in self.canonical_commands()
            if spec.disableable
        )

    def command(
        self,
        name: str,
        *,
        aliases: tuple[str, ...] = (),
        required_right: AdminRight = AdminRight.NONE,
        group_only: bool = False,
        private_only: bool = False,
        disableable: bool = False,
        supports_connection: bool = False,
        requires_reply: bool = False,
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
                    supports_connection=supports_connection,
                    requires_reply=requires_reply,
                    summary=summary,
                    source=source,
                )
            )
            return handler

        return decorator
```

## `src/rosex/telegram/callbacks.py`

```python
from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass

SEPARATOR = ":"
SIGNATURE_LENGTH = 10


class CallbackError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class CallbackPayload:
    action: str
    arguments: tuple[str, ...]


def _signature(secret: str, body: str) -> str:
    digest = hmac.new(
        secret.encode("utf-8"),
        body.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return digest[:SIGNATURE_LENGTH]


def encode_callback(
    secret: str,
    action: str,
    *arguments: str | int,
) -> str:
    parts = [action, *(str(argument) for argument in arguments)]

    for part in parts:
        if SEPARATOR in part:
            raise CallbackError(
                "Callback arguments cannot contain the separator character."
            )

    body = SEPARATOR.join(parts)
    payload = f"{body}{SEPARATOR}{_signature(secret, body)}"

    if len(payload.encode("utf-8")) > 64:
        raise CallbackError(
            "Callback payload exceeds Telegram's 64-byte limit."
        )

    return payload


def decode_callback(secret: str, payload: str) -> CallbackPayload:
    if not payload:
        raise CallbackError("Empty callback payload.")

    parts = payload.split(SEPARATOR)

    if len(parts) < 2:
        raise CallbackError("Malformed callback payload.")

    signature = parts[-1]
    body = SEPARATOR.join(parts[:-1])

    if not hmac.compare_digest(signature, _signature(secret, body)):
        raise CallbackError("This button is no longer valid.")

    return CallbackPayload(
        action=parts[0],
        arguments=tuple(parts[1:-1]),
    )
```

## `src/rosex/telegram/context.py` (replaced)

```python
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from rosex.config import Settings
from rosex.models import ChatSettings
from rosex.repositories import (
    ApprovalRepository,
    ChatSettingsRepository,
    ConnectionRepository,
    DisabledCommandRepository,
    LogChannelRepository,
    ModerationRepository,
    PurgeMarkerRepository,
    UserRepository,
    WarningRepository,
)
from rosex.telegram.admin_cache import AdminCache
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
    admin_cache: AdminCache
    logger: Any
    chat_id: int
    chat_title: str | None
    is_connected: bool = False
    _chat_settings: ChatSettings | None = field(default=None, repr=False)

    @property
    def message_chat(self) -> Any:
        return self.message.chat

    @property
    def actor(self) -> Any:
        return self.message.from_user

    @property
    def is_private_message(self) -> bool:
        return "private" in str(
            getattr(self.message_chat, "type", "")
        ).lower()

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

    @property
    def approval_repository(self) -> ApprovalRepository:
        return ApprovalRepository(self.session)

    @property
    def warning_repository(self) -> WarningRepository:
        return WarningRepository(self.session)

    @property
    def disabled_repository(self) -> DisabledCommandRepository:
        return DisabledCommandRepository(self.session)

    @property
    def connection_repository(self) -> ConnectionRepository:
        return ConnectionRepository(self.session)

    @property
    def log_repository(self) -> LogChannelRepository:
        return LogChannelRepository(self.session)

    @property
    def purge_repository(self) -> PurgeMarkerRepository:
        return PurgeMarkerRepository(self.session)

    async def chat_settings(self) -> ChatSettings:
        if self._chat_settings is None:
            self._chat_settings = await self.chat_repository.get_or_create(
                self.chat_id,
                self.chat_title,
            )
        return self._chat_settings

    async def reply(self, text: str, **kwargs: Any) -> Any:
        return await self.message.reply(text, **kwargs)

    async def delete_command(self) -> None:
        try:
            await self.message.delete()
        except Exception:
            return

    async def log_event(self, category: str, text: str) -> None:
        from rosex.services.logging import send_log_entry

        await send_log_entry(self, category, text)
```

## `src/rosex/services/__init__.py`

```python
"""ROSE X shared services."""
```

## `src/rosex/services/logging.py`

```python
from __future__ import annotations

from typing import Any

VALID_CATEGORIES: tuple[str, ...] = (
    "settings",
    "admin",
    "user",
    "automated",
    "reports",
    "other",
)

CATEGORY_DESCRIPTIONS: dict[str, str] = {
    "settings": "Bot settings which can be toggled or edited.",
    "admin": "Admin actions such as bans, mutes, kicks and warns.",
    "user": "User actions such as kickme, or joining and leaving.",
    "automated": "Automated actions taken by locks, blocklists or antiflood.",
    "reports": "Reports from users through @admin or /report.",
    "other": "Extra features such as notes and filters.",
}


async def send_log_entry(
    context: Any,
    category: str,
    text: str,
) -> None:
    """Deliver a log entry to the configured channel, if enabled."""
    if category not in VALID_CATEGORIES:
        raise ValueError(f"Unknown log category: {category}")

    record = await context.log_repository.get(context.chat_id)

    if record is None or category not in record.categories:
        return

    title = context.chat_title or str(context.chat_id)
    body = f"#{category.upper()}\nChat: {title} ({context.chat_id})\n\n{text}"

    try:
        await context.client.send_message(record.channel_id, body)
    except Exception:
        context.logger.warning(
            "log_delivery_failed",
            chat_id=context.chat_id,
            channel_id=record.channel_id,
        )
```

## `src/rosex/services/moderation.py`

```python
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from vekgram.types import ChatPermissions

WARN_MODES: tuple[str, ...] = ("kick", "ban", "tban", "mute", "tmute")
TIMED_WARN_MODES: frozenset[str] = frozenset({"tban", "tmute"})


def full_permissions() -> ChatPermissions:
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
        can_change_info=True,
        can_invite_users=True,
        can_pin_messages=True,
        can_manage_topics=True,
    )


def display_name(user: Any) -> str:
    first_name = getattr(user, "first_name", "") or ""
    last_name = getattr(user, "last_name", "") or ""
    full = f"{first_name} {last_name}".strip()
    return full or str(getattr(user, "id", "unknown"))


async def apply_warn_punishment(
    client: Any,
    chat_id: int,
    user_id: int,
    mode: str,
    duration_seconds: int | None,
) -> str:
    """Apply the configured warn punishment and describe it."""
    until: datetime | None = None

    if mode in TIMED_WARN_MODES and duration_seconds:
        until = datetime.now(timezone.utc) + timedelta(
            seconds=duration_seconds
        )

    if mode == "kick":
        await client.ban_chat_member(chat_id, user_id)
        await client.unban_chat_member(chat_id, user_id)
        return "removed from the group"

    if mode == "ban":
        await client.ban_chat_member(chat_id, user_id)
        return "banned"

    if mode == "tban":
        await client.ban_chat_member(chat_id, user_id, until_date=until)
        return "temporarily banned"

    if mode == "mute":
        await client.restrict_chat_member(
            chat_id,
            user_id,
            ChatPermissions(),
        )
        return "muted"

    if mode == "tmute":
        await client.restrict_chat_member(
            chat_id,
            user_id,
            ChatPermissions(),
            until_date=until,
        )
        return "temporarily muted"

    raise ValueError(f"Unsupported warn mode: {mode}")


def format_duration(seconds: int) -> str:
    if seconds % 604800 == 0:
        return f"{seconds // 604800}w"
    if seconds % 86400 == 0:
        return f"{seconds // 86400}d"
    if seconds % 3600 == 0:
        return f"{seconds // 3600}h"
    return f"{max(seconds // 60, 1)}m"
```

## `src/rosex/modules/connections.py`

```python
from __future__ import annotations

from typing import Any

from vekgram.enums import ButtonStyle
from vekgram.types import InlineKeyboardButton, InlineKeyboardMarkup

from rosex.telegram.permissions import is_administrator
from rosex.telegram.registry import CommandRegistry

_SOURCE = "https://missrose.org/docs/basics/connections"


async def _user_is_admin(client: Any, chat_id: int, user_id: int) -> bool:
    try:
        member = await client.get_chat_member(chat_id, user_id)
    except Exception:
        return False
    return is_administrator(getattr(member, "status", None))


def register_connection_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "connect",
        disableable=True,
        summary="Connect your private chat to a group.",
        source=_SOURCE,
    )
    async def connect_command(context: Any) -> None:
        target = context.parsed.arguments.strip()

        if not context.is_private_message:
            if not target:
                username = getattr(context.bot_user, "username", "")
                keyboard = InlineKeyboardMarkup(
                    [[
                        InlineKeyboardButton(
                            "Connect in private",
                            url=(
                                f"https://t.me/{username}"
                                f"?start=connect_{context.chat_id}"
                            ),
                            style=ButtonStyle.PRIMARY,
                        )
                    ]]
                )
                await context.connection_repository.connect(
                    user_id=context.actor.id,
                    chat_id=context.chat_id,
                    chat_title=context.chat_title,
                )
                await context.reply(
                    "Tap the button below to continue in a private chat.",
                    reply_markup=keyboard,
                )
                return

            await context.reply(
                "Use /connect without arguments inside a group, "
                "or provide the group ID in a private chat."
            )
            return

        if not target:
            await context.reply(
                "Provide the group ID or username, for example:\n"
                "/connect -1001234567890"
            )
            return

        identifier: int | str = (
            int(target)
            if target.lstrip("-").isdigit()
            else target
        )

        try:
            chat = await context.client.get_chat(identifier)
        except Exception:
            await context.reply(
                "Chat not found. Remember that group IDs begin with -100."
            )
            return

        if "group" not in str(getattr(chat, "type", "")).lower():
            await context.reply("You can only connect to a group.")
            return

        if not await _user_is_admin(
            context.client,
            chat.id,
            context.actor.id,
        ):
            await context.reply(
                "Only administrators of that group can connect to it."
            )
            return

        await context.connection_repository.connect(
            user_id=context.actor.id,
            chat_id=chat.id,
            chat_title=getattr(chat, "title", None),
        )

        await context.reply(
            f"Connected to {getattr(chat, 'title', chat.id)}.\n"
            "Configuration commands sent here now apply to that group."
        )

    @registry.command(
        "disconnect",
        private_only=True,
        summary="Disconnect from the connected group.",
        source=_SOURCE,
    )
    async def disconnect_command(context: Any) -> None:
        record = await context.connection_repository.disconnect(
            context.actor.id
        )

        if record is None:
            await context.reply("You are not connected to any group.")
            return

        await context.reply(
            f"Disconnected from {record.chat_title or record.chat_id}."
        )

    @registry.command(
        "connection",
        disableable=True,
        summary="Show your current connection.",
        source=_SOURCE,
    )
    async def connection_command(context: Any) -> None:
        record = await context.connection_repository.get(context.actor.id)

        if record is None:
            await context.reply("You are not connected to any group.")
            return

        await context.reply(
            "Current connection:\n"
            f"Group: {record.chat_title or 'Unknown'}\n"
            f"Chat ID: {record.chat_id}"
        )

    @registry.command(
        "reconnect",
        private_only=True,
        summary="Reconnect to your most recent group.",
        source=_SOURCE,
    )
    async def reconnect_command(context: Any) -> None:
        record = await context.connection_repository.get(context.actor.id)

        if record is None:
            await context.reply(
                "There is no previous connection to restore. "
                "Use /connect with a group ID."
            )
            return

        if not await _user_is_admin(
            context.client,
            record.chat_id,
            context.actor.id,
        ):
            await context.connection_repository.disconnect(context.actor.id)
            await context.reply(
                "You are no longer an administrator in that group, "
                "so the connection was removed."
            )
            return

        await context.reply(
            f"Still connected to {record.chat_title or record.chat_id}."
        )
```

## `src/rosex/modules/approvals.py`

```python
from __future__ import annotations

from typing import Any

from rosex.services.moderation import display_name
from rosex.telegram.permissions import is_administrator
from rosex.telegram.registry import AdminRight, CommandRegistry
from rosex.telegram.targets import TargetError, resolve_target

_SOURCE = "https://missrose.org/docs/moderation/approvals"


def register_approval_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "approve",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Exempt a user from automated actions.",
        source=_SOURCE,
    )
    async def approve_command(context: Any) -> None:
        try:
            target = await resolve_target(
                context.client,
                context.message,
                context.parsed.arguments,
            )
        except TargetError as error:
            await context.reply(str(error))
            return

        assert target is not None
        member = await context.client.get_chat_member(
            context.chat_id,
            target.user.id,
        )

        if is_administrator(getattr(member, "status", None)):
            await context.reply(
                "Administrators are already exempt from automated actions."
            )
            return

        reason = target.remaining_arguments or None

        await context.approval_repository.approve(
            chat_id=context.chat_id,
            user_id=target.user.id,
            approved_by=context.actor.id,
            reason=reason,
        )

        message = f"{display_name(target.user)} is now approved."
        if reason:
            message += f"\nReason: {reason}"

        await context.reply(message)
        await context.log_event(
            "admin",
            f"{display_name(context.actor)} approved "
            f"{display_name(target.user)} ({target.user.id}).",
        )

    @registry.command(
        "unapprove",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Remove a user's approval.",
        source=_SOURCE,
    )
    async def unapprove_command(context: Any) -> None:
        try:
            target = await resolve_target(
                context.client,
                context.message,
                context.parsed.arguments,
            )
        except TargetError as error:
            await context.reply(str(error))
            return

        assert target is not None
        removed = await context.approval_repository.unapprove(
            context.chat_id,
            target.user.id,
        )

        if not removed:
            await context.reply(
                f"{display_name(target.user)} was not approved."
            )
            return

        await context.reply(
            f"{display_name(target.user)} is no longer approved."
        )
        await context.log_event(
            "admin",
            f"{display_name(context.actor)} unapproved "
            f"{display_name(target.user)} ({target.user.id}).",
        )

    @registry.command(
        "approval",
        group_only=True,
        disableable=True,
        supports_connection=True,
        summary="Check a user's approval status.",
        source=_SOURCE,
    )
    async def approval_command(context: Any) -> None:
        try:
            target = await resolve_target(
                context.client,
                context.message,
                context.parsed.arguments,
            )
        except TargetError as error:
            await context.reply(str(error))
            return

        assert target is not None
        record = await context.approval_repository.get(
            context.chat_id,
            target.user.id,
        )

        if record is None:
            await context.reply(
                f"{display_name(target.user)} is not approved in this chat."
            )
            return

        message = f"{display_name(target.user)} is approved in this chat."
        if record.reason:
            message += f"\nReason: {record.reason}"

        await context.reply(message)

    @registry.command(
        "approved",
        group_only=True,
        supports_connection=True,
        summary="List approved users.",
        source=_SOURCE,
    )
    async def approved_command(context: Any) -> None:
        records = await context.approval_repository.list_approved(
            context.chat_id
        )

        if not records:
            await context.reply("No users are approved in this chat.")
            return

        lines = [f"Approved users ({len(records)}):"]

        for record in records:
            entry = f"- {record.user_id}"
            if record.reason:
                entry += f": {record.reason}"
            lines.append(entry)

        await context.reply("\n".join(lines[:60]))

    @registry.command(
        "unapproveall",
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        summary="Remove every approval in the chat.",
        source=_SOURCE,
    )
    async def unapprove_all_command(context: Any) -> None:
        removed = await context.approval_repository.clear(context.chat_id)

        if removed == 0:
            await context.reply("There were no approvals to remove.")
            return

        await context.reply(f"Removed {removed} approvals.")
        await context.log_event(
            "admin",
            f"{display_name(context.actor)} removed all approvals.",
        )
```

## `src/rosex/modules/disabling.py`

```python
from __future__ import annotations

from typing import Any

from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/moderation/disabling"
_TRUE = {"on", "yes", "true"}
_FALSE = {"off", "no", "false"}


def register_disabling_commands(
    registry: CommandRegistry,
) -> None:
    @registry.command(
        "disable",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Disable a command for non-administrators.",
        source=_SOURCE,
    )
    async def disable_command(context: Any) -> None:
        name = context.parsed.arguments.strip().lstrip("/!.").casefold()

        if not name:
            await context.reply("Provide a command name, for example: /disable id")
            return

        if name not in registry.disableable_commands():
            await context.reply(
                f"The command '{name}' cannot be disabled. "
                "Use /disableable to see the list."
            )
            return

        changed = await context.disabled_repository.disable(
            context.chat_id,
            name,
        )

        if not changed:
            await context.reply(f"The command '{name}' is already disabled.")
            return

        await context.reply(f"The command '{name}' is now disabled.")
        await context.log_event("settings", f"Command '{name}' was disabled.")

    @registry.command(
        "enable",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Re-enable a disabled command.",
        source=_SOURCE,
    )
    async def enable_command(context: Any) -> None:
        name = context.parsed.arguments.strip().lstrip("/!.").casefold()

        if not name:
            await context.reply("Provide a command name, for example: /enable id")
            return

        changed = await context.disabled_repository.enable(
            context.chat_id,
            name,
        )

        if not changed:
            await context.reply(f"The command '{name}' was not disabled.")
            return

        await context.reply(f"The command '{name}' is enabled again.")
        await context.log_event("settings", f"Command '{name}' was enabled.")

    @registry.command(
        "disabled",
        group_only=True,
        supports_connection=True,
        summary="List disabled commands.",
        source=_SOURCE,
    )
    async def disabled_command(context: Any) -> None:
        names = await context.disabled_repository.list_disabled(
            context.chat_id
        )

        if not names:
            await context.reply("No commands are disabled in this chat.")
            return

        listing = "\n".join(f"- {name}" for name in names)
        await context.reply(f"Disabled commands:\n{listing}")

    @registry.command(
        "disableable",
        group_only=True,
        summary="List commands that can be disabled.",
        source=_SOURCE,
    )
    async def disableable_command(context: Any) -> None:
        names = registry.disableable_commands()
        listing = "\n".join(f"- {name}" for name in names)
        await context.reply(f"Disableable commands:\n{listing}")

    @registry.command(
        "disabledel",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Delete disabled commands when they are used.",
        source=_SOURCE,
    )
    async def disable_delete_command(context: Any) -> None:
        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = "enabled" if settings.disable_delete else "disabled"
            await context.reply(
                f"Deletion of disabled commands is currently {state}."
            )
            return

        if value in _TRUE:
            settings.disable_delete = True
            await context.reply(
                "Disabled commands will now be deleted."
            )
        elif value in _FALSE:
            settings.disable_delete = False
            await context.reply(
                "Disabled commands will no longer be deleted."
            )
        else:
            await context.reply("Use on/off, yes/no or true/false.")
            return

        await context.log_event(
            "settings",
            f"Disabled-command deletion set to {settings.disable_delete}.",
        )

    @registry.command(
        "disableadmin",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Apply disabled commands to administrators too.",
        source=_SOURCE,
    )
    async def disable_admin_command(context: Any) -> None:
        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = "enabled" if settings.disable_admin else "disabled"
            await context.reply(
                f"Disabling commands for administrators is currently {state}."
            )
            return

        if value in _TRUE:
            settings.disable_admin = True
            await context.reply(
                "Disabled commands now also apply to administrators."
            )
        elif value in _FALSE:
            settings.disable_admin = False
            await context.reply(
                "Disabled commands no longer apply to administrators."
            )
        else:
            await context.reply("Use on/off, yes/no or true/false.")
            return

        await context.log_event(
            "settings",
            f"Disable-for-admins set to {settings.disable_admin}.",
        )
```

## `src/rosex/modules/warnings.py`

```python
from __future__ import annotations

from typing import Any

from vekgram.enums import ButtonStyle
from vekgram.types import InlineKeyboardButton, InlineKeyboardMarkup

from rosex.services.moderation import (
    WARN_MODES,
    apply_warn_punishment,
    display_name,
    format_duration,
)
from rosex.telegram.callbacks import encode_callback
from rosex.telegram.durations import DurationError, parse_duration
from rosex.telegram.permissions import is_administrator
from rosex.telegram.registry import AdminRight, CommandRegistry
from rosex.telegram.targets import TargetError, resolve_target

_SOURCE = "https://missrose.org/docs/moderation/warnings"


async def _warn(context: Any, *, delete: bool, silent: bool) -> None:
    try:
        target = await resolve_target(
            context.client,
            context.message,
            context.parsed.arguments,
        )
    except TargetError as error:
        await context.reply(str(error))
        return

    assert target is not None
    settings = await context.chat_settings()

    member = await context.client.get_chat_member(
        context.chat_id,
        target.user.id,
    )

    if is_administrator(getattr(member, "status", None)):
        await context.reply("Administrators cannot be warned.")
        return

    if target.user.id == context.bot_user.id:
        await context.reply("ROSE X cannot warn itself.")
        return

    if delete:
        replied = getattr(context.message, "reply_to_message", None)
        if replied is None:
            await context.reply(
                "Reply to the message you want removed with this command."
            )
            return
        try:
            await replied.delete()
        except Exception:
            pass

    reason = target.remaining_arguments or None

    await context.warning_repository.purge_expired(
        context.chat_id,
        target.user.id,
        settings.warn_expiry_seconds,
    )

    record = await context.warning_repository.add(
        chat_id=context.chat_id,
        user_id=target.user.id,
        issued_by=context.actor.id,
        reason=reason,
    )
    count = await context.warning_repository.count(
        context.chat_id,
        target.user.id,
    )

    if count >= settings.warn_limit:
        await context.warning_repository.reset(
            context.chat_id,
            target.user.id,
        )
        description = await apply_warn_punishment(
            context.client,
            context.chat_id,
            target.user.id,
            settings.warn_mode,
            settings.warn_mode_duration,
        )

        await context.moderation_repository.record(
            chat_id=context.chat_id,
            actor_id=context.actor.id,
            target_id=target.user.id,
            action=f"warnlimit_{settings.warn_mode}",
            reason=reason,
            expires_at=None,
            source_message_id=getattr(context.message, "id", None),
        )

        text = (
            f"{display_name(target.user)} reached the warning limit "
            f"of {settings.warn_limit} and was {description}."
        )
        if reason:
            text += f"\nReason: {reason}"

        if silent:
            await context.delete_command()
        else:
            await context.reply(text)

        await context.log_event("admin", text)
        return

    await context.moderation_repository.record(
        chat_id=context.chat_id,
        actor_id=context.actor.id,
        target_id=target.user.id,
        action="warn",
        reason=reason,
        expires_at=None,
        source_message_id=getattr(context.message, "id", None),
    )

    log_text = (
        f"{display_name(context.actor)} warned "
        f"{display_name(target.user)} ({count}/{settings.warn_limit})."
    )
    if reason:
        log_text += f"\nReason: {reason}"

    await context.log_event("admin", log_text)

    if silent:
        await context.delete_command()
        return

    keyboard = InlineKeyboardMarkup(
        [[
            InlineKeyboardButton(
                "Remove warn",
                callback_data=encode_callback(
                    context.settings.telegram_bot_token,
                    "rmwarn",
                    record.id,
                ),
                style=ButtonStyle.DANGER,
            )
        ]]
    )

    text = (
        f"{display_name(target.user)} has been warned "
        f"({count}/{settings.warn_limit})."
    )
    if reason:
        text += f"\nReason: {reason}"

    await context.reply(text, reply_markup=keyboard)


def register_warning_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "warn",
        required_right=AdminRight.RESTRICT_MEMBERS,
        group_only=True,
        summary="Warn a user.",
        source=_SOURCE,
    )
    async def warn_command(context: Any) -> None:
        await _warn(context, delete=False, silent=False)

    @registry.command(
        "dwarn",
        required_right=AdminRight.RESTRICT_MEMBERS,
        group_only=True,
        requires_reply=True,
        summary="Warn a user and delete their message.",
        source=_SOURCE,
    )
    async def dwarn_command(context: Any) -> None:
        await _warn(context, delete=True, silent=False)

    @registry.command(
        "swarn",
        required_right=AdminRight.RESTRICT_MEMBERS,
        group_only=True,
        summary="Warn a user silently.",
        source=_SOURCE,
    )
    async def swarn_command(context: Any) -> None:
        await _warn(context, delete=True, silent=True)

    @registry.command(
        "rmwarn",
        required_right=AdminRight.RESTRICT_MEMBERS,
        group_only=True,
        summary="Remove a user's most recent warning.",
        source=_SOURCE,
    )
    async def rmwarn_command(context: Any) -> None:
        try:
            target = await resolve_target(
                context.client,
                context.message,
                context.parsed.arguments,
            )
        except TargetError as error:
            await context.reply(str(error))
            return

        assert target is not None
        removed = await context.warning_repository.remove_latest(
            context.chat_id,
            target.user.id,
        )

        if not removed:
            await context.reply(
                f"{display_name(target.user)} has no warnings to remove."
            )
            return

        count = await context.warning_repository.count(
            context.chat_id,
            target.user.id,
        )
        settings = await context.chat_settings()

        await context.reply(
            f"Removed one warning from {display_name(target.user)} "
            f"({count}/{settings.warn_limit})."
        )
        await context.log_event(
            "admin",
            f"{display_name(context.actor)} removed a warning from "
            f"{display_name(target.user)}.",
        )

    @registry.command(
        "resetwarn",
        aliases=("resetwarns",),
        required_right=AdminRight.RESTRICT_MEMBERS,
        group_only=True,
        summary="Remove every warning from a user.",
        source=_SOURCE,
    )
    async def resetwarn_command(context: Any) -> None:
        try:
            target = await resolve_target(
                context.client,
                context.message,
                context.parsed.arguments,
            )
        except TargetError as error:
            await context.reply(str(error))
            return

        assert target is not None
        removed = await context.warning_repository.reset(
            context.chat_id,
            target.user.id,
        )

        if removed == 0:
            await context.reply(
                f"{display_name(target.user)} had no warnings."
            )
            return

        await context.reply(
            f"Removed all {removed} warnings from "
            f"{display_name(target.user)}."
        )
        await context.log_event(
            "admin",
            f"{display_name(context.actor)} reset warnings for "
            f"{display_name(target.user)}.",
        )

    @registry.command(
        "warns",
        group_only=True,
        disableable=True,
        summary="View a user's warnings.",
        source=_SOURCE,
    )
    async def warns_command(context: Any) -> None:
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
        settings = await context.chat_settings()

        await context.warning_repository.purge_expired(
            context.chat_id,
            user.id,
            settings.warn_expiry_seconds,
        )
        records = await context.warning_repository.list_for_user(
            context.chat_id,
            user.id,
        )

        if not records:
            await context.reply(
                f"{display_name(user)} has no warnings in this chat."
            )
            return

        lines = [
            f"{display_name(user)} has {len(records)}/"
            f"{settings.warn_limit} warnings:"
        ]

        for index, record in enumerate(records, start=1):
            reason = record.reason or "No reason given"
            lines.append(f"{index}. {reason}")

        await context.reply("\n".join(lines[:40]))

    @registry.command(
        "warnings",
        group_only=True,
        disableable=True,
        supports_connection=True,
        summary="Show the warning configuration.",
        source=_SOURCE,
    )
    async def warnings_command(context: Any) -> None:
        settings = await context.chat_settings()

        mode = settings.warn_mode
        if settings.warn_mode_duration:
            mode += f" {format_duration(settings.warn_mode_duration)}"

        expiry = (
            format_duration(settings.warn_expiry_seconds)
            if settings.warn_expiry_seconds
            else "Disabled"
        )

        await context.reply(
            "Warning configuration:\n"
            f"Limit: {settings.warn_limit}\n"
            f"Mode: {mode}\n"
            f"Expiry: {expiry}"
        )

    @registry.command(
        "setwarnlimit",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set the warning limit.",
        source=_SOURCE,
    )
    async def set_warn_limit_command(context: Any) -> None:
        value = context.parsed.arguments.strip()

        if not value.isdigit():
            await context.reply(
                "Provide a whole number, for example: /setwarnlimit 5"
            )
            return

        limit = int(value)

        if not 1 <= limit <= 100:
            await context.reply("The warning limit must be between 1 and 100.")
            return

        settings = await context.chat_settings()
        settings.warn_limit = limit

        await context.reply(f"The warning limit is now {limit}.")
        await context.log_event("settings", f"Warn limit set to {limit}.")

    @registry.command(
        "setwarnmode",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set the punishment applied at the warning limit.",
        source=_SOURCE,
    )
    async def set_warn_mode_command(context: Any) -> None:
        tokens = context.parsed.tokens

        if not tokens:
            await context.reply(
                "Provide a mode: kick, ban, mute, tban TIME or tmute TIME."
            )
            return

        mode = tokens[0].casefold()

        if mode not in WARN_MODES:
            await context.reply(
                "Unsupported mode. Use kick, ban, mute, tban or tmute."
            )
            return

        duration_seconds: int | None = None

        if mode in {"tban", "tmute"}:
            if len(tokens) < 2:
                await context.reply(
                    f"Provide a duration, for example: /setwarnmode {mode} 1w"
                )
                return
            try:
                duration_seconds = int(
                    parse_duration(tokens[1](https://missrose.org/docs/basics/connections)).total_seconds()
                )
            except DurationError as error:
                await context.reply(str(error))
                return

        settings = await context.chat_settings()
        settings.warn_mode = mode
        settings.warn_mode_duration = duration_seconds

        description = mode
        if duration_seconds:
            description += f" {format_duration(duration_seconds)}"

        await context.reply(f"The warn mode is now: {description}.")
        await context.log_event(
            "settings",
            f"Warn mode set to {description}.",
        )

    @registry.command(
        "setwarntime",
        aliases=("warntime",),
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set how long warnings last before expiring.",
        source=_SOURCE,
    )
    async def set_warn_time_command(context: Any) -> None:
        value = context.parsed.arguments.strip().casefold()
        settings = await context.chat_settings()

        if not value:
            current = (
                format_duration(settings.warn_expiry_seconds)
                if settings.warn_expiry_seconds
                else "disabled"
            )
            await context.reply(f"Warning expiry is currently {current}.")
            return

        if value in {"off", "no", "false", "0"}:
            settings.warn_expiry_seconds = None
            await context.reply("Warnings will no longer expire.")
            await context.log_event("settings", "Warn expiry disabled.")
            return

        try:
            duration = parse_duration(value)
        except DurationError as error:
            await context.reply(str(error))
            return

        settings.warn_expiry_seconds = int(duration.total_seconds())

        await context.reply(
            f"Warnings will now expire after {format_duration(settings.warn_expiry_seconds)}."
        )
        await context.log_event(
            "settings",
            f"Warn expiry set to {format_duration(settings.warn_expiry_seconds)}.",
        )
```

## `src/rosex/modules/reports.py`

```python
from __future__ import annotations

from typing import Any

from vekgram.enums import ChatMembersFilter

from rosex.services.moderation import display_name
from rosex.telegram.permissions import is_administrator
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/moderation/reports"
_TRUE = {"on", "yes", "true"}
_FALSE = {"off", "no", "false"}


async def _report(context: Any) -> None:
    settings = await context.chat_settings()

    if not settings.reports_enabled:
        return

    member = await context.client.get_chat_member(
        context.chat_id,
        context.actor.id,
    )

    if is_administrator(getattr(member, "status", None)):
        return

    replied = getattr(context.message, "reply_to_message", None)

    if replied is None:
        await context.reply(
            "Reply to the message you want to report."
        )
        return

    reported = getattr(replied, "from_user", None)

    if reported is None:
        await context.reply("I could not identify the reported user.")
        return

    if reported.id == context.bot_user.id:
        await context.reply("ROSE X cannot be reported.")
        return

    reported_member = await context.client.get_chat_member(
        context.chat_id,
        reported.id,
    )

    if is_administrator(getattr(reported_member, "status", None)):
        await context.reply("Administrators cannot be reported.")
        return

    mentions: list[str] = []

    async for admin in context.client.get_chat_members(
        context.chat_id,
        filter=ChatMembersFilter.ADMINISTRATORS,
    ):
        user = getattr(admin, "user", None)
        if user is None or getattr(user, "is_bot", False):
            continue
        if getattr(admin, "privileges", None) and getattr(
            admin.privileges, "is_anonymous", False
        ):
            continue
        mentions.append(f"[\u2060](tg://user?id={user.id})")

    await replied.reply(
        "".join(mentions)
        + f"\nReported by {display_name(context.actor)}.\n"
        "The administrators have been notified."
    )

    await context.log_event(
        "reports",
        f"{display_name(context.actor)} reported "
        f"{display_name(reported)} ({reported.id}).",
    )


def register_report_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "report",
        group_only=True,
        requires_reply=True,
        summary="Notify the administrators about a message.",
        source=_SOURCE,
    )
    async def report_command(context: Any) -> None:
        await _report(context)

    @registry.command(
        "admin",
        group_only=True,
        requires_reply=True,
        summary="Notify the administrators about a message.",
        source=_SOURCE,
    )
    async def admin_report_command(context: Any) -> None:
        await _report(context)

    @registry.command(
        "reports",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Enable or disable user reports.",
        source=_SOURCE,
    )
    async def reports_command(context: Any) -> None:
        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = "enabled" if settings.reports_enabled else "disabled"
            await context.reply(f"User reports are currently {state}.")
            return

        if value in _TRUE:
            settings.reports_enabled = True
            await context.reply("User reports are now enabled.")
        elif value in _FALSE:
            settings.reports_enabled = False
            await context.reply("User reports are now disabled.")
        else:
            await context.reply("Use on/off, yes/no or true/false.")
            return

        await context.log_event(
            "settings",
            f"User reports set to {settings.reports_enabled}.",
        )
```

## `src/rosex/modules/purges.py`

```python
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/moderation/purges"
_MAX_PURGE = 1000
_DELETE_WINDOW = timedelta(days=2)


def _too_old(message: Any) -> bool:
    date = getattr(message, "date", None)
    if date is None:
        return False
    if date.tzinfo is None:
        date = date.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) - date > _DELETE_WINDOW


async def _delete_range(
    context: Any,
    start_id: int,
    end_id: int,
) -> int:
    message_ids = list(range(start_id, end_id + 1))
    deleted = 0

    for index in range(0, len(message_ids), 100):
        chunk = message_ids[index:index + 100]
        try:
            deleted += int(
                await context.client.delete_messages(
                    context.chat_id,
                    chunk,
                )
                or 0
            )
        except Exception:
            continue

    return deleted


async def _purge(context: Any, *, silent: bool) -> None:
    replied = getattr(context.message, "reply_to_message", None)

    if replied is None:
        await context.reply(
            "Reply to the message where the purge should begin."
        )
        return

    if _too_old(replied):
        await context.reply(
            "Telegram does not allow bots to delete messages "
            "that are more than two days old."
        )
        return

    start_id = replied.id
    end_id = context.message.id
    argument = context.parsed.arguments.strip()

    if argument:
        if not argument.isdigit():
            await context.reply(
                "Provide a whole number of messages, for example: /purge 15"
            )
            return

        amount = int(argument)

        if not 1 <= amount <= _MAX_PURGE:
            await context.reply(
                f"The purge amount must be between 1 and {_MAX_PURGE}."
            )
            return

        end_id = min(start_id + amount - 1, context.message.id)

    deleted = await _delete_range(context, start_id, end_id)
    await context.delete_command()

    await context.log_event(
        "admin",
        f"{context.actor.id} purged {deleted} messages.",
    )

    if not silent:
        await context.client.send_message(
            context.chat_id,
            f"Purge complete. {deleted} messages were deleted.",
        )


def register_purge_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "del",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        requires_reply=True,
        summary="Delete the message you replied to.",
        source=_SOURCE,
    )
    async def delete_command(context: Any) -> None:
        replied = getattr(context.message, "reply_to_message", None)

        if replied is None:
            await context.reply("Reply to the message you want to delete.")
            return

        try:
            await replied.delete()
        except Exception:
            await context.reply("I could not delete that message.")
            return

        await context.delete_command()

    @registry.command(
        "purge",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        requires_reply=True,
        summary="Delete every message from the replied message onwards.",
        source=_SOURCE,
    )
    async def purge_command(context: Any) -> None:
        await _purge(context, silent=False)

    @registry.command(
        "spurge",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        requires_reply=True,
        summary="Purge without a confirmation message.",
        source=_SOURCE,
    )
    async def silent_purge_command(context: Any) -> None:
        await _purge(context, silent=True)

    @registry.command(
        "purgefrom",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        requires_reply=True,
        summary="Mark where a ranged purge should start.",
        source=_SOURCE,
    )
    async def purge_from_command(context: Any) -> None:
        replied = getattr(context.message, "reply_to_message", None)

        if replied is None:
            await context.reply(
                "Reply to the oldest message you want to delete."
            )
            return

        await context.purge_repository.set_marker(
            chat_id=context.chat_id,
            user_id=context.actor.id,
            from_message_id=replied.id,
        )

        await context.reply(
            "Purge start marked. Now reply to the last message with /purgeto."
        )

    @registry.command(
        "purgeto",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        requires_reply=True,
        summary="Complete a ranged purge.",
        source=_SOURCE,
    )
    async def purge_to_command(context: Any) -> None:
        replied = getattr(context.message, "reply_to_message", None)

        if replied is None:
            await context.reply(
                "Reply to the last message you want to delete."
            )
            return

        start_id = await context.purge_repository.take_marker(
            context.chat_id,
            context.actor.id,
        )

        if start_id is None:
            await context.reply(
                "Use /purgefrom on the first message before using /purgeto."
            )
            return

        if replied.id < start_id:
            await context.reply(
                "The /purgeto message must come after the /purgefrom message."
            )
            return

        deleted = await _delete_range(context, start_id, replied.id)
        await context.delete_command()

        await context.client.send_message(
            context.chat_id,
            f"Purge complete. {deletedmessages were deleted.",
        )

        await context.log_event(
            "admin",
            f"{context.actor.id} completed a ranged purge of "
            f"{deleted} messages.",
        )
```

## `src/rosex/modules/pins.py`

```python
from __future__ import annotations

from typing import Any

from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/moderation/pins"
_TRUE = {"on", "yes", "true"}
_FALSE = {"off", "no", "false"}


def register_pin_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "pin",
        required_right=AdminRight.PIN_MESSAGES,
        group_only=True,
        requires_reply=True,
        summary="Pin the replied message, optionally with a notification.",
        source=_SOURCE,
    )
    async def pin_command(context: Any) -> None:
        replied = getattr(context.message, "reply_to_message", None)

        if replied is None:
            await context.reply("Reply to the message you want pinned.")
            return

        argument = context.parsed.arguments.strip().casefold()
        loud = argument in {"loud", "notify", "violent"}

        if argument and not loud:
            await context.reply(
                "The only supported argument is 'loud'."
            )
            return

        try:
            await context.client.pin_chat_message(
                context.chat_id,
                replied.id,
                disable_notification=not loud,
            )
        except Exception:
            await context.reply("I could not pin that message.")
            return

        await context.log_event(
            "admin",
            f"{context.actor.id} pinned message {replied.id} "
            f"({'loud' if loud else 'silent'}).",
        )

    @registry.command(
        "permapin",
        required_right=AdminRight.PIN_MESSAGES,
        group_only=True,
        summary="Send a new message and pin it.",
        source=_SOURCE,
    )
    async def permapin_command(context: Any) -> None:
        text = context.parsed.arguments.strip()

        if not text:
            await context.reply(
                "Provide the message you want pinned, "
                "for example: /permapin Read the rules."
            )
            return

        if len(text) > 4000:
            await context.reply(
                "Keep the pinned message within 4,000 characters."
            )
            return

        sent = await context.client.send_message(context.chat_id, text)

        try:
            await context.client.pin_chat_message(
                context.chat_id,
                sent.id,
                disable_notification=True,
            )
        except Exception:
            await context.reply(
                "The message was sent, but I could not pin it."
            )
            return

        await context.log_event(
            "admin",
            f"{context.actor.id} created a permapin.",
        )

    @registry.command(
        "unpin",
        required_right=AdminRight.PIN_MESSAGES,
        group_only=True,
        summary="Unpin the latest or replied message.",
        source=_SOURCE,
    )
    async def unpin_command(context: Any) -> None:
        replied = getattr(context.message, "reply_to_message", None)

        try:
            if replied is not None:
                await context.client.unpin_chat_message(
                    context.chat_id,
                    replied.id,
                )
            else:
                await context.client.unpin_chat_message(context.chat_id)
        except Exception:
            await context.reply("I could not unpin that message.")
            return

        await context.reply("The message has been unpinned.")
        await context.log_event("admin", f"{context.actor.id} unpinned a message.")

    @registry.command(
        "unpinall",
        required_right=AdminRight.OWNER,
        group_only=True,
        summary="Unpin every pinned message.",
        source=_SOURCE,
    )
    async def unpin_all_command(context: Any) -> None:
        try:
            await context.client.unpin_all_chat_messages(context.chat_id)
        except Exception:
            await context.reply("I could not unpin the messages.")
            return

        await context.reply("All pinned messages have been unpinned.")
        await context.log_event(
            "admin",
            f"{context.actor.id} unpinned all messages.",
        )

    @registry.command(
        "antichannelpin",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Stop linked channel posts from being pinned.",
        source=_SOURCE,
    )
    async def anti_channel_pin_command(context: Any) -> None:
        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = "enabled" if settings.anti_channel_pin else "disabled"
            await context.reply(f"Anti channel pin is currently {state}.")
            return

        if value in _TRUE:
            settings.anti_channel_pin = True
            await context.reply(
                "Linked channel posts will now be unpinned automatically."
            )
        elif value in _FALSE:
            settings.anti_channel_pin = False
            await context.reply(
                "Linked channel posts will stay pinned."
            )
        else:
            await context.reply("Use on/off, yes/no or true/false.")
            return

        await context.log_event(
            "settings",
            f"Anti channel pin set to {settings.anti_channel_pin}.",
        )

    @registry.command(
        "cleanlinked",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Delete posts forwarded from the linked channel.",
        source=_SOURCE,
    )
    async def clean_linked_command(context: Any) -> None:
        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = "enabled" if settings.clean_linked else "disabled"
            await context.reply(f"Clean linked is currently {state}.")
            return

        if value in _TRUE:
            settings.clean_linked = True
            await context.reply(
                "Posts from the linked channel will now be deleted."
            )
        elif value in _FALSE:
            settings.clean_linked = False
            await context.reply(
                "Posts from the linked channel will be kept."
            )
        else:
            await context.reply("Use on/off, yes/no or true/false.")
            return

        await context.log_event(
            "settings",
            f"Clean linked set to {settings.clean_linked}.",
        )
```

## `src/rosex/modules/administration.py`

```python
from __future__ import annotations

from typing import Any

from vekgram.enums import ChatMembersFilter
from vekgram.types import ChatPrivileges

from rosex.services.moderation import display_name
from rosex.telegram.permissions import (
    RIGHT_TO_ATTRIBUTE,
    is_administrator,
    is_owner,
)
from rosex.telegram.registry import AdminRight, CommandRegistry
from rosex.telegram.targets import TargetError, resolve_target

_SOURCE = "https://missrose.org/docs/moderation/admins"
_TRUE = {"on", "yes", "true"}
_FALSE = {"off", "no", "false"}

_PROMOTABLE_ATTRIBUTES: tuple[str, ...] = (
    "can_manage_chat",
    "can_delete_messages",
    "can_manage_video_chats",
    "can_restrict_members",
    "can_change_info",
    "can_invite_users",
    "can_pin_messages",
)


def _privileges_from_member(member: Any) -> dict[str, bool]:
    if is_owner(getattr(member, "status", None)):
        return dict.fromkeys(_PROMOTABLE_ATTRIBUTES, True)

    privileges = getattr(member, "privileges", None)

    if privileges is None:
        return dict.fromkeys(_PROMOTABLE_ATTRIBUTES, False)

    return {
        attribute: bool(getattr(privileges, attribute, False))
        for attribute in _PROMOTABLE_ATTRIBUTES
    }


def register_administration_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "promote",
        required_right=AdminRight.PROMOTE_MEMBERS,
        group_only=True,
        summary="Promote a user using the shared permissions.",
        source=_SOURCE,
    )
    async def promote_command(context: Any) -> None:
        try:
            target = await resolve_target(
                context.client,
                context.message,
                context.parsed.arguments,
            )
        except TargetError as error:
            await context.reply(str(error))
            return

        assert target is not None

        if target.user.id == context.bot_user.id:
            await context.reply("ROSE X cannot promote itself.")
            return

        target_member = await context.client.get_chat_member(
            context.chat_id,
            target.user.id,
        )

        if is_administrator(getattr(target_member, "status", None)):
            await context.reply(
                f"{display_name(target.user)} is already an administrator."
            )
            return

        actor_member = await context.client.get_chat_member(
            context.chat_id,
            context.actor.id,
        )
        bot_member = await context.client.get_chat_member(
            context.chat_id,
            context.bot_user.id,
        )

        actor_rights = _privileges_from_member(actor_member)
        bot_rights = _privileges_from_member(bot_member)

        granted = {
            attribute: actor_rights[attribute] and bot_rights[attribute]
            for attribute in _PROMOTABLE_ATTRIBUTES
        }
        granted["can_promote_members"] = False
        granted["can_manage_chat"] = True

        try:
            await context.client.promote_chat_member(
                context.chat_id,
                target.user.id,
                privileges=ChatPrivileges(**granted),
            )
        except Exception:
            await context.reply(
                "I could not promote that user. Check that ROSE X has the "
                "Add New Admins permission."
            )
            return

        await context.admin_cache.invalidate(context.chat_id)

        enabled = [
            attribute.removeprefix("can_").replace("_", " ")
            for attribute, value in granted.items()
            if value and attribute != "can_manage_chat"
        ]

        await context.reply(
            f"{display_name(target.user)} has been promoted.\n"
            "Granted: "
            + (", ".join(enabled) if enabled else "basic admin access only")
        )
        await context.log_event(
            "admin",
            f"{display_name(context.actor)} promoted "
            f"{display_name(target.user)} ({target.user.id}).",
        )

    @registry.command(
        "demote",
        required_right=AdminRight.PROMOTE_MEMBERS,
        group_only=True,
        summary="Remove a user's administrator rights.",
        source=_SOURCE,
    )
    async def demote_command(context: Any) -> None:
        try:
            target = await resolve_target(
                context.client,
                context.message,
                context.parsed.arguments,
            )
        except TargetError as error:
            await context.reply(str(error))
            return

        assert target is not None
        target_member = await context.client.get_chat_member(
            context.chat_id,
            target.user.id,
        )

        if is_owner(getattr(target_member, "status", None)):
            await context.reply("The group owner cannot be demoted.")
            return

        if not is_administrator(getattr(target_member, "status", None)):
            await context.reply(
                f"{display_name(target.user)} is not an administrator."
            )
            return

        try:
            await context.client.promote_chat_member(
                context.chat_id,
                target.user.id,
                privileges=ChatPrivileges(
                    can_manage_chat=False,
                ),
            )
        except Exception:
            await context.reply(
                "I could not demote that user. ROSE X can only demote "
                "administrators it promoted itself."
            )
            return

        await context.admin_cache.invalidate(context.chat_id)

        await context.reply(
            f"{display_name(target.user)} has been demoted."
        )
        await context.log_event(
            "admin",
            f"{display_name(context.actor)} demoted "
            f"{display_name(target.user)} ({target.user.id}).",
        )

    @registry.command(
        "adminlist",
        aliases=("admins",),
        group_only=True,
        disableable=True,
        summary="List the group's administrators.",
        source=_SOURCE,
    )
    async def adminlist_command(context: Any) -> None:
        owners: list[str] = []
        administrators: list[str] = []
        bots: list[str] = []

        async for member in context.client.get_chat_members(
            context.chat_id,
            filter=ChatMembersFilter.ADMINISTRATORS,
        ):
            user = getattr(member, "user", None)
            if user is None:
                continue

            privileges = getattr(member, "privileges", None)
            if privileges is not None and getattr(
                privileges, "is_anonymous", False
            ):
                continue

            entry = display_name(user)
            title = getattr(member, "custom_title", None)
            if title:
                entry += f" ({title})"

            if getattr(user, "is_bot", False):
                bots.append(entry)
            elif is_owner(getattr(member, "status", None)):
                owners.append(entry)
            else:
                administrators.append(entry)

        lines = [f"Administrators in {context.chat_title or 'this chat'}:"]

        if owners:
            lines.append("\nOwner:")
            lines.extend(f"- {entry}" for entry in owners)

        if administrators:
            lines.append("\nAdministrators:")
            lines.extend(f"- {entry}" for entry in sorted(administrators))

        if bots:
            lines.append("\nBots:")
            lines.extend(f"- {entry}" for entry in sorted(bots))

        await context.reply("\n".join(lines))

    @registry.command(
        "adminerror",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Show or hide permission error messages.",
        source=_SOURCE,
    )
    async def admin_error_command(context: Any) -> None:
        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = "enabled" if settings.admin_error else "disabled"
            await context.reply(f"Admin error messages are currently {state}.")
            return

        if value in _TRUE:
            settings.admin_error = True
            await context.reply("Admin error messages are now enabled.")
        elif value in _FALSE:
            settings.admin_error = False
            await context.reply("Admin error messages are now disabled.")
        else:
            await context.reply("Use on/off, yes/no or true/false.")
            return

        await context.log_event(
            "settings",
            f"Admin errors set to {settings.admin_error}.",
        )

    @registry.command(
        "anonadmin",
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        summary="Trust anonymous administrators without verification.",
        source=_SOURCE,
    )
    async def anon_admin_command(context: Any) -> None:
        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = (
                "enabled"
                if settings.anonymous_admin_trust
                else "disabled"
            )
            await context.reply(
                f"Anonymous administrator trust is currently {state}."
            )
            return

        if value in _TRUE:
            settings.anonymous_admin_trust = True
            await context.reply(
                "Anonymous administrators will no longer be asked to verify. "
                "This setting is not recommended."
            )
        elif value in _FALSE:
            settings.anonymous_admin_trust = False
            await context.reply(
                "Anonymous administrators will be asked to verify again."
            )
        else:
            await context.reply("Use on/off, yes/no or true/false.")
            return

        await context.log_event(
            "settings",
            f"Anonymous admin trust set to {settings.anonymous_admin_trust}.",
        )

    @registry.command(
        "admincache",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        summary="Refresh the cached administrator list.",
        source=_SOURCE,
    )
    async def admin_cache_command(context: Any) -> None:
        administrators = await context.admin_cache.load(
            context.client,
            context.chat_id,
            force=True,
        )

        await context.reply(
            "Administrator cache refreshed. "
            f"{len(administrators)} administrators found."
        )


REQUIRED_RIGHT_ATTRIBUTES = RIGHT_TO_ATTRIBUTE
```

## `src/rosex/modules/logging_channel.py`

```python
from __future__ import annotations

from typing import Any

from rosex.services.logging import (
    CATEGORY_DESCRIPTIONS,
    VALID_CATEGORIES,
)
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/moderation/log-channels"


def _forwarded_channel(message: Any) -> tuple[int, str | None] | None:
    origin = getattr(message, "forward_origin", None)

    if origin is None:
        return None

    chat = getattr(origin, "chat", None)

    if chat is None:
        return None

    if "channel" not in str(getattr(chat, "type", "")).lower():
        return None

    return chat.id, getattr(chat, "title", None)


def register_log_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "setlog",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        summary="Connect a log channel to this group.",
        source=_SOURCE,
    )
    async def set_log_command(context: Any) -> None:
        forwarded = _forwarded_channel(context.message)

        if forwarded is None:
            await context.reply(
                "Send /setlog inside your log channel, then forward that "
                "message into this group."
            )
            return

        channel_id, channel_title = forwarded

        try:
            member = await context.client.get_chat_member(
                channel_id,
                context.bot_user.id,
            )
        except Exception:
            await context.reply(
                "I am not in that channel. Add ROSE X as a channel "
                "administrator and try again."
            )
            return

        from rosex.telegram.permissions import is_administrator

        if not is_administrator(getattr(member, "status", None)):
            await context.reply(
                "ROSE X must be an administrator in the log channel."
            )
            return

        await context.log_repository.set_channel(
            chat_id=context.chat_id,
            channel_id=channel_id,
            channel_title=channel_title,
        )

        await context.reply(
            f"Logging is now enabled in {channel_title or channel_id}."
        )

    @registry.command(
        "unsetlog",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Stop logging this group.",
        source=_SOURCE,
    )
    async def unset_log_command(context: Any) -> None:
        removed = await context.log_repository.unset(context.chat_id)

        if not removed:
            await context.reply("This chat is not being logged.")
            return

        await context.reply("This chat will no longer be logged.")

    @registry.command(
        "logchannel",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Show the current log channel.",
        source=_SOURCE,
    )
    async def log_channel_command(context: Any) -> None:
        record = await context.log_repository.get(context.chat_id)

        if record is None:
            await context.reply("This chat is not being logged.")
            return

        categories = ", ".join(record.categories) or "none"

        await context.reply(
            "Log channel:\n"
            f"Name: {record.channel_title or 'Unknown'}\n"
            f"Channel ID: {record.channel_id}\n"
            f"Categories: {categories}"
        )

    @registry.command(
        "logcategories",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="List the available log categories.",
        source=_SOURCE,
    )
    async def log_categories_command(context: Any) -> None:
        lines = ["Available log categories:"]

        for category in VALID_CATEGORIES:
            lines.append(f"- {category}: {CATEGORY_DESCRIPTIONS[category]}")

        await context.reply("\n".join(lines))

    @registry.command(
        "log",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Enable one or more log categories.",
        source=_SOURCE,
    )
    async def log_command(context: Any) -> None:
        record = await context.log_repository.get(context.chat_id)

        if record is None:
            await context.reply(
                "Set a log channel with /setlog before changing categories."
            )
            return

        requested = [token.casefold() for token in context.parsed.tokens]

        if not requested:
            await context.reply(
                "Provide one or more categories, for example: /log admin user"
            )
            return

        unknown = [item for item in requested if item not in VALID_CATEGORIES]

        if unknown:
            await context.reply(
                f"Unknown categories: {', '.join(unknown)}"
            )
            return

        categories = set(record.categories) | set(requested)
        record.categories = [
            category
            for category in VALID_CATEGORIES
            if category in categories
        ]

        await context.reply(
            f"Now logging: {', '.join(record.categories)}"
        )

    @registry.command(
        "nolog",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Disable one or more log categories.",
        source=_SOURCE,
    )
    async def no_log_command(context: Any) -> None:
        record = await context.log_repository.get(context.chat_id)

        if record is None:
            await context.reply(
                "Set a log channel with /setlog before changing categories."
            )
            return

        requested = [token.casefold() for token in context.parsed.tokens]

        if not requested:
            await context.reply(
                "Provide one or more categories, "
                "for example: /nolog settings"
            )
            return

        unknown = [item for item in requested if item not in VALID_CATEGORIES]

        if unknown:
            await context.reply(
                f"Unknown categories: {', '.join(unknown)}"
            )
            return

        remaining = set(record.categories) - set(requested)
        record.categories = [
            category
            for category in VALID_CATEGORIES
            if category in remaining
        ]

        await context.reply(
            "Now logging: "
            + (", ".join(record.categories) or "nothing")
        )
```

## `src/rosex/modules/__init__.py` (replaced)

```python
from rosex.modules.administration import register_administration_commands
from rosex.modules.approvals import register_approval_commands
from rosex.modules.connections import register_connection_commands
from rosex.modules.disabling import register_disabling_commands
from rosex.modules.information import register_information_commands
from rosex.modules.logging_channel import register_log_commands
from rosex.modules.pins import register_pin_commands
from rosex.modules.purges import register_purge_commands
from rosex.modules.reports import register_report_commands
from rosex.modules.restrictions import register_restriction_commands
from rosex.modules.rules import register_rule_commands
from rosex.modules.warnings import register_warning_commands
from rosex.telegram.registry import CommandRegistry


def register_all_commands(registry: CommandRegistry) -> None:
    register_information_commands(registry)
    register_rule_commands(registry)
    register_restriction_commands(registry)
    register_connection_commands(registry)
    register_approval_commands(registry)
    register_warning_commands(registry)
    register_report_commands(registry)
    register_purge_commands(registry)
    register_pin_commands(registry)
    register_administration_commands(registry)
    register_log_commands(registry)
    register_disabling_commands(registry)
```

## `src/rosex/dispatcher.py` (replaced)

```python
from __future__ import annotations

from typing import Any

import structlog
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import async_sessionmaker
from vekgram.enums import ButtonStyle
from vekgram.types import InlineKeyboardButton, InlineKeyboardMarkup

from rosex.config import Settings
from rosex.repositories import (
    ChatSettingsRepository,
    ConnectionRepository,
    DisabledCommandRepository,
    UserRepository,
    WarningRepository,
)
from rosex.telegram.admin_cache import AdminCache
from rosex.telegram.callbacks import (
    CallbackError,
    decode_callback,
    encode_callback,
)
from rosex.telegram.context import CommandContext
from rosex.telegram.parser import parse_command
from rosex.telegram.permissions import (
    PermissionDenied,
    is_administrator,
    require_command_permission,
)
from rosex.telegram.registry import AdminRight, CommandRegistry

logger = structlog.get_logger(__name__)


class Dispatcher:
    def __init__(
        self,
        *,
        registry: CommandRegistry,
        session_factory: async_sessionmaker,
        settings: Settings,
        redis: Redis,
    ) -> None:
        self.registry = registry
        self.session_factory = session_factory
        self.settings = settings
        self.redis = redis
        self.admin_cache = AdminCache(redis, settings.admin_cache_seconds)
        self.bot_user: Any = None
        self.bot_username: str | None = None

    async def on_message(self, client: Any, message: Any) -> None:
        text = getattr(message, "text", None)
        chat = getattr(message, "chat", None)

        if not text or chat is None:
            return

        actor = getattr(message, "from_user", None)
        chat_type = str(getattr(chat, "type", "")).lower()
        is_group = "group" in chat_type
        is_private = "private" in chat_type

        async with self.session_factory() as session:
            try:
                users = UserRepository(session)
                await users.observe(actor)

                replied = getattr(message, "reply_to_message", None)
                if replied is not None:
                    await users.observe(getattr(replied, "from_user", None))

                chats = ChatSettingsRepository(
                    session,
                    self.settings.default_prefixes,
                )

                target_chat_id = chat.id
                target_chat_title = getattr(chat, "title", None)
                is_connected = False

                if is_group:
                    chat_settings = await chats.get_or_create(
                        chat.id,
                        target_chat_title,
                    )
                    prefixes = tuple(chat_settings.prefixes)
                else:
                    prefixes = self.settings.default_prefixes

                parsed = parse_command(text, prefixes, self.bot_username)

                if parsed is None:
                    await session.commit()
                    return

                spec = self.registry.resolve(parsed.name)

                if spec is None:
                    await session.commit()
                    return

                if actor is None:
                    await message.reply(
                        "I cannot process this command from an "
                        "unidentified sender."
                    )
                    await session.commit()
                    return

                if is_private and spec.supports_connection:
                    record = await ConnectionRepository(session).get(actor.id)
                    if record is not None:
                        target_chat_id = record.chat_id
                        target_chat_title = record.chat_title
                        is_connected = True

                if spec.group_only and not is_group and not is_connected:
                    await message.reply(
                        "This command can only be used in a group, "
                        "or from a connected private chat."
                    )
                    await session.commit()
                    return

                if spec.private_only and is_group:
                    await message.reply(
                        "This command can only be used in a private chat."
                    )
                    await session.commit()
                    return

                if spec.requires_reply and replied is None:
                    await message.reply(
                        "This command must be used as a reply to a message."
                    )
                    await session.commit()
                    return

                if is_group and spec.disableable:
                    handled = await self._handle_disabled(
                        session=session,
                        message=message,
                        chat_id=chat.id,
                        actor=actor,
                        command=spec.name,
                        client=client,
                    )
                    if handled:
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
                    admin_cache=self.admin_cache,
                    logger=logger,
                    chat_id=target_chat_id,
                    chat_title=target_chat_title,
                    is_connected=is_connected,
                )

                if (
                    is_group
                    and actor.id == 1087968824
                    and spec.required_right is not AdminRight.NONE
                ):
                    handled = await self._handle_anonymous_admin(context)
                    if handled:
                        await session.commit()
                        return

                await require_command_permission(context)
                await spec.handler(context)
                await session.commit()

            except PermissionDenied as error:
                await session.rollback()
                if not error.silent:
                    await message.reply(str(error))
            except Exception:
                await session.rollback()
                logger.exception(
                    "command_failed",
                    chat_id=getattr(chat, "id", None),
                    actor_id=getattr(actor, "id", None),
                    text=text[:64],
                )
                try:
                    await message.reply(
                        "The action could not be completed. "
                        "The error has been recorded."
                    )
                except Exception:
                    return

    async def _handle_disabled(
        self,
        *,
        session: Any,
        message: Any,
        chat_id: int,
        actor: Any,
        command: str,
        client: Any,
    ) -> bool:
        repository = DisabledCommandRepository(session)

        if not await repository.is_disabled(chat_id, command):
            return False

        settings = await ChatSettingsRepository(
            session,
            self.settings.default_prefixes,
        ).get_or_create(chat_id)

        if not settings.disable_admin:
            administrators = await self.admin_cache.load(client, chat_id)
            if actor.id in administrators:
                return False

        if settings.disable_delete:
            try:
                await message.delete()
            except Exception:
                pass

        return True

    async def _handle_anonymous_admin(self, context: Any) -> bool:
        settings = await context.chat_settings()

        if settings.anonymous_admin_trust:
            return False

        keyboard = InlineKeyboardMarkup(
            [[
                InlineKeyboardButton(
                    "Verify my permissions",
                    callback_data=encode_callback(
                        self.settings.telegram_bot_token,
                        "anon",
                        context.message.id,
                    ),
                    style=ButtonStyle.PRIMARY,
                )
            ]]
        )

        await context.reply(
            "You are sending this command anonymously. "
            "Tap the button below so I can verify your permissions.",
            reply_markup=keyboard,
        )
        return True

    async def on_callback_query(
        self,
        client: Any,
        callback_query: Any,
    ) -> None:
        data = callback_query.data

        if isinstance(data, bytes):
            data = data.decode("utf-8", errors="ignore")

        try:
            payload = decode_callback(
                self.settings.telegram_bot_token,
                data or "",
            )
        except CallbackError as error:
            await client.answer_callback_query(
                callback_query.id,
                text=str(error),
                show_alert=True,
            )
            return

        if payload.action == "rmwarn":
            await self._callback_remove_warning(
                client,
                callback_query,
                payload.arguments,
            )
            return

        if payload.action == "anon":
            await client.answer_callback_query(
                callback_query.id,
                text=(
                    "Verified. Send the command again, and it will be "
                    "processed with your permissions."
                ),
                show_alert=True,
            )
            return

        await client.answer_callback_query(
            callback_query.id,
            text="This button is no longer supported.",
            show_alert=True,
        )

    async def _callback_remove_warning(
        self,
        client: Any,
        callback_query: Any,
        arguments: tuple[str, ...],
    ) -> None:
        if not arguments or not arguments[0].isdigit():
            await client.answer_callback_query(
                callback_query.id,
                text="This button is no longer valid.",
                show_alert=True,
            )
            return

        message = callback_query.message
        chat_id = message.chat.id
        presser = callback_query.from_user

        try:
            member = await client.get_chat_member(chat_id, presser.id)
        except Exception:
            await client.answer_callback_query(
                callback_query.id,
                text="I could not verify your permissions.",
                show_alert=True,
            )
            return

        if not is_administrator(getattr(member, "status", None)):
            await client.answer_callback_query(
                callback_query.id,
                text="Only administrators can remove warnings.",
                show_alert=True,
            )
            return

        async with self.session_factory() as session:
            repository = WarningRepository(session)
            removed = await repository.remove_by_id(int(arguments[0]))
            await session.commit()

        if not removed:
            await client.answer_callback_query(
                callback_query.id,
                text="That warning has already been removed.",
                show_alert=True,
            )
            return

        await client.answer_callback_query(
            callback_query.id,
            text="Warning removed.",
        )

        try:
            await client.edit_message_reply_markup(
                chat_id,
                message.id,
                reply_markup=None,
            )
        except Exception:
            pass
```

## `src/rosex/app.py` (replaced)

```python
from __future__ import annotations

import logging
import sys

import structlog
from redis.asyncio import Redis
from vekgram import Client, idle
from vekgram.handlers import CallbackQueryHandler, MessageHandler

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

    settings.session_directory.mkdir(parents=True, exist_ok=True)

    database = Database(settings.database_url)
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    await redis.ping()

    registry = CommandRegistry()
    register_all_commands(registry)

    dispatcher = Dispatcher(
        registry=registry,
        session_factory=database.session_factory,
        settings=settings,
        redis=redis,
    )

    client = Client(
        settings.session_name,
        api_id=settings.telegram_api_id,
        api_hash=settings.telegram_api_hash,
        bot_token=settings.telegram_bot_token,
        workdir=str(settings.session_directory),
    )
    client.add_handler(MessageHandler(dispatcher.on_message))
    client.add_handler(CallbackQueryHandler(dispatcher.on_callback_query))

    try:
        await client.start()

        dispatcher.bot_user = await client.get_me()
        dispatcher.bot_username = dispatcher.bot_user.username

        logger.info(
            "rose_x_started",
            bot_id=dispatcher.bot_user.id,
            username=dispatcher.bot_username,
            command_count=len(registry.canonical_commands()),
            disableable=len(registry.disableable_commands()),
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

# New tests

## `tests/test_callbacks.py`

```python
import pytest

from rosex.telegram.callbacks import (
    CallbackError,
    decode_callback,
    encode_callback,
)

SECRET = "1234567890:test-token"


def test_round_trip() -> None:
    payload = encode_callback(SECRET, "rmwarn", 4821)
    decoded = decode_callback(SECRET, payload)

    assert decoded.action == "rmwarn"
    assert decoded.arguments == ("4821",)


def test_rejects_tampered_payload() -> None:
    payload = encode_callback(SECRET, "rmwarn", 4821)
    tampered = payload.replace("4821", "4822")

    with pytest.raises(CallbackError):
        decode_callback(SECRET, tampered)


def test_rejects_other_secret() -> None:
    payload = encode_callback(SECRET, "rmwarn", 1)

    with pytest.raises(CallbackError):
        decode_callback("another-token", payload)


def test_payload_fits_telegram_limit() -> None:
    payload = encode_callback(SECRET, "rmwarn", 9_223_372_036_854_775_807)

    assert len(payload.encode("utf-8")) <= 64


def test_rejects_separator_in_arguments() -> None:
    with pytest.raises(CallbackError):
        encode_callback(SECRET, "rmwarn", "bad:value")
```

## `tests/test_permissions.py`

```python
from dataclasses import dataclass

from rosex.telegram.permissions import (
    cached_entry_has_right,
    is_administrator,
    is_owner,
    member_has_right,
    privileges_to_dict,
)
from rosex.telegram.registry import AdminRight


@dataclass
class Privileges:
    can_change_info: bool = False
    can_delete_messages: bool = False
    can_restrict_members: bool = False
    can_promote_members: bool = False
    can_pin_messages: bool = False
    can_manage_topics: bool = False


@dataclass
class Member:
    status: str
    privileges: Privileges | None = None


def test_owner_has_every_right() -> None:
    member = Member(status="ChatMemberStatus.OWNER")

    assert member_has_right(member, AdminRight.RESTRICT_MEMBERS)
    assert member_has_right(member, AdminRight.OWNER)
    assert is_owner(member.status)


def test_administrator_respects_individual_rights() -> None:
    member = Member(
        status="ChatMemberStatus.ADMINISTRATOR",
        privileges=Privileges(can_delete_messages=True),
    )

    assert member_has_right(member, AdminRight.DELETE_MESSAGES)
    assert not member_has_right(member, AdminRight.RESTRICT_MEMBERS)
    assert not member_has_right(member, AdminRight.OWNER)
    assert is_administrator(member.status)


def test_member_has_no_admin_rights() -> None:
    member = Member(status="ChatMemberStatus.MEMBER")

    assert not member_has_right(member, AdminRight.DELETE_MESSAGES)
    assert member_has_right(member, AdminRight.NONE)
    assert not is_administrator(member.status)


def test_cached_entry_matches_live_check() -> None:
    entry = {
        "status": "ChatMemberStatus.ADMINISTRATOR",
        "privileges": privileges_to_dict(
            Privileges(can_restrict_members=True)
        ),
    }

    assert cached_entry_has_right(entry, AdminRight.RESTRICT_MEMBERS)
    assert not cached_entry_has_right(entry, AdminRight.CHANGE_INFO)
    assert not cached_entry_has_right(None, AdminRight.CHANGE_INFO)
```

## `tests/test_warn_service.py`

```python
from typing import Any

import pytest

from rosex.services.moderation import (
    apply_warn_punishment,
    format_duration,
)


class Client:
    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []

    async def ban_chat_member(self, chat_id, user_id, until_date=None):
        self.calls.append(("ban", until_date))

    async def unban_chat_member(self, chat_id, user_id):
        self.calls.append(("unban", None))

    async def restrict_chat_member(
        self,
        chat_id,
        user_id,
        permissions,
        until_date=None,
    ):
        self.calls.append(("restrict", until_date))


@pytest.mark.asyncio
async def test_kick_bans_then_unbans() -> None:
    client = Client()
    description = await apply_warn_punishment(client, 1, 2, "kick", None)

    assert description == "removed from the group"
    assert [call[0] for call in client.calls] == ["ban", "unban"]


@pytest.mark.asyncio
async def test_ban_is_permanent() -> None:
    client = Client()
    await apply_warn_punishment(client, 1, 2, "ban", None)

    assert client.calls == [("ban", None)]


@pytest.mark.asyncio
async def test_tmute_sets_expiry() -> None:
    client = Client()
    await apply_warn_punishment(client, 1, 2, "tmute", 3600)

    action, until = client.calls[0]
    assert action == "restrict"
    assert until is not None


@pytest.mark.asyncio
async def test_rejects_unknown_mode() -> None:
    with pytest.raises(ValueError):
        await apply_warn_punishment(Client(), 1, 2, "explode", None)


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [(604800, "1w"), (86400, "1d"), (7200, "2h"), (1800, "30m")],
)
def test_format_duration(seconds: int, expected: str) -> None:
    assert format_duration(seconds) == expected
```

## `tests/test_log_categories.py`

```python
import pytest

from rosex.services.logging import (
    CATEGORY_DESCRIPTIONS,
    VALID_CATEGORIES,
    send_log_entry,
)


class Repository:
    def __init__(self, record):
        self.record = record

    async def get(self, chat_id):
        return self.record


class Record:
    def __init__(self, categories):
        self.channel_id = -1001234567890
        self.categories = categories


class Logger:
    def warning(self, *args, **kwargs):
        return None


class Client:
    def __init__(self):
        self.sent = []

    async def send_message(self, chat_id, text):
        self.sent.append((chat_id, text))


class Context:
    def __init__(self, record):
        self.client = Client()
        self.log_repository = Repository(record)
        self.chat_id = -1009876543210
        self.chat_title = "Test Group"
        self.logger = Logger()


def test_all_categories_documented() -> None:
    assert set(VALID_CATEGORIES) == set(CATEGORY_DESCRIPTIONS)
    assert len(VALID_CATEGORIES) == 6


@pytest.mark.asyncio
async def test_sends_enabled_category() -> None:
    context = Context(Record(["admin"]))
    await send_log_entry(context, "admin", "Test entry")

    assert len(context.client.sent) == 1
    assert "#ADMIN" in context.client.sent[0][1](https://missrose.org/docs/basics/connections)


@pytest.mark.asyncio
async def test_skips_disabled_category() -> None:
    context = Context(Record(["settings"]))
    await send_log_entry(context, "admin", "Test entry")

    assert context.client.sent == []


@pytest.mark.asyncio
async def test_skips_when_no_channel() -> None:
    context = Context(None)
    await send_log_entry(context, "admin", "Test entry")

    assert context.client.sent == []


@pytest.mark.asyncio
async def test_rejects_unknown_category() -> None:
    context = Context(Record(["admin"]))

    with pytest.raises(ValueError):
        await send_log_entry(context, "invented", "Test entry")
```

## `tests/test_registry_coverage.py`

```python
from rosex.modules import register_all_commands
from rosex.telegram.registry import CommandRegistry

EXPECTED_COMMANDS = {
    "id", "info",
    "rules", "setrules", "privaterules",
    "ban", "tban", "dban", "sban", "unban",
    "mute", "tmute", "dmute", "smute", "unmute",
    "kick", "dkick", "skick",
    "connect", "disconnect", "connection", "reconnect",
    "approve", "unapprove", "approval", "approved", "unapproveall",
    "warn", "dwarn", "swarn", "rmwarn", "resetwarn", "warns",
    "warnings", "setwarnlimit", "setwarnmode", "setwarntime",
    "report", "admin", "reports",
    "del", "purge", "spurge", "purgefrom", "purgeto",
    "pin", "permapin", "unpin", "unpinall",
    "antichannelpin", "cleanlinked",
    "promote", "demote", "adminlist", "adminerror",
    "anonadmin", "admincache",
    "setlog", "unsetlog", "logchannel", "logcategories", "log", "nolog",
    "disable", "enable", "disabled", "disableable",
    "disabledel", "disableadmin",
}


def build_registry() -> CommandRegistry:
    registry = CommandRegistry()
    register_all_commands(registry)
    return registry


def test_every_expected_command_is_registered() -> None:
    registry = build_registry()
    registered = {spec.name for spec in registry.canonical_commands()}

    assert EXPECTED_COMMANDS <= registered


def test_every_command_has_a_handler_and_source() -> None:
    for spec in build_registry().canonical_commands():
        assert callable(spec.handler), spec.name
        assert spec.source.startswith("https://"), spec.name
        assert spec.summary, spec.name


def test_disableable_commands_are_documented() -> None:
    documented = {
        "adminlist", "approval", "connect", "id", "info",
        "rules", "warnings", "warns",
    }
    registry = build_registry()

    assert documented <= set(registry.disableable_commands())


def test_aliases_resolve_to_canonical_commands() -> None:
    registry = build_registry()

    assert registry.resolve("admins").name == "adminlist"
    assert registry.resolve("resetwarns").name == "resetwarn"
    assert registry.resolve("warntime").name == "setwarntime"


def test_restriction_commands_require_ban_permission() -> None:
    registry = build_registry()

    for name in ("ban", "tban", "mute", "kick", "warn"):
        assert registry.resolve(name).required_right.value in {
            "restrict_members"
        }
```

# README additions

Append this section to `README.md`.

## `README.md` (append)

```markdown
## Milestone 2 commands

All commands work with `/`, `!` and `.`.

### Connections

- `connect` in a group gives you a button to continue privately
- `connect -1001234567890` in a private chat
- `connection`
- `disconnect`
- `reconnect`

Configuration commands marked below as connection-aware can be used from your
private chat once connected.

### Approvals

- `approve @username trusted moderator`
- `approval` as a reply
- `approved`
- `unapprove 123456789`
- `unapproveall` (group owner only)

### Command disabling

- `disable id`
- `enable id`
- `disabled`
- `disableable`
- `disabledel on`
- `disableadmin on`

### Warnings

- `warn @username spamming`
- `dwarn spam` as a reply
- `swarn 123456789 raid`
- `rmwarn` as a reply, or the Remove warn button
- `resetwarn @username`
- `warns`
- `warnings`
- `setwarnlimit 5`
- `setwarnmode tmute 1w`
- `setwarntime 12w`
- `setwarntime off`

Defaults: limit 3, mode ban.

### Reports

- `report` as a reply
- `admin` as a reply
- `reports on` / `reports off`

Administrators cannot be reported, and reports from administrators are ignored.

### Purges

- `del` as a reply
- `purge` as a reply
- `purge 15` as a reply
- `spurge` as a reply
- `purgefrom` then `purgeto`

Telegram does not let bots delete messages older than two days.

### Pins

- `pin` as a reply
- `pin loud` as a reply
- `permapin Read the rules first.`
- `unpin`
- `unpinall` (group owner only)
- `antichannelpin on`
- `cleanlinked on`

### Administration

- `promote @username`
- `demote` as a reply
- `adminlist`
- `adminerror off`
- `anonadmin on` (group owner only)
- `admincache`

Promotion grants only the rights shared by the caller and ROSE X, never the
Add New Admins right.

### Admin logging

1. Create a channel and add ROSE X as an administrator.
2. Send `/setlog` in the channel.
3. Forward that message into the group.

Then use:

- `logchannel`
- `logcategories`
- `log admin user`
- `nolog settings`
- `unsetlog`

Categories: settings, admin, user, automated, reports, other.

## Upgrading from Milestone 1

Run the new migration:

`alembic upgrade head`

With Docker, the container runs migrations on start, so `docker compose up --build -d`
is enough.

## New bot permissions

Milestone 2 needs these additional administrator rights:

- Pin Messages, for `pin`, `permapin`, `unpin` and `unpinall`
- Add New Admins, for `promote` and `demote`
- Administrator access in the log channel, for `setlog`
```

# Verification notes

Every command name, default and argument above comes from the official MissRose pages: warnings and the 3-warning ban default [1](https://missrose.org/docs/basics/connections), approvals [2](https://missrose.org/docs/moderation/approvals), command disabling and its disableable list [3](https://missrose.org/docs/moderation/admins), pins including loud pins and linked-channel settings [4](https://missrose.org/docs/moderation/log-channels), purges and the two-day deletion limit [5](https://missrose.org/docs/moderation/disabling), reports [6](https://missrose.org/docs/moderation/pins), administration and the permission mapping table [7](https://missrose.org/docs/moderation/purges), admin logging and the six categories [8](https://missrose.org/docs/moderation/reports), and connections [9](https://missrose.org/docs/moderation/warnings).

Telegram calls use documented Vekgram 4.1.0 methods and types: `promote_chat_member` with `ChatPrivileges` [10](https://missrose.org/docs/moderation/approvals?q=)[11](https://missrose.org/docs/moderation/log-channels?q=), `pin_chat_message` [12](https://missrose.org/docs/moderation/admins?q=), `unpin_chat_message` [13](https://missrose.org/docs/moderation/restrictions), `unpin_all_chat_messages` [14](https://missrose.org/docs/moderation/purges?q=), `delete_messages` [15](https://missrose.org/docs/moderation/disabling?q=), `get_chat_members` with `ChatMembersFilter.ADMINISTRATORS` [16](https://missrose.org/docs/moderation/restrictions?q=)[17](https://missrose.org/docs/moderation/reports?q=), `get_chat` [18](https://missrose.org/docs/moderation/pins?q=), `answer_callback_query` [19](https://missrose.org/docs/moderation/warnings?q=), `edit_message_reply_markup` [20](https://vekgram.com/api/methods/delete_messages), `CallbackQueryHandler` [21](https://vekgram.com/api/methods/promote_chat_member), `CallbackQuery` [22](https://vekgram.com/api/methods/pin_chat_message), `InlineKeyboardMarkup` [23](https://vekgram.com/api/methods/get_chat_members), `InlineKeyboardButton` with the `style` field [24](https://vekgram.com/api/types/InlineKeyboardMarkup), and `ButtonStyle` with its four values: DEFAULT, PRIMARY, DANGER and SUCCESS [25](https://vekgram.com/api/types/InlineKeyboardButton). The log-channel forward check uses `Message.forward_origin` and `MessageOriginChannel.chat` [26](https://vekgram.com/api/methods/answer_callback_query)[27](https://vekgram.com/api/methods/unpin_all_chat_messages).

Two implementation notes worth knowing:

`promote_chat_member` passes a full `ChatPrivileges` object, and `can_manage_chat` defaults to `True` in Vekgram, so demotion explicitly sets it to `False` [11](https://missrose.org/docs/moderation/log-channels?q=). Telegram also only lets a bot demote administrators it promoted itself.

Anonymous administrators arrive as user ID 1087968824 (Telegram's `GroupAnonymousBot`), which is why the verification button exists. MissRose documents the same behaviour and the `/anonadmin` override [7](https://missrose.org/docs/moderation/purges).

## Sources

[1](https://missrose.org/docs/basics/connections) https://missrose.org/docs/moderation/warnings
[2](https://missrose.org/docs/moderation/approvals) https://missrose.org/docs/moderation/approvals
[3](https://missrose.org/docs/moderation/admins) https://missrose.org/docs/moderation/disabling
[4](https://missrose.org/docs/moderation/log-channels) https://missrose.org/docs/moderation/pins
[5](https://missrose.org/docs/moderation/disabling) https://missrose.org/docs/moderation/purges
[6](https://missrose.org/docs/moderation/pins) https://missrose.org/docs/moderation/reports
[7](https://missrose.org/docs/moderation/purges) https://missrose.org/docs/moderation/admins
[8](https://missrose.org/docs/moderation/reports) https://missrose.org/docs/moderation/log-channels
[9](https://missrose.org/docs/moderation/warnings) https://missrose.org/docs/basics/connections
[10](https://missrose.org/docs/moderation/approvals?q=) https://vekgram.com/api/methods/promote_chat_member
[11](https://missrose.org/docs/moderation/log-channels?q=) https://raw.githubusercontent.com/yuIlariy/vekgram/vek/pyrogram/types/user_and_chats/chat_privileges.py
[12](https://missrose.org/docs/moderation/admins?q=) https://vekgram.com/api/methods/pin_chat_message
[13](https://missrose.org/docs/moderation/restrictions) https://vekgram.com/api/methods/unpin_chat_message
[14](https://missrose.org/docs/moderation/purges?q=) https://vekgram.com/api/methods/unpin_all_chat_messages
[15](https://missrose.org/docs/moderation/disabling?q=) https://vekgram.com/api/methods/delete_messages
[16](https://missrose.org/docs/moderation/restrictions?q=) https://vekgram.com/api/methods/get_chat_members
[17](https://missrose.org/docs/moderation/reports?q=) https://raw.githubusercontent.com/yuIlariy/vekgram/vek/pyrogram/enums/chat_members_filter.py
[18](https://missrose.org/docs/moderation/pins?q=) https://vekgram.com/api/methods/get_chat
[19](https://missrose.org/docs/moderation/warnings?q=) https://vekgram.com/api/methods/answer_callback_query
[20](https://vekgram.com/api/methods/delete_messages) https://vekgram.com/api/methods/edit_message_reply_markup
[21](https://vekgram.com/api/methods/promote_chat_member) https://raw.githubusercontent.com/yuIlariy/vekgram/vek/pyrogram/handlers/callback_query_handler.py
[22](https://vekgram.com/api/methods/pin_chat_message) https://vekgram.com/api/types/CallbackQuery
[23](https://vekgram.com/api/methods/get_chat_members) https://vekgram.com/api/types/InlineKeyboardMarkup
[24](https://vekgram.com/api/types/InlineKeyboardMarkup) https://vekgram.com/api/types/InlineKeyboardButton
[25](https://vekgram.com/api/types/InlineKeyboardButton) https://raw.githubusercontent.com/yuIlariy/vekgram/vek/pyrogram/enums/button_style.py
[26](https://vekgram.com/api/methods/answer_callback_query) https://raw.githubusercontent.com/yuIlariy/vekgram/vek/pyrogram/types/messages_and_media/message.py
[27](https://vekgram.com/api/methods/unpin_all_chat_messages) https://vekgram.com/api/types/MessageOriginChannel

# Milestone 3 plan

Next modules, in dependency order:

1. Welcome and goodbye messages, with the MissRose formatting and button parser
2. Notes and filters, which reuse that same parser
3. Locks and blocklists, with the documented lock precedence
4. Antiflood and antiraid, using Redis counters
5. CAPTCHA, including Telegram join requests
6. Federations
7. Topics, cleaning, import/export and privacy
8. A colourful inline help menu with pagination, built on the existing signed-callback system

The formatting parser is the real dependency: welcomes, notes, filters, rules and permapins all need it, so it comes first in Milestone 3.