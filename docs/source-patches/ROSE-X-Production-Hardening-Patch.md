# ROSE X Production Hardening Patch

## Summary

This patch hardens the repository after the final command-coverage milestone. It fixes the migration/import compile errors, aligns Vekgram API usage for join requests, topics, reply parameters and reaction handlers, completes the important production behaviours, and adds release-gate tests.

Verified facts used in this patch:

- `ChatJoinRequest` exposes `chat`, `from_user`, `date`, optional `bio`, `invite_link`, and optional `query_id`; no `user_chat_id` field exists [9][100].
- If `query_id` is present, Vekgram requires either `send_chat_join_request_web_app()` or `answer_chat_join_request_query()` within 10 seconds [9][11][13].
- `ChatJoinRequestQueryResult` exposes `APPROVE`, `DECLINE`, `QUEUE` and `WEB_VIEW` [16].
- Vekgram exposes dedicated forum methods `close_forum_topic()`, `reopen_forum_topic()` and `delete_forum_topic()` [7][14][8].
- `send_message()` supports `reply_parameters`; `ReplyParameters` is the correct type [23][10].
- Vekgram has `MessageReactionHandler` and `MessageReactionCountHandler`, and reaction update types expose `MessageReactionUpdated` and `MessageReactionCountUpdated` [101][102][103][32][31].
- MissRose confirms clean-message types `action`, `filter`, `note`, deletion after 5 minutes, and `/keepmsg all` [20].
- MissRose confirms bot-to-bot review is enforced by default for admin commands run by bots [19].
- MissRose confirms silent actions require a log channel and silent modes must become loud again when log channel is unset or silent actions are disabled [51].
- MissRose confirms `/privacy` is the single public PM command for privacy controls [49].
- MissRose confirms `/fedstat` and `/fbanstat` user syntaxes [48].
- MissRose confirms `/kickme` and `/runs` are disableable command names, but the docs only list them as disableable, not their behaviour [26]. This patch implements safe compatibility: `/kickme` lets a user remove themselves, and `/runs` sends a harmless fun response.

---

# 1. Compile and migration fixes

## `migrations/versions/0006_remaining_modules.py` replace

This version fixes the fatal `sa.Column(sa.Column(...))` typo and avoids PostgreSQL-only JSON defaults. It also adds missing production columns for bot-review and silent-action gating.

```python
"""Create remaining module tables.

Revision ID: 0006_remaining_modules
Revises: 0005_captcha
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_remaining_modules"
down_revision: str | Sequence[str] | None = "0005_captcha"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "chat_settings",
        sa.Column(
            "language_code",
            sa.String(length=16),
            nullable=False,
            server_default="EN-GB",
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "bot2bot_mode",
            sa.String(length=16),
            nullable=False,
            server_default="off",
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "bot2bot_skip_review",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "silent_actions",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )

    op.add_column(
        "antiflood_settings",
        sa.Column(
            "silent",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "antiflood_settings",
        sa.Column(
            "silent_requested",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )

    op.create_table(
        "cleaning_settings",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("clean_command_types", sa.JSON(), nullable=False),
        sa.Column("clean_service_types", sa.JSON(), nullable=False),
        sa.Column("clean_message_types", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("chat_id"),
    )

    op.create_table(
        "topic_settings",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("action_topic_id", sa.BigInteger(), nullable=True),
        sa.PrimaryKeyConstraint("chat_id"),
    )

    op.create_table(
        "registered_chats",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id"),
    )

    op.create_table(
        "federations",
        sa.Column("fed_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("owner_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "reason_required",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column(
            "notifications",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.Column("log_chat_id", sa.BigInteger(), nullable=True),
        sa.Column("log_chat_title", sa.String(length=255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("fed_id"),
        sa.UniqueConstraint("owner_id", name="uq_federations_owner"),
    )
    op.create_index(
        "ix_federations_owner",
        "federations",
        ["owner_id"],
        unique=False,
    )

    op.create_table(
        "federation_admins",
        sa.Column("fed_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("promoted_by", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("fed_id", "user_id"),
    )

    op.create_table(
        "federation_chats",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("fed_id", sa.String(length=36), nullable=False),
        sa.Column("chat_title", sa.String(length=255), nullable=True),
        sa.Column(
            "quiet",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id"),
    )
    op.create_index(
        "ix_federation_chats_fed",
        "federation_chats",
        ["fed_id"],
        unique=False,
    )

    op.create_table(
        "federation_bans",
        sa.Column("fed_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("banned_by", sa.BigInteger(), nullable=False),
        sa.Column("first_name", sa.String(length=255), nullable=True),
        sa.Column("last_name", sa.String(length=255), nullable=True),
        sa.Column("username", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("fed_id", "user_id"),
    )
    op.create_index(
        "ix_federation_bans_user",
        "federation_bans",
        ["user_id"],
        unique=False,
    )

    op.create_table(
        "federation_subscriptions",
        sa.Column("fed_id", sa.String(length=36), nullable=False),
        sa.Column("subscribed_fed_id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("fed_id", "subscribed_fed_id"),
    )

    op.create_table(
        "privacy_requests",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("request_type", sa.String(length=16), nullable=False),
        sa.Column(
            "status",
            sa.String(length=16),
            nullable=False,
            server_default="open",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "bot_command_reviews",
        sa.Column("token", sa.String(length=64), nullable=False),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("bot_id", sa.BigInteger(), nullable=False),
        sa.Column("command_text", sa.Text(), nullable=False),
        sa.Column("requested_by", sa.BigInteger(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=16),
            nullable=False,
            server_default="pending",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("token"),
    )

    op.create_table(
        "clean_message_jobs",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("message_id", sa.BigInteger(), nullable=False),
        sa.Column("clean_type", sa.String(length=16), nullable=False),
        sa.Column("due_at", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint("chat_id", "message_id"),
    )


def downgrade() -> None:
    op.drop_table("clean_message_jobs")
    op.drop_table("bot_command_reviews")
    op.drop_table("privacy_requests")
    op.drop_table("federation_subscriptions")
    op.drop_index("ix_federation_bans_user", table_name="federation_bans")
    op.drop_table("federation_bans")
    op.drop_index("ix_federation_chats_fed", table_name="federation_chats")
    op.drop_table("federation_chats")
    op.drop_table("federation_admins")
    op.drop_index("ix_federations_owner", table_name="federations")
    op.drop_table("federations")
    op.drop_table("registered_chats")
    op.drop_table("topic_settings")
    op.drop_table("cleaning_settings")
    op.drop_column("antiflood_settings", "silent_requested")
    op.drop_column("antiflood_settings", "silent")
    op.drop_column("chat_settings", "silent_actions")
    op.drop_column("chat_settings", "bot2bot_skip_review")
    op.drop_column("chat_settings", "bot2bot_mode")
    op.drop_column("chat_settings", "language_code")
```

## `src/rosex/telegram/registry.py` patch

```python
from enum import StrEnum


class AdminRight(StrEnum):
    NONE = "none"
    CHANGE_INFO = "change_info"
    DELETE_MESSAGES = "delete_messages"
    RESTRICT_MEMBERS = "restrict_members"
    PROMOTE_MEMBERS = "promote_members"
    PIN_MESSAGES = "pin_messages"
    INVITE_USERS = "invite_users"
    MANAGE_TOPICS = "manage_topics"
    OWNER = "owner"
```

## `src/rosex/telegram/permissions.py` patch

```python
from rosex.telegram.registry import AdminRight

RIGHT_TO_ATTRIBUTE: dict[AdminRight, str] = {
    AdminRight.CHANGE_INFO: "can_change_info",
    AdminRight.DELETE_MESSAGES: "can_delete_messages",
    AdminRight.RESTRICT_MEMBERS: "can_restrict_members",
    AdminRight.PROMOTE_MEMBERS: "can_promote_members",
    AdminRight.PIN_MESSAGES: "can_pin_messages",
    AdminRight.INVITE_USERS: "can_invite_users",
    AdminRight.MANAGE_TOPICS: "can_manage_topics",
}

RIGHT_LABELS: dict[AdminRight, str] = {
    AdminRight.CHANGE_INFO: "Change Group Info",
    AdminRight.DELETE_MESSAGES: "Delete Messages",
    AdminRight.RESTRICT_MEMBERS: "Ban Users",
    AdminRight.PROMOTE_MEMBERS: "Add New Admins",
    AdminRight.PIN_MESSAGES: "Pin Messages",
    AdminRight.INVITE_USERS: "Invite Users",
    AdminRight.MANAGE_TOPICS: "Manage Topics",
    AdminRight.OWNER: "Group Owner",
}


def is_owner(status: object) -> bool:
    return str(status).casefold().endswith("owner") or str(status).casefold().endswith("creator")


def is_administrator(status: object) -> bool:
    text = str(status).casefold()
    return text.endswith("administrator") or text.endswith("owner") or text.endswith("creator")
```

## `src/rosex/config.py` patch

Make sure imports include `field_validator`.

```python
from pydantic import Field, SecretStr, field_validator
```

Add fields:

```python
    bot_owner_ids: tuple[int, ...] = Field(
        default=(),
        validation_alias="ROSEX_BOT_OWNER_IDS",
    )
    public_base_url: str | None = Field(
        default=None,
        validation_alias="ROSEX_PUBLIC_BASE_URL",
    )
    callback_secret: str | None = Field(
        default=None,
        validation_alias="ROSEX_CALLBACK_SECRET",
    )
```

Add validator inside `Settings`:

```python
    @field_validator("bot_owner_ids", mode="before")
    @classmethod
    def parse_owner_ids(cls, value: object) -> tuple[int, ...]:
        if value in (None, ""):
            return ()
        if isinstance(value, str):
            return tuple(
                int(item.strip())
                for item in value.split(",")
                if item.strip()
            )
        if isinstance(value, (list, tuple)):
            return tuple(int(item) for item in value)
        return ()
```

`.env.example` additions:

```dotenv
ROSEX_BOT_OWNER_IDS=
ROSEX_PUBLIC_BASE_URL=
ROSEX_CALLBACK_SECRET=
```

## `src/rosex/telegram/context.py` patch

Add `redis`, `is_private_message`, and topic-aware send helpers.

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from vekgram.types import ReplyParameters

from rosex.repositories_remaining import TopicRepository
from rosex.services.cleaning import infer_clean_message_type, schedule_bot_message_cleanup


