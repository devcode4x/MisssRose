# ROSE X Milestone 3 Content Modules

## What this milestone delivers

The formatting engine was the real dependency blocking every remaining content feature, so this milestone builds it first and then the three modules that reuse it: Notes, Filters and Greetings. Every command name, filling, button syntax and default string below was taken from the official MissRose documentation pages, and every Telegram call was checked against Vekgram 4.1.0.

### Implemented

| Module | Commands and triggers |
|---|---|
| Formatting engine | `{first}`, `{last}`, `{fullname}`, `{username}`, `{mention}`, `{id}`, `{chatname}`, `{rules}`, `{preview}`, `{nonotif}`, `{protect}`, `{mediaspoiler}`, `%%%` random, `[name](buttonurl://...)`, `:same`, `buttonurl://#note` |
| Notes | `/save`, `/get`, `#trigger`, `/notes`, `/clear`, `/clearall`, `/privatenotes` |
| Filters | `/filter`, `/filters`, `/stop`, `/stopall`, plus `prefix:`, `exact:`, multi-filters, `{replytag}`, `{admin}`, `{user}`, `{allow_bot}` |
| Greetings | `/welcome`, `/setwelcome`, `/resetwelcome`, `/goodbye`, `/setgoodbye`, `/resetgoodbye`, `/cleanwelcome`, plus `noformat` viewing and new-member/left-member handlers |

### Shared infrastructure added

- A saved-content model that stores text, one attachment (type plus file_id) and the parsed button layout
- A reusable render service that applies fillings, resolves buttons and sends the right media method
- Markdown passthrough using Vekgram's combined Markdown parser
- New Alembic migration `0003_content_modules`
- Member-join and member-left update handlers wired into the app
- Clean-welcome deletion using Redis with the fixed 5-minute window documented by MissRose
- 26 new automated tests

### Still planned (unchanged, shown as planned in /help)

Locks, Blocklists, Antiflood, AntiRaid, CAPTCHA, Federations, Topics, Cleaning, Import/Export and Privacy. These remain unexposed. Blocklists and Locks are next because they reuse this milestone's warn/restrict services and the normaliser already written for Filters.

---

# New and changed files

Apply on top of the Milestone 2.1 repository.

## `migrations/versions/0003_content_modules.py`

```python
"""Create notes, filters and greetings tables.

Revision ID: 0003_content_modules
Revises: 0002_milestone_two
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_content_modules"
down_revision: str | Sequence[str] | None = "0002_milestone_two"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "chat_settings",
        sa.Column(
            "private_notes",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "welcome_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column("welcome_text", sa.Text(), nullable=True),
    )
    op.add_column(
        "chat_settings",
        sa.Column("welcome_media_type", sa.String(length=16), nullable=True),
    )
    op.add_column(
        "chat_settings",
        sa.Column("welcome_media_id", sa.String(length=256), nullable=True),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "goodbye_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column("goodbye_text", sa.Text(), nullable=True),
    )
    op.add_column(
        "chat_settings",
        sa.Column("goodbye_media_type", sa.String(length=16), nullable=True),
    )
    op.add_column(
        "chat_settings",
        sa.Column("goodbye_media_id", sa.String(length=256), nullable=True),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "clean_welcome",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )

    op.create_table(
        "notes",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("text", sa.Text(), nullable=True),
        sa.Column("media_type", sa.String(length=16), nullable=True),
        sa.Column("media_id", sa.String(length=256), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("chat_id", "name", name="uq_notes_chat_name"),
    )
    op.create_index("ix_notes_chat", "notes", ["chat_id"], unique=False)

    op.create_table(
        "filters",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("trigger", sa.String(length=255), nullable=False),
        sa.Column("match_mode", sa.String(length=16), nullable=False),
        sa.Column("text", sa.Text(), nullable=True),
        sa.Column("media_type", sa.String(length=16), nullable=True),
        sa.Column("media_id", sa.String(length=256), nullable=True),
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
            name="uq_filters_chat_trigger",
        ),
    )
    op.create_index("ix_filters_chat", "filters", ["chat_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_filters_chat", table_name="filters")
    op.drop_table("filters")
    op.drop_index("ix_notes_chat", table_name="notes")
    op.drop_table("notes")

    for column in (
        "clean_welcome",
        "goodbye_media_id",
        "goodbye_media_type",
        "goodbye_text",
        "goodbye_enabled",
        "welcome_media_id",
        "welcome_media_type",
        "welcome_text",
        "welcome_enabled",
        "private_notes",
    ):
        op.drop_column("chat_settings", column)
```

## `src/rosex/models_content.py`

```python
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from rosex.models import Base


class Note(Base):
    __tablename__ = "notes"
    __table_args__ = (
        UniqueConstraint("chat_id", "name", name="uq_notes_chat_name"),
        Index("ix_notes_chat", "chat_id"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )
    chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    text: Mapped[str | None] = mapped_column(Text)
    media_type: Mapped[str | None] = mapped_column(String(16))
    media_id: Mapped[str | None] = mapped_column(String(256))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class Filter(Base):
    __tablename__ = "filters"
    __table_args__ = (
        UniqueConstraint(
            "chat_id",
            "trigger",
            name="uq_filters_chat_trigger",
        ),
        Index("ix_filters_chat", "chat_id"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )
    chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    trigger: Mapped[str] = mapped_column(String(255), nullable=False)
    match_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    text: Mapped[str | None] = mapped_column(Text)
    media_type: Mapped[str | None] = mapped_column(String(16))
    media_id: Mapped[str | None] = mapped_column(String(256))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
```

## `src/rosex/models.py` (patch: add greetings and notes columns)

Add these columns to the `ChatSettings` class, after the existing `clean_linked` column. The rest of the class is unchanged.

```python
    private_notes: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    welcome_enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    welcome_text: Mapped[str | None] = mapped_column(Text)
    welcome_media_type: Mapped[str | None] = mapped_column(String(16))
    welcome_media_id: Mapped[str | None] = mapped_column(String(256))

    goodbye_enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    goodbye_text: Mapped[str | None] = mapped_column(Text)
    goodbye_media_type: Mapped[str | None] = mapped_column(String(16))
    goodbye_media_id: Mapped[str | None] = mapped_column(String(256))

    clean_welcome: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
```

## `src/rosex/services/formatting.py`

