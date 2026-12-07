# ROSE X Milestone 4 Automated Moderation Patch

## Summary

This patch adds the next remaining command set:

- **Locks:** `/locks`, `/locks list`, `/locktypes`, `/lock`, `/unlock`, `/lockwarns`, `/allowlist`, `/rmallowlist`, `/rmallowlistall`
- **Blocklists:** `/addblocklist`, `/rmblocklist`, `/rmblocklistall`, `/blocklist`, `/blocklistmode`, `/blocklistdelete`, `/setblocklistreason`, `/resetblocklistreason`
- **Antiflood:** `/flood`, `/setflood`, `/setfloodtimer`, `/setfloodmode`, `/clearflood`
- **AntiRaid:** `/antiraid`, `/raidtime`, `/raidactiontime`, `/autoantiraid`

This patch also changes the passive message pipeline so moderation runs in the correct order:

```text
Locks
→ Blocklists
→ Antiflood
→ Notes
→ Filters
```

Locks take precedence over blocklists, matching MissRose’s documented rule [1][2].

Reaction locks and outside-reaction locks are **listed as planned but not enforced yet**, because the currently verified Vekgram documentation does not expose a stable reaction-update handler. The patch does not claim those lock types as working.

---

# 1. Migration

## `migrations/versions/0004_automated_moderation.py`

```python
"""Create automated moderation tables.

Revision ID: 0004_automated_moderation
Revises: 0003_content_modules
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_automated_moderation"
down_revision: str | Sequence[str] | None = "0003_content_modules"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "chat_settings",
        sa.Column(
            "lock_warns",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )

    op.create_table(
        "antiflood_settings",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("consecutive_limit", sa.Integer(), nullable=True),
        sa.Column("timer_limit", sa.Integer(), nullable=True),
        sa.Column("timer_seconds", sa.Integer(), nullable=True),
        sa.Column("mode", sa.String(length=16), nullable=False, server_default="tmute"),
        sa.Column("mode_seconds", sa.Integer(), nullable=True, server_default="600"),
        sa.Column("clear_flood", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id"),
    )

    op.create_table(
        "antiraid_settings",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("raid_duration_seconds", sa.Integer(), nullable=False, server_default="21600"),
        sa.Column("raid_action_seconds", sa.Integer(), nullable=False, server_default="3600"),
        sa.Column("auto_threshold", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id"),
    )

    op.create_table(
        "lock_settings",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("lock_type", sa.String(length=32), nullable=False),
        sa.Column("mode", sa.String(length=16), nullable=False, server_default="nothing"),
        sa.Column("mode_seconds", sa.Integer(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id", "lock_type"),
    )

    op.create_table(
        "lock_allowlist",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("item", sa.String(length=255), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id", "item"),
    )

    op.create_table(
        "blocklist_settings",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("mode", sa.String(length=16), nullable=False, server_default="nothing"),
        sa.Column("mode_seconds", sa.Integer(), nullable=True),
        sa.Column("delete_message", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("default_reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id"),
    )

    op.create_table(
        "blocklist_entries",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("trigger", sa.String(length=255), nullable=False),
        sa.Column("match_mode", sa.String(length=16), nullable=False),
        sa.Column("entry_type", sa.String(length=24), nullable=False, server_default="text"),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("mode", sa.String(length=16), nullable=True),
        sa.Column("mode_seconds", sa.Integer(), nullable=True),
        sa.Column("silent", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "chat_id",
            "trigger",
            "entry_type",
            name="uq_blocklist_chat_trigger_type",
        ),
    )
    op.create_index(
        "ix_blocklist_entries_chat",
        "blocklist_entries",
        ["chat_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_blocklist_entries_chat", table_name="blocklist_entries")
    op.drop_table("blocklist_entries")
    op.drop_table("blocklist_settings")
    op.drop_table("lock_allowlist")
    op.drop_table("lock_settings")
    op.drop_table("antiraid_settings")
    op.drop_table("antiflood_settings")
    op.drop_column("chat_settings", "lock_warns")
```

## `migrations/env.py` patch

Add these imports after `from rosex.models import Base` so Alembic sees every model:

```python
import rosex.models_content  # noqa: F401
import rosex.models_automod  # noqa: F401
```

---

# 2. Models

## `src/rosex/models_automod.py`

```python
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from rosex.models import Base


class AntifloodSettings(Base):
    __tablename__ = "antiflood_settings"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    consecutive_limit: Mapped[int | None] = mapped_column(Integer)
    timer_limit: Mapped[int | None] = mapped_column(Integer)
    timer_seconds: Mapped[int | None] = mapped_column(Integer)
    mode: Mapped[str] = mapped_column(String(16), default="tmute", nullable=False)
    mode_seconds: Mapped[int | None] = mapped_column(Integer, default=600)
    clear_flood: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class AntiRaidSettings(Base):
    __tablename__ = "antiraid_settings"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    raid_duration_seconds: Mapped[int] = mapped_column(Integer, default=21600, nullable=False)
    raid_action_seconds: Mapped[int] = mapped_column(Integer, default=3600, nullable=False)
    auto_threshold: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class LockSetting(Base):
    __tablename__ = "lock_settings"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    lock_type: Mapped[str] = mapped_column(String(32), primary_key=True)
    mode: Mapped[str] = mapped_column(String(16), default="nothing", nullable=False)
    mode_seconds: Mapped[int | None] = mapped_column(Integer)
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class LockAllowlist(Base):
    __tablename__ = "lock_allowlist"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    item: Mapped[str] = mapped_column(String(255), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class BlocklistSettings(Base):
    __tablename__ = "blocklist_settings"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    mode: Mapped[str] = mapped_column(String(16), default="nothing", nullable=False)
    mode_seconds: Mapped[int | None] = mapped_column(Integer)
    delete_message: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    default_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class BlocklistEntry(Base):
    __tablename__ = "blocklist_entries"
    __table_args__ = (
        UniqueConstraint(
            "chat_id",
            "trigger",
            "entry_type",
            name="uq_blocklist_chat_trigger_type",
        ),
        Index("ix_blocklist_entries_chat", "chat_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    trigger: Mapped[str] = mapped_column(String(255), nullable=False)
    match_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    entry_type: Mapped[str] = mapped_column(String(24), default="text", nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    mode: Mapped[str | None] = mapped_column(String(16))
    mode_seconds: Mapped[int | None] = mapped_column(Integer)
    silent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
```

## `src/rosex/models.py` patch

Add this column to `ChatSettings`:

```python
    lock_warns: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
```

---

# 3. Repositories

## `src/rosex/repositories_automod.py`

```python
from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from rosex.models_automod import (
    AntiRaidSettings,
    AntifloodSettings,
    BlocklistEntry,
    BlocklistSettings,
    LockAllowlist,
    LockSetting,
)


class AntifloodRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_or_create(self, chat_id: int) -> AntifloodSettings:
        settings = await self.session.get(AntifloodSettings, chat_id)

        if settings is None:
            settings = AntifloodSettings(chat_id=chat_id)
            self.session.add(settings)
            await self.session.flush()

        return settings


class AntiRaidRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_or_create(self, chat_id: int) -> AntiRaidSettings:
        settings = await self.session.get(AntiRaidSettings, chat_id)

        if settings is None:
            settings = AntiRaidSettings(chat_id=chat_id)
            self.session.add(settings)
            await self.session.flush()

        return settings


class LockRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def set_lock(
        self,
        *,
        chat_id: int,
        lock_type: str,
        mode: str = "nothing",
        mode_seconds: int | None = None,
        reason: str | None = None,
    ) -> LockSetting:
        lock_type = lock_type.casefold()
        record = await self.session.get(LockSetting, (chat_id, lock_type))

        if record is None:
            record = LockSetting(
                chat_id=chat_id,
                lock_type=lock_type,
                mode=mode,
                mode_seconds=mode_seconds,
                reason=reason,
            )
            self.session.add(record)
        else:
            record.mode = mode
            record.mode_seconds = mode_seconds
            record.reason = reason

        await self.session.flush()
        return record

    async def unlock(self, chat_id: int, lock_type: str) -> bool:
        record = await self.session.get(LockSetting, (chat_id, lock_type.casefold()))

        if record is None:
            return False

        await self.session.delete(record)
        await self.session.flush()
        return True

    async def list_locks(self, chat_id: int) -> list[LockSetting]:
        result = await self.session.execute(
            select(LockSetting)
            .where(LockSetting.chat_id == chat_id)
            .order_by(LockSetting.lock_type)
        )
        return list(result.scalars().all())

    async def allowlist_add(self, chat_id: int, item: str) -> bool:
        item = item.casefold()
        existing = await self.session.get(LockAllowlist, (chat_id, item))

        if existing is not None:
            return False

        self.session.add(LockAllowlist(chat_id=chat_id, item=item))
        await self.session.flush()
        return True

    async def allowlist_remove(self, chat_id: int, item: str) -> bool:
        item = item.casefold()
        existing = await self.session.get(LockAllowlist, (chat_id, item))

        if existing is None:
            return False

        await self.session.delete(existing)
        await self.session.flush()
        return True

    async def allowlist_clear(self, chat_id: int) -> int:
        result = await self.session.execute(
            delete(LockAllowlist).where(LockAllowlist.chat_id == chat_id)
        )
        await self.session.flush()
        return int(result.rowcount or 0)

    async def allowlist_items(self, chat_id: int) -> set[str]:
        result = await self.session.execute(
            select(LockAllowlist.item)
            .where(LockAllowlist.chat_id == chat_id)
            .order_by(LockAllowlist.item)
        )
        return set(result.scalars().all())


class BlocklistRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def settings(self, chat_id: int) -> BlocklistSettings:
        settings = await self.session.get(BlocklistSettings, chat_id)

        if settings is None:
            settings = BlocklistSettings(chat_id=chat_id)
            self.session.add(settings)
            await self.session.flush()

        return settings

    async def upsert(
        self,
        *,
        chat_id: int,
        trigger: str,
        match_mode: str,
        entry_type: str,
        reason: str | None,
        mode: str | None,
        mode_seconds: int | None,
        silent: bool,
    ) -> BlocklistEntry:
        trigger = trigger.casefold()

        result = await self.session.execute(
            select(BlocklistEntry).where(
                BlocklistEntry.chat_id == chat_id,
                BlocklistEntry.trigger == trigger,
                BlocklistEntry.entry_type == entry_type,
            )
        )
        record = result.scalar_one_or_none()

        if record is None:
            record = BlocklistEntry(
                chat_id=chat_id,
                trigger=trigger,
                match_mode=match_mode,
                entry_type=entry_type,
                reason=reason,
                mode=mode,
                mode_seconds=mode_seconds,
                silent=silent,
            )
            self.session.add(record)
        else:
            record.match_mode = match_mode
            record.reason = reason
            record.mode = mode
            record.mode_seconds = mode_seconds
            record.silent = silent

        await self.session.flush()
        return record

    async def list_entries(self, chat_id: int) -> list[BlocklistEntry]:
        result = await self.session.execute(
            select(BlocklistEntry)
            .where(BlocklistEntry.chat_id == chat_id)
            .order_by(BlocklistEntry.entry_type, BlocklistEntry.trigger)
        )
        return list(result.scalars().all())

    async def delete(self, chat_id: int, trigger: str) -> int:
        trigger = trigger.casefold()
        result = await self.session.execute(
            delete(BlocklistEntry).where(
                BlocklistEntry.chat_id == chat_id,
                BlocklistEntry.trigger == trigger,
            )
        )
        await self.session.flush()
        return int(result.rowcount or 0)

    async def delete_all(self, chat_id: int) -> int:
        result = await self.session.execute(
            delete(BlocklistEntry).where(BlocklistEntry.chat_id == chat_id)
        )
        await self.session.flush()
        return int(result.rowcount or 0)
```