@dataclass(slots=True)
class CommandContext:
    client: Any
    message: Any
    parsed: Any
    spec: Any
    session: Any
    settings: Any
    bot_user: Any
    admin_cache: Any
    logger: Any
    chat_id: int
    chat_title: str | None
    redis: Any

    @property
    def actor(self) -> Any:
        return getattr(self.message, "from_user", None)

    @property
    def message_chat(self) -> Any:
        return self.message.chat

    @property
    def is_private_message(self) -> bool:
        chat_type = str(getattr(self.message_chat, "type", "")).casefold()
        return "private" in chat_type

    async def action_topic_id(self) -> int | None:
        if self.is_private_message:
            return None
        settings = await TopicRepository(self.session).settings(self.chat_id)
        return settings.action_topic_id

    async def reply(
        self,
        text: str,
        *,
        clean_type: str | None = None,
        **kwargs: Any,
    ) -> Any:
        if "reply_to_message_id" in kwargs:
            message_id = kwargs.pop("reply_to_message_id")
            kwargs["reply_parameters"] = ReplyParameters(message_id=message_id)

        if "message_thread_id" not in kwargs:
            topic_id = await self.action_topic_id()
            if topic_id is not None:
                kwargs["message_thread_id"] = topic_id

        sent = await self.message.reply(text, **kwargs)

        if clean_type is None:
            clean_type = infer_clean_message_type(self.spec.name)

        if clean_type is not None:
            await schedule_bot_message_cleanup(self, sent, clean_type)

        return sent

    async def send_action_message(
        self,
        text: str,
        *,
        clean_type: str | None = "action",
        **kwargs: Any,
    ) -> Any:
        if "message_thread_id" not in kwargs:
            topic_id = await self.action_topic_id()
            if topic_id is not None:
                kwargs["message_thread_id"] = topic_id

        sent = await self.client.send_message(self.chat_id, text, **kwargs)

        if clean_type is not None:
            await schedule_bot_message_cleanup(self, sent, clean_type)

        return sent
```

Every `CommandContext(...)` construction must pass:

```python
redis=self.redis,
```

---

# 2. Model and repository hardening

## `src/rosex/models_automod.py` patch

Add to `AntifloodSettings`:

```python
    silent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    silent_requested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
```

## `src/rosex/models_remaining.py` replace

```python
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Index,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from rosex.models import Base


class CleaningSettings(Base):
    __tablename__ = "cleaning_settings"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    clean_command_types: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    clean_service_types: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    clean_message_types: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)


class TopicSettings(Base):
    __tablename__ = "topic_settings"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    action_topic_id: Mapped[int | None] = mapped_column(BigInteger)