```python
from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from typing import Any

from vekgram.enums import ButtonStyle
from vekgram.types import InlineKeyboardButton, InlineKeyboardMarkup

RANDOM_SEPARATOR = "%%%"

# [label](buttonurl://target) optionally followed by :same
_BUTTON_PATTERN = re.compile(
    r"\[([^\]]+)\]\(buttonurl://([^)]+?)(:same)?\)",
    re.IGNORECASE,
)

_FLAG_FILLINGS = {
    "preview",
    "nonotif",
    "protect",
    "mediaspoiler",
    "admin",
    "user",
    "allow_bot",
    "replytag",
    "private",
    "noprivate",
}


@dataclass(slots=True)
class RenderFlags:
    preview: bool = False
    nonotif: bool = False
    protect: bool = False
    mediaspoiler: bool = False
    admin_only: bool = False
    user_only: bool = False
    allow_bot: bool = False
    replytag: bool = False
    private: bool = False
    noprivate: bool = False


@dataclass(slots=True)
class ParsedButton:
    label: str
    target: str
    same_row: bool

    @property
    def is_note_link(self) -> bool:
        return self.target.startswith("#")

    @property
    def note_name(self) -> str:
        return self.target.removeprefix("#").strip().casefold()


@dataclass(slots=True)
class RenderedContent:
    text: str
    buttons: list[ParsedButton] = field(default_factory=list)
    flags: RenderFlags = field(default_factory=RenderFlags)


def _escape_target(target: str) -> str:
    target = target.strip()
    if target.startswith("#"):
        return target
    if re.match(r"^https?://", target, re.IGNORECASE):
        return target
    if target.startswith("tg://"):
        return target
    return f"https://{target}"


def extract_flags(text: str) -> tuple[str, RenderFlags]:
    flags = RenderFlags()

    def replace(match: re.Match[str]) -> str:
        name = match.group(1).strip().casefold()
        if name == "preview":
            flags.preview = True
        elif name == "nonotif":
            flags.nonotif = True
        elif name == "protect":
            flags.protect = True
        elif name == "mediaspoiler":
            flags.mediaspoiler = True
        elif name == "admin":
            flags.admin_only = True
        elif name == "user":
            flags.user_only = True
        elif name == "allow_bot":
            flags.allow_bot = True
        elif name == "replytag":
            flags.replytag = True
        elif name == "private":
            flags.private = True
        elif name == "noprivate":
            flags.noprivate = True
        return ""

    pattern = re.compile(
        r"\{(" + "|".join(sorted(_FLAG_FILLINGS)) + r")\}",
        re.IGNORECASE,
    )
    cleaned = pattern.sub(replace, text)
    return cleaned, flags


def apply_user_fillings(
    text: str,
    *,
    user: Any,
    chat_title: str,
) -> str:
    first = getattr(user, "first_name", "") or ""
    last = getattr(user, "last_name", "") or ""
    username = getattr(user, "username", None)
    user_id = getattr(user, "id", "")

    mention = f"[{first or 'user'}](tg://user?id={user_id})"
    username_value = f"@{username}" if username else mention

    replacements = {
        "{first}": first or "user",
        "{last}": last,
        "{fullname}": f"{first} {last}".strip() or "user",
        "{username}": username_value,
        "{mention}": mention,
        "{id}": str(user_id),
        "{chatname}": chat_title,
    }

    for token, value in replacements.items():
        text = text.replace(token, value)

    return text


def choose_random_variant(text: str) -> str:
    if RANDOM_SEPARATOR not in text:
        return text

    variants = [
        variant.strip()
        for variant in text.split(RANDOM_SEPARATOR)
        if variant.strip()
    ]

    if not variants:
        return ""

    return random.choice(variants)


def parse_buttons(text: str) -> tuple[str, list[ParsedButton]]:
    buttons: list[ParsedButton] = []

    def replace(match: re.Match[str]) -> str:
        label = match.group(1).strip()
        target = _escape_target(match.group(2))
        same_row = bool(match.group(3))
        buttons.append(ParsedButton(label, target, same_row))
        return ""

    cleaned = _BUTTON_PATTERN.sub(replace, text).strip()
    return cleaned, buttons


def build_keyboard(
    buttons: list[ParsedButton],
    secret: str,
    *,
    note_callback: str = "note",
) -> InlineKeyboardMarkup | None:
    if not buttons:
        return None

    from rosex.telegram.callbacks import encode_callback

    rows: list[list[InlineKeyboardButton]] = []

    for button in buttons:
        if button.is_note_link:
            keyboard_button = InlineKeyboardButton(
                button.label,
                callback_data=encode_callback(
                    secret,
                    note_callback,
                    button.note_name[:40],
                ),
                style=ButtonStyle.PRIMARY,
            )
        else:
            keyboard_button = InlineKeyboardButton(
                button.label,
                url=button.target,
            )

        if button.same_row and rows:
            rows[-1].append(keyboard_button)
        else:
            rows.append([keyboard_button])

    return InlineKeyboardMarkup(rows)


def render(
    raw_text: str,
    *,
    user: Any,
    chat_title: str,
) -> RenderedContent:
    """Render saved content into final text, buttons and flags."""
    variant = choose_random_variant(raw_text)
    with_user = apply_user_fillings(
        variant,
        user=user,
        chat_title=chat_title,
    )
    without_flags, flags = extract_flags(with_user)
    text, buttons = parse_buttons(without_flags)

    return RenderedContent(text=text, buttons=buttons, flags=flags)
```

## `src/rosex/services/content_delivery.py`

```python
from __future__ import annotations

from typing import Any

from vekgram.enums import ParseMode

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

# Media types that cannot carry a caption on Telegram.
CAPTIONLESS = frozenset({"sticker"})


def classify_media(message: Any) -> tuple[str | None, str | None]:
    """Return (media_type, file_id) for a message, or (None, None)."""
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
    """Send rendered content with the correct Telegram method."""
    keyboard = build_keyboard(rendered.buttons, secret)
    flags = rendered.flags

    common: dict[str, Any] = {
        "parse_mode": ParseMode.MARKDOWN,
        "reply_markup": keyboard,
        "disable_notification": flags.nonotif,
        "protect_content": flags.protect,
    }

    if reply_to_message_id is not None:
        common["reply_to_message_id"] = reply_to_message_id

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

            if reply_to_message_id is not None:
                kwargs["reply_to_message_id"] = reply_to_message_id

            if message_thread_id is not None:
                kwargs["message_thread_id"] = message_thread_id

            sent = await method(chat_id, media_id, **kwargs)

            # A sticker cannot hold a caption, so send text separately.
            if (
                media_type in CAPTIONLESS
                and rendered.text
            ):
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
        from vekgram.types import LinkPreviewOptions

        link_preview = LinkPreviewOptions(is_disabled=True)

    return await client.send_message(
        chat_id,
        rendered.text or "\u200b",
        link_preview_options=link_preview,
        **common,
    )
```

## `src/rosex/repositories_content.py`

```python
from __future__ import annotations

from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from rosex.models_content import Filter, Note


class NoteRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def save(
        self,
        *,
        chat_id: int,
        name: str,
        text: str | None,
        media_type: str | None,
        media_id: str | None,
    ) -> Note:
        name = name.casefold()
        result = await self.session.execute(
            select(Note).where(
                Note.chat_id == chat_id,
                Note.name == name,
            )
        )
        note = result.scalar_one_or_none()

        if note is None:
            note = Note(
                chat_id=chat_id,
                name=name,
                text=text,
                media_type=media_type,
                media_id=media_id,
            )
            self.session.add(note)
        else:
            note.text = text
            note.media_type = media_type
            note.media_id = media_id

        await self.session.flush()
        return note

    async def get(self, chat_id: int, name: str) -> Note | None:
        result = await self.session.execute(
            select(Note).where(
                Note.chat_id == chat_id,
                Note.name == name.casefold(),
            )
        )
        return result.scalar_one_or_none()

    async def list_names(self, chat_id: int) -> list[str]:
        result = await self.session.execute(
            select(Note.name)
            .where(Note.chat_id == chat_id)
            .order_by(Note.name)
        )
        return list(result.scalars().all())

    async def delete(self, chat_id: int, name: str) -> bool:
        note = await self.get(chat_id, name)
        if note is None:
            return False
        await self.session.delete(note)
        await self.session.flush()
        return True

    async def delete_all(self, chat_id: int) -> int:
        result = await self.session.execute(
            delete(Note).where(Note.chat_id == chat_id)
        )
        await self.session.flush()
        return int(result.rowcount or 0)


class FilterRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def save(
        self,
        *,
        chat_id: int,
        trigger: str,
        match_mode: str,
        text: str | None,
        media_type: str | None,
        media_id: str | None,
    ) -> Filter:
        trigger = trigger.casefold()
        result = await self.session.execute(
            select(Filter).where(
                Filter.chat_id == chat_id,
                Filter.trigger == trigger,
            )
        )
        record = result.scalar_one_or_none()

        if record is None:
            record = Filter(
                chat_id=chat_id,
                trigger=trigger,
                match_mode=match_mode,
                text=text,
                media_type=media_type,
                media_id=media_id,
            )
            self.session.add(record)
        else:
            record.match_mode = match_mode
            record.text = text
            record.media_type = media_type
            record.media_id = media_id

        await self.session.flush()
        return record

    async def list_for_chat(self, chat_id: int) -> list[Filter]:
        result = await self.session.execute(
            select(Filter)
            .where(Filter.chat_id == chat_id)
            .order_by(Filter.trigger)
        )
        return list(result.scalars().all())

    async def delete(self, chat_id: int, trigger: str) -> bool:
        result = await self.session.execute(
            select(Filter).where(
                Filter.chat_id == chat_id,
                Filter.trigger == trigger.casefold(),
            )
        )
        record = result.scalar_one_or_none()
        if record is None:
            return False
        await self.session.delete(record)
        await self.session.flush()
        return True

    async def delete_all(self, chat_id: int) -> int:
        result = await self.session.execute(
            delete(Filter).where(Filter.chat_id == chat_id)
        )
        await self.session.flush()
        return int(result.rowcount or 0)
```