---

# 4. Shared action and matching services

## `src/rosex/services/action_modes.py`

```python
from __future__ import annotations

from dataclasses import dataclass

from rosex.telegram.durations import DurationError, parse_duration

VALID_ACTIONS = {
    "nothing",
    "warn",
    "kick",
    "ban",
    "tban",
    "mute",
    "tmute",
}

SILENT_ACTIONS = {
    "skick": "kick",
    "sban": "ban",
    "stban": "tban",
    "smute": "mute",
    "stmute": "tmute",
}


@dataclass(frozen=True, slots=True)
class ParsedMode:
    mode: str
    seconds: int | None = None
    silent: bool = False


def parse_mode_tokens(tokens: tuple[str, ...]) -> ParsedMode:
    if not tokens:
        return ParsedMode("nothing")

    raw = tokens[0].casefold()
    silent = False

    if raw in SILENT_ACTIONS:
        raw = SILENT_ACTIONS[raw]
        silent = True

    if raw not in VALID_ACTIONS:
        raise ValueError(
            "Use one of: nothing, warn, kick, ban, tban TIME, mute, tmute TIME."
        )

    seconds: int | None = None

    if raw in {"tban", "tmute"}:
        if len(tokens) < 2:
            raise ValueError(f"Provide a duration for {raw}, for example: {raw} 10m.")
        try:
            seconds = int(parse_duration(tokens[1](https://missrose.org/docs/anti-spam/antiflood)).total_seconds())
        except DurationError as error:
            raise ValueError(str(error)) from error

    return ParsedMode(raw, seconds, silent)


def split_custom_mode(text: str) -> tuple[str, ParsedMode | None]:
    """Extract a trailing {mode} block from saved moderation text."""
    stripped = text.strip()

    if not stripped.endswith("}") or "{" not in stripped:
        return stripped, None

    start = stripped.rfind("{")
    raw_mode = stripped[start + 1:-1].strip()

    if not raw_mode:
        return stripped, None

    try:
        mode = parse_mode_tokens(tuple(raw_mode.split()))
    except ValueError:
        return stripped, None

    return stripped[:start].strip(), mode
```

## `src/rosex/services/automod_actions.py`

```python
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from vekgram.types import ChatPermissions

from rosex.services.moderation import apply_warn_punishment, display_name


async def apply_action(
    context: Any,
    *,
    user: Any,
    mode: str,
    mode_seconds: int | None,
    reason: str,
    source: str,
    delete_message: bool = True,
    silent: bool = False,
) -> bool:
    """Delete the offending message and apply a moderation action."""
    if delete_message:
        try:
            await context.message.delete()
        except Exception:
            pass

    expires_at: datetime | None = None

    if mode in {"tban", "tmute"} and mode_seconds:
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=mode_seconds)

    if mode == "warn":
        settings = await context.chat_settings()

        await context.warning_repository.purge_expired(
            context.chat_id,
            user.id,
            settings.warn_expiry_seconds,
        )
        await context.warning_repository.add(
            chat_id=context.chat_id,
            user_id=user.id,
            issued_by=context.bot_user.id,
            reason=reason,
        )
        count = await context.warning_repository.count(context.chat_id, user.id)

        if count >= settings.warn_limit:
            await context.warning_repository.reset(context.chat_id, user.id)
            punishment = await apply_warn_punishment(
                context.client,
                context.chat_id,
                user.id,
                settings.warn_mode,
                settings.warn_mode_duration,
            )
            await context.log_event(
                "automated",
                f"{display_name(user)} reached the warning limit after {source} "
                f"and was {punishment}. Reason: {reason}",
            )
        elif not silent:
            await context.reply(
                f"{display_name(user)} has been warned "
                f"({count}/{settings.warn_limit}).\nReason: {reason}"
            )

        await _record(context, user, f"{source}_warn", reason, None)
        return True

    if mode == "kick":
        await context.client.ban_chat_member(context.chat_id, user.id)
        await context.client.unban_chat_member(context.chat_id, user.id)
    elif mode == "ban":
        await context.client.ban_chat_member(context.chat_id, user.id)
    elif mode == "tban":
        await context.client.ban_chat_member(
            context.chat_id,
            user.id,
            until_date=expires_at,
        )
    elif mode == "mute":
        await context.client.restrict_chat_member(
            context.chat_id,
            user.id,
            ChatPermissions(),
        )
    elif mode == "tmute":
        await context.client.restrict_chat_member(
            context.chat_id,
            user.id,
            ChatPermissions(),
            until_date=expires_at,
        )
    elif mode == "nothing":
        pass
    else:
        raise ValueError(f"Unsupported automated action: {mode}")

    await _record(context, user, f"{source}_{mode}", reason, expires_at)

    if mode != "nothing" and not silent:
        await context.reply(
            f"Automated action applied to {display_name(user)}.\n"
            f"Action: {mode}\nReason: {reason}"
        )

    await context.log_event(
        "automated",
        f"{source} matched {display_name(user)} ({user.id}). "
        f"Action: {mode}. Reason: {reason}",
    )

    return True


async def _record(
    context: Any,
    user: Any,
    action: str,
    reason: str,
    expires_at: datetime | None,
) -> None:
    await context.moderation_repository.record(
        chat_id=context.chat_id,
        actor_id=context.bot_user.id,
        target_id=user.id,
        action=action,
        reason=reason,
        expires_at=expires_at,
        source_message_id=getattr(context.message, "id", None),
    )
```

## `src/rosex/services/exemptions.py`

```python
from __future__ import annotations

from typing import Any

from rosex.telegram.permissions import is_administrator


async def is_automod_exempt(context: Any, user: Any) -> bool:
    if user is None:
        return True

    if getattr(user, "id", None) == getattr(context.bot_user, "id", None):
        return True

    try:
        member = await context.client.get_chat_member(context.chat_id, user.id)
        if is_administrator(getattr(member, "status", None)):
            return True
    except Exception:
        pass

    try:
        return await context.approval_repository.is_approved(context.chat_id, user.id)
    except Exception:
        return False
```

## `src/rosex/services/blocklist_matching.py`

```python
from __future__ import annotations

import re
from typing import Any

from rosex.services.matching import matches_exact, matches_prefix, matches_word, normalise

_CONFUSABLES = str.maketrans(
    {
        "а": "a",
        "е": "e",
        "о": "o",
        "р": "p",
        "с": "c",
        "х": "x",
        "у": "y",
        "і": "i",
        "0": "o",
        "1": "i",
        "3": "e",
        "5": "s",
        "7": "t",
    }
)


def lookalike_normalise(text: str) -> str:
    return normalise(text).translate(_CONFUSABLES)


def wildcard_regex(pattern: str) -> re.Pattern[str]:
    result = []
    index = 0
    pattern = normalise(pattern)

    while index < len(pattern):
        character = pattern[index]

        if character == "\\" and index + 1 < len(pattern):
            result.append(re.escape(pattern[index + 1]))
            index += 2
            continue

        if pattern.startswith("**", index):
            result.append(".*")
            index += 2
            continue

        if character == "*":
            result.append(r"\S*")
        elif character == "?":
            result.append(r"\S")
        else:
            result.append(re.escape(character))

        index += 1

    return re.compile(r"(?<!\w)" + "".join(result) + r"(?!\w)", re.IGNORECASE)


def text_matches(trigger: str, mode: str, message_text: str) -> bool:
    if mode == "prefix":
        return matches_prefix(trigger, message_text)

    if mode == "exact":
        return matches_exact(trigger, message_text)

    if mode == "lookalike":
        return lookalike_normalise(trigger) in lookalike_normalise(message_text)

    if "*" in trigger or "?" in trigger:
        return wildcard_regex(trigger).search(normalise(message_text)) is not None

    return matches_word(trigger, message_text)


def entry_matches(entry: Any, message: Any) -> bool:
    text = getattr(message, "text", None) or getattr(message, "caption", None) or ""
    trigger = entry.trigger

    if entry.entry_type == "text":
        return text_matches(trigger, entry.match_mode, text)

    if entry.entry_type == "file":
        document = getattr(message, "document", None)
        file_name = getattr(document, "file_name", "") or ""
        return wildcard_regex(trigger.removeprefix("file:")).search(normalise(file_name)) is not None

    if entry.entry_type == "stickerpack":
        sticker = getattr(message, "sticker", None)
        set_name = getattr(sticker, "set_name", None)
        return bool(set_name and normalise(set_name) == normalise(trigger.removeprefix("stickerpack:")))

    if entry.entry_type == "forward":
        origin = getattr(message, "forward_origin", None)
        if origin is None:
            return False

        candidates: list[str] = []

        user = getattr(origin, "sender_user", None)
        chat = getattr(origin, "chat", None) or getattr(origin, "sender_chat", None)

        if user is not None:
            candidates.extend([str(user.id), f"@{getattr(user, 'username', '')}".casefold()])
        if chat is not None:
            candidates.extend([str(chat.id), f"@{getattr(chat, 'username', '')}".casefold()])

        needle = trigger.removeprefix("forward:").casefold()
        return needle in candidates

    if entry.entry_type == "inline":
        via_bot = getattr(message, "via_bot", None)
        if via_bot is None:
            return False
        needle = trigger.removeprefix("inline:").casefold()
        return needle in {str(via_bot.id), f"@{getattr(via_bot, 'username', '')}".casefold()}

    if entry.entry_type == "name":
        user = getattr(message, "from_user", None)
        if user is None:
            return False
        full_name = f"{getattr(user, 'first_name', '')} {getattr(user, 'last_name', '')}"
        return wildcard_regex(trigger.removeprefix("name:")).search(normalise(full_name)) is not None

    if entry.entry_type == "username":
        user = getattr(message, "from_user", None)
        username = getattr(user, "username", "") if user else ""
        return wildcard_regex(trigger.removeprefix("username:")).search(normalise(username)) is not None

    return False
```

