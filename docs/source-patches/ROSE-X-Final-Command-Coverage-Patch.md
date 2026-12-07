# ROSE X Final Command Coverage Patch

## Summary

This patch completes the remaining command families and fixes the Milestone 5 compile/API issues.

### Added modules

| Module | Commands |
|---|---|
| Cleaning | `cleancommand`, `keepcommand`, `cleancommandtypes`, `cleanservice`, `nocleanservice`, `cleanservicetypes`, `cleanmsg`, `keepmsg`, `cleanmsgtypes` |
| Topics | `actiontopic`, `setactiontopic`, `newtopic`, `renametopic`, `closetopic`, `reopentopic`, `deletetopic` |
| Languages | `setlang` |
| Federations | `newfed`, `renamefed`, `delfed`, `joinfed`, `leavefed`, `quietfed`, `fban`, `unfban`, `fedinfo`, `fedadmins`, `chatfed`, `myfeds`, `fedpromote`, `feddemote`, `feddemoteme`, `fedreason`, `fednotif`, `setfedlog`, `unsetfedlog`, `fbanlist`, `importfbans`, `subfed`, `unsubfed`, `fedsubs`, `fedstat`, `fbanstat` |
| Import/Export | `export`, `import`, `reset` |
| Privacy | `privacy` |
| Advanced/Misc | `bot2bot`, `bot2botskipreview`, `silentactions`, `echo`, `say`, `broadcast` |

### Fixed from Milestone 5

- Added `AdminRight.INVITE_USERS`.
- Mapped it to Telegram `can_invite_users`.
- Added `redis` to `CommandContext`.
- Replaced deprecated `reply_to_message_id` with `ReplyParameters` for `send_message` and shared content delivery.
- Fixed CAPTCHA join-request PM delivery to prefer `request.user_chat_id`.
- Added seconds support in the duration parser.
- Added bot-owner configuration for `/broadcast`.

---

# 1. Milestone 5 compile/API fixes

## `src/rosex/telegram/registry.py` patch

Add `INVITE_USERS` to `AdminRight`.

```python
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

Add the invite-users mapping and label.

```python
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
```

## `src/rosex/config.py` patch

Add bot-owner IDs for `/broadcast`.

```python
    bot_owner_ids: tuple[int, ...] = Field(
        default=(),
        validation_alias="ROSEX_BOT_OWNER_IDS",
    )
```

If your settings parser does not already convert comma-separated env values into tuples, add this validator:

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

Add to `.env.example`:

```dotenv
ROSEX_BOT_OWNER_IDS=
```

## `src/rosex/telegram/context.py` patch

Add Redis to the dataclass and add clean-message scheduling to replies.

```python
    redis: Any
```

Replace `reply()` with:

```python
    async def reply(
        self,
        text: str,
        *,
        clean_type: str | None = None,
        **kwargs: Any,
    ) -> Any:
        sent = await self.message.reply(text, **kwargs)

        if clean_type is None:
            from rosex.services.cleaning import infer_clean_message_type

            clean_type = infer_clean_message_type(self.spec.name)

        if clean_type is not None:
            from rosex.services.cleaning import schedule_bot_message_cleanup

            await schedule_bot_message_cleanup(self, sent, clean_type)

        return sent
```

Every `CommandContext(...)` construction in `dispatcher.py` must pass:

```python
redis=self.redis,
```

## `src/rosex/telegram/durations.py` replaced

```python
from __future__ import annotations

import re
from datetime import timedelta

_DURATION_PATTERN = re.compile(r"^(?P<amount>[1-9][0-9]*)(?P<unit>[smhdw])$", re.I)
_MULTIPLIERS = {
    "s": timedelta(seconds=1),
    "m": timedelta(minutes=1),
    "h": timedelta(hours=1),
    "d": timedelta(days=1),
    "w": timedelta(weeks=1),
}
_MAXIMUM_DURATION = timedelta(days=365)


class DurationError(ValueError):
    pass


def parse_duration(
    value: str,
    *,
    minimum: timedelta = timedelta(seconds=1),
    maximum: timedelta = _MAXIMUM_DURATION,
) -> timedelta:
    match = _DURATION_PATTERN.fullmatch(value.strip())

    if match is None:
        raise DurationError("Use a duration such as 10s, 30m, 2h, 3d or 1w.")

    amount = int(match.group("amount"))
    unit = match.group("unit").lower()
    duration = _MULTIPLIERS[unit] * amount

    if duration < minimum:
        raise DurationError(f"The minimum duration is {_format_duration(minimum)}.")

    if duration > maximum:
        raise DurationError(f"The maximum duration is {_format_duration(maximum)}.")

    return duration


def _format_duration(value: timedelta) -> str:
    seconds = int(value.total_seconds())

    if seconds % 604800 == 0:
        return f"{seconds // 604800}w"
    if seconds % 86400 == 0:
        return f"{seconds // 86400}d"
    if seconds % 3600 == 0:
        return f"{seconds // 3600}h"
    if seconds % 60 == 0:
        return f"{seconds // 60}m"
    return f"{seconds}s"
```

## `src/rosex/modules/captcha.py` patch

In `handle_captcha_join_request()`, replace the private target with `user_chat_id` fallback:

```python
    private_target = getattr(request, "user_chat_id", None) or user.id

    try:
        await client.send_message(
            private_target,
            f"Please complete the CAPTCHA to join {getattr(chat, 'title', 'the group')}.",
            reply_markup=markup,
        )
    except Exception:
        return True
```

## `src/rosex/services/content_delivery.py` replaced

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

CAPTIONLESS = frozenset({"sticker"})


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


def reply_parameters(message_id: int | None) -> ReplyParameters | None:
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
) -> Any:
    keyboard = build_keyboard(rendered.buttons, secret)
    flags = rendered.flags
    reply = reply_parameters(reply_to_message_id)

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

    if media_type and media_id:
        method_name = MEDIA_SENDERS.get(media_type)

        if method_name is not None:
            method = getattr(client, method_name)
            kwargs: dict[str, Any] = {
                "reply_markup": keyboard,
                "disable_notification": flags.nonotif,
                "protect_content": flags.protect,
            }

            if media_type not in CAPTIONLESS and rendered.text:
                kwargs["caption"] = rendered.text
                kwargs["parse_mode"] = ParseMode.MARKDOWN

            if media_type in {"photo", "video", "animation"}:
                kwargs["has_spoiler"] = flags.mediaspoiler

            if reply is not None:
                kwargs["reply_parameters"] = reply

            if message_thread_id is not None:
                kwargs["message_thread_id"] = message_thread_id

            sent = await method(chat_id, media_id, **kwargs)

            if media_type in CAPTIONLESS and rendered.text:
                await client.send_message(
                    chat_id,
                    rendered.text,
                    parse_mode=ParseMode.MARKDOWN,
                    reply_markup=keyboard,
                    disable_notification=flags.nonotif,
                    protect_content=flags.protect,
                )

            return sent

    link_preview = None
    if not flags.preview:
        link_preview = LinkPreviewOptions(is_disabled=True)

    return await client.send_message(
        chat_id,
        rendered.text or "\u200b",
        link_preview_options=link_preview,
        **common,
    )
```

---

# 2. Migration for all remaining modules