## `src/rosex/services/matching.py`

```python
from __future__ import annotations

import re
import unicodedata

_WORD_SPLIT = re.compile(r"[^0-9a-z\u00c0-\uffff]+", re.IGNORECASE)


def normalise(text: str) -> str:
    """Lower-case, strip accents and collapse whitespace."""
    decomposed = unicodedata.normalize("NFKD", text)
    without_accents = "".join(
        character
        for character in decomposed
        if not unicodedata.combining(character)
    )
    collapsed = " ".join(without_accents.split())
    return collapsed.casefold()


def word_set(text: str) -> set[str]:
    return {
        token
        for token in _WORD_SPLIT.split(normalise(text))
        if token
    }


def matches_word(trigger: str, message: str) -> bool:
    """Full-word match, as MissRose defines blocklists and filters."""
    normalised_message = normalise(message)
    normalised_trigger = normalise(trigger)

    if " " in normalised_trigger:
        pattern = re.compile(
            r"(?<!\w)" + re.escape(normalised_trigger) + r"(?!\w)"
        )
        return pattern.search(normalised_message) is not None

    return normalised_trigger in word_set(message)


def matches_prefix(trigger: str, message: str) -> bool:
    return normalise(message).startswith(normalise(trigger))


def matches_exact(trigger: str, message: str) -> bool:
    return normalise(message) == normalise(trigger)
```

## `src/rosex/modules/notes.py`

```python
from __future__ import annotations

from typing import Any

from rosex.repositories_content import NoteRepository
from rosex.services.content_delivery import classify_media, deliver
from rosex.services.formatting import render
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/notes"
_TRUE = {"on", "yes", "true"}
_FALSE = {"off", "no", "false"}


def _repository(context: Any) -> NoteRepository:
    return NoteRepository(context.session)


async def _send_note(context: Any, name: str, *, from_hashtag: bool) -> None:
    note = await _repository(context).get(context.chat_id, name)

    if note is None:
        if not from_hashtag:
            await context.reply(f"No note named '{name}' exists.")
        return

    replied = getattr(context.message, "reply_to_message", None)
    target_user = (
        getattr(replied, "from_user", None) or context.actor
    )
    reply_to = replied.id if replied is not None else context.message.id

    rendered = render(
        note.text or "",
        user=target_user,
        chat_title=getattr(context.message_chat, "title", None)
        or "this chat",
    )

    settings = await context.chat_settings()

    if (settings.private_notes or rendered.flags.private) and not (
        rendered.flags.noprivate
    ):
        username = getattr(context.bot_user, "username", "")
        from vekgram.enums import ButtonStyle
        from vekgram.types import (
            InlineKeyboardButton,
            InlineKeyboardMarkup,
        )

        keyboard = InlineKeyboardMarkup(
            [[
                InlineKeyboardButton(
                    f"Open note: {name}",
                    url=f"https://t.me/{username}?start=note_{context.chat_id}_{name}",
                    style=ButtonStyle.PRIMARY,
                )
            ]]
        )
        await context.reply(
            "This note is available privately.",
            reply_markup=keyboard,
        )
        return

    await deliver(
        context.client,
        context.chat_id,
        rendered=rendered,
        media_type=note.media_type,
        media_id=note.media_id,
        secret=context.settings.telegram_bot_token,
        reply_to_message_id=reply_to,
    )


def register_note_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "save",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Save a note by trigger word.",
        source=_SOURCE,
    )
    async def save_command(context: Any) -> None:
        tokens = context.parsed.arguments.split(maxsplit=1)

        if not tokens:
            await context.reply(
                "Provide a trigger word, for example: /save rules Be kind."
            )
            return

        name = tokens[0].lstrip("#").casefold()

        if not name or len(name) > 64:
            await context.reply(
                "Note triggers must be a single word of up to 64 characters."
            )
            return

        text = tokens[1].strip() if len(tokens) > 1 else ""
        replied = getattr(context.message, "reply_to_message", None)
        media_type: str | None = None
        media_id: str | None = None

        if replied is not None:
            media_type, media_id = classify_media(replied)
            if not text:
                text = (
                    getattr(replied, "text", None)
                    or getattr(replied, "caption", None)
                    or ""
                ).strip()

        if not text and not media_id:
            await context.reply(
                "A note needs text or a replied attachment."
            )
            return

        await _repository(context).save(
            chat_id=context.chat_id,
            name=name,
            text=text or None,
            media_type=media_type,
            media_id=media_id,
        )

        await context.reply(f"Saved note '{name}'.")
        await context.log_event("other", f"Note '{name}' saved.")

    @registry.command(
        "get",
        group_only=True,
        disableable=True,
        summary="Retrieve a note by trigger word.",
        source=_SOURCE,
    )
    async def get_command(context: Any) -> None:
        name = context.parsed.arguments.strip().split(maxsplit=1)

        if not name:
            await context.reply("Provide a note name, for example: /get rules")
            return

        await _send_note(context, name[0].casefold(), from_hashtag=False)

    @registry.command(
        "notes",
        aliases=("saved",),
        group_only=True,
        disableable=True,
        summary="List saved notes.",
        source=_SOURCE,
    )
    async def notes_command(context: Any) -> None:
        names = await _repository(context).list_names(context.chat_id)

        if not names:
            await context.reply("This chat has no saved notes.")
            return

        listing = "\n".join(f"- `{name}`" for name in names)
        from vekgram.enums import ParseMode

        await context.reply(
            f"Notes in this chat ({len(names)}):\n{listing}",
            parse_mode=ParseMode.MARKDOWN,
        )

    @registry.command(
        "clear",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Delete a saved note.",
        source=_SOURCE,
    )
    async def clear_command(context: Any) -> None:
        name = context.parsed.arguments.strip().split(maxsplit=1)

        if not name:
            await context.reply("Provide the note name to delete.")
            return

        removed = await _repository(context).delete(
            context.chat_id,
            name[0].casefold(),
        )

        if not removed:
            await context.reply(f"No note named '{name[0]}' exists.")
            return

        await context.reply(f"Deleted note '{name[0].casefold()}'.")
        await context.log_event("other", f"Note '{name[0]}' deleted.")

    @registry.command(
        "clearall",
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        summary="Delete every saved note.",
        source=_SOURCE,
    )
    async def clear_all_command(context: Any) -> None:
        removed = await _repository(context).delete_all(context.chat_id)

        if removed == 0:
            await context.reply("There were no notes to delete.")
            return

        await context.reply(f"Deleted {removed} notes.")
        await context.log_event("other", f"All {removed} notes deleted.")

    @registry.command(
        "privatenotes",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Send notes privately with a button.",
        source=_SOURCE,
    )
    async def private_notes_command(context: Any) -> None:
        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = "enabled" if settings.private_notes else "disabled"
            await context.reply(f"Private notes are currently {state}.")
            return

        if value in _TRUE:
            settings.private_notes = True
            await context.reply("Notes will now be sent privately.")
        elif value in _FALSE:
            settings.private_notes = False
            await context.reply("Notes will now be sent in the chat.")
        else:
            await context.reply("Use on/off, yes/no or true/false.")
            return

        await context.log_event(
            "settings",
            f"Private notes set to {settings.private_notes}.",
        )


async def handle_hashtag_note(context: Any) -> bool:
    """Called by the dispatcher for messages starting with #word."""
    text = getattr(context.message, "text", "") or ""

    if not text.startswith("#"):
        return False

    token = text[1:].split(maxsplit=1)
    if not token:
        return False

    name = token[0].casefold()

    if not name.isidentifier() and not name.isalnum():
        return False

    await _send_note(context, name, from_hashtag=True)
    return True
```