---

# 5. Lock detection

## `src/rosex/services/lock_detection.py`

```python
from __future__ import annotations

import re
import unicodedata
from typing import Any

SUPPORTED_LOCK_TYPES: tuple[str, ...] = (
    "all",
    "album",
    "anonchannel",
    "audio",
    "bot",
    "button",
    "cashtag",
    "checklist",
    "cjk",
    "command",
    "contact",
    "cyrillic",
    "document",
    "email",
    "emoji",
    "emojicustom",
    "emojigame",
    "emojionly",
    "externalreply",
    "forward",
    "forwarduser",
    "forwardbot",
    "forwardchannel",
    "forwardstory",
    "game",
    "gif",
    "guestbot",
    "inline",
    "invitelink",
    "botlink",
    "location",
    "phone",
    "photo",
    "poll",
    "rtl",
    "spoiler",
    "sticker",
    "stickeranimated",
    "stickerpremium",
    "text",
    "url",
    "video",
    "videonote",
    "voice",
    "zalgo",
)

PLANNED_LOCK_TYPES: tuple[str, ...] = (
    "reaction",
    "outsidereaction",
    "comment",
)

_URL_RE = re.compile(r"(https?://|t\.me/|telegram\.me/|www\.)", re.I)
_INVITE_RE = re.compile(r"(t\.me/\+|t\.me/joinchat/|telegram\.me/joinchat/)", re.I)
_BOT_LINK_RE = re.compile(r"(t\.me/[A-Za-z0-9_]*bot\b)", re.I)
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w.-]+\.[a-z]{2,}", re.I)
_PHONE_RE = re.compile(r"(?<!\w)(\+?\d[\d\s().-]{7,}\d)(?!\w)")
_CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]")
_CYRILLIC_RE = re.compile(r"[\u0400-\u04ff]")
_RTL_RE = re.compile(r"[\u0590-\u08ff]")
_EMOJI_RE = re.compile(r"[\U0001F1E6-\U0001FAFF]")
_COMMAND_RE = re.compile(r"^/[A-Za-z0-9_]+(?:@\w+)?")


def entity_types(message: Any) -> set[str]:
    entities = list(getattr(message, "entities", None) or [])
    entities += list(getattr(message, "caption_entities", None) or [])

    return {
        str(getattr(entity, "type", "")).lower().split(".")[-1]
        for entity in entities
    }


def has_custom_emoji(message: Any) -> bool:
    entities = list(getattr(message, "entities", None) or [])
    entities += list(getattr(message, "caption_entities", None) or [])

    return any(getattr(entity, "custom_emoji_id", None) for entity in entities)


def message_text(message: Any) -> str:
    return getattr(message, "text", None) or getattr(message, "caption", None) or ""


def is_emoji_only(text: str) -> bool:
    stripped = "".join(ch for ch in text.strip() if not ch.isspace())
    return bool(stripped) and all(_EMOJI_RE.match(ch) for ch in stripped)


def has_zalgo(text: str) -> bool:
    if not text:
        return False

    combining = sum(1 for ch in text if unicodedata.combining(ch))
    return combining >= 6 or combining / max(len(text), 1) > 0.25


def forward_origin_type(message: Any) -> str:
    origin = getattr(message, "forward_origin", None)

    if origin is None:
        return ""

    user = getattr(origin, "sender_user", None)
    chat = getattr(origin, "chat", None) or getattr(origin, "sender_chat", None)

    if user is not None:
        return "bot" if getattr(user, "is_bot", False) else "user"

    if chat is not None:
        return "channel" if "channel" in str(getattr(chat, "type", "")).lower() else "chat"

    return "hidden"


def is_lock_match(lock_type: str, message: Any) -> bool:
    lock_type = lock_type.casefold()
    text = message_text(message)
    entities = entity_types(message)

    if lock_type == "all":
        return True
    if lock_type == "album":
        return getattr(message, "media_group_id", None) is not None
    if lock_type == "anonchannel":
        return getattr(message, "sender_chat", None) is not None
    if lock_type == "audio":
        return getattr(message, "audio", None) is not None
    if lock_type == "bot":
        return any(getattr(user, "is_bot", False) for user in getattr(message, "new_chat_members", []) or [])
    if lock_type == "button":
        return getattr(message, "reply_markup", None) is not None
    if lock_type == "cashtag":
        return "cashtag" in entities
    if lock_type == "checklist":
        return getattr(message, "checklist", None) is not None
    if lock_type == "cjk":
        return _CJK_RE.search(text) is not None
    if lock_type == "command":
        return _COMMAND_RE.match(text.strip()) is not None or "bot_command" in entities
    if lock_type == "contact":
        return getattr(message, "contact", None) is not None
    if lock_type == "cyrillic":
        return _CYRILLIC_RE.search(text) is not None
    if lock_type == "document":
        return getattr(message, "document", None) is not None
    if lock_type == "email":
        return _EMAIL_RE.search(text) is not None or "email" in entities
    if lock_type == "emoji":
        return _EMOJI_RE.search(text) is not None
    if lock_type == "emojicustom":
        return has_custom_emoji(message)
    if lock_type == "emojigame":
        return getattr(message, "dice", None) is not None
    if lock_type == "emojionly":
        return is_emoji_only(text)
    if lock_type == "externalreply":
        return getattr(message, "external_reply", None) is not None
    if lock_type == "forward":
        return getattr(message, "forward_origin", None) is not None
    if lock_type == "forwarduser":
        return forward_origin_type(message) == "user"
    if lock_type == "forwardbot":
        return forward_origin_type(message) == "bot"
    if lock_type == "forwardchannel":
        return forward_origin_type(message) == "channel"
    if lock_type == "forwardstory":
        return getattr(message, "reply_to_story", None) is not None or getattr(message, "story", None) is not None
    if lock_type == "game":
        return getattr(message, "game", None) is not None
    if lock_type == "gif":
        return getattr(message, "animation", None) is not None
    if lock_type == "guestbot":
        return bool(getattr(message, "guest_query_id", None))
    if lock_type == "inline":
        return getattr(message, "via_bot", None) is not None
    if lock_type == "invitelink":
        return _INVITE_RE.search(text) is not None
    if lock_type == "botlink":
        return _BOT_LINK_RE.search(text) is not None
    if lock_type == "location":
        return getattr(message, "location", None) is not None or getattr(message, "venue", None) is not None
    if lock_type == "phone":
        return getattr(message, "contact", None) is not None or _PHONE_RE.search(text) is not None or "phone_number" in entities
    if lock_type == "photo":
        return getattr(message, "photo", None) is not None
    if lock_type == "poll":
        return getattr(message, "poll", None) is not None
    if lock_type == "rtl":
        return _RTL_RE.search(text) is not None
    if lock_type == "spoiler":
        return "spoiler" in entities
    if lock_type == "sticker":
        return getattr(message, "sticker", None) is not None
    if lock_type == "stickeranimated":
        sticker = getattr(message, "sticker", None)
        return bool(sticker and getattr(sticker, "is_animated", False))
    if lock_type == "stickerpremium":
        sticker = getattr(message, "sticker", None)
        return bool(sticker and getattr(sticker, "premium_animation", None))
    if lock_type == "text":
        return bool(getattr(message, "text", None))
    if lock_type == "url":
        return _URL_RE.search(text) is not None or "url" in entities or "text_link" in entities
    if lock_type == "video":
        return getattr(message, "video", None) is not None
    if lock_type == "videonote":
        return getattr(message, "video_note", None) is not None
    if lock_type == "voice":
        return getattr(message, "voice", None) is not None
    if lock_type == "zalgo":
        return has_zalgo(text)

    return False


def allowlist_candidates(message: Any) -> set[str]:
    text = message_text(message).casefold()
    candidates = set(re.findall(r"(?:https?://)?(?:t\.me/)?[a-z0-9.-]+\.[a-z]{2,}(?:/\S*)?", text, re.I))

    via_bot = getattr(message, "via_bot", None)
    if via_bot is not None:
        candidates.add(str(via_bot.id))
        username = getattr(via_bot, "username", None)
        if username:
            candidates.add(f"@{username}".casefold())

    sticker = getattr(message, "sticker", None)
    if sticker is not None:
        set_name = getattr(sticker, "set_name", None)
        if set_name:
            candidates.add(f"stickerpack:{set_name}".casefold())

    origin = getattr(message, "forward_origin", None)
    if origin is not None:
        for obj in (
            getattr(origin, "sender_user", None),
            getattr(origin, "chat", None),
            getattr(origin, "sender_chat", None),
        ):
            if obj is None:
                continue
            candidates.add(str(getattr(obj, "id", "")))
            username = getattr(obj, "username", None)
            if username:
                candidates.add(f"@{username}".casefold())

    return {candidate for candidate in candidates if candidate}
```