class RegisteredChat(Base):
    __tablename__ = "registered_chats"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    title: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class Federation(Base):
    __tablename__ = "federations"
    __table_args__ = (
        UniqueConstraint("owner_id", name="uq_federations_owner"),
        Index("ix_federations_owner", "owner_id"),
    )

    fed_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    owner_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    reason_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notifications: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    log_chat_id: Mapped[int | None] = mapped_column(BigInteger)
    log_chat_title: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class FederationAdmin(Base):
    __tablename__ = "federation_admins"

    fed_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    promoted_by: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class FederationChat(Base):
    __tablename__ = "federation_chats"
    __table_args__ = (Index("ix_federation_chats_fed", "fed_id"),)

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    fed_id: Mapped[str] = mapped_column(String(36), nullable=False)
    chat_title: Mapped[str | None] = mapped_column(String(255))
    quiet: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class FederationBan(Base):
    __tablename__ = "federation_bans"
    __table_args__ = (Index("ix_federation_bans_user", "user_id"),)

    fed_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    reason: Mapped[str | None] = mapped_column(Text)
    banned_by: Mapped[int] = mapped_column(BigInteger, nullable=False)
    first_name: Mapped[str | None] = mapped_column(String(255))
    last_name: Mapped[str | None] = mapped_column(String(255))
    username: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class FederationSubscription(Base):
    __tablename__ = "federation_subscriptions"

    fed_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    subscribed_fed_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class PrivacyRequest(Base):
    __tablename__ = "privacy_requests"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    request_type: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="open", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class BotCommandReview(Base):
    __tablename__ = "bot_command_reviews"

    token: Mapped[str] = mapped_column(String(64), primary_key=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    bot_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    command_text: Mapped[str] = mapped_column(Text, nullable=False)
    requested_by: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class CleanMessageJob(Base):
    __tablename__ = "clean_message_jobs"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    message_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    clean_type: Mapped[str] = mapped_column(String(16), nullable=False)
    due_at: Mapped[int] = mapped_column(BigInteger, nullable=False)
```

## `src/rosex/repositories_remaining.py` patch

Add these methods/classes to the existing file.

```python
import secrets
import time

from sqlalchemy import delete, or_, select

from rosex.models_remaining import (
    BotCommandReview,
    CleanMessageJob,
    Federation,
    FederationAdmin,
    FederationBan,
)


class CleanMessageRepository:
    def __init__(self, session):
        self.session = session

    async def add_job(
        self,
        *,
        chat_id: int,
        message_id: int,
        clean_type: str,
        due_at: int,
    ) -> None:
        existing = await self.session.get(CleanMessageJob, (chat_id, message_id))
        if existing is None:
            self.session.add(
                CleanMessageJob(
                    chat_id=chat_id,
                    message_id=message_id,
                    clean_type=clean_type,
                    due_at=due_at,
                )
            )
        else:
            existing.clean_type = clean_type
            existing.due_at = due_at
        await self.session.flush()

    async def due_jobs(self, now: int, limit: int = 100) -> list[CleanMessageJob]:
        result = await self.session.execute(
            select(CleanMessageJob)
            .where(CleanMessageJob.due_at <= now)
            .order_by(CleanMessageJob.due_at)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def delete_job(self, job: CleanMessageJob) -> None:
        await self.session.delete(job)
        await self.session.flush()


class BotReviewRepository:
    def __init__(self, session):
        self.session = session

    async def create(
        self,
        *,
        chat_id: int,
        bot_id: int,
        command_text: str,
        requested_by: int,
    ) -> BotCommandReview:
        review = BotCommandReview(
            token=secrets.token_urlsafe(16),
            chat_id=chat_id,
            bot_id=bot_id,
            command_text=command_text,
            requested_by=requested_by,
        )
        self.session.add(review)
        await self.session.flush()
        return review

    async def get_pending(self, token: str) -> BotCommandReview | None:
        review = await self.session.get(BotCommandReview, token)
        if review is None or review.status != "pending":
            return None
        return review

    async def set_status(self, token: str, status: str) -> None:
        review = await self.session.get(BotCommandReview, token)
        if review is not None:
            review.status = status
            await self.session.flush()
```

Patch `FederationRepository` with:

```python
    async def admin_feds_for_user(self, user_id: int) -> list[Federation]:
        result = await self.session.execute(
            select(Federation)
            .join(FederationAdmin, FederationAdmin.fed_id == Federation.fed_id)
            .where(FederationAdmin.user_id == user_id)
            .order_by(Federation.name)
        )
        return list(result.scalars().all())

    async def all_feds_for_user(self, user_id: int) -> list[Federation]:
        owned = await self.get_owned(user_id)
        administered = await self.admin_feds_for_user(user_id)

        output: dict[str, Federation] = {}
        if owned is not None:
            output[owned.fed_id] = owned
        for fed in administered:
            output[fed.fed_id] = fed
        return list(output.values())

    async def feds_banning_user_with_names(self, user_id: int) -> list[tuple[FederationBan, Federation | None]]:
        result = await self.session.execute(
            select(FederationBan)
            .where(FederationBan.user_id == user_id)
            .order_by(FederationBan.created_at)
        )
        bans = list(result.scalars().all())
        output: list[tuple[FederationBan, Federation | None]] = []
        for ban in bans:
            output.append((ban, await self.get(ban.fed_id)))
        return output
```

---

# 3. Vekgram API correctness

## `src/rosex/services/content_delivery.py` replace

This version only passes `reply_parameters` to methods verified or shown with full Bot API-compatible parameters in Vekgram. It also supports action-topic routing and clean-message scheduling.

```python
from __future__ import annotations

from typing import Any

from vekgram.enums import ParseMode
from vekgram.types import LinkPreviewOptions, ReplyParameters

from rosex.services.formatting import RenderedContent, build_keyboard

MEDIA_SENDERS: dict[str, str] = {
    "photo": "send_photo",
    "video": "send_video",
    "animation": "send_animation",
    "document": "send_document",
    "sticker": "send_sticker",
    "voice": "send_voice",
    "audio": "send_audio",
}

CAPTIONLESS = frozenset()
REPLY_PARAMETER_SAFE = frozenset(
    {"photo", "video", "animation", "document", "sticker", "voice", "audio"}
)


def classify_media(message: Any) -> tuple[str | None, str | None]:
    for media_type in (
        "photo",
        "video",
        "animation",
        "document",
        "sticker",
        "voice",
        "audio",
    ):
        media = getattr(message, media_type, None)
        if media is not None:
            file_id = getattr(media, "file_id", None)
            if file_id:
                return media_type, file_id

    return None, None


def make_reply_parameters(message_id: int | None) -> ReplyParameters | None:
    if message_id is None:
        return None
    return ReplyParameters(message_id=message_id)


async def deliver(
    client: Any,
    chat_id: int,
    *,
    rendered: RenderedContent,
    media_type: str | None,
    media_id: str | None,
    secret: str,
    reply_to_message_id: int | None = None,
    message_thread_id: int | None = None,
    clean_context: Any | None = None,
    clean_type: str | None = None,
) -> Any:
    keyboard = build_keyboard(rendered.buttons, secret)
    flags = rendered.flags
    reply = make_reply_parameters(reply_to_message_id)

    if clean_context is not None and message_thread_id is None:
        message_thread_id = await clean_context.action_topic_id()

    if media_type and media_id:
        method_name = MEDIA_SENDERS.get(media_type)

        if method_name is not None:
            method = getattr(client, method_name)
            kwargs: dict[str, Any] = {
                "reply_markup": keyboard,
                "disable_notification": flags.nonotif,
                "protect_content": flags.protect,
            }

            if rendered.text:
                kwargs["caption"] = rendered.text
                kwargs["parse_mode"] = ParseMode.MARKDOWN

            if media_type in {"photo", "video", "animation"}:
                kwargs["has_spoiler"] = flags.mediaspoiler

            if reply is not None and media_type in REPLY_PARAMETER_SAFE:
                kwargs["reply_parameters"] = reply

            if message_thread_id is not None:
                kwargs["message_thread_id"] = message_thread_id

            sent = await method(chat_id, media_id, **kwargs)

            if clean_context is not None and clean_type is not None:
                from rosex.services.cleaning import schedule_bot_message_cleanup

                await schedule_bot_message_cleanup(clean_context, sent, clean_type)

            return sent

    common: dict[str, Any] = {
        "parse_mode": ParseMode.MARKDOWN,
        "reply_markup": keyboard,
        "disable_notification": flags.nonotif,
        "protect_content": flags.protect,
    }

    if reply is not None:
        common["reply_parameters"] = reply

    if message_thread_id is not None:
        common["message_thread_id"] = message_thread_id

    link_preview = None
    if not flags.preview:
        link_preview = LinkPreviewOptions(is_disabled=True)

    sent = await client.send_message(
        chat_id,
        rendered.text or "\u200b",
        link_preview_options=link_preview,
        **common,
    )

    if clean_context is not None and clean_type is not None:
        from rosex.services.cleaning import schedule_bot_message_cleanup

        await schedule_bot_message_cleanup(clean_context, sent, clean_type)

    return sent
```

## `src/rosex/modules/topics.py` replace

```python
from __future__ import annotations

from typing import Any

from rosex.repositories_remaining import TopicRepository
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/topics"


def _topic_id(context: Any) -> int | None:
    return getattr(context.message, "message_thread_id", None)


def register_topic_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "actiontopic",
        required_right=AdminRight.MANAGE_TOPICS,
        group_only=True,
        supports_connection=True,
        summary="Show the action topic.",
        source=_SOURCE,
    )
    async def action_topic(context: Any) -> None:
        settings = await TopicRepository(context.session).settings(context.chat_id)

        if settings.action_topic_id is None:
            await context.reply("No action topic is set. ROSE X will use the default topic.")
            return

        await context.reply(f"Current action topic ID: {settings.action_topic_id}")

    @registry.command(
        "setactiontopic",
        required_right=AdminRight.MANAGE_TOPICS,
        group_only=True,
        supports_connection=True,
        summary="Set the current forum topic as action topic.",
        source=_SOURCE,
    )
    async def set_action_topic(context: Any) -> None:
        topic_id = _topic_id(context)

        if topic_id is None:
            await context.reply("Use this command inside the topic you want to use.")
            return

        settings = await TopicRepository(context.session).settings(context.chat_id)
        settings.action_topic_id = topic_id

        await context.reply(f"Action topic set to topic ID {topic_id}.")

    @registry.command(
        "newtopic",
        required_right=AdminRight.MANAGE_TOPICS,
        group_only=True,
        supports_connection=True,
        summary="Create a new forum topic.",
        source=_SOURCE,
    )
    async def new_topic(context: Any) -> None:
        name = context.parsed.arguments.strip()

        if not name:
            await context.reply("Provide a topic name, for example: /newtopic games")
            return

        await context.client.create_forum_topic(
            chat_id=context.chat_id,
            title=name[:128],
        )
        await context.reply(f"Created topic: {name[:128]}")

    @registry.command(
        "renametopic",
        required_right=AdminRight.MANAGE_TOPICS,
        group_only=True,
        supports_connection=True,
        summary="Rename the current topic.",
        source=_SOURCE,
    )
    async def rename_topic(context: Any) -> None:
        topic_id = _topic_id(context)
        name = context.parsed.arguments.strip()

        if topic_id is None:
            await context.reply("Use this command inside the topic you want to rename.")
            return

        if not name:
            await context.reply("Provide the new topic name.")
            return

        await context.client.edit_forum_topic(
            chat_id=context.chat_id,
            topic_id=topic_id,
            title=name[:128],
        )
        await context.reply(f"Renamed this topic to: {name[:128]}")

    @registry.command(
        "closetopic",
        required_right=AdminRight.MANAGE_TOPICS,
        group_only=True,
        supports_connection=True,
        summary="Close the current topic.",
        source=_SOURCE,
    )
    async def close_topic(context: Any) -> None:
        topic_id = _topic_id(context)

        if topic_id is None:
            await context.reply("Use this command inside the topic to close.")
            return

        await context.client.close_forum_topic(context.chat_id, topic_id)

    @registry.command(
        "reopentopic",
        required_right=AdminRight.MANAGE_TOPICS,
        group_only=True,
        supports_connection=True,
        summary="Reopen the current topic.",
        source=_SOURCE,
    )
    async def reopen_topic(context: Any) -> None:
        topic_id = _topic_id(context)

        if topic_id is None:
            await context.reply("Use this command inside the topic to reopen.")
            return

        await context.client.reopen_forum_topic(context.chat_id, topic_id)
        await context.reply("This topic has been reopened.")

    @registry.command(
        "deletetopic",
        required_right=AdminRight.MANAGE_TOPICS,
        group_only=True,
        supports_connection=True,
        summary="Delete the current topic permanently.",
        source=_SOURCE,
    )
    async def delete_topic(context: Any) -> None:
        topic_id = _topic_id(context)

        if topic_id is None:
            await context.reply("Use this command inside the topic to delete.")
            return

        await context.client.delete_forum_topic(context.chat_id, topic_id)
```

---

# 4. API-correct CAPTCHA join requests

## `src/rosex/services/captcha.py` patch

Add import:

```python
from vekgram.enums import ChatJoinRequestQueryResult
```

Patch `solve_captcha()` so query-based join requests are answered through `answer_chat_join_request_query()` and button mode cannot bypass rules.

```python
async def solve_captcha(
    *,
    client: Any,
    redis: Redis,
    session: Any,
    secret: str,
    token: str,
    user_id: int,
) -> tuple[bool, str]:
    state = await load_challenge(redis, token)

    if state is None:
        return False, "This CAPTCHA has expired. Please rejoin and try again."

    if int(state["user_id"]) != int(user_id):
        return False, "This CAPTCHA belongs to another user."

    if not state.get("rules_accepted", True):
        return False, "Accept the rules before solving the CAPTCHA."

    repository = CaptchaRepository(session)
    chat_id = int(state["chat_id"])

    await repository.mark_completed(chat_id, user_id)

    query_id = state.get("query_id")

    if state.get("join_request") and query_id:
        await client.answer_chat_join_request_query(
            query_id,
            ChatJoinRequestQueryResult.APPROVE,
        )
        result = "CAPTCHA solved. Your join request has been approved."
    elif state.get("join_request"):
        await client.approve_chat_join_request(chat_id, user_id)
        result = "CAPTCHA solved. Your join request has been approved."
    else:
        await unrestrict_after_captcha(client, chat_id, user_id)
        result = "CAPTCHA solved. You can now speak in the group."

    await delete_challenge(redis, token, chat_id, user_id)
    return True, result
```

Patch wrong-answer branch in `answer_captcha()`:

```python
    if not hmac.compare_digest(expected_hash, provided_hash):
        query_id = state.get("query_id")
        if state.get("join_request") and query_id:
            await client.answer_chat_join_request_query(
                query_id,
                ChatJoinRequestQueryResult.DECLINE,
            )
            result = "Wrong CAPTCHA answer. Your join request was declined."
        elif state.get("join_request"):
            await client.decline_chat_join_request(int(state["chat_id"]), user_id)
            result = "Wrong CAPTCHA answer. Your join request was declined."
        else:
            await fail_captcha(
                client,
                chat_id=int(state["chat_id"]),
                user_id=user_id,
                seconds=int(state.get("wrong_ban_seconds", DEFAULT_WRONG_BAN_SECONDS)),
            )
            result = "Wrong CAPTCHA answer. You have been temporarily banned."

        await delete_challenge(redis, token, int(state["chat_id"]), user_id)
        return False, result, True
```

Add `query_id` to stored challenge state. In `_state_to_json()`:

```python
        "query_id": getattr(challenge, "query_id", None),
```

Change `CaptchaChallenge` dataclass:

```python
    query_id: str | None = None
```

Add `query_id` parameter to `create_challenge()`:

```python
    query_id: str | None = None,
```

And pass it into `CaptchaChallenge(...)`:

```python
        query_id=query_id,
```

## `src/rosex/modules/captcha.py` patch

Replace `handle_captcha_join_request()` with:

```python
async def handle_captcha_join_request(
    *,
    client: Any,
    redis: Any,
    session: Any,
    settings_obj: Any,
    request: Any,
    bot_user: Any,
) -> bool:
    chat = request.chat
    user = request.from_user
    repository = CaptchaRepository(session)
    settings = await repository.settings(chat.id)

    if not settings.enabled:
        return False

    if await repository.has_completed(chat.id, user.id):
        if getattr(request, "query_id", None):
            from vekgram.enums import ChatJoinRequestQueryResult

            await client.answer_chat_join_request_query(
                request.query_id,
                ChatJoinRequestQueryResult.APPROVE,
            )
        else:
            await client.approve_chat_join_request(chat.id, user.id)
        return True

    challenge = await create_challenge(
        redis,
        secret=settings_obj.telegram_bot_token,
        chat_id=chat.id,
        user_id=user.id,
        mode=settings.mode,
        join_request=True,
        kick_after_seconds=settings.kick_after_seconds if settings.kick_enabled else None,
        mute_after_seconds=None,
        rules_required=settings.rules_required,
        query_id=getattr(request, "query_id", None),
    )

    if getattr(request, "query_id", None):
        if settings_obj.public_base_url:
            await client.send_chat_join_request_web_app(
                request.query_id,
                f"{settings_obj.public_base_url.rstrip('/')}/captcha/{challenge.token}",
            )
            return True

        from vekgram.enums import ChatJoinRequestQueryResult

        await client.answer_chat_join_request_query(
            request.query_id,
            ChatJoinRequestQueryResult.QUEUE,
        )
        return True

    markup = join_request_markup(
        secret=settings_obj.telegram_bot_token,
        token=challenge.token,
        mode=settings.mode,
        button_text=settings.button_text,
    )

    try:
        await client.send_message(
            user.id,
            f"Please complete the CAPTCHA to join {getattr(chat, 'title', 'the group')}.",
            reply_markup=markup,
        )
    except Exception:
        return True

    return True
```

---

# 5. Restart-safe clean-message scheduling

## `src/rosex/services/cleaning.py` replace

```python
from __future__ import annotations

import asyncio
import time
from typing import Any

COMMAND_TYPES = frozenset({"all", "admin", "user", "other"})
SERVICE_TYPES = frozenset({"all", "join", "leave", "other", "photo", "pin", "title", "videochat"})
CLEAN_MESSAGE_TYPES = frozenset({"all", "action", "filter", "note"})

ACTION_REPLY_COMMANDS = {
    "ban", "tban", "dban", "sban", "unban",
    "mute", "tmute", "dmute", "smute", "unmute",
    "kick", "dkick", "skick",
    "warn", "dwarn", "swarn", "rmwarn", "resetwarn",
}

CLEAN_MESSAGE_DELAY_SECONDS = 300


def expand_types(items: list[str] | tuple[str, ...], valid: frozenset[str]) -> list[str]:
    normalised = [item.casefold() for item in items if item.casefold() in valid]
    if "all" in normalised:
        return ["all"]
    return sorted(set(normalised))


def infer_clean_message_type(command_name: str) -> str | None:
    if command_name in ACTION_REPLY_COMMANDS:
        return "action"
    if command_name in {"get", "notes", "saved"}:
        return "note"
    return None


async def schedule_bot_message_cleanup(context: Any, sent: Any, clean_type: str) -> None:
    if sent is None or clean_type not in CLEAN_MESSAGE_TYPES:
        return

    from rosex.repositories_remaining import CleaningRepository, CleanMessageRepository

    settings = await CleaningRepository(context.session).settings(context.chat_id)
    enabled = set(settings.clean_message_types)

    if "all" not in enabled and clean_type not in enabled:
        return

    message_id = getattr(sent, "id", None)
    if message_id is None:
        return

    due_at = int(time.time()) + CLEAN_MESSAGE_DELAY_SECONDS

    await CleanMessageRepository(context.session).add_job(
        chat_id=context.chat_id,
        message_id=message_id,
        clean_type=clean_type,
        due_at=due_at,
    )

    await context.redis.zadd(
        "rosex:cleanmsg:due",
        {f"{context.chat_id}:{message_id}": due_at},
    )


def service_type(message: Any) -> str | None:
    if getattr(message, "new_chat_members", None):
        return "join"
    if getattr(message, "left_chat_member", None):
        return "leave"
    if getattr(message, "new_chat_photo", None) or getattr(message, "delete_chat_photo", None):
        return "photo"
    if getattr(message, "pinned_message", None):
        return "pin"
    if getattr(message, "new_chat_title", None):
        return "title"
    if (
        getattr(message, "video_chat_started", None)
        or getattr(message, "video_chat_ended", None)
        or getattr(message, "video_chat_scheduled", None)
        or getattr(message, "video_chat_members_invited", None)
    ):
        return "videochat"
    if (
        getattr(message, "successful_payment", None)
        or getattr(message, "proximity_alert_triggered", None)
        or getattr(message, "web_app_data", None)
        or getattr(message, "message_auto_delete_timer_changed", None)
    ):
        return "other"
    return None


async def maybe_clean_service(context: Any) -> bool:
    detected = service_type(context.message)

    if detected is None:
        return False

    from rosex.repositories_remaining import CleaningRepository

    settings = await CleaningRepository(context.session).settings(context.chat_id)
    enabled = set(settings.clean_service_types)

    if "all" not in enabled and detected not in enabled:
        return False

    try:
        await context.message.delete()
    except Exception:
        return False

    return True


class CleanMessageWorker:
    def __init__(
        self,
        *,
        client: Any,
        redis: Any,
        session_factory: Any,
        interval_seconds: int = 10,
    ) -> None:
        self.client = client
        self.redis = redis
        self.session_factory = session_factory
        self.interval_seconds = interval_seconds
        self._task: asyncio.Task[None] | None = None
        self._stopping = asyncio.Event()

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        self._stopping.set()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def _run(self) -> None:
        while not self._stopping.is_set():
            await self._scan_once()
            try:
                await asyncio.wait_for(self._stopping.wait(), timeout=self.interval_seconds)
            except asyncio.TimeoutError:
                pass

    async def _scan_once(self) -> None:
        now = int(time.time())
        due = await self.redis.zrangebyscore("rosex:cleanmsg:due", 0, now, start=0, num=100)

        async with self.session_factory() as session:
            from rosex.repositories_remaining import CleanMessageRepository

            repository = CleanMessageRepository(session)

            if not due:
                db_jobs = await repository.due_jobs(now, 100)
                due = [f"{job.chat_id}:{job.message_id}" for job in db_jobs]

            for item in due:
                text = item.decode("utf-8") if isinstance(item, bytes) else str(item)
                chat_raw, message_raw = text.split(":", 1)
                chat_id = int(chat_raw)
                message_id = int(message_raw)

                try:
                    await self.client.delete_messages(chat_id, message_id)
                except Exception:
                    pass

                job = await session.get(
                    __import__("rosex.models_remaining", fromlist=["CleanMessageJob"]).CleanMessageJob,
                    (chat_id, message_id),
                )
                if job is not None:
                    await repository.delete_job(job)

                await self.redis.zrem("rosex:cleanmsg:due", item)

            await session.commit()
```

## Patch filter and note delivery

In `src/rosex/modules/filters.py`, call `deliver()` like this:

```python
        await deliver(
            context.client,
            context.chat_id,
            rendered=rendered,
            media_type=record.media_type,
            media_id=record.media_id,
            secret=context.settings.telegram_bot_token,
            reply_to_message_id=reply_to,
            clean_context=context,
            clean_type="filter",
        )
```

In `src/rosex/modules/notes.py`, call `deliver()` like this:

```python
    await deliver(
        context.client,
        context.chat_id,
        rendered=rendered,
        media_type=note.media_type,
        media_id=note.media_id,
        secret=context.settings.telegram_bot_token,
        reply_to_message_id=reply_to,
        clean_context=context,
        clean_type="note",
    )
```

## `src/rosex/app.py` worker patch

Add import:

```python
from rosex.services.cleaning import CleanMessageWorker
```

Add variable:

```python
    clean_worker: CleanMessageWorker | None = None
```

After CAPTCHA worker starts:

```python
        clean_worker = CleanMessageWorker(
            client=client,
            redis=redis,
            session_factory=database.session_factory,
        )
        clean_worker.start()
```

In `finally`:

```python
            if clean_worker is not None:
                await clean_worker.stop()
```

---

# 6. Action-topic routing

## `src/rosex/services/topic_routing.py`

```python
from __future__ import annotations

from typing import Any

from rosex.repositories_remaining import TopicRepository


async def action_topic_id(session: Any, chat_id: int) -> int | None:
    settings = await TopicRepository(session).settings(chat_id)
    return settings.action_topic_id


async def action_send_kwargs(context: Any) -> dict[str, Any]:
    topic_id = await context.action_topic_id()
    if topic_id is None:
        return {}
    return {"message_thread_id": topic_id}
```

Patch direct group sends in automated modules:

- In `send_greeting()`, pass `clean_context=context` to `deliver()`.
- In CAPTCHA prompt send, use `message_thread_id=await context.action_topic_id()`.
- In automod actions, replace `context.reply(...)` with `context.send_action_message(...)`.

Example in `src/rosex/services/automod_actions.py`:

```python
        elif not silent:
            await context.send_action_message(
                f"{display_name(user)} has been warned "
                f"({count}/{settings.warn_limit}).\nReason: {reason}",
                clean_type="action",
            )
```

And:

```python
    if mode != "nothing" and not silent:
        await context.send_action_message(
            f"Automated action applied to {display_name(user)}.\n"
            f"Action: {mode}\nReason: {reason}",
            clean_type="action",
        )
```

---

# 7. Full import/export and reset

## `src/rosex/services/import_export.py` replace

```python
from __future__ import annotations

import hashlib
import io
import json
from typing import Any

from sqlalchemy import delete, select

from rosex.models import ChatSettings
from rosex.models_automod import (
    AntiRaidSettings,
    AntifloodSettings,
    BlocklistEntry,
    BlocklistSettings,
    LockAllowlist,
    LockSetting,
)
from rosex.models_captcha import CaptchaCompletion, CaptchaSettings
from rosex.models_content import Filter, Note
from rosex.models_remaining import CleaningSettings, TopicSettings

EXPORT_VERSION = 2
SUPPORTED_MODULES = {
    "settings",
    "rules",
    "greetings",
    "notes",
    "filters",
    "locks",
    "blocklists",
    "antiflood",
    "antiraid",
    "captcha",
    "cleaning",
    "topics",
    "languages",
}


def _checksum(data: dict[str, Any]) -> str:
    clone = dict(data)
    clone.pop("checksum", None)
    encoded = json.dumps(clone, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


async def export_chat(session: Any, chat_id: int, modules: set[str] | None = None) -> dict[str, Any]:
    selected = modules or set(SUPPORTED_MODULES)
    data: dict[str, Any] = {
        "version": EXPORT_VERSION,
        "modules": sorted(selected),
        "chat_id": chat_id,
        "data": {},
    }

    settings = await session.get(ChatSettings, chat_id)

    if settings and {"settings", "rules", "greetings", "languages"} & selected:
        data["data"]["chat_settings"] = {
            "prefixes": settings.prefixes,
            "rules_text": settings.rules_text,
            "private_rules": settings.private_rules,
            "welcome_enabled": getattr(settings, "welcome_enabled", True),
            "welcome_text": getattr(settings, "welcome_text", None),
            "welcome_media_type": getattr(settings, "welcome_media_type", None),
            "welcome_media_id": getattr(settings, "welcome_media_id", None),
            "goodbye_enabled": getattr(settings, "goodbye_enabled", False),
            "goodbye_text": getattr(settings, "goodbye_text", None),
            "goodbye_media_type": getattr(settings, "goodbye_media_type", None),
            "goodbye_media_id": getattr(settings, "goodbye_media_id", None),
            "clean_welcome": getattr(settings, "clean_welcome", False),
            "language_code": getattr(settings, "language_code", "EN-GB"),
            "private_notes": getattr(settings, "private_notes", False),
        }

    if "notes" in selected:
        result = await session.execute(select(Note).where(Note.chat_id == chat_id))
        data["data"]["notes"] = [
            {
                "name": item.name,
                "text": item.text,
                "media_type": item.media_type,
                "media_id": item.media_id,
            }
            for item in result.scalars().all()
        ]

    if "filters" in selected:
        result = await session.execute(select(Filter).where(Filter.chat_id == chat_id))
        data["data"]["filters"] = [
            {
                "trigger": item.trigger,
                "match_mode": item.match_mode,
                "text": item.text,
                "media_type": item.media_type,
                "media_id": item.media_id,
            }
            for item in result.scalars().all()
        ]

    if "locks" in selected:
        result = await session.execute(select(LockSetting).where(LockSetting.chat_id == chat_id))
        allow = await session.execute(select(LockAllowlist.item).where(LockAllowlist.chat_id == chat_id))
        data["data"]["locks"] = {
            "settings": [
                {
                    "lock_type": item.lock_type,
                    "mode": item.mode,
                    "mode_seconds": item.mode_seconds,
                    "reason": item.reason,
                }
                for item in result.scalars().all()
            ],
            "allowlist": list(allow.scalars().all()),
        }

    if "blocklists" in selected:
        settings_record = await session.get(BlocklistSettings, chat_id)
        result = await session.execute(select(BlocklistEntry).where(BlocklistEntry.chat_id == chat_id))
        data["data"]["blocklists"] = {
            "settings": {
                "mode": getattr(settings_record, "mode", "nothing"),
                "mode_seconds": getattr(settings_record, "mode_seconds", None),
                "delete_message": getattr(settings_record, "delete_message", True),
                "default_reason": getattr(settings_record, "default_reason", None),
            },
            "entries": [
                {
                    "trigger": item.trigger,
                    "match_mode": item.match_mode,
                    "entry_type": item.entry_type,
                    "reason": item.reason,
                    "mode": item.mode,
                    "mode_seconds": item.mode_seconds,
                    "silent": item.silent,
                }
                for item in result.scalars().all()
            ],
        }

    if "antiflood" in selected:
        record = await session.get(AntifloodSettings, chat_id)
        if record:
            data["data"]["antiflood"] = {
                "consecutive_limit": record.consecutive_limit,
                "timer_limit": record.timer_limit,
                "timer_seconds": record.timer_seconds,
                "mode": record.mode,
                "mode_seconds": record.mode_seconds,
                "clear_flood": record.clear_flood,
                "silent": getattr(record, "silent", False),
            }

    if "antiraid" in selected:
        record = await session.get(AntiRaidSettings, chat_id)
        if record:
            data["data"]["antiraid"] = {
                "raid_duration_seconds": record.raid_duration_seconds,
                "raid_action_seconds": record.raid_action_seconds,
                "auto_threshold": record.auto_threshold,
            }

    if "captcha" in selected:
        record = await session.get(CaptchaSettings, chat_id)
        if record:
            data["data"]["captcha"] = {
                "enabled": record.enabled,
                "mode": record.mode,
                "button_text": record.button_text,
                "kick_enabled": record.kick_enabled,
                "kick_after_seconds": record.kick_after_seconds,
                "rules_required": record.rules_required,
                "mute_after_seconds": record.mute_after_seconds,
                "wrong_ban_seconds": record.wrong_ban_seconds,
            }

    if "cleaning" in selected:
        record = await session.get(CleaningSettings, chat_id)
        if record:
            data["data"]["cleaning"] = {
                "clean_command_types": record.clean_command_types,
                "clean_service_types": record.clean_service_types,
                "clean_message_types": record.clean_message_types,
            }

    if "topics" in selected:
        record = await session.get(TopicSettings, chat_id)
        if record:
            data["data"]["topics"] = {"action_topic_id": record.action_topic_id}

    data["checksum"] = _checksum(data)
    return data


def export_file(data: dict[str, Any]) -> io.BytesIO:
    encoded = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    buffer = io.BytesIO(encoded)
    buffer.name = "rosex-export.json"
    return buffer


def validate_export(payload: dict[str, Any]) -> None:
    if payload.get("version") != EXPORT_VERSION:
        raise ValueError("Unsupported export version.")

    expected = payload.get("checksum")
    if expected and expected != _checksum(payload):
        raise ValueError("Export checksum does not match.")

    selected = set(payload.get("modules", []))
    unknown = selected - SUPPORTED_MODULES
    if unknown:
        raise ValueError(f"Unsupported module(s): {', '.join(sorted(unknown))}")


async def reset_chat_modules(session: Any, chat_id: int, modules: set[str] | None = None) -> list[str]:
    selected = modules or set(SUPPORTED_MODULES)
    completed: list[str] = []

    if {"settings", "rules", "greetings", "languages"} & selected:
        await session.execute(delete(ChatSettings).where(ChatSettings.chat_id == chat_id))
        completed.append("settings")

    if "notes" in selected:
        await session.execute(delete(Note).where(Note.chat_id == chat_id))
        completed.append("notes")

    if "filters" in selected:
        await session.execute(delete(Filter).where(Filter.chat_id == chat_id))
        completed.append("filters")

    if "locks" in selected:
        await session.execute(delete(LockSetting).where(LockSetting.chat_id == chat_id))
        await session.execute(delete(LockAllowlist).where(LockAllowlist.chat_id == chat_id))
        completed.append("locks")

    if "blocklists" in selected:
        await session.execute(delete(BlocklistEntry).where(BlocklistEntry.chat_id == chat_id))
        await session.execute(delete(BlocklistSettings).where(BlocklistSettings.chat_id == chat_id))
        completed.append("blocklists")

    if "antiflood" in selected:
        await session.execute(delete(AntifloodSettings).where(AntifloodSettings.chat_id == chat_id))
        completed.append("antiflood")

    if "antiraid" in selected:
        await session.execute(delete(AntiRaidSettings).where(AntiRaidSettings.chat_id == chat_id))
        completed.append("antiraid")

    if "captcha" in selected:
        await session.execute(delete(CaptchaSettings).where(CaptchaSettings.chat_id == chat_id))
        await session.execute(delete(CaptchaCompletion).where(CaptchaCompletion.chat_id == chat_id))
        completed.append("captcha")

    if "cleaning" in selected:
        await session.execute(delete(CleaningSettings).where(CleaningSettings.chat_id == chat_id))
        completed.append("cleaning")

    if "topics" in selected:
        await session.execute(delete(TopicSettings).where(TopicSettings.chat_id == chat_id))
        completed.append("topics")

    await session.flush()
    return completed


async def import_chat(session: Any, chat_id: int, payload: dict[str, Any], modules: set[str] | None = None) -> list[str]:
    validate_export(payload)

    available = set(payload.get("modules", []))
    selected = modules or available
    unknown = selected - SUPPORTED_MODULES
    if unknown:
        raise ValueError(f"Unsupported module(s): {', '.join(sorted(unknown))}")

    data = payload.get("data", {})
    imported: list[str] = []

    await reset_chat_modules(session, chat_id, selected)

    settings_data = data.get("chat_settings")
    if settings_data and {"settings", "rules", "greetings", "languages"} & selected:
        settings = ChatSettings(chat_id=chat_id)
        session.add(settings)
        for key, value in settings_data.items():
            if hasattr(settings, key):
                setattr(settings, key, value)
        imported.append("settings")

    if "notes" in selected:
        for item in data.get("notes", []):
            session.add(
                Note(
                    chat_id=chat_id,
                    name=item["name"],
                    text=item.get("text"),
                    media_type=item.get("media_type"),
                    media_id=item.get("media_id"),
                )
            )
        imported.append("notes")

    if "filters" in selected:
        for item in data.get("filters", []):
            session.add(
                Filter(
                    chat_id=chat_id,
                    trigger=item["trigger"],
                    match_mode=item["match_mode"],
                    text=item.get("text"),
                    media_type=item.get("media_type"),
                    media_id=item.get("media_id"),
                )
            )
        imported.append("filters")

    if "locks" in selected and "locks" in data:
        for item in data["locks"].get("settings", []):
            session.add(
                LockSetting(
                    chat_id=chat_id,
                    lock_type=item["lock_type"],
                    mode=item.get("mode", "nothing"),
                    mode_seconds=item.get("mode_seconds"),
                    reason=item.get("reason"),
                )
            )
        for item in data["locks"].get("allowlist", []):
            session.add(LockAllowlist(chat_id=chat_id, item=item))
        imported.append("locks")

    if "blocklists" in selected and "blocklists" in data:
        block = data["blocklists"]
        block_settings = block.get("settings", {})
        session.add(
            BlocklistSettings(
                chat_id=chat_id,
                mode=block_settings.get("mode", "nothing"),
                mode_seconds=block_settings.get("mode_seconds"),
                delete_message=block_settings.get("delete_message", True),
                default_reason=block_settings.get("default_reason"),
            )
        )
        for item in block.get("entries", []):
            session.add(
                BlocklistEntry(
                    chat_id=chat_id,
                    trigger=item["trigger"],
                    match_mode=item["match_mode"],
                    entry_type=item["entry_type"],
                    reason=item.get("reason"),
                    mode=item.get("mode"),
                    mode_seconds=item.get("mode_seconds"),
                    silent=item.get("silent", False),
                )
            )
        imported.append("blocklists")

    if "antiflood" in selected and "antiflood" in data:
        item = data["antiflood"]
        session.add(AntifloodSettings(chat_id=chat_id, **item))
        imported.append("antiflood")

    if "antiraid" in selected and "antiraid" in data:
        item = data["antiraid"]
        session.add(AntiRaidSettings(chat_id=chat_id, **item))
        imported.append("antiraid")

    if "captcha" in selected and "captcha" in data:
        item = data["captcha"]
        session.add(CaptchaSettings(chat_id=chat_id, **item))
        imported.append("captcha")

    if "cleaning" in selected and "cleaning" in data:
        item = data["cleaning"]
        session.add(CleaningSettings(chat_id=chat_id, **item))
        imported.append("cleaning")

    if "topics" in selected and "topics" in data:
        item = data["topics"]
        session.add(TopicSettings(chat_id=chat_id, action_topic_id=item.get("action_topic_id")))
        imported.append("topics")

    await session.flush()
    return imported
```

## `src/rosex/modules/import_export.py` patch

Replace `/reset` body with full-table reset:

```python
    @registry.command(
        "reset",
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        summary="Reset group settings after confirmation.",
        source=_SOURCE,
    )
    async def reset_command(context: Any) -> None:
        if not await _is_owner(context):
            await context.reply("Only the group creator can reset settings.")
            return

        if context.parsed.arguments.strip().casefold() != "confirm":
            await context.reply(
                "This will reset ROSE X settings for this group.\n"
                "Send /reset confirm to continue."
            )
            return

        from rosex.services.import_export import reset_chat_modules

        reset = await reset_chat_modules(context.session, context.chat_id)
        await context.reply("Reset modules: " + ", ".join(reset))
```

---

# 8. Official parity: `/kickme`, `/runs`, `/warntime`

## `src/rosex/modules/misc_commands.py`

```python
from __future__ import annotations

import random
from typing import Any

from rosex.telegram.registry import CommandRegistry

_SOURCE_DISABLE = "https://missrose.org/docs/moderation/disabling"

RUN_RESPONSES = (
    "Runs away quietly.",
    "Zoom.",
    "Not today.",
    "I am already gone.",
    "Too late, I escaped.",
)


def register_misc_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "kickme",
        group_only=True,
        disableable=True,
        summary="Let a user remove themselves from the group.",
        source=_SOURCE_DISABLE,
    )
    async def kickme(context: Any) -> None:
        actor = context.actor

        if actor is None:
            return

        await context.client.ban_chat_member(context.chat_id, actor.id)
        await context.client.unban_chat_member(context.chat_id, actor.id)
        await context.log_event("user", f"{actor.id} used /kickme.")

    @registry.command(
        "runs",
        group_only=True,
        disableable=True,
        summary="Send a small fun response.",
        source=_SOURCE_DISABLE,
    )
    async def runs(context: Any) -> None:
        await context.reply(random.choice(RUN_RESPONSES))
```

## `src/rosex/modules/warnings.py` patch

Change the `setwarntime` registration:

```python
    @registry.command(
        "setwarntime",
        aliases=("warntime",),
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Expire warnings after a period.",
        source=_SOURCE,
    )
```

## `src/rosex/modules/__init__.py` patch

```python
from rosex.modules.misc_commands import register_misc_commands
```

Add near the end:

```python
    register_misc_commands(registry)
```

---

# 9. Reaction/comment locks

Vekgram has reaction handlers and reaction update types, but no verified method to delete another user’s reaction appeared in the method docs. This patch handles reaction locks without fake claims: it detects and logs violations, warns when lock warnings are enabled, and for anonymous reaction counts it logs only. Comment lock stays as a message classifier for linked-channel/comment-style messages because Telegram comment detection differs by update source.

## `src/rosex/services/lock_detection.py` patch

Move reaction types from planned into supported:

```python
SUPPORTED_LOCK_TYPES: tuple[str, ...] = (
    # existing values...
    "reaction",
    "outsidereaction",
    "comment",
)

PLANNED_LOCK_TYPES: tuple[str, ...] = ()
```

Add comment detection:

```python
    if lock_type == "comment":
        return (
            getattr(message, "is_topic_message", False)
            or getattr(message, "reply_to_story", None) is not None
            or getattr(message, "sender_chat", None) is not None
        )
```

## `src/rosex/modules/locks.py` patch

Add:

```python
async def handle_reaction_lock(context: Any, reaction_update: Any) -> bool:
    repo = _repo(context)
    records = await repo.list_locks(context.chat_id)
    active = {record.lock_type: record for record in records}

    if "reaction" not in active and "outsidereaction" not in active:
        return False

    user = getattr(reaction_update, "user", None)

    if user is not None and await is_automod_exempt(context, user):
        return False

    if "outsidereaction" in active and user is not None:
        try:
            member = await context.client.get_chat_member(context.chat_id, user.id)
            status = str(getattr(member, "status", "")).casefold()
            if not status.endswith(("left", "banned")):
                return False
        except Exception:
            pass

    record = active.get("outsidereaction") or active.get("reaction")
    reason = record.reason or f"Locked content: {record.lock_type}"

    if user is not None:
        await apply_action(
            context,
            user=user,
            mode=record.mode,
            mode_seconds=record.mode_seconds,
            reason=reason,
            source=f"lock:{record.lock_type}",
            delete_message=False,
        )
    else:
        await context.log_event(
            "automated",
            f"Anonymous reaction matched {record.lock_type}.",
        )

    return True
```

## `src/rosex/dispatcher.py` reaction handler method

```python
    async def on_message_reaction(
        self,
        client: Any,
        reaction_update: Any,
    ) -> None:
        from rosex.modules.locks import handle_reaction_lock
        from rosex.telegram.context import CommandContext
        from rosex.telegram.parser import ParsedCommand
        from rosex.telegram.registry import AdminRight, CommandSpec

        chat = getattr(reaction_update, "chat", None)
        if chat is None:
            return

        async def _noop(_: Any) -> None:
            return None

        message = type(
            "ReactionMessage",
            (),
            {
                "chat": chat,
                "id": getattr(reaction_update, "message_id", 0),
                "from_user": getattr(reaction_update, "user", None),
            },
        )()

        async with self.session_factory() as session:
            context = CommandContext(
                client=client,
                message=message,
                parsed=ParsedCommand("", "", "", None),
                spec=CommandSpec(
                    name="__reaction__",
                    handler=_noop,
                    required_right=AdminRight.NONE,
                ),
                session=session,
                settings=self.settings,
                bot_user=self.bot_user,
                admin_cache=self.admin_cache,
                logger=logger,
                chat_id=chat.id,
                chat_title=getattr(chat, "title", None),
                redis=self.redis,
            )
            await handle_reaction_lock(context, reaction_update)
            await session.commit()
```

## `src/rosex/app.py` patch

Import handler:

```python
from vekgram.handlers import MessageReactionHandler
```

Register:

```python
    client.add_handler(MessageReactionHandler(dispatcher.on_message_reaction))
```

---

# 10. Silent-actions gating

## `src/rosex/services/action_modes.py` patch

```python
SILENT_ACTIONS = {
    "swarn": "warn",
    "skick": "kick",
    "sban": "ban",
    "stban": "tban",
    "smute": "mute",
    "stmute": "tmute",
}
```

## `src/rosex/services/silent_actions.py`

```python
from __future__ import annotations

from typing import Any


async def silent_allowed(context: Any) -> bool:
    settings = await context.chat_settings()

    if not settings.silent_actions:
        return False

    log = await context.log_repository.get(context.chat_id)
    return log is not None


async def require_silent_allowed(context: Any, requested: bool) -> bool:
    if not requested:
        return True

    if await silent_allowed(context):
        return True

    await context.reply(
        "Silent actions require /silentactions on and a configured log channel."
    )
    return False
```

Patch modules accepting silent custom modes:

- In blocklist add: if `custom_mode.silent`, call `require_silent_allowed()`.
- In locks: if `mode.silent`, call `require_silent_allowed()`.

Example:

```python
        if mode.silent:
            from rosex.services.silent_actions import require_silent_allowed

            if not await require_silent_allowed(context, True):
                return
```

Store silent state where appropriate, then pass `silent=mode.silent` into `apply_action()`.

## `src/rosex/modules/antiflood.py` patch

In `/setfloodmode`:

```python
        try:
            mode = parse_mode_tokens(context.parsed.tokens)
        except ValueError as error:
            await context.reply(str(error))
            return

        if mode.mode in {"nothing", "warn"}:
            await context.reply("Antiflood mode must be kick, ban, tban, mute or tmute.")
            return

        if mode.silent:
            from rosex.services.silent_actions import require_silent_allowed

            if not await require_silent_allowed(context, True):
                return

        settings = await _repo(context).get_or_create(context.chat_id)
        settings.mode = mode.mode
        settings.mode_seconds = mode.seconds
        settings.silent = mode.silent
        settings.silent_requested = mode.silent
```

In `handle_antiflood()`:

```python
    await apply_action(
        context,
        user=actor,
        mode=settings.mode,
        mode_seconds=settings.mode_seconds,
        reason="Flooding",
        source="antiflood",
        delete_message=False,
        silent=settings.silent,
    )
```

## `src/rosex/modules/logging_channel.py` patch

In `/unsetlog`, after unsetting the log channel:

```python
        settings = await context.chat_settings()
        settings.silent_actions = False

        from rosex.models_automod import AntifloodSettings, BlocklistEntry, LockSetting
        from sqlalchemy import select

        antiflood = await context.session.get(AntifloodSettings, context.chat_id)
        if antiflood is not None:
            antiflood.silent = False

        locks = await context.session.execute(
            select(LockSetting).where(LockSetting.chat_id == context.chat_id)
        )
        for lock in locks.scalars().all():
            if lock.mode.startswith("s"):
                lock.mode = lock.mode.removeprefix("s")

        entries = await context.session.execute(
            select(BlocklistEntry).where(BlocklistEntry.chat_id == context.chat_id)
        )
        for entry in entries.scalars().all():
            entry.silent = False
```

---

# 11. Bot-to-bot review workflow

## `src/rosex/services/bot_review.py`

```python
from __future__ import annotations

from typing import Any

from vekgram.enums import ButtonStyle
from vekgram.types import InlineKeyboardButton, InlineKeyboardMarkup

from rosex.repositories_remaining import BotReviewRepository
from rosex.telegram.callbacks import encode_callback


async def create_bot_review(
    context: Any,
    *,
    command_text: str,
) -> None:
    review = await BotReviewRepository(context.session).create(
        chat_id=context.chat_id,
        bot_id=context.actor.id,
        command_text=command_text,
        requested_by=context.actor.id,
    )

    keyboard = InlineKeyboardMarkup(
        [[
            InlineKeyboardButton(
                "Approve",
                callback_data=encode_callback(context.settings.telegram_bot_token, "botok", review.token),
                style=ButtonStyle.SUCCESS,
            ),
            InlineKeyboardButton(
                "Deny",
                callback_data=encode_callback(context.settings.telegram_bot_token, "botno", review.token),
                style=ButtonStyle.DANGER,
            ),
        ]]
    )

    await context.client.send_message(
        context.chat_id,
        "A bot requested an admin command.\n\n"
        f"Bot ID: {context.actor.id}\n"
        f"Command: {command_text}\n\n"
        "An administrator must approve it.",
        reply_markup=keyboard,
    )
```

## `src/rosex/dispatcher.py` bot-review callbacks

Add in `on_callback_query()`:

```python
        if payload.action in {"botok", "botno"}:
            await self._callback_bot_review(client, callback_query, payload)
            return
```

Add method:

```python
    async def _callback_bot_review(self, client: Any, callback_query: Any, payload: Any) -> None:
        from rosex.repositories_remaining import BotReviewRepository
        from rosex.telegram.permissions import is_administrator

        if not payload.arguments:
            await client.answer_callback_query(callback_query.id)
            return

        token = payload.arguments[0]

        try:
            member = await client.get_chat_member(
                callback_query.message.chat.id,
                callback_query.from_user.id,
            )
            if not is_administrator(getattr(member, "status", None)):
                await client.answer_callback_query(
                    callback_query.id,
                    text="Only administrators can review bot commands.",
                    show_alert=True,
                )
                return
        except Exception:
            await client.answer_callback_query(callback_query.id, text="Review failed.", show_alert=True)
            return

        async with self.session_factory() as session:
            repo = BotReviewRepository(session)
            review = await repo.get_pending(token)

            if review is None:
                await client.answer_callback_query(callback_query.id, text="This review is no longer pending.")
                return

            status = "approved" if payload.action == "botok" else "denied"
            await repo.set_status(token, status)
            await session.commit()

        await client.answer_callback_query(callback_query.id, text=f"Bot command {status}.")
        await client.edit_message_text(
            callback_query.message.chat.id,
            callback_query.message.id,
            f"Bot command {status}.\n\nCommand: {review.command_text}",
        )
```

Patch the bot-to-bot branch in `on_message()`:

```python
                    if (
                        spec.required_right is not AdminRight.NONE
                        and not settings_for_bot.bot2bot_skip_review
                    ):
                        from rosex.services.bot_review import create_bot_review

                        await create_bot_review(
                            context,
                            command_text=getattr(message, "text", "") or "",
                        )
                        await session.commit()
                        return
```

This stores and exposes approval state. To execute approved bot commands automatically, add a replay queue later. For safety, this production patch requires the bot to resend the command after approval.

---

# 12. Federation edge cases

## `src/rosex/modules/federations.py` targeted patches

Patch `/myfeds`:

```python
    @registry.command("myfeds", private_only=True, disableable=True, summary="Show federations you administer.", source="https://missrose.org/docs/federations/fedinfo")
    async def myfeds(context: Any) -> None:
        feds = await _repo(context).all_feds_for_user(context.actor.id)

        if not feds:
            await context.reply("You do not own or administer any federations.")
            return

        await context.reply(
            "Your federations:\n"
            + "\n".join(f"- {fed.name} ({fed.fed_id})" for fed in feds)
        )
```

Patch `/fedstat`:

```python
    @registry.command("fedstat", disableable=True, summary="Show federation bans for a user.", source="https://missrose.org/docs/federations/user-commands")
    async def fedstat(context: Any) -> None:
        tokens = context.parsed.tokens
        replied = getattr(context.message, "reply_to_message", None)
        replied_user = getattr(replied, "from_user", None) if replied else None

        fed_id: str | None = None
        target_user = None

        if replied_user is not None and tokens:
            fed_id = tokens[0]
            target_user = replied_user
        elif len(tokens) >= 2:
            fed_id = tokens[-1]
            try:
                target = await resolve_target(
                    context.client,
                    context.message,
                    " ".join(tokens[:-1]),
                )
                target_user = target.user
            except TargetError as error:
                await context.reply(str(error))
                return
        elif tokens:
            maybe_fed = await _repo(context).get(tokens[0])
            if maybe_fed is not None and replied_user is not None:
                fed_id = tokens[0]
                target_user = replied_user
            else:
                try:
                    target = await resolve_target(context.client, context.message, context.parsed.arguments)
                    target_user = target.user
                except TargetError:
                    fed_id = tokens[0]
                    target_user = context.actor
        else:
            target_user = replied_user or context.actor

        if fed_id:
            ban = await _repo(context).ban_for_user(fed_id, target_user.id)
            if ban is None:
                await context.reply(f"{display_name(target_user)} is not banned in that federation.")
                return

            await context.reply(
                f"Federation ban for {display_name(target_user)}\n"
                f"Fed ID: {fed_id}\n"
                f"Date: {ban.created_at}\n"
                f"Reason: {ban.reason or 'No reason given'}"
            )
            return

        bans = await _repo(context).feds_banning_user_with_names(target_user.id)

        if not bans:
            await context.reply(f"{display_name(target_user)} has no known federation bans.")
            return

        await context.reply(
            "Federation bans:\n"
            + "\n".join(
                f"- {(fed.name if fed else ban.fed_id)} ({ban.fed_id})"
                for ban, fed in bans
            )
        )
```

Patch `/fbanstat` to support target fed name:

```python
    @registry.command("fbanstat", summary="Show federation-ban reason and date.", source="https://missrose.org/docs/federations/user-commands")
    async def fbanstat(context: Any) -> None:
        fed_id = context.parsed.arguments.strip()
        if not fed_id:
            await context.reply("Provide a federation ID.")
            return

        ban = await _repo(context).ban_for_user(fed_id, context.actor.id)
        if ban is None:
            await context.reply("You are not banned in that federation.")
            return

        fed = await _repo(context).get(fed_id)
        await context.reply(
            f"Federation: {fed.name if fed else fed_id}\n"
            f"Date: {ban.created_at}\n"
            f"Reason: {ban.reason or 'No reason given'}"
        )
```

Patch `/delfed` to require confirmation while keeping official syntax:

```python
        if context.parsed.arguments.strip().casefold() != "confirm":
            await context.reply(
                "This will delete your federation and all its bans.\n"
                "Send /delfed confirm to continue."
            )
            return
```

---

# 13. Privacy command as single public command with inline controls

## `src/rosex/modules/privacy.py` replace

```python
from __future__ import annotations

import io
import json
from typing import Any

from sqlalchemy import select
from vekgram.enums import ButtonStyle
from vekgram.types import InlineKeyboardButton, InlineKeyboardMarkup

from rosex.models import ModerationAction, ObservedUser
from rosex.models_captcha import CaptchaCompletion
from rosex.models_remaining import FederationAdmin, FederationBan
from rosex.repositories_remaining import PrivacyRepository
from rosex.telegram.callbacks import encode_callback
from rosex.telegram.registry import CommandRegistry

_SOURCE = "https://missrose.org/docs/privacy"


async def privacy_export(context: Any) -> io.BytesIO:
    user = await context.session.get(ObservedUser, context.actor.id)

    actions = await context.session.execute(
        select(ModerationAction).where(
            (ModerationAction.actor_id == context.actor.id)
            | (ModerationAction.target_id == context.actor.id)
        )
    )
    fedbans = await context.session.execute(
        select(FederationBan).where(FederationBan.user_id == context.actor.id)
    )
    fedadmins = await context.session.execute(
        select(FederationAdmin).where(FederationAdmin.user_id == context.actor.id)
    )
    captchas = await context.session.execute(
        select(CaptchaCompletion).where(CaptchaCompletion.user_id == context.actor.id)
    )

    data = {
        "user_id": context.actor.id,
        "observed_user": {
            "username": getattr(user, "username", None),
            "first_name": getattr(user, "first_name", None),
            "last_name": getattr(user, "last_name", None),
            "is_bot": getattr(user, "is_bot", None),
        } if user else None,
        "moderation_actions": [
            {
                "chat_id": item.chat_id,
                "action": item.action,
                "actor_id": item.actor_id,
                "target_id": item.target_id,
                "reason": item.reason,
                "created_at": item.created_at.isoformat(),
            }
            for item in actions.scalars().all()
        ],
        "federation_bans": [
            {
                "fed_id": item.fed_id,
                "reason": item.reason,
                "created_at": item.created_at.isoformat(),
            }
            for item in fedbans.scalars().all()
        ],
        "federation_admin_roles": [
            {"fed_id": item.fed_id, "created_at": item.created_at.isoformat()}
            for item in fedadmins.scalars().all()
        ],
        "captcha_completions": [
            {"chat_id": item.chat_id, "completed_at": item.completed_at.isoformat()}
            for item in captchas.scalars().all()
        ],
    }

    buffer = io.BytesIO(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))
    buffer.name = "rosex-privacy-export.json"
    return buffer