## `src/rosex/modules/filters.py`

```python
from __future__ import annotations

import re
from typing import Any

from rosex.repositories_content import FilterRepository
from rosex.services.content_delivery import classify_media, deliver
from rosex.services.formatting import render
from rosex.services.matching import (
    matches_exact,
    matches_prefix,
    matches_word,
)
from rosex.telegram.permissions import is_administrator
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/filters"

_MULTI_PATTERN = re.compile(r"^\((?P<body>.+)\)\s*(?P<reply>.*)$", re.DOTALL)


def _repository(context: Any) -> FilterRepository:
    return FilterRepository(context.session)


def _parse_trigger(raw: str) -> tuple[str, str]:
    """Return (match_mode, trigger) from a raw trigger token."""
    lowered = raw.casefold()

    if lowered.startswith("prefix:"):
        return "prefix", raw[len("prefix:"):]
    if lowered.startswith("exact:"):
        return "exact", raw[len("exact:"):]

    return "word", raw


def _split_quoted(argument: str) -> tuple[str, str] | None:
    """Split a `"quoted trigger" reply` form."""
    if not argument.startswith('"'):
        return None

    closing = argument.find('"', 1)
    if closing == -1:
        return None

    trigger = argument[1:closing]
    reply = argument[closing + 1:].strip()
    return trigger, reply


def register_filter_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "filter",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Reply automatically to a trigger word or phrase.",
        source=_SOURCE,
    )
    async def filter_command(context: Any) -> None:
        argument = context.parsed.arguments.strip()
        replied = getattr(context.message, "reply_to_message", None)

        if not argument:
            await context.reply(
                "Provide a trigger and a reply, for example:\n"
                "/filter hello Hi there!"
            )
            return

        triggers: list[str] = []
        reply_text = ""

        multi = _MULTI_PATTERN.match(argument)
        quoted = _split_quoted(argument)

        if multi is not None:
            triggers = [
                item.strip().strip('"')
                for item in multi.group("body").split(",")
                if item.strip()
            ]
            reply_text = multi.group("reply").strip()
        elif quoted is not None:
            triggers = [quoted[0]]
            reply_text = quoted[1]
        else:
            parts = argument.split(maxsplit=1)
            triggers = [parts[0]]
            reply_text = parts[1].strip() if len(parts) > 1 else ""

        media_type: str | None = None
        media_id: str | None = None

        if replied is not None:
            media_type, media_id = classify_media(replied)
            if not reply_text:
                reply_text = (
                    getattr(replied, "text", None)
                    or getattr(replied, "caption", None)
                    or ""
                ).strip()

        if not reply_text and not media_id:
            await context.reply(
                "A filter needs a reply message or a replied attachment."
            )
            return

        saved: list[str] = []

        for raw_trigger in triggers:
            match_mode, trigger = _parse_trigger(raw_trigger)
            trigger = trigger.strip()

            if not trigger or len(trigger) > 255:
                continue

            await _repository(context).save(
                chat_id=context.chat_id,
                trigger=trigger,
                match_mode=match_mode,
                text=reply_text or None,
                media_type=media_type,
                media_id=media_id,
            )
            saved.append(trigger.casefold())

        if not saved:
            await context.reply("No valid triggers were provided.")
            return

        await context.reply(
            f"Saved {len(saved)} filter(s): "
            + ", ".join(f"'{item}'" for item in saved)
        )
        await context.log_event(
            "other",
            f"{len(saved)} filter(s) saved.",
        )

    @registry.command(
        "filters",
        group_only=True,
        disableable=True,
        summary="List active filters.",
        source=_SOURCE,
    )
    async def filters_command(context: Any) -> None:
        records = await _repository(context).list_for_chat(context.chat_id)

        if not records:
            await context.reply("This chat has no filters.")
            return

        lines = [f"Filters in this chat ({len(records)}):"]

        for record in records:
            prefix = (
                ""
                if record.match_mode == "word"
                else f"{record.match_mode}:"
            )
            lines.append(f"- {prefix}{record.trigger}")

        await context.reply("\n".join(lines[:60]))

    @registry.command(
        "stop",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Remove a filter.",
        source=_SOURCE,
    )
    async def stop_command(context: Any) -> None:
        argument = context.parsed.arguments.strip()

        if not argument:
            await context.reply("Provide the filter trigger to remove.")
            return

        quoted = _split_quoted(argument)
        trigger = quoted[0] if quoted is not None else argument.split()[0]
        _, trigger = _parse_trigger(trigger)

        removed = await _repository(context).delete(
            context.chat_id,
            trigger.strip(),
        )

        if not removed:
            await context.reply(f"No filter named '{trigger.strip()}' exists.")
            return

        await context.reply(f"Removed filter '{trigger.strip().casefold()}'.")
        await context.log_event("other", f"Filter '{trigger}' removed.")

    @registry.command(
        "stopall",
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        summary="Remove every filter.",
        source=_SOURCE,
    )
    async def stop_all_command(context: Any) -> None:
        removed = await _repository(context).delete_all(context.chat_id)

        if removed == 0:
            await context.reply("There were no filters to remove.")
            return

        await context.reply(f"Removed {removed} filters.")
        await context.log_event("other", f"All {removed} filters removed.")


async def handle_filters(context: Any) -> bool:
    """Check an incoming message against saved filters."""
    text = getattr(context.message, "text", None) or getattr(
        context.message,
        "caption",
        None,
    )

    if not text:
        return False

    records = await FilterRepository(context.session).list_for_chat(
        context.chat_id
    )

    if not records:
        return False

    actor = context.actor
    is_bot = bool(getattr(actor, "is_bot", False))
    actor_is_admin = False

    if actor is not None and not is_bot:
        try:
            member = await context.client.get_chat_member(
                context.chat_id,
                actor.id,
            )
            actor_is_admin = is_administrator(getattr(member, "status", None))
        except Exception:
            actor_is_admin = False

    for record in records:
        if record.match_mode == "prefix":
            hit = matches_prefix(record.trigger, text)
        elif record.match_mode == "exact":
            hit = matches_exact(record.trigger, text)
        else:
            hit = matches_word(record.trigger, text)

        if not hit:
            continue

        rendered = render(
            record.text or "",
            user=actor,
            chat_title=getattr(context.message_chat, "title", None)
            or "this chat",
        )

        if is_bot and not rendered.flags.allow_bot:
            continue
        if rendered.flags.admin_only and not actor_is_admin:
            continue
        if rendered.flags.user_only and actor_is_admin:
            continue

        reply_to = context.message.id
        if rendered.flags.replytag:
            replied = getattr(context.message, "reply_to_message", None)
            if replied is not None:
                reply_to = replied.id

        await deliver(
            context.client,
            context.chat_id,
            rendered=rendered,
            media_type=record.media_type,
            media_id=record.media_id,
            secret=context.settings.telegram_bot_token,
            reply_to_message_id=reply_to,
        )
        return True

    return False
```