---

# 6. Locks module

## `src/rosex/modules/locks.py`

```python
from __future__ import annotations

from typing import Any

from rosex.repositories_automod import LockRepository
from rosex.services.action_modes import parse_mode_tokens
from rosex.services.automod_actions import apply_action
from rosex.services.exemptions import is_automod_exempt
from rosex.services.lock_detection import (
    PLANNED_LOCK_TYPES,
    SUPPORTED_LOCK_TYPES,
    allowlist_candidates,
    is_lock_match,
)
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/anti-spam/locks"
_TRUE = {"on", "yes", "true"}
_FALSE = {"off", "no", "false"}


def _repo(context: Any) -> LockRepository:
    return LockRepository(context.session)


def _split_lock_arguments(arguments: str) -> tuple[list[str], str | None, tuple[str, ...]]:
    if "###" not in arguments:
        return arguments.split(), None, ()

    left, right = arguments.split("###", 1)
    reason = right.strip()
    mode_tokens: tuple[str, ...] = ()

    if reason.endswith("}") and "{" in reason:
        start = reason.rfind("{")
        raw = reason[start + 1:-1].strip()
        reason = reason[:start].strip()
        mode_tokens = tuple(raw.split())

    return left.split(), reason or None, mode_tokens


def register_lock_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "locks",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Show active locks or every lock status.",
        source=_SOURCE,
    )
    async def locks_command(context: Any) -> None:
        records = await _repo(context).list_locks(context.chat_id)
        full = context.parsed.arguments.strip().casefold() == "list"

        if not records and not full:
            await context.reply("No lock types are currently enabled.")
            return

        active = {record.lock_type: record for record in records}

        if full:
            lines = ["Lock status:"]
            for lock_type in SUPPORTED_LOCK_TYPES:
                state = "locked" if lock_type in active else "open"
                lines.append(f"- {lock_type}: {state}")
        else:
            lines = ["Enabled locks:"]
            for record in records:
                mode = record.mode
                if record.mode_seconds:
                    mode += f" {record.mode_seconds}s"
                lines.append(f"- {record.lock_type}: {mode}")

        await context.reply("\n".join(lines))

    @registry.command(
        "locktypes",
        group_only=True,
        disableable=True,
        summary="Show supported lock types.",
        source=_SOURCE,
    )
    async def locktypes_command(context: Any) -> None:
        supported = ", ".join(SUPPORTED_LOCK_TYPES)
        planned = ", ".join(PLANNED_LOCK_TYPES)

        await context.reply(
            "Supported lock types:\n"
            f"{supported}\n\n"
            "Planned reaction-only lock types:\n"
            f"{planned}"
        )

    @registry.command(
        "lock",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        supports_connection=True,
        summary="Enable one or more locks.",
        source=_SOURCE,
    )
    async def lock_command(context: Any) -> None:
        lock_types, reason, mode_tokens = _split_lock_arguments(context.parsed.arguments)

        if not lock_types:
            await context.reply("Provide at least one lock type, for example: /lock sticker")
            return

        if "all" in [item.casefold() for item in lock_types]:
            lock_types = list(SUPPORTED_LOCK_TYPES)

        invalid = [item for item in lock_types if item.casefold() not in SUPPORTED_LOCK_TYPES]

        if invalid:
            await context.reply(f"Unsupported lock type(s): {', '.join(invalid)}")
            return

        try:
            mode = parse_mode_tokens(mode_tokens) if mode_tokens else parse_mode_tokens(())
        except ValueError as error:
            await context.reply(str(error))
            return

        for lock_type in lock_types:
            await _repo(context).set_lock(
                chat_id=context.chat_id,
                lock_type=lock_type,
                mode=mode.mode,
                mode_seconds=mode.seconds,
                reason=reason,
            )

        await context.reply(f"Locked: {', '.join(sorted(set(lock_types)))}")
        await context.log_event("settings", f"Locked: {', '.join(lock_types)}")

    @registry.command(
        "unlock",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        supports_connection=True,
        summary="Disable one or more locks.",
        source=_SOURCE,
    )
    async def unlock_command(context: Any) -> None:
        lock_types = context.parsed.tokens

        if not lock_types:
            await context.reply("Provide at least one lock type, for example: /unlock sticker")
            return

        if "all" in [item.casefold() for item in lock_types]:
            lock_types = SUPPORTED_LOCK_TYPES

        removed: list[str] = []

        for lock_type in lock_types:
            if await _repo(context).unlock(context.chat_id, lock_type):
                removed.append(lock_type.casefold())

        if not removed:
            await context.reply("No matching locks were enabled.")
            return

        await context.reply(f"Unlocked: {', '.join(removed)}")
        await context.log_event("settings", f"Unlocked: {', '.join(removed)}")

    @registry.command(
        "lockwarns",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Warn users when they trigger locks.",
        source=_SOURCE,
    )
    async def lock_warns_command(context: Any) -> None:
        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = "enabled" if settings.lock_warns else "disabled"
            await context.reply(f"Lock warnings are currently {state}.")
            return

        if value in _TRUE:
            settings.lock_warns = True
            await context.reply("Lock warnings are now enabled.")
        elif value in _FALSE:
            settings.lock_warns = False
            await context.reply("Lock warnings are now disabled.")
        else:
            await context.reply("Use on/off, yes/no or true/false.")

    @registry.command(
        "allowlist",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="View or add lock allowlist items.",
        source=_SOURCE,
    )
    async def allowlist_command(context: Any) -> None:
        tokens = context.parsed.tokens

        if not tokens:
            items = await _repo(context).allowlist_items(context.chat_id)
            if not items:
                await context.reply("The lock allowlist is empty.")
                return
            await context.reply("Allowlisted items:\n" + "\n".join(f"- {item}" for item in sorted(items)))
            return

        added = 0
        for item in tokens:
            if await _repo(context).allowlist_add(context.chat_id, item):
                added += 1

        await context.reply(f"Added {added} allowlist item(s).")

    @registry.command(
        "rmallowlist",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Remove lock allowlist items.",
        source=_SOURCE,
    )
    async def remove_allowlist_command(context: Any) -> None:
        tokens = context.parsed.tokens

        if not tokens:
            await context.reply("Provide at least one allowlist item to remove.")
            return

        removed = 0
        for item in tokens:
            if await _repo(context).allowlist_remove(context.chat_id, item):
                removed += 1

        await context.reply(f"Removed {removed} allowlist item(s).")

    @registry.command(
        "rmallowlistall",
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        summary="Clear the lock allowlist.",
        source=_SOURCE,
    )
    async def remove_allowlist_all_command(context: Any) -> None:
        removed = await _repo(context).allowlist_clear(context.chat_id)
        await context.reply(f"Removed {removed} allowlist item(s).")


async def handle_locks(context: Any) -> bool:
    actor = context.actor

    if actor is None or await is_automod_exempt(context, actor):
        return False

    records = await _repo(context).list_locks(context.chat_id)

    if not records:
        return False

    allowlisted = await _repo(context).allowlist_items(context.chat_id)
    candidates = allowlist_candidates(context.message)

    if allowlisted.intersection(candidates):
        return False

    settings = await context.chat_settings()

    for record in records:
        if not is_lock_match(record.lock_type, context.message):
            continue

        reason = record.reason or f"Locked content: {record.lock_type}"
        mode = "warn" if settings.lock_warns and record.mode == "nothing" else record.mode

        await apply_action(
            context,
            user=actor,
            mode=mode,
            mode_seconds=record.mode_seconds,
            reason=reason,
            source=f"lock:{record.lock_type}",
            delete_message=True,
        )
        return True

    return False
```

---

# 7. Blocklists module

## `src/rosex/modules/blocklists.py`