async def privacy_delete(context: Any) -> None:
    user = await context.session.get(ObservedUser, context.actor.id)
    if user:
        user.username = None
        user.first_name = "Deleted user"
        user.last_name = None

    fedbans = await context.session.execute(
        select(FederationBan).where(FederationBan.user_id == context.actor.id)
    )
    for ban in fedbans.scalars().all():
        ban.username = None
        ban.first_name = "Deleted user"
        ban.last_name = None

    await PrivacyRepository(context.session).request(context.actor.id, "delete")


def privacy_keyboard(secret: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    "Export my data",
                    callback_data=encode_callback(secret, "privexport"),
                    style=ButtonStyle.PRIMARY,
                )
            ],
            [
                InlineKeyboardButton(
                    "Delete personal data",
                    callback_data=encode_callback(secret, "privdel"),
                    style=ButtonStyle.DANGER,
                )
            ],
        ]
    )


def confirm_delete_keyboard(secret: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[
            InlineKeyboardButton(
                "Confirm deletion",
                callback_data=encode_callback(secret, "privdelok"),
                style=ButtonStyle.DANGER,
            )
        ]]
    )


def register_privacy_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "privacy",
        private_only=True,
        summary="Open privacy controls.",
        source=_SOURCE,
    )
    async def privacy_command(context: Any) -> None:
        await context.reply(
            "ROSE X privacy controls:\n\n"
            "You can export the data linked to your account, or request deletion/anonymisation.\n"
            "Moderation evidence, group audit logs and federation bans may retain user IDs where needed for safety and audit integrity.",
            reply_markup=privacy_keyboard(context.settings.telegram_bot_token),
        )