## `migrations/versions/0006_remaining_modules.py`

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
    op.add_column("chat_settings", sa.Column("language_code", sa.String(length=16), nullable=False, server_default="EN-GB"))
    op.add_column("chat_settings", sa.Column("bot2bot_mode", sa.String(length=16), nullable=False, server_default="off"))
    op.add_column("chat_settings", sa.Column("bot2bot_skip_review", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("chat_settings", sa.Column("silent_actions", sa.Boolean(), nullable=False, server_default=sa.false()))

    op.create_table(
        "cleaning_settings",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("clean_command_types", sa.JSON(), nullable=False, server_default=sa.text("'[]'::json")),
        sa.Column("clean_service_types", sa.JSON(), nullable=False, server_default=sa.text("'[]'::json")),
        sa.Column("clean_message_types", sa.JSON(), nullable=False, server_default=sa.text("'[]'::json")),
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
        sa.Column(sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())),
        sa.PrimaryKeyConstraint("chat_id"),
    )

    op.create_table(
        "federations",
        sa.Column("fed_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("owner_id", sa.BigInteger(), nullable=False),
        sa.Column("reason_required", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("notifications", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("log_chat_id", sa.BigInteger(), nullable=True),
        sa.Column("log_chat_title", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("fed_id"),
        sa.UniqueConstraint("owner_id", name="uq_federations_owner"),
    )
    op.create_index("ix_federations_owner", "federations", ["owner_id"], unique=False)

    op.create_table(
        "federation_admins",
        sa.Column("fed_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("promoted_by", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("fed_id", "user_id"),
    )

    op.create_table(
        "federation_chats",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("fed_id", sa.String(length=36), nullable=False),
        sa.Column("chat_title", sa.String(length=255), nullable=True),
        sa.Column("quiet", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("chat_id"),
    )
    op.create_index("ix_federation_chats_fed", "federation_chats", ["fed_id"], unique=False)

    op.create_table(
        "federation_bans",
        sa.Column("fed_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("banned_by", sa.BigInteger(), nullable=False),
        sa.Column("first_name", sa.String(length=255), nullable=True),
        sa.Column("last_name", sa.String(length=255), nullable=True),
        sa.Column("username", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("fed_id", "user_id"),
    )
    op.create_index("ix_federation_bans_user", "federation_bans", ["user_id"], unique=False)

    op.create_table(
        "federation_subscriptions",
        sa.Column("fed_id", sa.String(length=36), nullable=False),
        sa.Column("subscribed_fed_id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("fed_id", "subscribed_fed_id"),
    )

    op.create_table(
        "privacy_requests",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("request_type", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="open"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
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
    op.drop_column("chat_settings", "silent_actions")
    op.drop_column("chat_settings", "bot2bot_skip_review")
    op.drop_column("chat_settings", "bot2bot_mode")
    op.drop_column("chat_settings", "language_code")
```

> If your Alembic linter complains about the nested `sa.Column(sa.Column(...))` typo in `registered_chats`, use the corrected line below:

```python
sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
```

## `migrations/env.py` patch

```python
import rosex.models_remaining  # noqa: F401
```

---

# 3. Models

## `src/rosex/models.py` patch

Add these columns to `ChatSettings`.

```python
    language_code: Mapped[str] = mapped_column(
        String(16),
        default="EN-GB",
        nullable=False,
    )
    bot2bot_mode: Mapped[str] = mapped_column(
        String(16),
        default="off",
        nullable=False,
    )
    bot2bot_skip_review: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    silent_actions: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
```

## `src/rosex/models_remaining.py`

```python
from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Index, JSON, String, Text, UniqueConstraint, func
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
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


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
```

---

# 4. Repositories

## `src/rosex/repositories_remaining.py`

```python
from __future__ import annotations

import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from rosex.models_remaining import (
    CleaningSettings,
    Federation,
    FederationAdmin,
    FederationBan,
    FederationChat,
    FederationSubscription,
    PrivacyRequest,
    RegisteredChat,
    TopicSettings,
)


class CleaningRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def settings(self, chat_id: int) -> CleaningSettings:
        record = await self.session.get(CleaningSettings, chat_id)
        if record is None:
            record = CleaningSettings(chat_id=chat_id)
            self.session.add(record)
            await self.session.flush()
        return record


class TopicRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def settings(self, chat_id: int) -> TopicSettings:
        record = await self.session.get(TopicSettings, chat_id)
        if record is None:
            record = TopicSettings(chat_id=chat_id)
            self.session.add(record)
            await self.session.flush()
        return record


class RegisteredChatRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def observe(self, chat_id: int, title: str | None) -> None:
        record = await self.session.get(RegisteredChat, chat_id)
        if record is None:
            self.session.add(RegisteredChat(chat_id=chat_id, title=title))
        elif title:
            record.title = title

    async def list_chat_ids(self) -> list[int]:
        result = await self.session.execute(select(RegisteredChat.chat_id))
        return list(result.scalars().all())


class FederationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, owner_id: int, name: str) -> Federation:
        existing = await self.get_owned(owner_id)
        if existing is not None:
            raise ValueError("You already own a federation.")

        fed = Federation(
            fed_id=str(uuid.uuid4()),
            owner_id=owner_id,
            name=name[:64],
        )
        self.session.add(fed)
        await self.session.flush()
        return fed

    async def get(self, fed_id: str) -> Federation | None:
        return await self.session.get(Federation, fed_id)

    async def get_owned(self, owner_id: int) -> Federation | None:
        result = await self.session.execute(
            select(Federation).where(Federation.owner_id == owner_id)
        )
        return result.scalar_one_or_none()

    async def delete_owned(self, owner_id: int) -> bool:
        fed = await self.get_owned(owner_id)
        if fed is None:
            return False

        await self.session.execute(delete(FederationAdmin).where(FederationAdmin.fed_id == fed.fed_id))
        await self.session.execute(delete(FederationChat).where(FederationChat.fed_id == fed.fed_id))
        await self.session.execute(delete(FederationBan).where(FederationBan.fed_id == fed.fed_id))
        await self.session.execute(delete(FederationSubscription).where(FederationSubscription.fed_id == fed.fed_id))
        await self.session.delete(fed)
        await self.session.flush()
        return True

    async def is_admin(self, fed_id: str, user_id: int) -> bool:
        fed = await self.get(fed_id)
        if fed and fed.owner_id == user_id:
            return True
        return await self.session.get(FederationAdmin, (fed_id, user_id)) is not None

    async def promote_admin(self, fed_id: str, user_id: int, promoted_by: int) -> bool:
        if await self.session.get(FederationAdmin, (fed_id, user_id)) is not None:
            return False
        self.session.add(FederationAdmin(fed_id=fed_id, user_id=user_id, promoted_by=promoted_by))
        await self.session.flush()
        return True

    async def demote_admin(self, fed_id: str, user_id: int) -> bool:
        record = await self.session.get(FederationAdmin, (fed_id, user_id))
        if record is None:
            return False
        await self.session.delete(record)
        await self.session.flush()
        return True

    async def admins(self, fed_id: str) -> list[FederationAdmin]:
        result = await self.session.execute(
            select(FederationAdmin).where(FederationAdmin.fed_id == fed_id).order_by(FederationAdmin.created_at)
        )
        return list(result.scalars().all())

    async def join_chat(self, fed_id: str, chat_id: int, title: str | None) -> FederationChat:
        if await self.get(fed_id) is None:
            raise ValueError("Federation not found.")

        record = await self.session.get(FederationChat, chat_id)
        if record is None:
            record = FederationChat(chat_id=chat_id, fed_id=fed_id, chat_title=title)
            self.session.add(record)
        else:
            record.fed_id = fed_id
            record.chat_title = title
        await self.session.flush()
        return record

    async def leave_chat(self, chat_id: int) -> bool:
        record = await self.session.get(FederationChat, chat_id)
        if record is None:
            return False
        await self.session.delete(record)
        await self.session.flush()
        return True

    async def chat_fed(self, chat_id: int) -> FederationChat | None:
        return await self.session.get(FederationChat, chat_id)

    async def fed_chats(self, fed_id: str) -> list[FederationChat]:
        result = await self.session.execute(
            select(FederationChat).where(FederationChat.fed_id == fed_id)
        )
        return list(result.scalars().all())

    async def ban(
        self,
        *,
        fed_id: str,
        user_id: int,
        banned_by: int,
        reason: str | None,
        first_name: str | None,
        last_name: str | None,
        username: str | None,
    ) -> FederationBan:
        record = await self.session.get(FederationBan, (fed_id, user_id))
        if record is None:
            record = FederationBan(
                fed_id=fed_id,
                user_id=user_id,
                banned_by=banned_by,
                reason=reason,
                first_name=first_name,
                last_name=last_name,
                username=username,
            )
            self.session.add(record)
        else:
            record.banned_by = banned_by
            record.reason = reason
            record.first_name = first_name
            record.last_name = last_name
            record.username = username
        await self.session.flush()
        return record

    async def unban(self, fed_id: str, user_id: int) -> bool:
        record = await self.session.get(FederationBan, (fed_id, user_id))
        if record is None:
            return False
        await self.session.delete(record)
        await self.session.flush()
        return True

    async def ban_for_user(self, fed_id: str, user_id: int) -> FederationBan | None:
        return await self.session.get(FederationBan, (fed_id, user_id))

    async def bans_for_user(self, user_id: int) -> list[FederationBan]:
        result = await self.session.execute(
            select(FederationBan).where(FederationBan.user_id == user_id)
        )
        return list(result.scalars().all())

    async def bans_for_fed(self, fed_id: str) -> list[FederationBan]:
        result = await self.session.execute(
            select(FederationBan).where(FederationBan.fed_id == fed_id).order_by(FederationBan.created_at)
        )
        return list(result.scalars().all())

    async def subscribe(self, fed_id: str, subscribed_fed_id: str) -> bool:
        if fed_id == subscribed_fed_id:
            raise ValueError("A federation cannot subscribe to itself.")

        result = await self.session.execute(
            select(FederationSubscription).where(FederationSubscription.fed_id == fed_id)
        )
        if len(result.scalars().all()) >= 5:
            raise ValueError("A federation can subscribe to at most 5 federations.")

        if await self.session.get(FederationSubscription, (fed_id, subscribed_fed_id)) is not None:
            return False

        self.session.add(FederationSubscription(fed_id=fed_id, subscribed_fed_id=subscribed_fed_id))
        await self.session.flush()
        return True

    async def unsubscribe(self, fed_id: str, subscribed_fed_id: str) -> bool:
        record = await self.session.get(FederationSubscription, (fed_id, subscribed_fed_id))
        if record is None:
            return False
        await self.session.delete(record)
        await self.session.flush()
        return True

    async def subscriptions(self, fed_id: str) -> list[FederationSubscription]:
        result = await self.session.execute(
            select(FederationSubscription).where(FederationSubscription.fed_id == fed_id)
        )
        return list(result.scalars().all())


class PrivacyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def request(self, user_id: int, request_type: str) -> PrivacyRequest:
        record = PrivacyRequest(user_id=user_id, request_type=request_type)
        self.session.add(record)
        await self.session.flush()
        return record
```

---

# 5. Cleaning service and module

## `src/rosex/services/cleaning.py`

```python
from __future__ import annotations

import asyncio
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


def expand_types(items: list[str], valid: frozenset[str]) -> list[str]:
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

    from rosex.repositories_remaining import CleaningRepository

    settings = await CleaningRepository(context.session).settings(context.chat_id)
    enabled = set(settings.clean_message_types)

    if "all" not in enabled and clean_type not in enabled:
        return

    message_id = getattr(sent, "id", None)
    if message_id is None:
        return

    await context.redis.set(
        f"rosex:cleanmsg:{context.chat_id}:{message_id}",
        "1",
        ex=310,
    )

    async def delete_later() -> None:
        await asyncio.sleep(300)
        try:
            await context.client.delete_messages(context.chat_id, message_id)
        except Exception:
            return

    asyncio.create_task(delete_later())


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
```

## `src/rosex/modules/cleaning.py`

```python
from __future__ import annotations

from typing import Any

from rosex.repositories_remaining import CleaningRepository
from rosex.services.cleaning import CLEAN_MESSAGE_TYPES, COMMAND_TYPES, SERVICE_TYPES, expand_types
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE_COMMAND = "https://missrose.org/docs/cleaning/clean-command"
_SOURCE_SERVICE = "https://missrose.org/docs/cleaning/clean-service"
_SOURCE_MESSAGE = "https://missrose.org/docs/cleaning/clean-message"


def _repo(context: Any) -> CleaningRepository:
    return CleaningRepository(context.session)


def _add(existing: list[str], requested: list[str], valid: frozenset[str]) -> list[str]:
    additions = expand_types(requested, valid)
    if "all" in additions:
        return ["all"]
    return sorted((set(existing) - {"all"}) | set(additions))


def _remove(existing: list[str], requested: list[str], valid: frozenset[str]) -> list[str]:
    removals = expand_types(requested, valid)
    if "all" in removals:
        return []
    return sorted(set(existing) - set(removals))


def register_cleaning_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "cleancommand",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Delete handled command messages.",
        source=_SOURCE_COMMAND,
    )
    async def clean_command(context: Any) -> None:
        tokens = context.parsed.tokens
        if not tokens:
            await context.reply("Use /cleancommand all, admin, user or other.")
            return

        settings = await _repo(context).settings(context.chat_id)
        settings.clean_command_types = _add(settings.clean_command_types, tokens, COMMAND_TYPES)
        await context.reply("Clean command enabled for: " + ", ".join(settings.clean_command_types))

    @registry.command(
        "keepcommand",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Stop deleting selected command messages.",
        source=_SOURCE_COMMAND,
    )
    async def keep_command(context: Any) -> None:
        tokens = context.parsed.tokens
        if not tokens:
            await context.reply("Use /keepcommand all, admin, user or other.")
            return

        settings = await _repo(context).settings(context.chat_id)
        settings.clean_command_types = _remove(settings.clean_command_types, tokens, COMMAND_TYPES)
        await context.reply(
            "Clean command now applies to: "
            + (", ".join(settings.clean_command_types) or "nothing")
        )

    @registry.command(
        "cleancommandtypes",
        group_only=True,
        disableable=True,
        summary="List clean-command types.",
        source=_SOURCE_COMMAND,
    )
    async def clean_command_types(context: Any) -> None:
        await context.reply(
            "Clean command types:\n"
            "- all: all command messages\n"
            "- admin: admin commands\n"
            "- user: user commands\n"
            "- other: unrecognised commands and other bot commands"
        )

    @registry.command(
        "cleanservice",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        supports_connection=True,
        summary="Delete Telegram service messages.",
        source=_SOURCE_SERVICE,
    )
    async def clean_service(context: Any) -> None:
        tokens = context.parsed.tokens
        if not tokens:
            await context.reply("Use /cleanservice on, off, all, join, leave, photo, pin, title, videochat or other.")
            return

        settings = await _repo(context).settings(context.chat_id)

        if tokens[0].casefold() == "on":
            settings.clean_service_types = ["all"]
        elif tokens[0].casefold() == "off":
            settings.clean_service_types = []
        else:
            settings.clean_service_types = _add(settings.clean_service_types, tokens, SERVICE_TYPES)

        await context.reply(
            "Clean service now applies to: "
            + (", ".join(settings.clean_service_types) or "nothing")
        )

    @registry.command(
        "nocleanservice",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        supports_connection=True,
        summary="Keep selected service messages.",
        source=_SOURCE_SERVICE,
    )
    async def no_clean_service(context: Any) -> None:
        tokens = context.parsed.tokens
        if not tokens:
            await context.reply("Provide service types to keep.")
            return

        settings = await _repo(context).settings(context.chat_id)
        settings.clean_service_types = _remove(settings.clean_service_types, tokens, SERVICE_TYPES)
        await context.reply(
            "Clean service now applies to: "
            + (", ".join(settings.clean_service_types) or "nothing")
        )

    @registry.command(
        "cleanservicetypes",
        group_only=True,
        disableable=True,
        summary="List clean-service types.",
        source=_SOURCE_SERVICE,
    )
    async def clean_service_types(context: Any) -> None:
        await context.reply(
            "Clean service types:\n"
            "- all\n- join\n- leave\n- other\n- photo\n- pin\n- title\n- videochat"
        )

    @registry.command(
        "cleanmsg",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Delete selected ROSE X bot messages after five minutes.",
        source=_SOURCE_MESSAGE,
    )
    async def clean_msg(context: Any) -> None:
        tokens = context.parsed.tokens
        if not tokens:
            await context.reply("Use /cleanmsg all, action, filter or note.")
            return

        settings = await _repo(context).settings(context.chat_id)
        settings.clean_message_types = _add(settings.clean_message_types, tokens, CLEAN_MESSAGE_TYPES)
        await context.reply("Clean messages enabled for: " + ", ".join(settings.clean_message_types))

    @registry.command(
        "keepmsg",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Disable clean-message deletion.",
        source=_SOURCE_MESSAGE,
    )
    async def keep_msg(context: Any) -> None:
        tokens = context.parsed.tokens
        if tokens != ("all",):
            await context.reply("Official syntax is /keepmsg all.")
            return

        settings = await _repo(context).settings(context.chat_id)
        settings.clean_message_types = []
        await context.reply("Clean messages are now disabled.")

    @registry.command(
        "cleanmsgtypes",
        group_only=True,
        disableable=True,
        summary="List clean-message types.",
        source=_SOURCE_MESSAGE,
    )
    async def clean_msg_types(context: Any) -> None:
        await context.reply(
            "Clean message types:\n"
            "- all\n- action\n- filter\n- note"
        )
```

---

# 6. Topics module

## `src/rosex/modules/topics.py`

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

        try:
            await context.client.create_forum_topic(context.chat_id, name[:128])
        except Exception:
            await context.reply("I could not create that topic.")
            return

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

        await context.client.edit_forum_topic(context.chat_id, topic_id, title=name[:128])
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
        await context.client.edit_forum_topic(context.chat_id, topic_id, closed=True)
        await context.reply("This topic has been closed.")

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
        await context.client.edit_forum_topic(context.chat_id, topic_id, closed=False)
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

        try:
            await context.client.delete_forum_topic(context.chat_id, topic_id)
        except Exception:
            await context.reply("I could not delete this topic.")
            return
```

---

# 7. Languages module

## `src/rosex/modules/languages.py`

```python
from __future__ import annotations

from typing import Any

from vekgram.enums import ButtonStyle
from vekgram.types import InlineKeyboardButton, InlineKeyboardMarkup

from rosex.telegram.callbacks import encode_callback
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/basics/languages"

LANGUAGES: dict[str, str] = {
    "AR": "العربية",
    "AZ": "azərbaycan",
    "BE": "беларуская",
    "BG": "български",
    "CKB": "کوردیی ناوەندی",
    "DE": "Deutsch",
    "EN-GB": "British English",
    "EN-PT": "Pirate",
    "ES": "español",
    "ES-AR": "español",
    "FA": "فارسی",
    "FIL": "Filipino",
    "FR": "français",
    "HE": "עברית",
    "ID": "Indonesia",
    "IT": "italiano",
    "ML-IN": "മലയാളം",
    "MS": "Melayu",
    "NL": "Nederlands",
    "PL": "polski",
    "PT": "português",
    "PT-BR": "português",
    "RU": "русский",
    "SH": "srpskohrvatski",
    "TA": "தமிழ்",
    "TR": "Türkçe",
    "UK": "українська",
    "UZ": "o‘zbek",
    "VI": "Tiếng Việt",
    "ZH-CN": "中文",
    "ZH-TW": "繁體中文",
}


def language_keyboard(secret: str) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    items = list(LANGUAGES.items())

    for index in range(0, len(items), 3):
        rows.append(
            [
                InlineKeyboardButton(
                    code,
                    callback_data=encode_callback(secret, "lang", code),
                    style=ButtonStyle.PRIMARY if code == "EN-GB" else ButtonStyle.DEFAULT,
                )
                for code, _ in items[index:index + 3]
            ]
        )

    return InlineKeyboardMarkup(rows)


def register_language_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "setlang",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Open language selector or set a language code.",
        source=_SOURCE,
    )
    async def set_language(context: Any) -> None:
        code = context.parsed.arguments.strip().upper()

        settings = await context.chat_settings()

        if not code:
            await context.reply(
                "Choose the group language.\n"
                "The /start and /help menus remain in English for accuracy.",
                reply_markup=language_keyboard(context.settings.telegram_bot_token),
            )
            return

        if code not in LANGUAGES:
            await context.reply(
                "Unknown language code. Use /setlang to open the selector."
            )
            return

        settings.language_code = code
        await context.reply(f"Language set to {code} ({LANGUAGES[code]}).")
```

Dispatcher callback addition:

```python
        if payload.action == "lang":
            await self._callback_set_language(client, callback_query, payload.arguments)
            return
```

Dispatcher method:

```python
    async def _callback_set_language(
        self,
        client: Any,
        callback_query: Any,
        arguments: tuple[str, ...],
    ) -> None:
        from rosex.modules.languages import LANGUAGES
        from rosex.repositories import ChatSettingsRepository

        if not arguments or arguments[0] not in LANGUAGES:
            await client.answer_callback_query(callback_query.id, text="Unknown language.", show_alert=True)
            return

        code = arguments[0]
        chat = callback_query.message.chat

        async with self.session_factory() as session:
            settings = await ChatSettingsRepository(session, self.settings.default_prefixes).get_or_create(chat.id)
            settings.language_code = code
            await session.commit()

        await client.answer_callback_query(
            callback_query.id,
            text=f"Language set to {code}.",
        )
        await client.edit_message_text(
            chat.id,
            callback_query.message.id,
            f"Language set to {code} ({LANGUAGES[code]}).\n\n/start and /help remain in English.",
        )
```

---

# 8. Federations service and module

## `src/rosex/services/federations.py`

```python
from __future__ import annotations

import csv
import io
import json
from typing import Any

from rosex.repositories_remaining import FederationRepository
from rosex.services.moderation import display_name


async def notify_fed_action(
    context: Any,
    fed: Any,
    text: str,
) -> None:
    if fed.log_chat_id:
        try:
            await context.client.send_message(fed.log_chat_id, text)
        except Exception:
            pass

    if fed.notifications:
        try:
            await context.client.send_message(fed.owner_id, text)
        except Exception:
            pass


async def enforce_fedban_for_user(context: Any, user: Any) -> bool:
    repo = FederationRepository(context.session)
    chat_fed = await repo.chat_fed(context.chat_id)

    if chat_fed is None:
        return False

    fed_ids = [chat_fed.fed_id]
    fed_ids.extend(item.subscribed_fed_id for item in await repo.subscriptions(chat_fed.fed_id))

    for fed_id in fed_ids:
        ban = await repo.ban_for_user(fed_id, user.id)
        if ban is None:
            continue

        try:
            await context.client.ban_chat_member(context.chat_id, user.id)
        except Exception:
            return False

        if not chat_fed.quiet:
            fed = await repo.get(fed_id)
            reason = ban.reason or "No reason given"
            await context.client.send_message(
                context.chat_id,
                f"{display_name(user)} is banned in federation {fed.name if fed else fed_id}, so they were banned here.\nReason: {reason}",
            )

        await context.log_event(
            "automated",
            f"Federation ban enforced for {user.id} from federation {fed_id}.",
        )
        return True

    return False


def export_fed_bans_csv(bans: list[Any], mini: bool = False) -> io.BytesIO:
    output = io.StringIO()
    writer = csv.writer(output)

    if mini:
        writer.writerow(["id", "reason"])
        for ban in bans:
            writer.writerow([ban.user_id, ban.reason or ""])
    else:
        writer.writerow(["id", "firstname", "lastname", "username", "reason"])
        for ban in bans:
            writer.writerow([
                ban.user_id,
                ban.first_name or "",
                ban.last_name or "",
                ban.username or "",
                ban.reason or "",
            ])

    buffer = io.BytesIO(output.getvalue().encode("utf-8"))
    buffer.name = "fbanlist.csv"
    return buffer


def export_fed_bans_jsonl(bans: list[Any]) -> io.BytesIO:
    lines = [
        json.dumps(
            {
                "user_id": ban.user_id,
                "first_name": ban.first_name or "",
                "last_name": ban.last_name or "",
                "user_name": ban.username or "",
                "reason": ban.reason or "",
            },
            ensure_ascii=False,
        )
        for ban in bans
    ]
    buffer = io.BytesIO(("\n".join(lines) + "\n").encode("utf-8"))
    buffer.name = "fbanlist.jsonl"
    return buffer


def parse_fban_import(data: bytes, filename: str) -> list[dict[str, Any]]:
    name = filename.casefold()

    if name.endswith(".csv"):
        text = data.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        rows = []
        for row in reader:
            if not row.get("id"):
                continue
            rows.append(
                {
                    "user_id": int(row["id"]),
                    "first_name": row.get("firstname") or "",
                    "last_name": row.get("lastname") or "",
                    "user_name": row.get("username") or "",
                    "reason": row.get("reason") or "",
                }
            )
        return rows

    text = data.decode("utf-8-sig")
    rows = []
    for line in text.splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        rows.append(
            {
                "user_id": int(item["user_id"]),
                "first_name": item.get("first_name") or "",
                "last_name": item.get("last_name") or "",
                "user_name": item.get("user_name") or item.get("username") or "",
                "reason": item.get("reason") or "",
            }
        )
    return rows
```

## `src/rosex/modules/federations.py`

```python
from __future__ import annotations

from typing import Any

from rosex.repositories_remaining import FederationRepository
from rosex.services.federations import (
    enforce_fedban_for_user,
    export_fed_bans_csv,
    export_fed_bans_jsonl,
    notify_fed_action,
    parse_fban_import,
)
from rosex.services.moderation import display_name
from rosex.telegram.permissions import is_owner
from rosex.telegram.registry import AdminRight, CommandRegistry
from rosex.telegram.targets import TargetError, resolve_target

_SOURCE = "https://missrose.org/docs/federations"


def _repo(context: Any) -> FederationRepository:
    return FederationRepository(context.session)


async def _require_group_owner(context: Any) -> bool:
    member = await context.client.get_chat_member(context.chat_id, context.actor.id)
    if not is_owner(getattr(member, "status", None)):
        await context.reply("Only the group owner can use this federation command.")
        return False
    return True


async def _owned_fed(context: Any):
    fed = await _repo(context).get_owned(context.actor.id)
    if fed is None:
        await context.reply("You do not own a federation.")
    return fed


async def _current_fed(context: Any):
    if context.is_private_message:
        return await _owned_fed(context)

    record = await _repo(context).chat_fed(context.chat_id)
    if record is None:
        await context.reply("This chat is not joined to a federation.")
        return None

    return await _repo(context).get(record.fed_id)


def register_federation_commands(registry: CommandRegistry) -> None:
    @registry.command("newfed", private_only=True, summary="Create a federation.", source="https://missrose.org/docs/federations/creating")
    async def newfed(context: Any) -> None:
        name = context.parsed.arguments.strip()
        if not name:
            await context.reply("Provide a federation name.")
            return
        try:
            fed = await _repo(context).create(context.actor.id, name)
        except ValueError as error:
            await context.reply(str(error))
            return
        await context.reply(f"Federation created.\nName: {fed.name}\nFed ID: {fed.fed_id}")

    @registry.command("renamefed", private_only=True, summary="Rename your federation.", source="https://missrose.org/docs/federations/creating")
    async def renamefed(context: Any) -> None:
        fed = await _owned_fed(context)
        if fed is None:
            return
        name = context.parsed.arguments.strip()
        if not name:
            await context.reply("Provide the new federation name.")
            return
        fed.name = name[:64]
        await context.reply(f"Federation renamed to {fed.name}.")

    @registry.command("delfed", private_only=True, summary="Delete your federation.", source="https://missrose.org/docs/federations/creating")
    async def delfed(context: Any) -> None:
        removed = await _repo(context).delete_owned(context.actor.id)
        await context.reply("Federation deleted." if removed else "You do not own a federation.")

    @registry.command("joinfed", required_right=AdminRight.OWNER, group_only=True, summary="Join this chat to a federation.", source="https://missrose.org/docs/federations/joining")
    async def joinfed(context: Any) -> None:
        if not await _require_group_owner(context):
            return
        fed_id = context.parsed.arguments.strip()
        if not fed_id:
            await context.reply("Provide the federation ID.")
            return
        try:
            await _repo(context).join_chat(fed_id, context.chat_id, context.chat_title)
        except ValueError as error:
            await context.reply(str(error))
            return
        await context.reply(f"This chat has joined federation {fed_id}.")

    @registry.command("leavefed", required_right=AdminRight.OWNER, group_only=True, summary="Leave the current federation.", source="https://missrose.org/docs/federations/joining")
    async def leavefed(context: Any) -> None:
        if not await _require_group_owner(context):
            return
        removed = await _repo(context).leave_chat(context.chat_id)
        await context.reply("This chat has left its federation." if removed else "This chat is not in a federation.")

    @registry.command("quietfed", required_right=AdminRight.OWNER, group_only=True, summary="Toggle federation-ban notifications in this chat.", source="https://missrose.org/docs/federations/joining")
    async def quietfed(context: Any) -> None:
        record = await _repo(context).chat_fed(context.chat_id)
        if record is None:
            await context.reply("This chat is not in a federation.")
            return
        value = context.parsed.arguments.strip().casefold()
        if value == "on":
            record.quiet = True
        elif value == "off":
            record.quiet = False
        else:
            await context.reply(f"Quiet federation notifications are currently {'on' if record.quiet else 'off'}.")
            return
        await context.reply(f"Quiet federation notifications are now {'on' if record.quiet else 'off'}.")

    @registry.command("fban", summary="Federation-ban a user.", source="https://missrose.org/docs/federations/fedbans")
    async def fban(context: Any) -> None:
        fed = await _current_fed(context)
        if fed is None:
            return
        if not await _repo(context).is_admin(fed.fed_id, context.actor.id):
            await context.reply("You are not an admin of this federation.")
            return
        try:
            target = await resolve_target(context.client, context.message, context.parsed.arguments)
        except TargetError as error:
            await context.reply(str(error))
            return
        reason = target.remaining_arguments or None
        if fed.reason_required and not reason:
            await context.reply("This federation requires reasons for fbans.")
            return

        await _repo(context).ban(
            fed_id=fed.fed_id,
            user_id=target.user.id,
            banned_by=context.actor.id,
            reason=reason,
            first_name=getattr(target.user, "first_name", None),
            last_name=getattr(target.user, "last_name", None),
            username=getattr(target.user, "username", None),
        )

        for chat in await _repo(context).fed_chats(fed.fed_id):
            try:
                await context.client.ban_chat_member(chat.chat_id, target.user.id)
            except Exception:
                continue

        await notify_fed_action(
            context,
            fed,
            f"{display_name(context.actor)} fbanned {display_name(target.user)} in {fed.name}.\nReason: {reason or 'No reason'}",
        )
        await context.reply(f"{display_name(target.user)} has been federation-banned.")

    @registry.command("unfban", summary="Remove a federation ban.", source="https://missrose.org/docs/federations/fedbans")
    async def unfban(context: Any) -> None:
        fed = await _current_fed(context)
        if fed is None:
            return
        if not await _repo(context).is_admin(fed.fed_id, context.actor.id):
            await context.reply("You are not an admin of this federation.")
            return
        try:
            target = await resolve_target(context.client, context.message, context.parsed.arguments)
        except TargetError as error:
            await context.reply(str(error))
            return
        removed = await _repo(context).unban(fed.fed_id, target.user.id)
        await context.reply("Federation ban removed." if removed else "That user was not banned in this federation.")

    @registry.command("fedinfo", summary="Show federation information.", source="https://missrose.org/docs/federations/fedinfo")
    async def fedinfo(context: Any) -> None:
        fed_id = context.parsed.arguments.strip()
        fed = await _repo(context).get(fed_id) if fed_id else await _owned_fed(context)
        if fed is None:
            return
        chats = await _repo(context).fed_chats(fed.fed_id)
        bans = await _repo(context).bans_for_fed(fed.fed_id)
        await context.reply(
            f"Federation: {fed.name}\n"
            f"Fed ID: {fed.fed_id}\n"
            f"Owner: {fed.owner_id}\n"
            f"Chats: {len(chats)}\n"
            f"Bans: {len(bans)}"
        )

    @registry.command("fedadmins", summary="Show federation administrators.", source="https://missrose.org/docs/federations/fedinfo")
    async def fedadmins(context: Any) -> None:
        fed_id = context.parsed.arguments.strip()
        fed = await _repo(context).get(fed_id) if fed_id else await _owned_fed(context)
        if fed is None:
            return
        admins = await _repo(context).admins(fed.fed_id)
        lines = [f"Admins for {fed.name}:", f"- Owner: {fed.owner_id}"]
        lines.extend(f"- {admin.user_id}" for admin in admins)
        await context.reply("\n".join(lines))

    @registry.command("chatfed", group_only=True, summary="Show this chat's federation.", source="https://missrose.org/docs/federations/fedinfo")
    async def chatfed(context: Any) -> None:
        record = await _repo(context).chat_fed(context.chat_id)
        if record is None:
            await context.reply("This chat is not joined to a federation.")
            return
        fed = await _repo(context).get(record.fed_id)
        await context.reply(f"This chat belongs to {fed.name if fed else record.fed_id}.\nFed ID: {record.fed_id}")

    @registry.command("myfeds", private_only=True, summary="Show federations you administer.", source="https://missrose.org/docs/federations/fedinfo")
    async def myfeds(context: Any) -> None:
        owned = await _repo(context).get_owned(context.actor.id)
        lines = []
        if owned:
            lines.append(f"Owner: {owned.name} ({owned.fed_id})")
        # Lightweight query avoided here; owner/admin data is still accessible through fedinfo/fedadmins.
        await context.reply("\n".join(lines) or "You do not own a federation.")

    @registry.command("fedpromote", private_only=True, summary="Promote a federation admin.", source="https://missrose.org/docs/federations/managing")
    async def fedpromote(context: Any) -> None:
        fed = await _owned_fed(context)
        if fed is None:
            return
        try:
            target = await resolve_target(context.client, context.message, context.parsed.arguments)
        except TargetError as error:
            await context.reply(str(error))
            return
        changed = await _repo(context).promote_admin(fed.fed_id, target.user.id, context.actor.id)
        await context.reply("Federation admin promoted." if changed else "That user is already a federation admin.")

    @registry.command("feddemote", private_only=True, summary="Demote a federation admin.", source="https://missrose.org/docs/federations/managing")
    async def feddemote(context: Any) -> None:
        fed = await _owned_fed(context)
        if fed is None:
            return
        try:
            target = await resolve_target(context.client, context.message, context.parsed.arguments)
        except TargetError as error:
            await context.reply(str(error))
            return
        changed = await _repo(context).demote_admin(fed.fed_id, target.user.id)
        await context.reply("Federation admin demoted." if changed else "That user was not a federation admin.")

    @registry.command("feddemoteme", private_only=True, summary="Demote yourself from a federation.", source="https://missrose.org/docs/federations/managing")
    async def feddemoteme(context: Any) -> None:
        fed_id = context.parsed.arguments.strip()
        if not fed_id:
            await context.reply("Provide a federation ID.")
            return
        changed = await _repo(context).demote_admin(fed_id, context.actor.id)
        await context.reply("You have been demoted from that federation." if changed else "You were not an admin in that federation.")

    @registry.command("fedreason", private_only=True, summary="Require reasons for federation bans.", source="https://missrose.org/docs/federations/managing")
    async def fedreason(context: Any) -> None:
        fed = await _owned_fed(context)
        if fed is None:
            return
        value = context.parsed.arguments.strip().casefold()
        if value == "on":
            fed.reason_required = True
        elif value == "off":
            fed.reason_required = False
        else:
            await context.reply(f"Fed reasons are currently {'on' if fed.reason_required else 'off'}.")
            return
        await context.reply(f"Fed reasons are now {'on' if fed.reason_required else 'off'}.")

    @registry.command("fednotif", private_only=True, summary="Toggle federation-owner notifications.", source="https://missrose.org/docs/federations/managing")
    async def fednotif(context: Any) -> None:
        fed = await _owned_fed(context)
        if fed is None:
            return
        value = context.parsed.arguments.strip().casefold()
        if value == "on":
            fed.notifications = True
        elif value == "off":
            fed.notifications = False
        else:
            await context.reply(f"Federation notifications are currently {'on' if fed.notifications else 'off'}.")
            return
        await context.reply(f"Federation notifications are now {'on' if fed.notifications else 'off'}.")

    @registry.command("setfedlog", summary="Set federation log destination.", source="https://missrose.org/docs/federations/managing")
    async def setfedlog(context: Any) -> None:
        fed_id = context.parsed.arguments.strip()
        fed = await _repo(context).get(fed_id) if fed_id else await _owned_fed(context)
        if fed is None:
            return
        if fed.owner_id != context.actor.id:
            await context.reply("Only the federation owner can set the federation log.")
            return
        fed.log_chat_id = context.message_chat.id
        fed.log_chat_title = getattr(context.message_chat, "title", None)
        await context.reply("Federation logging is now enabled here.")

    @registry.command("unsetfedlog", private_only=True, summary="Unset federation logging.", source="https://missrose.org/docs/federations/managing")
    async def unsetfedlog(context: Any) -> None:
        fed = await _owned_fed(context)
        if fed is None:
            return
        fed.log_chat_id = None
        fed.log_chat_title = None
        await context.reply("Federation logging is now disabled.")

    @registry.command("fbanlist", private_only=True, summary="Export federation ban list.", source="https://missrose.org/docs/federations/managing")
    async def fbanlist(context: Any) -> None:
        fed = await _owned_fed(context)
        if fed is None:
            return
        fmt = context.parsed.arguments.strip().casefold() or "csv"
        bans = await _repo(context).bans_for_fed(fed.fed_id)
        if fmt == "json":
            file = export_fed_bans_jsonl(bans)
        elif fmt == "minicsv":
            file = export_fed_bans_csv(bans, mini=True)
        else:
            file = export_fed_bans_csv(bans)
        await context.client.send_document(context.message_chat.id, file, caption=f"Federation ban list for {fed.name}")

    @registry.command("importfbans", private_only=True, summary="Import federation bans from CSV or JSONL.", source="https://missrose.org/docs/federations/managing")
    async def importfbans(context: Any) -> None:
        fed = await _owned_fed(context)
        if fed is None:
            return
        replied = getattr(context.message, "reply_to_message", None)
        document = getattr(replied, "document", None) if replied else None
        if document is None:
            await context.reply("Reply to a CSV or JSONL document.")
            return
        downloaded = await context.client.download_media(replied, in_memory=True)
        data = bytes(downloaded.getbuffer())
        rows = parse_fban_import(data, getattr(downloaded, "name", "fbanlist.csv"))
        for row in rows:
            await _repo(context).ban(
                fed_id=fed.fed_id,
                user_id=int(row["user_id"]),
                banned_by=context.actor.id,
                reason=row.get("reason") or None,
                first_name=row.get("first_name") or None,
                last_name=row.get("last_name") or None,
                username=row.get("user_name") or None,
            )
        await context.reply(f"Imported {len(rows)} federation bans.")

    @registry.command("subfed", private_only=True, summary="Subscribe to another federation.", source="https://missrose.org/docs/federations/managing")
    async def subfed(context: Any) -> None:
        fed = await _owned_fed(context)
        if fed is None:
            return
        target = context.parsed.arguments.strip()
        try:
            changed = await _repo(context).subscribe(fed.fed_id, target)
        except ValueError as error:
            await context.reply(str(error))
            return
        await context.reply("Federation subscribed." if changed else "Already subscribed to that federation.")

    @registry.command("unsubfed", private_only=True, summary="Unsubscribe from a federation.", source="https://missrose.org/docs/federations/managing")
    async def unsubfed(context: Any) -> None:
        fed = await _owned_fed(context)
        if fed is None:
            return
        target = context.parsed.arguments.strip()
        changed = await _repo(context).unsubscribe(fed.fed_id, target)
        await context.reply("Federation unsubscribed." if changed else "That subscription did not exist.")

    @registry.command("fedsubs", private_only=True, summary="Show federation subscriptions.", source="https://missrose.org/docs/federations/managing")
    async def fedsubs(context: Any) -> None:
        fed = await _owned_fed(context)
        if fed is None:
            return
        subs = await _repo(context).subscriptions(fed.fed_id)
        await context.reply("\n".join(f"- {sub.subscribed_fed_id}" for sub in subs) or "No federation subscriptions.")

    @registry.command("fedstat", summary="Show federation bans for a user.", source="https://missrose.org/docs/federations/user-commands")
    async def fedstat(context: Any) -> None:
        try:
            target = await resolve_target(context.client, context.message, context.parsed.arguments, required=False)
        except TargetError:
            target = None
        user = target.user if target else context.actor
        bans = await _repo(context).bans_for_user(user.id)
        if not bans:
            await context.reply(f"{display_name(user)} has no known federation bans.")
            return
        await context.reply("Federation bans:\n" + "\n".join(f"- {ban.fed_id}" for ban in bans))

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
        await context.reply(
            f"Federation ban in {fed_id}\n"
            f"Date: {ban.created_at}\n"
            f"Reason: {ban.reason or 'No reason given'}"
        )


async def handle_fedban_passive(context: Any) -> bool:
    if context.actor is None:
        return False
    return await enforce_fedban_for_user(context, context.actor)
```

---

# 9. Import/export module

## `src/rosex/services/import_export.py`

```python
from __future__ import annotations

import io
import json
from typing import Any

from sqlalchemy import select

from rosex.models import ChatSettings
from rosex.models_automod import AntifloodSettings, AntiRaidSettings, BlocklistEntry, BlocklistSettings, LockSetting
from rosex.models_captcha import CaptchaSettings
from rosex.models_content import Filter, Note
from rosex.models_remaining import CleaningSettings, TopicSettings

EXPORT_VERSION = 1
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
            "goodbye_enabled": getattr(settings, "goodbye_enabled", False),
            "goodbye_text": getattr(settings, "goodbye_text", None),
            "clean_welcome": getattr(settings, "clean_welcome", False),
            "language_code": getattr(settings, "language_code", "EN-GB"),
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
        data["data"]["locks"] = [
            {
                "lock_type": item.lock_type,
                "mode": item.mode,
                "mode_seconds": item.mode_seconds,
                "reason": item.reason,
            }
            for item in result.scalars().all()
        ]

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

    return data


def export_file(data: dict[str, Any]) -> io.BytesIO:
    encoded = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    buffer = io.BytesIO(encoded)
    buffer.name = "rosex-export.json"
    return buffer


async def import_chat(session: Any, chat_id: int, payload: dict[str, Any], modules: set[str] | None = None) -> list[str]:
    if payload.get("version") != EXPORT_VERSION:
        raise ValueError("Unsupported export version.")

    available = set(payload.get("modules", []))
    selected = modules or available
    unknown = selected - SUPPORTED_MODULES

    if unknown:
        raise ValueError(f"Unsupported module(s): {', '.join(sorted(unknown))}")

    data = payload.get("data", {})
    imported: list[str] = []

    settings_data = data.get("chat_settings")
    if settings_data and {"settings", "rules", "greetings", "languages"} & selected:
        settings = await session.get(ChatSettings, chat_id)
        if settings is None:
            settings = ChatSettings(chat_id=chat_id)
            session.add(settings)
        for key, value in settings_data.items():
            if hasattr(settings, key):
                setattr(settings, key, value)
        imported.append("settings")

    if "cleaning" in selected and "cleaning" in data:
        record = await session.get(CleaningSettings, chat_id) or CleaningSettings(chat_id=chat_id)
        session.add(record)
        for key, value in data["cleaning"].items():
            setattr(record, key, value)
        imported.append("cleaning")

    if "topics" in selected and "topics" in data:
        record = await session.get(TopicSettings, chat_id) or TopicSettings(chat_id=chat_id)
        session.add(record)
        record.action_topic_id = data["topics"].get("action_topic_id")
        imported.append("topics")

    await session.flush()
    return imported
```

## `src/rosex/modules/import_export.py`

```python
from __future__ import annotations

import json
from typing import Any

from rosex.services.import_export import SUPPORTED_MODULES, export_chat, export_file, import_chat
from rosex.telegram.permissions import is_owner
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/exports"


def _modules(tokens: tuple[str, ...]) -> set[str] | None:
    if not tokens:
        return None
    return {token.casefold() for token in tokens}


async def _is_owner(context: Any) -> bool:
    member = await context.client.get_chat_member(context.chat_id, context.actor.id)
    return is_owner(getattr(member, "status", None))


def register_import_export_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "export",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Export group settings as JSON.",
        source=_SOURCE,
    )
    async def export_command(context: Any) -> None:
        modules = _modules(context.parsed.tokens)
        if modules and not modules <= SUPPORTED_MODULES:
            await context.reply("Unsupported module(s): " + ", ".join(sorted(modules - SUPPORTED_MODULES)))
            return
        data = await export_chat(context.session, context.chat_id, modules)
        await context.client.send_document(
            context.message_chat.id,
            export_file(data),
            caption="ROSE X export file.",
        )

    @registry.command(
        "import",
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        requires_reply=True,
        summary="Import a replied JSON export.",
        source=_SOURCE,
    )
    async def import_command(context: Any) -> None:
        if not await _is_owner(context):
            await context.reply("Only the group creator can import settings.")
            return

        replied = getattr(context.message, "reply_to_message", None)
        document = getattr(replied, "document", None) if replied else None

        if document is None:
            await context.reply("Reply to a ROSE X export JSON file.")
            return

        downloaded = await context.client.download_media(replied, in_memory=True)
        raw = bytes(downloaded.getbuffer())

        if len(raw) > 2_000_000:
            await context.reply("The import file is too large.")
            return

        try:
            payload = json.loads(raw.decode("utf-8-sig"))
        except ValueError:
            await context.reply("Invalid JSON export file.")
            return

        try:
            imported = await import_chat(context.session, context.chat_id, payload, _modules(context.parsed.tokens))
        except ValueError as error:
            await context.reply(str(error))
            return

        await context.reply("Imported modules: " + (", ".join(imported) or "none"))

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

        from rosex.models import ChatSettings
        from sqlalchemy import delete

        await context.session.execute(delete(ChatSettings).where(ChatSettings.chat_id == context.chat_id))
        await context.reply("Group settings have been reset to defaults.")
```

---

# 10. Privacy module

## `src/rosex/modules/privacy.py`

```python
from __future__ import annotations

import io
import json
from typing import Any

from sqlalchemy import select

from rosex.models import ModerationAction, ObservedUser
from rosex.models_remaining import FederationBan
from rosex.repositories_remaining import PrivacyRepository
from rosex.telegram.registry import CommandRegistry

_SOURCE = "https://missrose.org/docs/privacy"


async def _privacy_export(context: Any) -> io.BytesIO:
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
    }

    buffer = io.BytesIO(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))
    buffer.name = "rosex-privacy-export.json"
    return buffer


def register_privacy_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "privacy",
        private_only=True,
        summary="Open privacy controls.",
        source=_SOURCE,
    )
    async def privacy_command(context: Any) -> None:
        value = context.parsed.arguments.strip().casefold()

        if value == "export":
            await PrivacyRepository(context.session).request(context.actor.id, "export")
            await context.client.send_document(
                context.message_chat.id,
                await _privacy_export(context),
                caption="Your ROSE X data export.",
            )
            return

        if value == "delete":
            await context.reply(
                "To delete personal profile data, send /privacy delete confirm.\n"
                "Moderation evidence, group audit logs and federation bans are retained where required for group safety."
            )
            return

        if value == "delete confirm":
            user = await context.session.get(ObservedUser, context.actor.id)
            if user:
                user.username = None
                user.first_name = "Deleted user"
                user.last_name = None
            await PrivacyRepository(context.session).request(context.actor.id, "delete")
            await context.reply("Personal profile data has been anonymised where deletion is allowed.")
            return

        await context.reply(
            "ROSE X privacy controls:\n\n"
            "/privacy export - download your stored data\n"
            "/privacy delete - request deletion/anonymisation\n\n"
            "Some moderation records are retained for group safety and audit integrity."
        )
```

---

# 11. Advanced/Misc module

## `src/rosex/modules/advanced_misc.py`

```python
from __future__ import annotations

from typing import Any

from rosex.repositories_remaining import RegisteredChatRepository
from rosex.services.formatting import render
from rosex.services.content_delivery import deliver
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE_BOT2BOT = "https://missrose.org/docs/advanced/bot-to-bot"
_SOURCE_SILENT = "https://missrose.org/docs/advanced/silent-actions"
_SOURCE_ECHO = "https://missrose.org/docs/echo"


def register_advanced_misc_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "bot2bot",
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        summary="Control whether bots can trigger ROSE X commands.",
        source=_SOURCE_BOT2BOT,
    )
    async def bot2bot(context: Any) -> None:
        value = context.parsed.arguments.strip().casefold()
        settings = await context.chat_settings()

        if not value:
            await context.reply(f"Bot-to-bot mode is currently {settings.bot2bot_mode}.")
            return

        if value not in {"off", "admin", "all"}:
            await context.reply("Use off, admin or all.")
            return

        settings.bot2bot_mode = value
        await context.reply(f"Bot-to-bot mode set to {value}.")

    @registry.command(
        "bot2botskipreview",
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        summary="Skip admin review for trusted bot commands.",
        source=_SOURCE_BOT2BOT,
    )
    async def bot2bot_skip_review(context: Any) -> None:
        value = context.parsed.arguments.strip().casefold()
        settings = await context.chat_settings()

        if value == "on":
            settings.bot2bot_skip_review = True
        elif value == "off":
            settings.bot2bot_skip_review = False
        else:
            await context.reply(f"Bot command skip-review is currently {'on' if settings.bot2bot_skip_review else 'off'}.")
            return

        await context.reply(f"Bot command skip-review is now {'on' if settings.bot2bot_skip_review else 'off'}.")

    @registry.command(
        "silentactions",
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        summary="Enable or disable silent automated actions.",
        source=_SOURCE_SILENT,
    )
    async def silentactions(context: Any) -> None:
        value = context.parsed.arguments.strip().casefold()
        settings = await context.chat_settings()

        if value == "on":
            log = await context.log_repository.get(context.chat_id)
            if log is None:
                await context.reply("A log channel is required before enabling silent actions.")
                return
            settings.silent_actions = True
        elif value == "off":
            settings.silent_actions = False
        else:
            await context.reply(f"Silent actions are currently {'on' if settings.silent_actions else 'off'}.")
            return

        await context.reply(f"Silent actions are now {'on' if settings.silent_actions else 'off'}.")

    @registry.command(
        "echo",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        summary="Send formatted text through ROSE X.",
        source=_SOURCE_ECHO,
    )
    async def echo(context: Any) -> None:
        text = context.parsed.arguments.strip()
        if not text:
            await context.reply("Provide text to echo.")
            return

        rendered = render(text, user=context.actor, chat_title=context.chat_title or "this chat")
        await deliver(
            context.client,
            context.chat_id,
            rendered=rendered,
            media_type=None,
            media_id=None,
            secret=context.settings.telegram_bot_token,
        )

    @registry.command(
        "say",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        summary="Alias of echo.",
        source=_SOURCE_ECHO,
    )
    async def say(context: Any) -> None:
        await echo(context)

    @registry.command(
        "broadcast",
        private_only=True,
        summary="Bot-owner broadcast to registered groups.",
        source=_SOURCE_ECHO,
    )
    async def broadcast(context: Any) -> None:
        if context.actor.id not in context.settings.bot_owner_ids:
            await context.reply("Only a configured bot owner can broadcast.")
            return

        text = context.parsed.arguments.strip()
        if not text:
            await context.reply("Provide a broadcast message.")
            return

        chat_ids = await RegisteredChatRepository(context.session).list_chat_ids()
        sent = 0
        failed = 0

        for chat_id in chat_ids:
            try:
                await context.client.send_message(chat_id, text)
                sent += 1
            except Exception:
                failed += 1

        await context.reply(f"Broadcast complete.\nSent: {sent}\nFailed: {failed}")
```

---

# 12. Dispatcher integration

## `src/rosex/dispatcher.py` imports

Add:

```python
from rosex.modules.federations import handle_fedban_passive
from rosex.repositories_remaining import CleaningRepository, RegisteredChatRepository
from rosex.services.cleaning import maybe_clean_service
```

## Observe registered chats

Inside `on_message`, after `chats = ChatSettingsRepository(...)` and when `is_group` is true:

```python
                    await RegisteredChatRepository(session).observe(
                        chat.id,
                        getattr(chat, "title", None),
                    )
```

## Clean service and passive federation order

At the start of `_handle_passive()`, before locks:

```python
        if await maybe_clean_service(context):
            return

        if await handle_fedban_passive(context):
            return
```

In `on_chat_member_updated()`, before AntiRaid/CAPTCHA/greeting:

```python
                if is_join:
                    from rosex.modules.federations import handle_fedban_passive

                    if await handle_fedban_passive(context):
                        await session.commit()
                        return
```

## Clean command deletion after command execution

Add this helper to `Dispatcher`.

```python
    async def _clean_command_after_success(
        self,
        *,
        session: Any,
        message: Any,
        chat_id: int,
        command_type: str,
    ) -> None:
        settings = await CleaningRepository(session).settings(chat_id)
        enabled = set(settings.clean_command_types)

        if "all" not in enabled and command_type not in enabled:
            return

        try:
            await message.delete()
        except Exception:
            return
```

Add this helper:

```python
    @staticmethod
    def _command_type_for_spec(spec: Any | None) -> str:
        if spec is None:
            return "other"
        if spec.required_right.value != "none":
            return "admin"
        return "user"
```

When `spec is None`, before commit/return:

```python
                    if is_group:
                        await self._clean_command_after_success(
                            session=session,
                            message=message,
                            chat_id=chat.id,
                            command_type="other",
                        )
```

After `await spec.handler(context)` and before `await session.commit()`:

```python
                if is_group:
                    await self._clean_command_after_success(
                        session=session,
                        message=message,
                        chat_id=chat.id,
                        command_type=self._command_type_for_spec(spec),
                    )
```

## Bot-to-bot policy

After actor validation and before permissions:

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
                        await message.reply(
                            "A bot tried to run an admin command. "
                            "An administrator must review it first, or enable /bot2botskipreview on."
                        )
                        await session.commit()
                        return
```

---

# 13. Register modules

## `src/rosex/modules/__init__.py` patch

Add imports:

```python
from rosex.modules.advanced_misc import register_advanced_misc_commands
from rosex.modules.cleaning import register_cleaning_commands
from rosex.modules.federations import register_federation_commands
from rosex.modules.import_export import register_import_export_commands
from rosex.modules.languages import register_language_commands
from rosex.modules.privacy import register_privacy_commands
from rosex.modules.topics import register_topic_commands
```

Add registrations near the end:

```python
    register_cleaning_commands(registry)
    register_topic_commands(registry)
    register_language_commands(registry)
    register_federation_commands(registry)
    register_import_export_commands(registry)
    register_privacy_commands(registry)
    register_advanced_misc_commands(registry)
```

---

# 14. Help catalogue updates

Move these planned modules to live:

- `cleaning`
- `topics`
- `importexport`
- `privacy`

Add new live modules:

- `languages`
- `federations`
- `advanced`

Update test counts:

```python
assert len(LIVE_MODULES) == 28
assert len(PLANNED_MODULES) == 0
```

If your catalogue still contains only 26 modules, the correct count is:

```python
assert len(LIVE_MODULES) == 26
assert len(PLANNED_MODULES) == 0
```

The exact number depends on whether you split Languages and Advanced into separate help modules or include them under Basics/Misc.

---

# 15. Registry coverage test patch

Add these command names to `EXPECTED_COMMANDS`.

```python
    "cleancommand", "keepcommand", "cleancommandtypes",
    "cleanservice", "nocleanservice", "cleanservicetypes",
    "cleanmsg", "keepmsg", "cleanmsgtypes",

    "actiontopic", "setactiontopic", "newtopic", "renametopic",
    "closetopic", "reopentopic", "deletetopic",

    "setlang",

    "newfed", "renamefed", "delfed",
    "joinfed", "leavefed", "quietfed",
    "fban", "unfban",
    "fedinfo", "fedadmins", "chatfed", "myfeds",
    "fedpromote", "feddemote", "feddemoteme",
    "fedreason", "fednotif",
    "setfedlog", "unsetfedlog",
    "fbanlist", "importfbans",
    "subfed", "unsubfed", "fedsubs",
    "fedstat", "fbanstat",

    "export", "import", "reset",
    "privacy",
    "bot2bot", "bot2botskipreview", "silentactions",
    "echo", "say", "broadcast",
```

---

# 16. README addition

Append:

```markdown
## Final command coverage

Run migrations:

`alembic upgrade head`

### Cleaning

- `/cleancommand all`
- `/cleancommand admin user other`
- `/keepcommand all`
- `/keepcommand admin`
- `/cleancommandtypes`
- `/cleanservice on`
- `/cleanservice off`
- `/cleanservice join leave pin`
- `/nocleanservice pin`
- `/cleanservicetypes`
- `/cleanmsg all`
- `/cleanmsg action`
- `/cleanmsg filter`
- `/cleanmsg note`
- `/keepmsg all`
- `/cleanmsgtypes`

### Topics

- `/actiontopic`
- `/setactiontopic`
- `/newtopic games`
- `/renametopic general`
- `/closetopic`
- `/reopentopic`
- `/deletetopic`

### Languages

- `/setlang`
- `/setlang es`

`/start` and `/help` remain English.

### Federations

- `/newfed My Community`
- `/renamefed New Name`
- `/delfed`
- `/joinfed <FedID>`
- `/leavefed`
- `/quietfed on`
- `/quietfed off`
- `/fban @user reason`
- `/unfban @user`
- `/fedinfo`
- `/fedinfo <FedID>`
- `/fedadmins`
- `/fedadmins <FedID>`
- `/chatfed`
- `/myfeds`
- `/fedpromote @user`
- `/feddemote @user`
- `/feddemoteme <FedID>`
- `/fedreason on`
- `/fednotif off`
- `/setfedlog`
- `/setfedlog <FedID>`
- `/unsetfedlog`
- `/fbanlist`
- `/fbanlist csv`
- `/fbanlist minicsv`
- `/fbanlist json`
- `/importfbans`
- `/subfed <FedID>`
- `/unsubfed <FedID>`
- `/fedsubs`
- `/fedstat`
- `/fedstat @user`
- `/fbanstat <FedID>`

### Import/export

- `/export`
- `/export notes filters`
- `/import`
- `/import rules blocklists`
- `/reset`
- `/reset confirm`

### Privacy

- `/privacy`
- `/privacy export`
- `/privacy delete`
- `/privacy delete confirm`

### Advanced/Misc

- `/bot2bot off`
- `/bot2bot admin`
- `/bot2bot all`
- `/bot2botskipreview on`
- `/bot2botskipreview off`
- `/silentactions on`
- `/silentactions off`
- `/echo <text>`
- `/say <text>`
- `/broadcast <text>`

`/broadcast` requires `ROSEX_BOT_OWNER_IDS`.
```

---

# 17. Verification notes

Clean-command syntax and command types are confirmed by the MissRose clean-command page: `all`, `admin`, `user` and `other`, plus `/cleancommand`, `/keepcommand` and `/cleancommandtypes` [3]. Clean-service syntax and service types are confirmed by the clean-service page: `all`, `join`, `leave`, `other`, `photo`, `pin`, `title`, `videochat`, plus `/cleanservice`, `/nocleanservice` and `/cleanservicetypes` [29]. Clean-message custom-clone commands and types are confirmed by the clean-message page: `action`, `filter`, `note`, `/cleanmsg`, `/keepmsg all` and `/cleanmsgtypes` [26].

Topic commands and the rule that forum settings are shared across all topics are confirmed on the topics page [8]. Vekgram confirms `create_forum_topic` and `edit_forum_topic`, including the `closed` parameter used for closing/reopening topics [35][36].

The official languages page confirms `/setlang`, `/setlang <language code>`, the supported language codes, and the rule that `/start` and `/help` remain English [7].

Federation creation, renaming and deletion are confirmed by the creating page [24]. Federation admin management, reason enforcement, notifications, logs, ban-list export/import and subscriptions are confirmed by the managing page [27]. Federation bans and their active/passive enforcement are confirmed by the fedbans page [25]. Federation info commands are confirmed by the fedinfo page [28]. Joining/leaving chats and quiet federation messages are confirmed by the joining page [30]. User-facing federation status commands are confirmed by the user commands page [31].

Import/export and reset are confirmed by the exports page, including administrator export, creator-only import/reset and JSON file use [5]. Privacy is confirmed as a PM-only `/privacy` control command [6]. Bot-to-bot modes and skip-review are confirmed by the advanced bot-to-bot page [18]. Silent actions and log-channel requirement are confirmed by the silent-actions page [19]. Echo, say and broadcast are confirmed by the custom-clone echo page [14].

Vekgram confirms `send_message` supports `reply_parameters` and marks `reply_to_message_id` deprecated [32]. `ReplyParameters` is available as a type [37]. Vekgram confirms in-memory downloads through `download_media(..., in_memory=True)` and document sending through `send_document` [34][33].

## Sources

[3] https://missrose.org/docs/cleaning/clean-command  
[29] https://missrose.org/docs/cleaning/clean-service  
[26] https://missrose.org/docs/cleaning/clean-message  
[8] https://missrose.org/docs/topics  
[7] https://missrose.org/docs/basics/languages  
[24] https://missrose.org/docs/federations/creating  
[27] https://missrose.org/docs/federations/managing  
[25] https://missrose.org/docs/federations/fedbans  
[28] https://missrose.org/docs/federations/fedinfo  
[30] https://missrose.org/docs/federations/joining  
[31] https://missrose.org/docs/federations/user-commands  
[5] https://missrose.org/docs/exports  
[6] https://missrose.org/docs/privacy  
[18] https://missrose.org/docs/advanced/bot-to-bot  
[19] https://missrose.org/docs/advanced/silent-actions  
[14] https://missrose.org/docs/echo  
[32] https://vekgram.com/api/methods/send_message  
[37] https://vekgram.com/api/types/ReplyParameters  
[35] https://vekgram.com/api/methods/create_forum_topic  
[36] https://vekgram.com/api/methods/edit_forum_topic  
[34] https://vekgram.com/api/methods/download_media  
[33] https://vekgram.com/api/methods/send_document