```python
from __future__ import annotations

import re
from typing import Any

from rosex.repositories_automod import BlocklistRepository
from rosex.services.action_modes import ParsedMode, parse_mode_tokens, split_custom_mode
from rosex.services.automod_actions import apply_action
from rosex.services.blocklist_matching import entry_matches
from rosex.services.exemptions import is_automod_exempt
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/anti-spam/blocklists"
_TRUE = {"on", "yes", "true"}
_FALSE = {"off", "no", "false"}

_MULTI_RE = re.compile(r"^\((?P<body>.+)\)\s*(?P<reason>.*)$", re.DOTALL)


def _repo(context: Any) -> BlocklistRepository:
    return BlocklistRepository(context.session)


def _split_quoted(text: str) -> tuple[str, str] | None:
    if not text.startswith('"'):
        return None

    end = text.find('"', 1)
    if end < 0:
        return None

    return text[1:end], text[end + 1:].strip()


def _parse_trigger(raw: str) -> tuple[str, str, str]:
    raw = raw.strip()
    lowered = raw.casefold()

    if lowered.startswith("prefix:"):
        return "text", "prefix", raw[len("prefix:"):]
    if lowered.startswith("exact:"):
        return "text", "exact", raw[len("exact:"):]
    if lowered.startswith("lookalike:"):
        return "text", "lookalike", raw[len("lookalike:"):]
    if lowered.startswith("file:"):
        return "file", "wildcard", raw
    if lowered.startswith("stickerpack:") or lowered.startswith("emojipack:"):
        return "stickerpack", "exact", raw.replace("emojipack:", "stickerpack:", 1)
    if lowered.startswith("forward:"):
        return "forward", "exact", raw
    if lowered.startswith("inline:"):
        return "inline", "exact", raw
    if lowered.startswith("name:"):
        return "name", "wildcard", raw
    if lowered.startswith("username:"):
        return "username", "wildcard", raw

    return "text", "word", raw


def _parse_entries(argument: str) -> tuple[list[str], str]:
    multi = _MULTI_RE.match(argument)

    if multi:
        triggers = [
            item.strip().strip('"')
            for item in multi.group("body").split(",")
            if item.strip()
        ]
        return triggers, multi.group("reason").strip()

    quoted = _split_quoted(argument)

    if quoted is not None:
        return [quoted[0]], quoted[1](https://missrose.org/docs/anti-spam/antiflood)

    parts = argument.split(maxsplit=1)

    if not parts:
        return [], ""

    return [parts[0]], parts[1](https://missrose.org/docs/anti-spam/antiflood).strip() if len(parts) > 1 else ""


async def _add_blocklist(context: Any, argument: str) -> None:
    triggers, reason = _parse_entries(argument)

    if not triggers:
        await context.reply(
            "Provide a trigger, for example: /addblocklist spam No spam."
        )
        return

    reason, custom_mode = split_custom_mode(reason)
    saved = 0

    for trigger in triggers:
        entry_type, match_mode, clean_trigger = _parse_trigger(trigger)

        if clean_trigger == "stickerpack:<>":
            replied = getattr(context.message, "reply_to_message", None)
            sticker = getattr(replied, "sticker", None) if replied else None
            set_name = getattr(sticker, "set_name", None)
            if not set_name:
                await context.reply("Reply to a sticker from the pack you want to block.")
                return
            clean_trigger = f"stickerpack:{set_name}"

        if not clean_trigger or len(clean_trigger) > 255:
            continue

        await _repo(context).upsert(
            chat_id=context.chat_id,
            trigger=clean_trigger,
            match_mode=match_mode,
            entry_type=entry_type,
            reason=reason or None,
            mode=custom_mode.mode if custom_mode else None,
            mode_seconds=custom_mode.seconds if custom_mode else None,
            silent=custom_mode.silent if custom_mode else False,
        )
        saved += 1

    await context.reply(f"Added {saved} blocklist item(s).")
    await context.log_event("settings", f"Added {saved} blocklist item(s).")


def register_blocklist_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "addblocklist",
        aliases=("blocklistadd",),
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Add blocklist triggers.",
        source=_SOURCE,
    )
    async def add_blocklist_command(context: Any) -> None:
        await _add_blocklist(context, context.parsed.arguments.strip())

    @registry.command(
        "blocklist",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="List blocklists, or add one when arguments are provided.",
        source=_SOURCE,
    )
    async def blocklist_command(context: Any) -> None:
        argument = context.parsed.arguments.strip()

        if argument:
            await _add_blocklist(context, argument)
            return

        entries = await _repo(context).list_entries(context.chat_id)

        if not entries:
            await context.reply("This chat has no blocklist items.")
            return

        lines = [f"Blocklist items ({len(entries)}):"]

        for entry in entries:
            mode = entry.mode or "default"
            lines.append(f"- {entry.trigger} [{entry.entry_type}, {entry.match_mode}, {mode}]")

        await context.reply("\n".join(lines[:80]))

    @registry.command(
        "rmblocklist",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Remove blocklist triggers.",
        source=_SOURCE,
    )
    async def remove_blocklist_command(context: Any) -> None:
        triggers, _ = _parse_entries(context.parsed.arguments.strip())

        if not triggers:
            await context.reply("Provide one or more triggers to remove.")
            return

        removed = 0

        for trigger in triggers:
            _, _, clean = _parse_trigger(trigger)
            removed += await _repo(context).delete(context.chat_id, clean)

        await context.reply(f"Removed {removed} blocklist item(s).")

    @registry.command(
        "rmblocklistall",
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        summary="Remove every blocklist item.",
        source=_SOURCE,
    )
    async def remove_all_blocklist_command(context: Any) -> None:
        removed = await _repo(context).delete_all(context.chat_id)
        await context.reply(f"Removed {removed} blocklist item(s).")

    @registry.command(
        "blocklistmode",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set the default blocklist action.",
        source="https://missrose.org/docs/anti-spam/blocklists/modes",
    )
    async def blocklist_mode_command(context: Any) -> None:
        settings = await _repo(context).settings(context.chat_id)
        tokens = context.parsed.tokens

        if not tokens:
            mode = settings.mode
            if settings.mode_seconds:
                mode += f" {settings.mode_seconds}s"
            await context.reply(f"The default blocklist mode is: {mode}.")
            return

        try:
            mode = parse_mode_tokens(tokens)
        except ValueError as error:
            await context.reply(str(error))
            return

        if mode.silent:
            await context.reply("Silent modes can only be used on individual blocklist entries.")
            return

        settings.mode = mode.mode
        settings.mode_seconds = mode.seconds

        await context.reply(f"The default blocklist mode is now: {settings.mode}.")
        await context.log_event("settings", f"Blocklist mode set to {settings.mode}.")

    @registry.command(
        "blocklistdelete",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Enable or disable deleting blocklist matches.",
        source="https://missrose.org/docs/anti-spam/blocklists/modes",
    )
    async def blocklist_delete_command(context: Any) -> None:
        settings = await _repo(context).settings(context.chat_id)
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = "enabled" if settings.delete_message else "disabled"
            await context.reply(f"Blocklist deletion is currently {state}.")
            return

        if value in _TRUE:
            settings.delete_message = True
            await context.reply("Blocklisted messages will now be deleted.")
        elif value in _FALSE:
            settings.delete_message = False
            await context.reply("Blocklisted messages will no longer be deleted.")
        else:
            await context.reply("Use on/off, yes/no or true/false.")

    @registry.command(
        "setblocklistreason",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set the default blocklist reason.",
        source="https://missrose.org/docs/anti-spam/blocklists/advanced",
    )
    async def set_blocklist_reason_command(context: Any) -> None:
        reason = context.parsed.arguments.strip()

        if not reason:
            await context.reply("Provide a default reason.")
            return

        settings = await _repo(context).settings(context.chat_id)
        settings.default_reason = reason

        await context.reply("The default blocklist reason has been updated.")

    @registry.command(
        "resetblocklistreason",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Reset the default blocklist reason.",
        source="https://missrose.org/docs/anti-spam/blocklists/advanced",
    )
    async def reset_blocklist_reason_command(context: Any) -> None:
        settings = await _repo(context).settings(context.chat_id)
        settings.default_reason = None
        await context.reply("The default blocklist reason has been reset.")


async def handle_blocklists(context: Any) -> bool:
    actor = context.actor

    if actor is None or await is_automod_exempt(context, actor):
        return False

    repo = _repo(context)
    settings = await repo.settings(context.chat_id)
    entries = await repo.list_entries(context.chat_id)

    for entry in entries:
        if not entry_matches(entry, context.message):
            continue

        reason = (
            entry.reason
            or settings.default_reason
            or f"Automated blocklist action, due to a match on: {entry.trigger}"
        )
        mode = entry.mode or settings.mode
        seconds = entry.mode_seconds if entry.mode is not None else settings.mode_seconds

        await apply_action(
            context,
            user=actor,
            mode=mode,
            mode_seconds=seconds,
            reason=reason,
            source=f"blocklist:{entry.trigger}",
            delete_message=settings.delete_message,
            silent=entry.silent,
        )
        return True

    return False
```

---

# 8. Antiflood module

## `src/rosex/modules/antiflood.py`