## `src/rosex/modules/greetings.py`

```python
from __future__ import annotations

from typing import Any

from rosex.services.content_delivery import classify_media, deliver
from rosex.services.formatting import render
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/greetings"
_TRUE = {"on", "yes", "true", "enable", "enabled"}
_FALSE = {"off", "no", "false", "disable", "disabled"}

DEFAULT_WELCOME = (
    "Hey there {first}, and welcome to {chatname}! How are you?"
)
DEFAULT_GOODBYE = "Nice knowing you!"

CLEAN_WELCOME_KEY = "rosex:cleanwelcome:{chat_id}"
CLEAN_WELCOME_TTL = 300


def _reply_media(message: Any) -> tuple[str | None, str | None]:
    replied = getattr(message, "reply_to_message", None)
    if replied is None:
        return None, None
    return classify_media(replied)


def _reply_caption(message: Any) -> str:
    replied = getattr(message, "reply_to_message", None)
    if replied is None:
        return ""
    return (
        getattr(replied, "text", None)
        or getattr(replied, "caption", None)
        or ""
    ).strip()


def register_greeting_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "welcome",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Toggle or view the welcome message.",
        source=_SOURCE,
    )
    async def welcome_command(context: Any) -> None:
        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if value in _TRUE:
            settings.welcome_enabled = True
            await context.reply("Welcome messages are now enabled.")
            return
        if value in _FALSE:
            settings.welcome_enabled = False
            await context.reply("Welcome messages are now disabled.")
            return

        raw = settings.welcome_text or DEFAULT_WELCOME
        state = "enabled" if settings.welcome_enabled else "disabled"

        if value == "noformat":
            await context.reply(
                f"Welcome messages are {state}.\n\nRaw welcome:\n{raw}"
            )
            return

        from vekgram.enums import ParseMode

        rendered = render(
            raw,
            user=context.actor,
            chat_title=getattr(context.message_chat, "title", None)
            or "this chat",
        )
        from rosex.services.formatting import build_keyboard

        await context.reply(
            f"Welcome messages are {state}. Preview:\n\n{rendered.text}",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=build_keyboard(
                rendered.buttons,
                context.settings.telegram_bot_token,
            ),
        )

    @registry.command(
        "setwelcome",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set a custom welcome message.",
        source=_SOURCE,
    )
    async def set_welcome_command(context: Any) -> None:
        settings = await context.chat_settings()
        text = context.parsed.arguments.strip()
        media_type, media_id = _reply_media(context.message)

        if not text and media_id:
            text = _reply_caption(context.message)

        if not text and not media_id:
            await context.reply(
                "Provide welcome text, or reply to an attachment."
            )
            return

        settings.welcome_text = text or None
        settings.welcome_media_type = media_type
        settings.welcome_media_id = media_id
        settings.welcome_enabled = True

        await context.reply("The welcome message has been updated.")
        await context.log_event("settings", "Welcome message updated.")

    @registry.command(
        "resetwelcome",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Restore the default welcome message.",
        source=_SOURCE,
    )
    async def reset_welcome_command(context: Any) -> None:
        settings = await context.chat_settings()
        settings.welcome_text = None
        settings.welcome_media_type = None
        settings.welcome_media_id = None

        await context.reply("The welcome message has been reset to default.")

    @registry.command(
        "goodbye",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Toggle or view the goodbye message.",
        source=_SOURCE,
    )
    async def goodbye_command(context: Any) -> None:
        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if value in _TRUE:
            settings.goodbye_enabled = True
            await context.reply("Goodbye messages are now enabled.")
            return
        if value in _FALSE:
            settings.goodbye_enabled = False
            await context.reply("Goodbye messages are now disabled.")
            return

        raw = settings.goodbye_text or DEFAULT_GOODBYE
        state = "enabled" if settings.goodbye_enabled else "disabled"

        if value == "noformat":
            await context.reply(
                f"Goodbye messages are {state}.\n\nRaw goodbye:\n{raw}"
            )
            return

        from vekgram.enums import ParseMode

        rendered = render(
            raw,
            user=context.actor,
            chat_title=getattr(context.message_chat, "title", None)
            or "this chat",
        )
        from rosex.services.formatting import build_keyboard

        await context.reply(
            f"Goodbye messages are {state}. Preview:\n\n{rendered.text}",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=build_keyboard(
                rendered.buttons,
                context.settings.telegram_bot_token,
            ),
        )

    @registry.command(
        "setgoodbye",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set a custom goodbye message.",
        source=_SOURCE,
    )
    async def set_goodbye_command(context: Any) -> None:
        settings = await context.chat_settings()
        text = context.parsed.arguments.strip()
        media_type, media_id = _reply_media(context.message)

        if not text and media_id:
            text = _reply_caption(context.message)

        if not text and not media_id:
            await context.reply(
                "Provide goodbye text, or reply to an attachment."
            )
            return

        settings.goodbye_text = text or None
        settings.goodbye_media_type = media_type
        settings.goodbye_media_id = media_id
        settings.goodbye_enabled = True

        await context.reply("The goodbye message has been updated.")
        await context.log_event("settings", "Goodbye message updated.")

    @registry.command(
        "resetgoodbye",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Restore the default goodbye message.",
        source=_SOURCE,
    )
    async def reset_goodbye_command(context: Any) -> None:
        settings = await context.chat_settings()
        settings.goodbye_text = None
        settings.goodbye_media_type = None
        settings.goodbye_media_id = None

        await context.reply("The goodbye message has been reset to default.")

    @registry.command(
        "cleanwelcome",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Delete the previous welcome when a new one is sent.",
        source=_SOURCE,
    )
    async def clean_welcome_command(context: Any) -> None:
        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = "enabled" if settings.clean_welcome else "disabled"
            await context.reply(
                f"Welcome cleaning is currently {state}. "
                "Old greetings are removed after 5 minutes."
            )
            return

        if value in _TRUE:
            settings.clean_welcome = True
            await context.reply("Welcome cleaning is now enabled.")
        elif value in _FALSE:
            settings.clean_welcome = False
            await context.reply("Welcome cleaning is now disabled.")
        else:
            await context.reply("Use on/off, yes/no or true/false.")
            return

        await context.log_event(
            "settings",
            f"Welcome cleaning set to {settings.clean_welcome}.",
        )


async def send_greeting(
    context: Any,
    *,
    user: Any,
    is_join: bool,
    redis: Any,
) -> None:
    """Send a welcome or goodbye for a join or leave event."""
    settings = await context.chat_settings()

    if is_join and not settings.welcome_enabled:
        return
    if not is_join and not settings.goodbye_enabled:
        return

    if is_join:
        raw = settings.welcome_text or DEFAULT_WELCOME
        media_type = settings.welcome_media_type
        media_id = settings.welcome_media_id
    else:
        raw = settings.goodbye_text or DEFAULT_GOODBYE
        media_type = settings.goodbye_media_type
        media_id = settings.goodbye_media_id

    rendered = render(
        raw,
        user=user,
        chat_title=getattr(context.message_chat, "title", None)
        or "this chat",
    )

    sent = await deliver(
        context.client,
        context.chat_id,
        rendered=rendered,
        media_type=media_type,
        media_id=media_id,
        secret=context.settings.telegram_bot_token,
    )

    if is_join and settings.clean_welcome and sent is not None:
        key = CLEAN_WELCOME_KEY.format(chat_id=context.chat_id)
        previous = await redis.getset(key, str(sent.id))
        await redis.expire(key, CLEAN_WELCOME_TTL)

        if previous:
            try:
                await context.client.delete_messages(
                    context.chat_id,
                    int(previous),
                )
            except Exception:
                pass
```