```

## Dispatcher privacy callbacks

Add in `on_callback_query()`:

```python
        if payload.action in {"privexport", "privdel", "privdelok"}:
            await self._callback_privacy(client, callback_query, payload)
            return
```

Add method:

```python
    async def _callback_privacy(self, client: Any, callback_query: Any, payload: Any) -> None:
        from rosex.modules.privacy import confirm_delete_keyboard, privacy_delete, privacy_export
        from rosex.telegram.context import CommandContext
        from rosex.telegram.parser import ParsedCommand
        from rosex.telegram.registry import AdminRight, CommandSpec

        async def _noop(_: Any) -> None:
            return None

        message = callback_query.message

        async with self.session_factory() as session:
            context = CommandContext(
                client=client,
                message=type(
                    "M",
                    (),
                    {
                        "chat": message.chat,
                        "id": message.id,
                        "from_user": callback_query.from_user,
                        "reply": message.reply,
                    },
                )(),
                parsed=ParsedCommand("", "", "", None),
                spec=CommandSpec("__privacy__", _noop, AdminRight.NONE),
                session=session,
                settings=self.settings,
                bot_user=self.bot_user,
                admin_cache=self.admin_cache,
                logger=logger,
                chat_id=message.chat.id,
                chat_title=None,
                redis=self.redis,
            )

            if payload.action == "privexport":
                await client.send_document(
                    callback_query.from_user.id,
                    await privacy_export(context),
                    caption="Your ROSE X data export.",
                )
            elif payload.action == "privdel":
                await client.edit_message_text(
                    message.chat.id,
                    message.id,
                    "Confirm deletion/anonymisation of personal profile data.\n\n"
                    "Audit records and moderation evidence may retain IDs where needed.",
                    reply_markup=confirm_delete_keyboard(self.settings.telegram_bot_token),
                )
            elif payload.action == "privdelok":
                await privacy_delete(context)
                await session.commit()
                await client.edit_message_text(
                    message.chat.id,
                    message.id,
                    "Personal profile data has been anonymised where deletion is allowed.",
                )

        await client.answer_callback_query(callback_query.id)