```python
from __future__ import annotations

import time
from typing import Any

from rosex.repositories_automod import AntifloodRepository
from rosex.services.action_modes import parse_mode_tokens
from rosex.services.automod_actions import apply_action
from rosex.services.exemptions import is_automod_exempt
from rosex.services.moderation import format_duration
from rosex.telegram.durations import DurationError, parse_duration
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/anti-spam/antiflood"
_TRUE = {"on", "yes", "true"}
_FALSE = {"off", "no", "false"}


def _repo(context: Any) -> AntifloodRepository:
    return AntifloodRepository(context.session)


def _last_key(chat_id: int) -> str:
    return f"rosex:flood:last:{chat_id}"


def _count_key(chat_id: int, user_id: int) -> str:
    return f"rosex:flood:count:{chat_id}:{user_id}"


def _list_key(chat_id: int, user_id: int) -> str:
    return f"rosex:flood:ids:{chat_id}:{user_id}"


def _timer_key(chat_id: int, user_id: int) -> str:
    return f"rosex:flood:timer:{chat_id}:{user_id}"


def _punish_key(chat_id: int, user_id: int) -> str:
    return f"rosex:flood:punish:{chat_id}:{user_id}"


def register_antiflood_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "flood",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Show antiflood settings.",
        source=_SOURCE,
    )
    async def flood_command(context: Any) -> None:
        settings = await _repo(context).get_or_create(context.chat_id)

        consecutive = (
            str(settings.consecutive_limit)
            if settings.consecutive_limit
            else "disabled"
        )
        timer = (
            f"{settings.timer_limit} messages in {format_duration(settings.timer_seconds)}"
            if settings.timer_limit and settings.timer_seconds
            else "disabled"
        )
        mode = settings.mode
        if settings.mode_seconds:
            mode += f" {format_duration(settings.mode_seconds)}"

        await context.reply(
            "Antiflood settings:\n"
            f"Consecutive: {consecutive}\n"
            f"Timed: {timer}\n"
            f"Mode: {mode}\n"
            f"Clear flood: {'on' if settings.clear_flood else 'off'}"
        )

    @registry.command(
        "setflood",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set the consecutive flood limit.",
        source=_SOURCE,
    )
    async def set_flood_command(context: Any) -> None:
        value = context.parsed.arguments.strip().casefold()
        settings = await _repo(context).get_or_create(context.chat_id)

        if value in {"off", "no", "0"}:
            settings.consecutive_limit = None
            await context.reply("Consecutive antiflood is now disabled.")
            return

        if not value.isdigit():
            await context.reply("Provide a number, for example: /setflood 5")
            return

        limit = int(value)

        if not 2 <= limit <= 100:
            await context.reply("The flood limit must be between 2 and 100.")
            return

        settings.consecutive_limit = limit
        await context.reply(f"Consecutive antiflood limit set to {limit}.")

    @registry.command(
        "setfloodtimer",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set timed antiflood.",
        source=_SOURCE,
    )
    async def set_flood_timer_command(context: Any) -> None:
        tokens = context.parsed.tokens
        settings = await _repo(context).get_or_create(context.chat_id)

        if tokens and tokens[0].casefold() in {"off", "no", "0"}:
            settings.timer_limit = None
            settings.timer_seconds = None
            await context.reply("Timed antiflood is now disabled.")
            return

        if len(tokens) != 2 or not tokens[0].isdigit():
            await context.reply("Use: /setfloodtimer <number> <duration>")
            return

        limit = int(tokens[0])

        if not 2 <= limit <= 100:
            await context.reply("The timed flood limit must be between 2 and 100.")
            return

        try:
            seconds = int(parse_duration(tokens[1](https://missrose.org/docs/anti-spam/antiflood)).total_seconds())
        except DurationError as error:
            await context.reply(str(error))
            return

        settings.timer_limit = limit
        settings.timer_seconds = seconds

        await context.reply(
            f"Timed antiflood set to {limit} messages in {format_duration(seconds)}."
        )

    @registry.command(
        "setfloodmode",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set the antiflood action.",
        source=_SOURCE,
    )
    async def set_flood_mode_command(context: Any) -> None:
        try:
            mode = parse_mode_tokens(context.parsed.tokens)
        except ValueError as error:
            await context.reply(str(error))
            return

        if mode.mode in {"nothing", "warn"}:
            await context.reply("Antiflood mode must be kick, ban, tban, mute or tmute.")
            return

        settings = await _repo(context).get_or_create(context.chat_id)
        settings.mode = mode.mode
        settings.mode_seconds = mode.seconds

        await context.reply(f"Antiflood mode set to {mode.mode}.")

    @registry.command(
        "clearflood",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Delete all messages in a flood burst.",
        source=_SOURCE,
    )
    async def clear_flood_command(context: Any) -> None:
        settings = await _repo(context).get_or_create(context.chat_id)
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = "enabled" if settings.clear_flood else "disabled"
            await context.reply(f"Clearflood is currently {state}.")
            return

        if value in _TRUE:
            settings.clear_flood = True
            await context.reply("Clearflood is now enabled.")
        elif value in _FALSE:
            settings.clear_flood = False
            await context.reply("Clearflood is now disabled.")
        else:
            await context.reply("Use on/off, yes/no or true/false.")


async def handle_antiflood(context: Any) -> bool:
    actor = context.actor

    if actor is None or await is_automod_exempt(context, actor):
        return False

    settings = await _repo(context).get_or_create(context.chat_id)

    if not settings.consecutive_limit and not (settings.timer_limit and settings.timer_seconds):
        return False

    redis = context.redis
    now = int(time.time())
    message_id = getattr(context.message, "id", None)

    if message_id is None:
        return False

    triggered = False
    ids_to_delete = [message_id]

    if settings.consecutive_limit:
        last = await redis.get(_last_key(context.chat_id))
        current = f"{actor.id}"

        if last == current:
            count = await redis.incr(_count_key(context.chat_id, actor.id))
        else:
            await redis.set(_last_key(context.chat_id), current, ex=3600)
            await redis.set(_count_key(context.chat_id, actor.id), 1, ex=3600)
            await redis.delete(_list_key(context.chat_id, actor.id))
            count = 1

        await redis.rpush(_list_key(context.chat_id, actor.id), message_id)
        await redis.expire(_list_key(context.chat_id, actor.id), 3600)

        if int(count) > settings.consecutive_limit:
            triggered = True
            if settings.clear_flood:
                ids_to_delete = [
                    int(item)
                    for item in await redis.lrange(_list_key(context.chat_id, actor.id), 0, -1)
                ]

    if settings.timer_limit and settings.timer_seconds:
        timer_key = _timer_key(context.chat_id, actor.id)
        await redis.zadd(timer_key, {str(message_id): now})
        await redis.zremrangebyscore(timer_key, 0, now - settings.timer_seconds)
        await redis.expire(timer_key, settings.timer_seconds + 30)
        total = await redis.zcard(timer_key)

        if int(total) > settings.timer_limit:
            triggered = True
            if settings.clear_flood:
                ids_to_delete = [int(item) for item in await redis.zrange(timer_key, 0, -1)]

    if not triggered:
        return False

    lock_acquired = await redis.set(
        _punish_key(context.chat_id, actor.id),
        "1",
        ex=10,
        nx=True,
    )

    if not lock_acquired:
        return True

    for item in ids_to_delete:
        try:
            await context.client.delete_messages(context.chat_id, item)
        except Exception:
            pass

    await apply_action(
        context,
        user=actor,
        mode=settings.mode,
        mode_seconds=settings.mode_seconds,
        reason="Flooding",
        source="antiflood",
        delete_message=False,
    )

    await redis.delete(_count_key(context.chat_id, actor.id))
    await redis.delete(_list_key(context.chat_id, actor.id))
    await redis.delete(_timer_key(context.chat_id, actor.id))

    return True
```

---

# 9. AntiRaid module

## `src/rosex/modules/antiraid.py`

```python
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import time
from typing import Any

from rosex.repositories_automod import AntiRaidRepository
from rosex.services.exemptions import is_automod_exempt
from rosex.services.moderation import display_name, format_duration
from rosex.telegram.durations import DurationError, parse_duration
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/anti-spam/antiraid"


def _repo(context: Any) -> AntiRaidRepository:
    return AntiRaidRepository(context.session)


def _active_key(chat_id: int) -> str:
    return f"rosex:antiraid:active:{chat_id}"


def _joins_key(chat_id: int) -> str:
    return f"rosex:antiraid:joins:{chat_id}"


def register_antiraid_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "antiraid",
        required_right=AdminRight.RESTRICT_MEMBERS,
        group_only=True,
        supports_connection=True,
        summary="Show, enable or disable AntiRaid.",
        source=_SOURCE,
    )
    async def antiraid_command(context: Any) -> None:
        settings = await _repo(context).get_or_create(context.chat_id)
        value = context.parsed.arguments.strip().casefold()
        redis = context.redis

        if not value:
            ttl = await redis.ttl(_active_key(context.chat_id))
            state = f"active for {format_duration(ttl)}" if ttl and ttl > 0 else "inactive"
            await context.reply(
                "AntiRaid status:\n"
                f"State: {state}\n"
                f"Default duration: {format_duration(settings.raid_duration_seconds)}\n"
                f"Ban duration: {format_duration(settings.raid_action_seconds)}\n"
                f"Auto threshold: {settings.auto_threshold or 'disabled'}"
            )
            return

        if value in {"off", "no", "false"}:
            await redis.delete(_active_key(context.chat_id))
            await context.reply("AntiRaid is now disabled.")
            return

        seconds = settings.raid_duration_seconds

        if value not in {"on", "yes", "true"}:
            try:
                seconds = int(parse_duration(value).total_seconds())
            except DurationError as error:
                await context.reply(str(error))
                return

        await redis.set(_active_key(context.chat_id), "1", ex=seconds)
        await context.reply(f"AntiRaid is now active for {format_duration(seconds)}.")
        await context.log_event("settings", f"AntiRaid enabled for {format_duration(seconds)}.")

    @registry.command(
        "raidtime",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set the default AntiRaid active duration.",
        source=_SOURCE,
    )
    async def raid_time_command(context: Any) -> None:
        value = context.parsed.arguments.strip()

        if not value:
            settings = await _repo(context).get_or_create(context.chat_id)
            await context.reply(
                f"AntiRaid duration is {format_duration(settings.raid_duration_seconds)}."
            )
            return

        try:
            seconds = int(parse_duration(value).total_seconds())
        except DurationError as error:
            await context.reply(str(error))
            return

        settings = await _repo(context).get_or_create(context.chat_id)
        settings.raid_duration_seconds = seconds

        await context.reply(f"AntiRaid duration set to {format_duration(seconds)}.")

    @registry.command(
        "raidactiontime",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set how long raid joiners are temporarily banned.",
        source=_SOURCE,
    )
    async def raid_action_time_command(context: Any) -> None:
        value = context.parsed.arguments.strip()

        if not value:
            settings = await _repo(context).get_or_create(context.chat_id)
            await context.reply(
                f"Raid action duration is {format_duration(settings.raid_action_seconds)}."
            )
            return

        try:
            seconds = int(parse_duration(value).total_seconds())
        except DurationError as error:
            await context.reply(str(error))
            return

        settings = await _repo(context).get_or_create(context.chat_id)
        settings.raid_action_seconds = seconds

        await context.reply(f"Raid action duration set to {format_duration(seconds)}.")

    @registry.command(
        "autoantiraid",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Automatically enable AntiRaid after many joins.",
        source=_SOURCE,
    )
    async def auto_antiraid_command(context: Any) -> None:
        value = context.parsed.arguments.strip().casefold()
        settings = await _repo(context).get_or_create(context.chat_id)

        if not value:
            await context.reply(
                f"Auto AntiRaid threshold: {settings.auto_threshold or 'disabled'}"
            )
            return

        if value in {"off", "no", "0"}:
            settings.auto_threshold = None
            await context.reply("Auto AntiRaid is now disabled.")
            return

        if not value.isdigit():
            await context.reply("Use a number or off, for example: /autoantiraid 10")
            return

        threshold = int(value)

        if not 2 <= threshold <= 200:
            await context.reply("Auto AntiRaid threshold must be between 2 and 200.")
            return

        settings.auto_threshold = threshold
        await context.reply(
            f"Auto AntiRaid will activate after {threshold} joins in one minute."
        )


async def handle_antiraid_join(context: Any, user: Any) -> bool:
    settings = await _repo(context).get_or_create(context.chat_id)
    redis = context.redis
    active_key = _active_key(context.chat_id)

    if await is_automod_exempt(context, user):
        return False

    active = await redis.exists(active_key)

    if not active and settings.auto_threshold:
        now = int(time.time())
        joins_key = _joins_key(context.chat_id)
        await redis.zadd(joins_key, {str(user.id): now})
        await redis.zremrangebyscore(joins_key, 0, now - 60)
        await redis.expire(joins_key, 90)
        count = await redis.zcard(joins_key)

        if int(count) >= settings.auto_threshold:
            await redis.set(active_key, "1", ex=settings.raid_duration_seconds)
            active = True
            await context.log_event(
                "automated",
                f"Auto AntiRaid enabled after {count} joins in one minute.",
            )

    if not active:
        return False

    until = datetime.now(timezone.utc) + timedelta(seconds=settings.raid_action_seconds)

    await context.client.ban_chat_member(
        context.chat_id,
        user.id,
        until_date=until,
    )

    await context.moderation_repository.record(
        chat_id=context.chat_id,
        actor_id=context.bot_user.id,
        target_id=user.id,
        action="antiraid_tban",
        reason="AntiRaid active",
        expires_at=until,
        source_message_id=None,
    )

    await context.log_event(
        "automated",
        f"{display_name(user)} ({user.id}) was temporarily banned by AntiRaid.",
    )
    return True
```