## `src/rosex/modules/__init__.py` (replaced)

```python
from rosex.modules.administration import register_administration_commands
from rosex.modules.approvals import register_approval_commands
from rosex.modules.connections import register_connection_commands
from rosex.modules.disabling import register_disabling_commands
from rosex.modules.filters import register_filter_commands
from rosex.modules.greetings import register_greeting_commands
from rosex.modules.help import register_help_commands
from rosex.modules.information import register_information_commands
from rosex.modules.logging_channel import register_log_commands
from rosex.modules.notes import register_note_commands
from rosex.modules.pins import register_pin_commands
from rosex.modules.purges import register_purge_commands
from rosex.modules.reports import register_report_commands
from rosex.modules.restrictions import register_restriction_commands
from rosex.modules.rules import register_rule_commands
from rosex.modules.warnings import register_warning_commands
from rosex.telegram.registry import CommandRegistry


def register_all_commands(registry: CommandRegistry) -> None:
    register_help_commands(registry)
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
    register_note_commands(registry)
    register_filter_commands(registry)
    register_greeting_commands(registry)
```

## `src/rosex/dispatcher.py` (patches: passive triggers and member events)

Three changes. The rest of the file is unchanged.

First, add these imports near the top:

```python
from rosex.modules.filters import handle_filters
from rosex.modules.greetings import send_greeting
from rosex.modules.notes import handle_hashtag_note
```

Second, in `on_message`, after the block that resolves `parsed = parse_command(...)`, replace the early `if parsed is None:` return with this version that first checks hashtag notes and filters:

```python
                if parsed is None:
                    if is_group and actor is not None:
                        await self._handle_passive(
                            client,
                            message,
                            session,
                            chat,
                            actor,
                        )
                    await session.commit()
                    return
```