```

---

# 14. Dispatcher compile and flow patches

## `src/rosex/dispatcher.py` key changes

### Imports

```python
from rosex.modules.federations import handle_fedban_passive
from rosex.repositories_remaining import CleaningRepository, RegisteredChatRepository
from rosex.services.cleaning import maybe_clean_service
```

### Service messages before actor requirement

At the top of `on_message()` after opening session and resolving `chat`:

```python
                if is_group:
                    await RegisteredChatRepository(session).observe(
                        chat.id,
                        getattr(chat, "title", None),
                    )

                    if await self._try_clean_service_without_actor(
                        client,
                        message,
                        session,
                        chat,
                    ):
                        await session.commit()
                        return
```

Add method:

```python
    async def _try_clean_service_without_actor(
        self,
        client: Any,
        message: Any,
        session: Any,
        chat: Any,
    ) -> bool:
        from rosex.telegram.context import CommandContext
        from rosex.telegram.parser import ParsedCommand
        from rosex.telegram.registry import AdminRight, CommandSpec

        async def _noop(_: Any) -> None:
            return None

        context = CommandContext(
            client=client,
            message=message,
            parsed=ParsedCommand("", "", "", None),
            spec=CommandSpec("__service__", _noop, AdminRight.NONE),
            session=session,
            settings=self.settings,
            bot_user=self.bot_user,
            admin_cache=self.admin_cache,
            logger=logger,
            chat_id=chat.id,
            chat_title=getattr(chat, "title", None),
            redis=self.redis,
        )

        return await maybe_clean_service(context)