---

# 10. Context and dispatcher integration

## `src/rosex/telegram/context.py` patch

Add `redis` to `CommandContext`:

```python
    redis: Any
```

Any place that constructs `CommandContext` must now pass:

```python
redis=self.redis
```

That includes `on_message`, `_handle_passive` and `on_chat_member_updated`.

## `src/rosex/modules/__init__.py` patch

Add imports:

```python
from rosex.modules.antiflood import register_antiflood_commands
from rosex.modules.antiraid import register_antiraid_commands
from rosex.modules.blocklists import register_blocklist_commands
from rosex.modules.locks import register_lock_commands
```

Then add these in `register_all_commands()`:

```python
    register_lock_commands(registry)
    register_blocklist_commands(registry)
    register_antiflood_commands(registry)
    register_antiraid_commands(registry)
```

Recommended position: after warning/report moderation commands and before notes/filters.

## `src/rosex/dispatcher.py` patch

Add imports:

```python
from rosex.modules.antiflood import handle_antiflood
from rosex.modules.antiraid import handle_antiraid_join
from rosex.modules.blocklists import handle_blocklists
from rosex.modules.locks import handle_locks
```

Replace `_handle_passive()` with:

```python
    async def _handle_passive(
        self,
        client: Any,
        message: Any,
        session: Any,
        chat: Any,
        actor: Any,
    ) -> None:
        from rosex.telegram.context import CommandContext
        from rosex.telegram.parser import ParsedCommand
        from rosex.telegram.registry import AdminRight, CommandSpec

        async def _noop(_: Any) -> None:
            return None

        placeholder = CommandSpec(
            name="__passive__",
            handler=_noop,
            required_right=AdminRight.NONE,
        )

        context = CommandContext(
            client=client,
            message=message,
            parsed=ParsedCommand("", "", "", None),
            spec=placeholder,
            session=session,
            settings=self.settings,
            bot_user=self.bot_user,
            admin_cache=self.admin_cache,
            logger=logger,
            chat_id=chat.id,
            chat_title=getattr(chat, "title", None),
            redis=self.redis,
        )

        if await handle_locks(context):
            return

        if await handle_blocklists(context):
            return

        if await handle_antiflood(context):
            return

        text = getattr(message, "text", "") or ""

        if text.startswith("#"):
            if await handle_hashtag_note(context):
                return

        await handle_filters(context)
```

In `on_chat_member_updated()`, pass `redis=self.redis` to the `CommandContext`, then add this before `send_greeting()`:

```python
                if is_join:
                    acted = await handle_antiraid_join(context, user)
                    if acted:
                        await session.commit()
                        return
```

This gives the join flow:

```text
AntiRaid
→ Greeting
```

CAPTCHA and federation-bans will be inserted before greetings in later milestones.

---

# 11. Help catalogue update

In `src/rosex/ui/catalog.py`, move these modules from `PLANNED` to `LIVE`.

## Locks entry

```python
    HelpModule(
        key="locks",
        title="Locks",
        state=ModuleState.LIVE,
        style=ButtonStyle.DANGER,
        summary="Delete and act on locked content types before blocklists run.",
        commands=(
            CommandEntry("/locks", "Show enabled locks.", admin_only=True),
            CommandEntry("/locks list", "Show every supported lock type.", admin_only=True),
            CommandEntry("/locktypes", "List supported lock types."),
            CommandEntry("/lock <type>", "Enable a lock.", admin_only=True),
            CommandEntry("/lock <type> ### <reason> {ban}", "Set a custom lock action.", admin_only=True),
            CommandEntry("/unlock <type>", "Disable a lock.", admin_only=True),
            CommandEntry("/lockwarns <on/off>", "Warn users when locks match.", admin_only=True),
            CommandEntry("/allowlist <item>", "Allow a URL, inline bot, pack or forward source.", admin_only=True),
            CommandEntry("/rmallowlist <item>", "Remove an allowlist item.", admin_only=True),
            CommandEntry("/rmallowlistall", "Clear the allowlist.", admin_only=True),
        ),
        examples=(
            Example("Stop invite links", "/lock invitelink ### No invite links. {tmute 10m}", "Invite links are deleted and the sender is muted."),
            Example("Allow one domain", "/allowlist wikipedia.org", "Wikipedia links bypass URL/button/invite-related locks."),
            Example("Warn instead of only deleting", "/lockwarns on", "Lock matches now issue a warning."),
        ),
        permission_note="Requires Delete Messages. Custom punishments require ROSE X to have Ban Users.",
        source="https://missrose.org/docs/anti-spam/locks",
    ),
```

## Blocklists entry

```python
    HelpModule(
        key="blocklists",
        title="Blocklists",
        state=ModuleState.LIVE,
        style=ButtonStyle.DANGER,
        summary="Delete and punish messages matching blocked words, phrases, packs or sources.",
        commands=(
            CommandEntry("/addblocklist <trigger> [reason]", "Add a blocklist item.", admin_only=True),
            CommandEntry('/addblocklist "<phrase>" [reason]', "Add a phrase trigger.", admin_only=True),
            CommandEntry('/addblocklist (one, two, "three words") <reason>', "Add several triggers.", admin_only=True),
            CommandEntry("/blocklist", "List blocklist items.", admin_only=True),
            CommandEntry("/rmblocklist <trigger>", "Remove an item.", admin_only=True),
            CommandEntry("/rmblocklistall", "Remove all items.", admin_only=True),
            CommandEntry("/blocklistmode <action>", "Set default mode.", admin_only=True),
            CommandEntry("/blocklistdelete <on/off>", "Toggle deleting matches.", admin_only=True),
            CommandEntry("/setblocklistreason <reason>", "Set default reason.", admin_only=True),
            CommandEntry("/resetblocklistreason", "Reset default reason.", admin_only=True),
        ),
        examples=(
            Example("Mute profanity for one minute", '/addblocklist "stupid" Be respectful. {tmute 1m}', "The match is deleted and the user is muted."),
            Example("Block PDF files", "/addblocklist file:*.pdf No PDFs here.", "Matching documents are deleted."),
            Example("Default to warnings", "/blocklistmode warn", "Future blocklist matches issue warnings."),
        ),
        permission_note="Admins and approved users are exempt. Locks run before blocklists.",
        source="https://missrose.org/docs/anti-spam/blocklists",
    ),
```

## Antiflood entry

```python
    HelpModule(
        key="antiflood",
        title="Antiflood",
        state=ModuleState.LIVE,
        style=ButtonStyle.DANGER,
        summary="Punish members who send too many messages consecutively or within a time window.",
        commands=(
            CommandEntry("/flood", "Show antiflood settings.", admin_only=True),
            CommandEntry("/setflood <number/off>", "Set consecutive-message antiflood.", admin_only=True),
            CommandEntry("/setfloodtimer <number> <duration>", "Set timed antiflood.", admin_only=True),
            CommandEntry("/setfloodmode <mode>", "Set the punishment.", admin_only=True),
            CommandEntry("/clearflood <on/off>", "Delete the full flood burst.", admin_only=True),
        ),
        examples=(
            Example("Mute after five consecutive messages", "/setflood 5", "The fifth extra flood message triggers punishment."),
            Example("Detect rapid spam", "/setfloodtimer 5 10s", "More than five messages in ten seconds triggers punishment."),
            Example("Mute for ten minutes", "/setfloodmode tmute 10m", "Antiflood mode set to tmute."),
        ),
        permission_note="Admins and approved users are exempt.",
        source="https://missrose.org/docs/anti-spam/antiflood",
    ),
```

## AntiRaid entry

```python
    HelpModule(
        key="antiraid",
        title="AntiRaid",
        state=ModuleState.LIVE,
        style=ButtonStyle.DANGER,
        summary="Temporarily ban new joiners while a raid is active.",
        commands=(
            CommandEntry("/antiraid", "Show AntiRaid status.", admin_only=True),
            CommandEntry("/antiraid on", "Enable AntiRaid using the default duration.", admin_only=True),
            CommandEntry("/antiraid <duration>", "Enable AntiRaid for a custom duration.", admin_only=True),
            CommandEntry("/antiraid off", "Disable AntiRaid.", admin_only=True),
            CommandEntry("/raidtime <duration>", "Set the default active duration.", admin_only=True),
            CommandEntry("/raidactiontime <duration>", "Set the temporary-ban duration.", admin_only=True),
            CommandEntry("/autoantiraid <number/off>", "Enable automatic raid detection.", admin_only=True),
        ),
        examples=(
            Example("Enable for six hours", "/antiraid 6h", "AntiRaid is now active for 6h."),
            Example("Ban raid joiners for three hours", "/raidactiontime 3h", "Raid action duration set to 3h."),
            Example("Auto-enable after ten joins", "/autoantiraid 10", "AntiRaid will activate after 10 joins in one minute."),
        ),
        permission_note="Requires Ban Users. Approved users and admins are exempt.",
        source="https://missrose.org/docs/anti-spam/antiraid",
    ),
```