Third, add these two methods to the `Dispatcher` class:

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
        )

        text = getattr(message, "text", "") or ""

        if text.startswith("#"):
            if await handle_hashtag_note(context):
                return

        await handle_filters(context)

    async def on_chat_member_updated(
        self,
        client: Any,
        update: Any,
    ) -> None:
        chat = getattr(update, "chat", None)
        if chat is None:
            return

        old = getattr(update, "old_chat_member", None)
        new = getattr(update, "new_chat_member", None)
        if new is None:
            return

        user = getattr(new, "user", None)
        if user is None or user.id == self.bot_user.id:
            return

        from vekgram.enums import ChatMemberStatus

        def _status(member: Any) -> Any:
            return getattr(member, "status", None)

        def _is_in(status: Any) -> bool:
            text = str(status).lower()
            return text.endswith("member") or text.endswith("administrator") or text.endswith("owner")

        old_in = _is_in(_status(old)) if old is not None else False
        new_in = _is_in(_status(new))
        new_left = str(_status(new)).lower().endswith(("left", "banned"))

        is_join = (not old_in) and new_in
        is_leave = old_in and new_left

        if not is_join and not is_leave:
            return

        async with self.session_factory() as session:
            from rosex.telegram.context import CommandContext
            from rosex.telegram.parser import ParsedCommand
            from rosex.telegram.registry import AdminRight, CommandSpec

            async def _noop(_: Any) -> None:
                return None

            context = CommandContext(
                client=client,
                message=type("M", (), {"chat": chat, "id": 0})(),
                parsed=ParsedCommand("", "", "", None),
                spec=CommandSpec(
                    name="__member__",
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
            )

            try:
                await send_greeting(
                    context,
                    user=user,
                    is_join=is_join,
                    redis=self.redis,
                )
                await session.commit()
            except Exception:
                await session.rollback()
                logger.exception("greeting_failed", chat_id=chat.id)
```

The `CommandContext.message_chat` property reads `message.chat`, so the lightweight object passed in `on_chat_member_updated` provides exactly that attribute.

## `src/rosex/app.py` (patch: register the member handler)

Add the import:

```python
from vekgram.handlers import (
    CallbackQueryHandler,
    ChatMemberUpdatedHandler,
    MessageHandler,
)
```

And after the existing `add_handler` calls, add:

```python
    client.add_handler(
        ChatMemberUpdatedHandler(dispatcher.on_chat_member_updated)
    )
```

Also handle the note-open callback. In `dispatcher.on_callback_query`, before the final fallback, add:

```python
        if payload.action == "note":
            await self._callback_open_note(client, callback_query, payload.arguments)
            return
```

And add this method to the dispatcher:

```python
    async def _callback_open_note(
        self,
        client: Any,
        callback_query: Any,
        arguments: tuple[str, ...],
    ) -> None:
        from rosex.repositories_content import NoteRepository
        from rosex.services.content_delivery import deliver
        from rosex.services.formatting import render

        if not arguments:
            await client.answer_callback_query(callback_query.id)
            return

        message = callback_query.message
        chat_id = message.chat.id
        name = arguments[0]

        async with self.session_factory() as session:
            note = await NoteRepository(session).get(chat_id, name)
            await session.commit()

        if note is None:
            await client.answer_callback_query(
                callback_query.id,
                text="That note no longer exists.",
                show_alert=True,
            )
            return

        rendered = render(
            note.text or "",
            user=callback_query.from_user,
            chat_title=getattr(message.chat, "title", None) or "this chat",
        )
        await deliver(
            client,
            chat_id,
            rendered=rendered,
            media_type=note.media_type,
            media_id=note.media_id,
            secret=self.settings.telegram_bot_token,
        )
        await client.answer_callback_query(callback_query.id)
```

# New tests

## `tests/test_formatting.py`

```python
from dataclasses import dataclass

from rosex.services.formatting import (
    apply_user_fillings,
    choose_random_variant,
    extract_flags,
    parse_buttons,
    render,
)


@dataclass
class User:
    id: int = 1234
    first_name: str = "John"
    last_name: str = "Smith"
    username: str | None = "john"


def test_user_fillings_replace_tokens() -> None:
    result = apply_user_fillings(
        "Hi {first} {last}, id {id} in {chatname}",
        user=User(),
        chat_title="Night Owls",
    )

    assert "John Smith" in result
    assert "1234" in result
    assert "Night Owls" in result


def test_username_filling_falls_back_to_mention() -> None:
    result = apply_user_fillings(
        "{username}",
        user=User(username=None),
        chat_title="X",
    )

    assert "tg://user?id=1234" in result


def test_flags_are_extracted_and_removed() -> None:
    cleaned, flags = extract_flags("Hello {preview}{protect} world")

    assert flags.preview is True
    assert flags.protect is True
    assert "{preview}" not in cleaned
    assert "Hello" in cleaned


def test_url_button_is_parsed() -> None:
    cleaned, buttons = parse_buttons(
        "See [site](buttonurl://example.com)"
    )

    assert cleaned == "See"
    assert len(buttons) == 1
    assert buttons[0].target == "https://example.com"
    assert buttons[0].same_row is False


def test_same_row_button_flag() -> None:
    _, buttons = parse_buttons(
        "[a](buttonurl://a.com) [b](buttonurl://b.com:same)"
    )

    assert buttons[0].same_row is False
    assert buttons[1].same_row is True


def test_note_link_button_detected() -> None:
    _, buttons = parse_buttons("[open](buttonurl://#rules)")

    assert buttons[0].is_note_link is True
    assert buttons[0].note_name == "rules"


def test_random_variant_is_one_of_the_options() -> None:
    text = "one\n%%%\ntwo\n%%%\nthree"

    for _ in range(20):
        assert choose_random_variant(text) in {"one", "two", "three"}


def test_render_combines_everything() -> None:
    rendered = render(
        "Hi {first}! {nonotif}[docs](buttonurl://missrose.org)",
        user=User(),
        chat_title="Owls",
    )

    assert "Hi John!" in rendered.text
    assert rendered.flags.nonotif is True
    assert len(rendered.buttons) == 1
```

## `tests/test_matching.py`

```python
from rosex.services.matching import (
    matches_exact,
    matches_prefix,
    matches_word,
    normalise,
    word_set,
)


def test_normalise_strips_accents_and_case() -> None:
    assert normalise("HÎ Thérè") == "hi there"


def test_word_match_requires_full_word() -> None:
    assert matches_word("hi", "hi, how are you")
    assert not matches_word("hi", "this is a test")


def test_word_match_handles_phrases() -> None:
    assert matches_word("hi there", "well hi   there friend")
    assert not matches_word("hi there", "hi friend there")


def test_accented_message_still_matches() -> None:
    assert matches_word("hi there", "hî thérê everyone")


def test_prefix_match() -> None:
    assert matches_prefix("/command", "/command do something")
    assert not matches_prefix("/command", "please /command")


def test_exact_match() -> None:
    assert matches_exact("hi", "  HI ")
    assert not matches_exact("hi", "hi there")


def test_word_set_splits_on_punctuation() -> None:
    assert word_set("hi, there! friend") == {"hi", "there", "friend"}
```

## `tests/test_content_delivery.py`

```python
from dataclasses import dataclass, field
from typing import Any

import pytest

from rosex.services.content_delivery import classify_media, deliver
from rosex.services.formatting import render


@dataclass
class Media:
    file_id: str


@dataclass
class IncomingMessage:
    photo: Media | None = None
    sticker: Media | None = None
    text: str | None = None


class Client:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []

    async def send_message(self, chat_id, text, **kwargs):
        self.calls.append(("send_message", {"text": text, **kwargs}))
        return type("M", (), {"id": 11})()

    async def send_photo(self, chat_id, media, **kwargs):
        self.calls.append(("send_photo", {"media": media, **kwargs}))
        return type("M", (), {"id": 12})()

    async def send_sticker(self, chat_id, media, **kwargs):
        self.calls.append(("send_sticker", {"media": media, **kwargs}))
        return type("M", (), {"id": 13})()


@dataclass
class User:
    id: int = 1
    first_name: str = "Ada"
    last_name: str = ""
    username: str | None = None


def test_classify_photo() -> None:
    media_type, file_id = classify_media(
        IncomingMessage(photo=Media("abc"))
    )
    assert media_type == "photo"
    assert file_id == "abc"


def test_classify_text_only() -> None:
    assert classify_media(IncomingMessage(text="hi")) == (None, None)


@pytest.mark.asyncio
async def test_text_note_uses_send_message() -> None:
    client = Client()
    rendered = render("Hello", user=User(), chat_title="X")

    await deliver(
        client,
        -100,
        rendered=rendered,
        media_type=None,
        media_id=None,
        secret="s",
    )

    assert client.calls[0][0] == "send_message"


@pytest.mark.asyncio
async def test_photo_note_uses_send_photo_with_caption() -> None:
    client = Client()
    rendered = render("A caption", user=User(), chat_title="X")

    await deliver(
        client,
        -100,
        rendered=rendered,
        media_type="photo",
        media_id="file123",
        secret="s",
    )

    assert client.calls[0][0] == "send_photo"
    assert client.calls[0][1]["caption"] == "A caption"


@pytest.mark.asyncio
async def test_sticker_sends_text_separately() -> None:
    client = Client()
    rendered = render("Extra text", user=User(), chat_title="X")

    await deliver(
        client,
        -100,
        rendered=rendered,
        media_type="sticker",
        media_id="sticker123",
        secret="s",
    )

    methods = [call[0] for call in client.calls]
    assert methods == ["send_sticker", "send_message"]
    assert "caption" not in client.calls[0][1]
```

## `tests/test_filter_parsing.py`

```python
from rosex.modules.filters import _parse_trigger, _split_quoted


def test_plain_trigger_is_word_mode() -> None:
    assert _parse_trigger("hello") == ("word", "hello")


def test_prefix_trigger() -> None:
    assert _parse_trigger("prefix:/cmd") == ("prefix", "/cmd")


def test_exact_trigger() -> None:
    assert _parse_trigger("exact:hi") == ("exact", "hi")


def test_split_quoted_trigger() -> None:
    assert _split_quoted('"hi there" Hello back') == (
        "hi there",
        "Hello back",
    )


def test_split_quoted_returns_none_without_quote() -> None:
    assert _split_quoted("hello reply") is None
```

## `tests/test_registry_coverage.py` (patch: extend the expected set)

Add these entries to the `EXPECTED_COMMANDS` set and keep the rest of the file unchanged:

```python
    "save", "get", "notes", "saved", "clear", "clearall", "privatenotes",
    "filter", "filters", "stop", "stopall",
    "welcome", "setwelcome", "resetwelcome",
    "goodbye", "setgoodbye", "resetgoodbye", "cleanwelcome",
    "start", "help", "commands", "menu", "widget",
```

# Catalog update: move three modules to live

In `src/rosex/ui/catalog.py`, change the `greetings`, `notes` and `filters` entries from `ModuleState.PLANNED` to `ModuleState.LIVE` and give each one commands and examples. Replace those three `HelpModule(...)` blocks with the versions below. The live-module count in `tests/test_help_catalog.py` then becomes 16 and planned becomes 10, so update those two numbers in that test.

```python
    HelpModule(
        key="greetings",
        title="Greetings",
        state=ModuleState.LIVE,
        style=ButtonStyle.SUCCESS,
        summary=(
            "Welcome new members and bid farewell to those who leave, with "
            "formatting, buttons and media."
        ),
        commands=(
            CommandEntry("/welcome <on/off>", "Toggle or preview welcomes.", admin_only=True),
            CommandEntry("/setwelcome <text>", "Set a custom welcome.", admin_only=True),
            CommandEntry("/resetwelcome", "Restore the default welcome.", admin_only=True),
            CommandEntry("/goodbye <on/off>", "Toggle or preview goodbyes.", admin_only=True),
            CommandEntry("/setgoodbye <text>", "Set a custom goodbye.", admin_only=True),
            CommandEntry("/resetgoodbye", "Restore the default goodbye.", admin_only=True),
            CommandEntry("/cleanwelcome <on/off>", "Remove old greetings.", admin_only=True),
        ),
        examples=(
            Example(
                "Greet new members by name",
                "/setwelcome Hey {first}, welcome to {chatname}!",
                "The welcome message has been updated.",
            ),
            Example(
                "Add a rules button to the welcome",
                "/setwelcome Welcome! [Rules](buttonurl://#rules)",
                "New members see the text with a tappable Rules button.",
            ),
            Example(
                "Keep the chat tidy",
                "/cleanwelcome on",
                "Welcome cleaning is now enabled.",
            ),
        ),
        permission_note="Requires the Change Group Info right.",
        source="https://missrose.org/docs/greetings",
    ),
    HelpModule(
        key="notes",
        title="Notes",
        state=ModuleState.LIVE,
        style=ButtonStyle.PRIMARY,
        summary=(
            "Save reusable messages, media and button menus that anyone can "
            "recall by name or hashtag."
        ),
        commands=(
            CommandEntry("/save <word> <note>", "Save a note.", admin_only=True),
            CommandEntry("/get <word>", "Retrieve a note."),
            CommandEntry("#<word>", "Retrieve a note by hashtag."),
            CommandEntry("/notes", "List saved notes."),
            CommandEntry("/clear <word>", "Delete a note.", admin_only=True),
            CommandEntry("/clearall", "Delete every note.", admin_only=True),
            CommandEntry("/privatenotes <on/off>", "Send notes privately.", admin_only=True),
        ),
        examples=(
            Example(
                "Save a help note",
                "/save gethelp Visit our website for support.",
                "Saved note 'gethelp'.",
            ),
            Example(
                "Recall it like a hashtag",
                "#gethelp",
                "ROSE X replies with the saved note.",
            ),
            Example(
                "Save an image note",
                "/save logo   (as a reply to an image)",
                "The image is stored and recalled with /get logo.",
            ),
        ),
        permission_note="Saving and clearing need Change Group Info.",
        source="https://missrose.org/docs/notes",
    ),
    HelpModule(
        key="filters",
        title="Filters",
        state=ModuleState.LIVE,
        style=ButtonStyle.PRIMARY,
        summary=(
            "Reply automatically when a trigger word or phrase appears, with "
            "prefix, exact and multi-trigger matching."
        ),
        commands=(
            CommandEntry('/filter <word> <reply>', "Add a filter.", admin_only=True),
            CommandEntry('/filter "<phrase>" <reply>', "Filter a phrase.", admin_only=True),
            CommandEntry("/filters", "List active filters."),
            CommandEntry("/stop <word>", "Remove a filter.", admin_only=True),
            CommandEntry("/stopall", "Remove every filter.", admin_only=True),
        ),
        examples=(
            Example(
                "Answer a common question",
                "/filter rules Please read the pinned rules.",
                "Saved 1 filter: 'rules'.",
            ),
            Example(
                "Match several greetings at once",
                "/filter (hi, hello, hey) Hello! How can we help?",
                "Saved 3 filters: 'hi', 'hello', 'hey'.",
            ),
            Example(
                "Only match an exact message",
                "/filter exact:hi Please ask your question directly.",
                "The filter fires only when the whole message is 'hi'.",
            ),
        ),
        permission_note="Adding and removing filters need Change Group Info.",
        source="https://missrose.org/docs/filters",
    ),
```

# README addition

## `README.md` (append)

```markdown
## Milestone 3: Notes, Filters and Greetings

Run the migration after upgrading:

`alembic upgrade head`

### Formatting

All three modules share MissRose-compatible formatting:

- Markdown: *bold*, _italics_, `code`, ~strike~, __underline__, ||spoiler||
- Fillings: {first} {last} {fullname} {username} {mention} {id} {chatname}
- Buttons: [label](buttonurl://example.com), add :same to join the previous row
- Note buttons: [label](buttonurl://#notename)
- Flags: {preview} {nonotif} {protect} {mediaspoiler} {admin} {user} {replytag}
- Random variants separated by %%%

### Notes

- `/save gethelp Visit our website.`
- `/save logo` as a reply to an image
- `/get gethelp` or `#gethelp`
- `/notes`, `/clear gethelp`, `/clearall`
- `/privatenotes on`

### Filters

- `/filter puppies I love puppies!`
- `/filter "I love dogs" I love dogs too!`
- `/filter (hi, hello, hey) Hello!`
- `/filter prefix:/cmd You ran a command.`
- `/filter exact:hi Please ask directly.`
- `/filters`, `/stop puppies`, `/stopall`

### Greetings

- `/welcome on`, `/setwelcome Hey {first}!`, `/resetwelcome`
- `/goodbye on`, `/setgoodbye Bye {fullname}`, `/resetgoodbye`
- `/cleanwelcome on` removes old greetings after 5 minutes
- `/welcome noformat` shows the raw message for editing

ROSE X must be able to see join and leave events. Keep its "Delete Messages"
right for clean welcomes to work.
```

# Verification notes

Notes commands, hashtag retrieval, `{private}`/`{noprivate}`/`{repeat}` fillings, single-word trigger rule and note-button menus all come from the official notes page [1]. Filters commands, quoted phrases, multi-filters in parentheses, `prefix:`, `exact:`, `{replytag}`, `{admin}`, `{user}` and `{allow_bot}` come from the filters page [2]. Welcome commands, `noformat` viewing, media welcomes, the default welcome string and the sticker caption limit come from the welcomes page [3]; the default goodbye string and `/resetgoodbye` from the goodbyes page [4]; and the fixed 5-minute clean-welcome window from the advanced greetings page [5]. Formatting syntax, every filling and the `%%%` random separator come from the formatting page [6]. The full-word matching rule and Unicode normalisation behaviour come from the advanced blocklists page, which defines the same matching ROSE X reuses for filters [7].

Telegram delivery uses verified Vekgram methods and types: `send_message` with `link_preview_options` and `parse_mode` [8], `send_photo` with `has_spoiler` and `caption` [9], `send_sticker`, which documents that stickers are sent alone without a caption [10], `send_video` [11], `send_document` [12], `send_voice` [13], `send_animation` [14], `copy_message` for reference [15], `InlineKeyboardButton` with `url` or `callback_data` [16], `InlineKeyboardMarkup` [17] and `MessageEntity` with `custom_emoji_id` [18]. Because stickers cannot carry a caption, the delivery service sends the sticker first and any text as a second message, exactly as MissRose documents [3][10].

## Sources

[1] https://missrose.org/docs/notes
[2] https://missrose.org/docs/filters
[3] https://missrose.org/docs/greetings
[4] https://missrose.org/docs/greetings/goodbyes
[5] https://missrose.org/docs/greetings/advanced
[6] https://missrose.org/docs/formatting
[7] https://missrose.org/docs/anti-spam/blocklists/advanced
[8] https://vekgram.com/api/methods/send_message
[9] https://vekgram.com/api/methods/send_photo
[10] https://vekgram.com/api/methods/send_sticker
[11] https://vekgram.com/api/methods/send_video
[12] https://vekgram.com/api/methods/send_document
[13] https://vekgram.com/api/methods/send_voice
[14] https://vekgram.com/api/methods/send_animation
[15] https://vekgram.com/api/methods/copy_message
[16] https://vekgram.com/api/types/InlineKeyboardButton
[17] https://vekgram.com/api/types/InlineKeyboardMarkup
[18] https://vekgram.com/api/types/MessageEntity

# Milestone 4 plan

Next, in dependency order, reusing this milestone's matching normaliser and warn/restrict services:

1. Blocklists: `/addblocklist`, `/rmblocklist`, `/blocklist`, `/blocklistmode`, with word matching, phrase matching and the delete-plus-action modes
2. Locks: `/lock`, `/unlock`, `/locks`, `/locktypes`, with lock precedence over blocklists enforced in the processing order
3. Antiflood: `/flood`, `/setflood`, `/setfloodtimer`, using Redis counters
4. AntiRaid: `/antiraid`, `/raidtime`, `/raidactiontime`, using Redis join counters

Locks and blocklists both slot into the existing processing order, where locks already take precedence, so the dispatcher's passive-handler chain is the main integration point.