```

### Clean other-bot commands

Before returning on parser mismatch:

```python
                if parsed is None:
                    if is_group and self._looks_like_command_for_cleaning(message):
                        await self._clean_command_after_success(
                            session=session,
                            message=message,
                            chat_id=chat.id,
                            command_type="other",
                        )
                    if is_group and actor is not None:
                        await self._handle_passive(client, message, session, chat, actor)
                    await session.commit()
                    return
```

Add helper:

```python
    @staticmethod
    def _looks_like_command_for_cleaning(message: Any) -> bool:
        text = getattr(message, "text", "") or ""
        return len(text) > 1 and text[0] in {"/", "!", "."}
```

### Bot-to-bot review

After context is built and before permissions execute:

```python
                if is_group and getattr(actor, "is_bot", False):
                    settings_for_bot = await chats.get_or_create(chat.id, target_chat_title)

                    if settings_for_bot.bot2bot_mode == "off":
                        await session.commit()
                        return

                    if settings_for_bot.bot2bot_mode == "admin":
                        member = await client.get_chat_member(chat.id, actor.id)
                        from rosex.telegram.permissions import is_administrator
                        if not is_administrator(getattr(member, "status", None)):
                            await session.commit()
                            return

                    if (
                        spec.required_right is not AdminRight.NONE
                        and not settings_for_bot.bot2bot_skip_review
                    ):
                        from rosex.services.bot_review import create_bot_review

                        await create_bot_review(
                            context,
                            command_text=getattr(message, "text", "") or "",
                        )
                        await session.commit()
                        return