Update `tests/test_help_catalog.py` expected counts:

```python
assert len(LIVE_MODULES) == 20
assert len(PLANNED_MODULES) == 6
```

---

# 12. Tests

## `tests/test_action_modes.py`

```python
import pytest

from rosex.services.action_modes import parse_mode_tokens, split_custom_mode


def test_default_mode_is_nothing() -> None:
    mode = parse_mode_tokens(())
    assert mode.mode == "nothing"
    assert mode.seconds is None
    assert mode.silent is False


def test_tmute_mode() -> None:
    mode = parse_mode_tokens(("tmute", "10m"))
    assert mode.mode == "tmute"
    assert mode.seconds == 600


def test_silent_kick_mode() -> None:
    mode = parse_mode_tokens(("skick",))
    assert mode.mode == "kick"
    assert mode.silent is True


def test_rejects_unknown_mode() -> None:
    with pytest.raises(ValueError):
        parse_mode_tokens(("explode",))


def test_split_custom_mode() -> None:
    reason, mode = split_custom_mode("No spam here {tban 1w}")

    assert reason == "No spam here"
    assert mode is not None
    assert mode.mode == "tban"
    assert mode.seconds == 604800
```

## `tests/test_lock_detection.py`

```python
from dataclasses import dataclass

from rosex.services.lock_detection import is_lock_match


@dataclass
class Message:
    text: str | None = None
    caption: str | None = None
    sticker: object | None = None
    photo: object | None = None
    video: object | None = None
    voice: object | None = None
    document: object | None = None
    entities: list | None = None
    caption_entities: list | None = None
    forward_origin: object | None = None
    via_bot: object | None = None
    media_group_id: str | None = None


def test_url_lock() -> None:
    assert is_lock_match("url", Message(text="Visit https://example.com"))


def test_invitelink_lock() -> None:
    assert is_lock_match("invitelink", Message(text="Join t.me/+abcdef"))


def test_botlink_lock() -> None:
    assert is_lock_match("botlink", Message(text="Use t.me/examplebot"))


def test_command_lock() -> None:
    assert is_lock_match("command", Message(text="/start hello"))


def test_cyrillic_lock() -> None:
    assert is_lock_match("cyrillic", Message(text="Привет"))


def test_zalgo_lock() -> None:
    assert is_lock_match("zalgo", Message(text="h̷e̵l̸l̵o̵"))
```

## `tests/test_blocklist_matching.py`

```python
from dataclasses import dataclass

from rosex.services.blocklist_matching import entry_matches, text_matches


@dataclass
class Entry:
    trigger: str
    match_mode: str = "word"
    entry_type: str = "text"


@dataclass
class Message:
    text: str | None = None
    caption: str | None = None
    document: object | None = None
    sticker: object | None = None
    forward_origin: object | None = None
    via_bot: object | None = None
    from_user: object | None = None


@dataclass
class Document:
    file_name: str


def test_full_word_match() -> None:
    assert text_matches("hi", "word", "hi there")
    assert not text_matches("hi", "word", "this is not matched")


def test_accent_normalisation() -> None:
    assert text_matches("hi there", "word", "hî   thérê")


def test_prefix_match() -> None:
    assert text_matches("earn", "prefix", "earn money now")
    assert not text_matches("earn", "prefix", "please earn money")


def test_exact_match() -> None:
    assert text_matches("hi", "exact", " HI ")
    assert not text_matches("hi", "exact", "hi there")


def test_wildcard_file_match() -> None:
    assert entry_matches(
        Entry("file:*.pdf", "wildcard", "file"),
        Message(document=Document("rules.pdf")),
    )
```

## `tests/test_antiflood_keys.py`

```python
from rosex.modules.antiflood import (
    _count_key,
    _last_key,
    _list_key,
    _punish_key,
    _timer_key,
)


def test_antiflood_keys_include_chat_and_user() -> None:
    assert _last_key(-100).endswith(":-100")
    assert "42" in _count_key(-100, 42)
    assert "42" in _list_key(-100, 42)
    assert "42" in _timer_key(-100, 42)
    assert "42" in _punish_key(-100, 42)
```

## `tests/test_registry_coverage.py` patch

Add these names to `EXPECTED_COMMANDS`:

```python
    "locks", "locktypes", "lock", "unlock", "lockwarns",
    "allowlist", "rmallowlist", "rmallowlistall",
    "addblocklist", "blocklistadd", "blocklist", "rmblocklist",
    "rmblocklistall", "blocklistmode", "blocklistdelete",
    "setblocklistreason", "resetblocklistreason",
    "flood", "setflood", "setfloodtimer", "setfloodmode", "clearflood",
    "antiraid", "raidtime", "raidactiontime", "autoantiraid",
```

---

# 13. README addition

Append:

```markdown
## Milestone 4: Locks, Blocklists, Antiflood and AntiRaid

Run the migration:

`alembic upgrade head`

### Locks

- `/locktypes`
- `/locks`
- `/locks list`
- `/lock sticker`
- `/lock invitelink ### No invite links. {tmute 10m}`
- `/unlock sticker`
- `/lockwarns on`
- `/allowlist wikipedia.org`
- `/rmallowlist wikipedia.org`
- `/rmallowlistall`

Locks run before blocklists. Admins and approved users are exempt.

Reaction-only locks are not enabled yet because the verified Vekgram documentation
does not currently expose a stable reaction-update handler.

### Blocklists

- `/addblocklist spam No spam.`
- `/addblocklist "bad phrase" Stop that. {warn}`
- `/addblocklist (hi, hey, "hello there") Please ask your question directly.`
- `/addblocklist file:*.pdf No PDFs.`
- `/addblocklist forward:@channelname No forwarded ads.`
- `/blocklist`
- `/rmblocklist spam`
- `/rmblocklistall`
- `/blocklistmode tmute 10m`
- `/blocklistdelete on`
- `/setblocklistreason Automated moderation.`
- `/resetblocklistreason`

Supported blocklist entry types: text, prefix, exact, lookalike, file, stickerpack,
forward, inline, name and username.

### Antiflood

- `/flood`
- `/setflood 5`
- `/setflood off`
- `/setfloodtimer 5 10s`
- `/setfloodtimer off`
- `/setfloodmode tmute 10m`
- `/clearflood on`

Consecutive and timed antiflood both use Redis. Clearflood deletes the whole
burst instead of only the messages after the limit.

### AntiRaid

- `/antiraid`
- `/antiraid on`
- `/antiraid 6h`
- `/antiraid off`
- `/raidtime 6h`
- `/raidactiontime 1h`
- `/autoantiraid 10`
- `/autoantiraid off`

AntiRaid temporarily bans new joiners while active. AutoAntiRaid activates when
the configured number of users joins within one minute.

### Required bot rights

For Milestone 4, ROSE X needs:

- Delete Messages
- Ban Users
- Invite Users, later needed by CAPTCHA/join-request features
```

---

# 14. Verification notes

MissRose documents `/flood`, `/setflood`, `/setfloodtimer`, `/setfloodmode` and `/clearflood`, including consecutive-mode, timed-mode, supported punishment modes and clearflood behaviour [3]. It documents `/antiraid`, `/raidtime`, `/raidactiontime` and `/autoantiraid`, including the 6-hour default active duration and 1-hour default temporary-ban duration [4]. It documents lock precedence over blocklists, `/locks`, `/locks list`, `/locktypes`, `/lock`, `/unlock`, `/lockwarns`, custom lock modes and allowlists [1]. It documents `/addblocklist`, `/rmblocklist`, `/rmblocklistall`, `/blocklist`, `/blocklistmode`, `/blocklistdelete`, custom blocklist reasons, wildcard modifiers, prefix/exact/lookalike entries, sticker packs, files, forwards, inline bots, names and usernames [2][5][6].

Vekgram provides the methods used here: `delete_messages` for deleting offending messages [7], `ban_chat_member` with `until_date` for temporary bans [8], `restrict_chat_member` with `ChatPermissions` for mutes [9], and `get_chat_member` for exemption checks [10]. The lock classifiers rely on verified `Message` fields including `forward_origin`, `media_group_id`, `checklist`, `external_reply`, `via_bot`, `guest_query_id`, service fields, media fields, entities and captions [11]. Custom emoji detection uses `MessageEntity.custom_emoji_id`; sticker-pack handling uses `Sticker.set_name` [12][13]. Join handling uses `ChatMemberUpdated.new_chat_member` [14].

## Sources

[1] https://missrose.org/docs/anti-spam/locks  
[2] https://missrose.org/docs/anti-spam/blocklists  
[3] https://missrose.org/docs/anti-spam/antiflood  
[4] https://missrose.org/docs/anti-spam/antiraid  
[5] https://missrose.org/docs/anti-spam/blocklists/modes  
[6] https://missrose.org/docs/anti-spam/blocklists/advanced  
[7] https://vekgram.com/api/methods/delete_messages  
[8] https://vekgram.com/api/methods/ban_chat_member  
[9] https://vekgram.com/api/methods/restrict_chat_member  
[10] https://vekgram.com/api/methods/get_chat_member  
[11] https://vekgram.com/api/types/Message  
[12] https://vekgram.com/api/types/MessageEntity  
[13] https://vekgram.com/api/types/Sticker  
[14] https://vekgram.com/api/types/ChatMemberUpdated

# 15. Remaining modules after Milestone 4

The remaining unfinished modules are now:

1. CAPTCHA
2. Clean command
3. Clean service
4. Clean bot messages
5. Federations
6. Import/Export
7. Languages
8. Misc and advanced commands
9. Privacy
10. Topics

Next recommended milestone: **CAPTCHA**, because it must be inserted into the join pipeline before greetings and after AntiRaid/federation checks.