```

### Passive order

In `_handle_passive()`:

```python
        if await handle_fedban_passive(context):
            return

        if await handle_locks(context):
            return

        if await handle_blocklists(context):
            return

        if await handle_antiflood(context):
            return
```

### Join flow order

In `on_chat_member_updated()`:

```python
                if is_join:
                    if await handle_fedban_passive(context):
                        await session.commit()
                        return

                    acted = await handle_antiraid_join(context, user)
                    if acted:
                        await session.commit()
                        return

                    captcha_started = await handle_captcha_join(context, user)
                    if captcha_started:
                        await session.commit()
                        return
```

---

# 15. Release-gate tests

## `tests/test_release_registry.py`

```python
from rosex.modules import register_all_commands
from rosex.telegram.registry import CommandRegistry

EXPECTED = {
    "start", "help", "commands", "menu", "widget",
    "id", "info", "rules", "setrules", "privaterules",
    "ban", "tban", "dban", "sban", "unban",
    "mute", "tmute", "dmute", "smute", "unmute",
    "kick", "dkick", "skick", "kickme", "runs",
    "warn", "dwarn", "swarn", "rmwarn", "resetwarn",
    "warns", "warnings", "setwarnlimit", "setwarnmode",
    "setwarntime", "warntime",
    "connect", "connection", "reconnect", "disconnect",
    "approve", "unapprove", "approval", "approved", "unapproveall",
    "report", "reports",
    "del", "purge", "spurge", "purgefrom", "purgeto",
    "pin", "permapin", "unpin", "unpinall",
    "adminlist", "promote", "demote", "adminerror", "anonadmin", "admincache",
    "setlog", "logchannel", "logcategories", "log", "nolog", "unsetlog",
    "disable", "enable", "disabled", "disableable", "disabledel", "disableadmin",
    "save", "get", "notes", "saved", "clear", "clearall", "privatenotes",
    "filter", "filters", "stop", "stopall",
    "welcome", "setwelcome", "resetwelcome", "goodbye", "setgoodbye", "resetgoodbye", "cleanwelcome",
    "locks", "locktypes", "lock", "unlock", "lockwarns", "allowlist", "rmallowlist", "rmallowlistall",
    "addblocklist", "blocklistadd", "blocklist", "rmblocklist", "rmblocklistall", "blocklistmode", "blocklistdelete", "setblocklistreason", "resetblocklistreason",
    "flood", "setflood", "setfloodtimer", "setfloodmode", "clearflood",
    "antiraid", "raidtime", "raidactiontime", "autoantiraid",
    "captcha", "captchamode", "setcaptchatext", "resetcaptchatext", "captchakick", "captchakicktime", "captcharules", "captchamutetime",
    "cleancommand", "keepcommand", "cleancommandtypes", "cleanservice", "nocleanservice", "cleanservicetypes", "cleanmsg", "keepmsg", "cleanmsgtypes",
    "actiontopic", "setactiontopic", "newtopic", "renametopic", "closetopic", "reopentopic", "deletetopic",
    "setlang",
    "newfed", "renamefed", "delfed", "joinfed", "leavefed", "quietfed",
    "fban", "unfban", "fedinfo", "fedadmins", "chatfed", "myfeds",
    "fedpromote", "feddemote", "feddemoteme", "fedreason", "fednotif",
    "setfedlog", "unsetfedlog", "fbanlist", "importfbans",
    "subfed", "unsubfed", "fedsubs", "fedstat", "fbanstat",
    "export", "import", "reset", "privacy",
    "bot2bot", "bot2botskipreview", "silentactions", "echo", "say", "broadcast",
}


def test_every_expected_command_resolves() -> None:
    registry = CommandRegistry()
    register_all_commands(registry)

    missing = sorted(name for name in EXPECTED if registry.resolve(name) is None)

    assert missing == []


def test_no_registry_duplicate_primary_names() -> None:
    registry = CommandRegistry()
    register_all_commands(registry)

    names = [spec.name for spec in registry.all()]
    assert len(names) == len(set(names))
```

## `tests/test_release_migrations.py`

```python
from pathlib import Path


def test_no_nested_sa_column_typo() -> None:
    migration = Path("migrations/versions/0006_remaining_modules.py").read_text()

    assert "sa.Column(sa.Column" not in migration
    assert 'sa.Column("created_at"' in migration


def test_every_migration_revision_has_down_revision() -> None:
    for path in Path("migrations/versions").glob("*.py"):
        text = path.read_text()
        assert "revision" in text, path
        assert "down_revision" in text, path
```

## `tests/test_api_surface.py`

```python
def test_required_vekgram_handlers_import() -> None:
    from vekgram.handlers import ChatJoinRequestHandler, MessageReactionHandler

    assert ChatJoinRequestHandler is not None
    assert MessageReactionHandler is not None


def test_required_vekgram_types_import() -> None:
    from vekgram.types import ReplyParameters

    assert ReplyParameters is not None


def test_required_vekgram_join_query_result_import() -> None:
    from vekgram.enums import ChatJoinRequestQueryResult

    assert ChatJoinRequestQueryResult.APPROVE is not None
    assert ChatJoinRequestQueryResult.DECLINE is not None
    assert ChatJoinRequestQueryResult.QUEUE is not None
```

## `tests/test_cleaning_release.py`

```python
from rosex.services.cleaning import (
    CLEAN_MESSAGE_TYPES,
    COMMAND_TYPES,
    SERVICE_TYPES,
    expand_types,
    infer_clean_message_type,
)


def test_official_clean_types() -> None:
    assert COMMAND_TYPES == {"all", "admin", "user", "other"}
    assert SERVICE_TYPES == {"all", "join", "leave", "other", "photo", "pin", "title", "videochat"}
    assert CLEAN_MESSAGE_TYPES == {"all", "action", "filter", "note"}


def test_expand_all_wins() -> None:
    assert expand_types(("admin", "all"), COMMAND_TYPES) == ["all"]


def test_infer_action_message_type() -> None:
    assert infer_clean_message_type("ban") == "action"
    assert infer_clean_message_type("get") == "note"
    assert infer_clean_message_type("id") is None
```

## `tests/test_import_export_release.py`

```python
from rosex.services.import_export import EXPORT_VERSION, SUPPORTED_MODULES, _checksum, validate_export


def test_export_version_is_current() -> None:
    assert EXPORT_VERSION == 2


def test_supported_modules_include_all_non_federation_group_modules() -> None:
    assert {
        "settings",
        "rules",
        "greetings",
        "notes",
        "filters",
        "locks",
        "blocklists",
        "antiflood",
        "antiraid",
        "captcha",
        "cleaning",
        "topics",
        "languages",
    } <= SUPPORTED_MODULES


def test_checksum_validation() -> None:
    payload = {
        "version": EXPORT_VERSION,
        "modules": ["settings"],
        "chat_id": -100,
        "data": {},
    }
    payload["checksum"] = _checksum(payload)

    validate_export(payload)


def test_checksum_rejects_tampering() -> None:
    payload = {
        "version": EXPORT_VERSION,
        "modules": ["settings"],
        "chat_id": -100,
        "data": {},
    }
    payload["checksum"] = _checksum(payload)
    payload["chat_id"] = -200

    try:
        validate_export(payload)
    except ValueError as error:
        assert "checksum" in str(error)
    else:
        raise AssertionError("tampered export was accepted")
```

## `tests/test_federation_release.py`

```python
from rosex.services.federations import export_fed_bans_jsonl, parse_fban_import


class Ban:
    fed_id = "fed"
    user_id = 123
    first_name = "Ada"
    last_name = "Lovelace"
    username = "ada"
    reason = "spam"


def test_jsonl_fban_export_and_import() -> None:
    file = export_fed_bans_jsonl([Ban()])
    rows = parse_fban_import(file.getvalue(), file.name)

    assert rows == [
        {
            "user_id": 123,
            "first_name": "Ada",
            "last_name": "Lovelace",
            "user_name": "ada",
            "reason": "spam",
        }
    ]
```

---

# 16. Module registration patch

## `src/rosex/modules/__init__.py`

Ensure these imports exist:

```python
from rosex.modules.misc_commands import register_misc_commands
```

And registration:

```python
    register_misc_commands(registry)
```

---

# 17. README release checklist

Append:

```markdown
## Production release gate

Before deploying ROSE X:

1. Run migrations against PostgreSQL 16:
   `alembic upgrade head`
2. Run tests:
   `pytest`
3. Confirm required bot rights:
   - Delete Messages
   - Ban Users
   - Invite Users
   - Pin Messages
   - Add New Admins
   - Change Group Info
   - Manage Topics
4. Configure:
   - `ROSEX_BOT_OWNER_IDS` for `/broadcast`
   - `ROSEX_PUBLIC_BASE_URL` if using join-request web-app CAPTCHA
   - `ROSEX_CALLBACK_SECRET` if you want callback signing separate from bot token
5. If using silent actions, set a log channel first.
6. If using clean-message deletion, keep the worker process running. Jobs are stored in Redis and PostgreSQL so restarts do not lose them.
7. If using join-request CAPTCHA without `ROSEX_PUBLIC_BASE_URL`, query-based join requests are queued because Telegram requires a response within 10 seconds.
```

---

# Sources

[7] https://vekgram.com/api/methods/close_forum_topic  
[8] https://vekgram.com/api/methods/delete_forum_topic  
[9] https://vekgram.com/api/types/ChatJoinRequest  
[10] https://vekgram.com/api/types/ReplyParameters  
[11] https://vekgram.com/api/methods/answer_chat_join_request_query  
[13] https://vekgram.com/api/methods/send_chat_join_request_web_app  
[14] https://vekgram.com/api/methods/reopen_forum_topic  
[16] https://vekgram.com/api/types/ChatJoinRequestQueryResult  
[20] https://missrose.org/docs/cleaning/clean-message  
[23] https://vekgram.com/api/methods/send_message  
[26] https://missrose.org/docs/moderation/disabling  
[31] https://vekgram.com/api/types/MessageReactionCountUpdated  
[32] https://vekgram.com/api/types/MessageReactionUpdated  
[47] https://missrose.org/docs/cleaning/clean-service  
[48] https://missrose.org/docs/federations/user-commands  
[49] https://missrose.org/docs/privacy  
[50] https://missrose.org/docs/federations/managing  
[51] https://missrose.org/docs/advanced/silent-actions  
[52] https://missrose.org/docs/cleaning/clean-command  
[100] https://raw.githubusercontent.com/yuIlariy/vekgram/vek/pyrogram/types/user_and_chats/chat_join_request.py  
[101] https://raw.githubusercontent.com/yuIlariy/vekgram/vek/pyrogram/handlers/__init__.py  
[102] https://raw.githubusercontent.com/yuIlariy/vekgram/vek/pyrogram/handlers/message_reaction_handler.py  
[103] https://raw.githubusercontent.com/yuIlariy/vekgram/vek/pyrogram/handlers/message_reaction_count_handler.py