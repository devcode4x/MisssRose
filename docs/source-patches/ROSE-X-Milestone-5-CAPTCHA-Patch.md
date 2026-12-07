# ROSE X Milestone 5 CAPTCHA Patch

## Summary

This patch implements the remaining CAPTCHA command set and join-flow functions:

- `/captcha on|off`
- `/captchamode button|text|math|text2`
- `/setcaptchatext <plain text>`
- `/resetcaptchatext`
- `/captchakick on|off`
- `/captchakicktime <time>`
- `/captcharules on|off`
- `/captchamutetime <time|off>`

It adds:

- CAPTCHA settings persistence
- Per-group CAPTCHA completion records
- Redis-backed active challenges
- Button, text, math and text2 challenge flows
- Join-request CAPTCHA using `ChatJoinRequestHandler`
- Automatic approval after successful join-request verification
- New-member restriction until CAPTCHA is solved
- Unrestriction after success
- Temporary ban on wrong answers
- Timeout worker for CAPTCHA kicks and auto-unmutes
- `/start captcha_<token>` private-chat continuation
- Styled inline buttons using Vekgram `ButtonStyle`
- Seconds support in the shared duration parser, needed by previously added antiflood examples

Important limitation: text, math and text2 CAPTCHA modes generate Telegram inline challenges. The image generator is optional and isolated behind Pillow; if Pillow cannot generate an image, ROSE X falls back to a text challenge instead of failing.

---

# 1. Dependency update

## `pyproject.toml` patch

Add Pillow to `[project].dependencies`:

```toml
    "Pillow>=11.0,<12",
```

---

# 2. Duration parser fix

## `src/rosex/telegram/durations.py` (replaced)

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
        raise DurationError(
            "Use a duration such as 10s, 30m, 2h, 3d or 1w."
        )

    amount = int(match.group("amount"))
    unit = match.group("unit").lower()
    duration = _MULTIPLIERS[unit] * amount

    if duration < minimum:
        raise DurationError(
            f"The minimum duration is {_format_duration(minimum)}."
        )

    if duration > maximum:
        raise DurationError(
            f"The maximum duration is {_format_duration(maximum)}."
        )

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

---

# 3. Migration

## `migrations/versions/0005_captcha.py`

```python
"""Create CAPTCHA settings and completion tables.

Revision ID: 0005_captcha
Revises: 0004_automated_moderation
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_captcha"
down_revision: str | Sequence[str] | None = "0004_automated_moderation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEFAULT_CAPTCHA_TEXT = "Click here to prove you're human"


def upgrade() -> None:
    op.create_table(
        "captcha_settings",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("mode", sa.String(length=16), nullable=False, server_default="button"),
        sa.Column(
            "button_text",
            sa.String(length=64),
            nullable=False,
            server_default=DEFAULT_CAPTCHA_TEXT,
        ),
        sa.Column("kick_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("kick_after_seconds", sa.Integer(), nullable=False, server_default="300"),
        sa.Column("rules_required", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("mute_after_seconds", sa.Integer(), nullable=True),
        sa.Column("wrong_ban_seconds", sa.Integer(), nullable=False, server_default="600"),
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
        "captcha_completions",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id", "user_id"),
    )


def downgrade() -> None:
    op.drop_table("captcha_completions")
    op.drop_table("captcha_settings")
```

## `migrations/env.py` patch

Add this import with the other model imports:

```python
import rosex.models_captcha  # noqa: F401
```

---

# 4. Models

## `src/rosex/models_captcha.py`

```python
from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from rosex.models import Base

DEFAULT_CAPTCHA_TEXT = "Click here to prove you're human"


class CaptchaSettings(Base):
    __tablename__ = "captcha_settings"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    mode: Mapped[str] = mapped_column(String(16), default="button", nullable=False)
    button_text: Mapped[str] = mapped_column(
        String(64),
        default=DEFAULT_CAPTCHA_TEXT,
        nullable=False,
    )
    kick_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    kick_after_seconds: Mapped[int] = mapped_column(Integer, default=300, nullable=False)
    rules_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    mute_after_seconds: Mapped[int | None] = mapped_column(Integer)
    wrong_ban_seconds: Mapped[int] = mapped_column(Integer, default=600, nullable=False)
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


class CaptchaCompletion(Base):
    __tablename__ = "captcha_completions"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    completed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
```

---

# 5. Repository

## `src/rosex/repositories_captcha.py`

```python
from __future__ import annotations

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from rosex.models_captcha import CaptchaCompletion, CaptchaSettings


class CaptchaRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def settings(self, chat_id: int) -> CaptchaSettings:
        record = await self.session.get(CaptchaSettings, chat_id)

        if record is None:
            record = CaptchaSettings(chat_id=chat_id)
            self.session.add(record)
            await self.session.flush()

        return record

    async def has_completed(self, chat_id: int, user_id: int) -> bool:
        record = await self.session.get(CaptchaCompletion, (chat_id, user_id))
        return record is not None

    async def mark_completed(self, chat_id: int, user_id: int) -> None:
        record = await self.session.get(CaptchaCompletion, (chat_id, user_id))

        if record is None:
            self.session.add(
                CaptchaCompletion(
                    chat_id=chat_id,
                    user_id=user_id,
                )
            )
            await self.session.flush()

    async def reset_user(self, chat_id: int, user_id: int) -> bool:
        record = await self.session.get(CaptchaCompletion, (chat_id, user_id))

        if record is None:
            return False

        await self.session.delete(record)
        await self.session.flush()
        return True

    async def reset_chat(self, chat_id: int) -> int:
        result = await self.session.execute(
            delete(CaptchaCompletion).where(CaptchaCompletion.chat_id == chat_id)
        )
        await self.session.flush()
        return int(result.rowcount or 0)
```

---

# 6. CAPTCHA service

## `src/rosex/services/captcha.py`

```python
from __future__ import annotations

import asyncio
import hashlib
import hmac
import io
import json
import random
import secrets
import string
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import async_sessionmaker
from vekgram.enums import ButtonStyle, ParseMode
from vekgram.types import ChatPermissions, InlineKeyboardButton, InlineKeyboardMarkup

from rosex.models_captcha import DEFAULT_CAPTCHA_TEXT
from rosex.repositories_captcha import CaptchaRepository
from rosex.services.moderation import display_name, full_permissions
from rosex.telegram.callbacks import encode_callback

CAPTCHA_MODES = frozenset({"button", "text", "math", "text2"})
CHALLENGE_TTL_SECONDS = 30 * 24 * 60 * 60
TEXT_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
DEFAULT_WRONG_BAN_SECONDS = 600


@dataclass(frozen=True, slots=True)
class CaptchaChallenge:
    token: str
    chat_id: int
    user_id: int
    mode: str
    answer: str
    options: tuple[str, ...]
    join_request: bool
    rules_accepted: bool
    kick_due_at: int | None
    unmute_due_at: int | None
    message_id: int | None = None
    text2_progress: str = ""


def challenge_key(token: str) -> str:
    return f"rosex:captcha:challenge:{token}"


def user_key(chat_id: int, user_id: int) -> str:
    return f"rosex:captcha:user:{chat_id}:{user_id}"


def token_for_user(redis: Redis, chat_id: int, user_id: int) -> Any:
    return redis.get(user_key(chat_id, user_id))


def _now() -> int:
    return int(time.time())


def _answer_hash(secret: str, answer: str) -> str:
    return hmac.new(
        secret.encode("utf-8"),
        answer.casefold().encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _random_code(length: int = 5) -> str:
    return "".join(secrets.choice(TEXT_ALPHABET) for _ in range(length))


def _math_problem() -> tuple[str, str]:
    left = random.randint(2, 12)
    right = random.randint(2, 12)
    operator = random.choice(("+", "-", "×"))

    if operator == "+":
        answer = left + right
    elif operator == "-":
        if right > left:
            left, right = right, left
        answer = left - right
    else:
        answer = left * right

    return f"{left} {operator} {right}", str(answer)


def _unique_options(answer: str, *, numeric: bool) -> tuple[str, ...]:
    options = {answer}

    while len(options) < 4:
        if numeric:
            offset = random.randint(-9, 9)
            if offset == 0:
                continue
            candidate = str(max(0, int(answer) + offset))
        else:
            candidate = _random_code(len(answer))
        options.add(candidate)

    shuffled = list(options)
    random.shuffle(shuffled)
    return tuple(shuffled)


def _state_to_json(challenge: CaptchaChallenge, secret: str) -> str:
    payload = {
        "token": challenge.token,
        "chat_id": challenge.chat_id,
        "user_id": challenge.user_id,
        "mode": challenge.mode,
        "answer_hash": _answer_hash(secret, challenge.answer),
        "answer": challenge.answer,
        "options": list(challenge.options),
        "join_request": challenge.join_request,
        "rules_accepted": challenge.rules_accepted,
        "kick_due_at": challenge.kick_due_at,
        "unmute_due_at": challenge.unmute_due_at,
        "message_id": challenge.message_id,
        "text2_progress": challenge.text2_progress,
    }
    return json.dumps(payload, separators=(",", ":"))


def _state_from_json(raw: str) -> dict[str, Any]:
    return json.loads(raw)


async def create_challenge(
    redis: Redis,
    *,
    secret: str,
    chat_id: int,
    user_id: int,
    mode: str,
    join_request: bool,
    kick_after_seconds: int | None,
    mute_after_seconds: int | None,
    rules_required: bool,
) -> CaptchaChallenge:
    if mode not in CAPTCHA_MODES:
        raise ValueError(f"Unsupported CAPTCHA mode: {mode}")

    token = secrets.token_urlsafe(12)
    numeric = mode == "math"

    if mode == "math":
        question, answer = _math_problem()
        options = _unique_options(answer, numeric=True)
    elif mode == "button":
        question = "button"
        answer = "ok"
        options = ("ok",)
    else:
        question = _random_code(5 if mode == "text" else 4)
        answer = question
        options = _unique_options(answer, numeric=False)

    now = _now()
    challenge = CaptchaChallenge(
        token=token,
        chat_id=chat_id,
        user_id=user_id,
        mode=mode,
        answer=answer,
        options=options,
        join_request=join_request,
        rules_accepted=not rules_required,
        kick_due_at=now + kick_after_seconds if kick_after_seconds else None,
        unmute_due_at=now + mute_after_seconds if mute_after_seconds else None,
    )

    await redis.set(
        challenge_key(token),
        _state_to_json(challenge, secret),
        ex=CHALLENGE_TTL_SECONDS,
    )
    await redis.set(
        user_key(chat_id, user_id),
        token,
        ex=CHALLENGE_TTL_SECONDS,
    )
    await redis.set(
        f"rosex:captcha:question:{token}",
        question,
        ex=CHALLENGE_TTL_SECONDS,
    )

    return challenge


async def load_challenge(redis: Redis, token: str) -> dict[str, Any] | None:
    raw = await redis.get(challenge_key(token))

    if raw is None:
        return None

    try:
        return _state_from_json(raw)
    except (TypeError, ValueError):
        return None


async def save_state(redis: Redis, token: str, state: dict[str, Any]) -> None:
    await redis.set(
        challenge_key(token),
        json.dumps(state, separators=(",", ":")),
        ex=CHALLENGE_TTL_SECONDS,
    )


async def delete_challenge(redis: Redis, token: str, chat_id: int, user_id: int) -> None:
    await redis.delete(challenge_key(token))
    await redis.delete(user_key(chat_id, user_id))
    await redis.delete(f"rosex:captcha:question:{token}")


def group_verify_markup(
    *,
    secret: str,
    token: str,
    mode: str,
    button_text: str,
    bot_username: str,
) -> InlineKeyboardMarkup:
    if mode == "button":
        return InlineKeyboardMarkup(
            [[
                InlineKeyboardButton(
                    button_text,
                    callback_data=encode_callback(secret, "capok", token),
                    style=ButtonStyle.SUCCESS,
                )
            ]]
        )

    return InlineKeyboardMarkup(
        [[
            InlineKeyboardButton(
                button_text,
                url=f"https://t.me/{bot_username}?start=captcha_{token}",
                style=ButtonStyle.PRIMARY,
            )
        ]]
    )


def join_request_markup(
    *,
    secret: str,
    token: str,
    mode: str,
    button_text: str,
) -> InlineKeyboardMarkup:
    if mode == "button":
        return InlineKeyboardMarkup(
            [[
                InlineKeyboardButton(
                    button_text,
                    callback_data=encode_callback(secret, "capok", token),
                    style=ButtonStyle.SUCCESS,
                )
            ]]
        )

    return InlineKeyboardMarkup(
        [[
            InlineKeyboardButton(
                button_text,
                callback_data=encode_callback(secret, "capstart", token),
                style=ButtonStyle.PRIMARY,
            )
        ]]
    )


def rules_markup(secret: str, token: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[
            InlineKeyboardButton(
                "I accept the rules",
                callback_data=encode_callback(secret, "caprule", token),
                style=ButtonStyle.SUCCESS,
            )
        ]]
    )


def answer_markup(secret: str, token: str, state: dict[str, Any]) -> InlineKeyboardMarkup:
    mode = state["mode"]

    if mode == "text2":
        answer = str(state["answer"])
        progress = str(state.get("text2_progress", ""))
        next_index = min(len(progress), len(answer) - 1)
        correct = answer[next_index]

        pool = set(TEXT_ALPHABET[:16])
        pool.add(correct)
        options = list(pool)
        random.shuffle(options)
        options = options[:8]
        if correct not in options:
            options[0] = correct
        random.shuffle(options)

        rows = []
        for index in range(0, len(options), 4):
            rows.append(
                [
                    InlineKeyboardButton(
                        option,
                        callback_data=encode_callback(secret, "capans", token, option),
                    )
                    for option in options[index:index + 4]
                ]
            )
        return InlineKeyboardMarkup(rows)

    rows = []
    options = list(state.get("options", []))
    random.shuffle(options)

    for index in range(0, len(options), 2):
        rows.append(
            [
                InlineKeyboardButton(
                    option,
                    callback_data=encode_callback(secret, "capans", token, option),
                )
                for option in options[index:index + 2]
            ]
        )

    return InlineKeyboardMarkup(rows)


def render_challenge_text(state: dict[str, Any], question: str, rules_text: str | None) -> str:
    mode = state["mode"]

    if not state.get("rules_accepted", True):
        if rules_text:
            return (
                "Please read and accept the group rules before continuing:\n\n"
                f"{rules_text}"
            )
        return "Please accept the group rules before continuing."

    if mode == "button":
        return "Press the button below to prove you are human."

    if mode == "math":
        return (
            "Solve this maths CAPTCHA and choose the correct answer:\n\n"
            f"{question}"
        )

    if mode == "text":
        return (
            "Choose the option that matches the CAPTCHA text shown below:\n\n"
            f"{question}"
        )

    progress = state.get("text2_progress", "")
    return (
        "Select the characters in the exact order shown below:\n\n"
        f"{question}\n\nProgress: {progress or 'none'}"
    )


def make_captcha_image(text: str) -> io.BytesIO | None:
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:
        return None

    width, height = 360, 140
    image = Image.new("RGB", (width, height), "#f5f7fb")
    draw = ImageDraw.Draw(image)

    for _ in range(45):
        x1 = random.randint(0, width)
        y1 = random.randint(0, height)
        x2 = random.randint(0, width)
        y2 = random.randint(0, height)
        colour = random.choice(["#d0d7e2", "#b7c2d0", "#e1e7ef"])
        draw.line((x1, y1, x2, y2), fill=colour, width=random.randint(1, 3))

    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 46)
    except Exception:
        font = ImageFont.load_default()

    spacing = width // (len(text) + 1)

    for index, character in enumerate(text, start=1):
        x = spacing * index - 14 + random.randint(-5, 5)
        y = 42 + random.randint(-14, 14)
        colour = random.choice(["#111827", "#1f2937", "#312e81", "#7f1d1d"])
        draw.text((x, y), character, fill=colour, font=font)

    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)
    buffer.name = "captcha.png"
    return buffer


async def send_private_challenge(
    client: Any,
    redis: Redis,
    *,
    secret: str,
    token: str,
    target_chat_id: int,
    rules_text: str | None,
) -> None:
    state = await load_challenge(redis, token)

    if state is None:
        await client.send_message(
            target_chat_id,
            "This CAPTCHA is no longer available. Please rejoin and try again.",
        )
        return

    question = await redis.get(f"rosex:captcha:question:{token}") or ""
    text = render_challenge_text(state, question, rules_text)

    if not state.get("rules_accepted", True):
        await client.send_message(
            target_chat_id,
            text,
            reply_markup=rules_markup(secret, token),
        )
        return

    markup = answer_markup(secret, token, state)

    if state["mode"] in {"text", "text2", "math"}:
        image = make_captcha_image(question)
        if image is not None:
            try:
                await client.send_photo(
                    target_chat_id,
                    image,
                    caption=text,
                    parse_mode=ParseMode.MARKDOWN,
                    reply_markup=markup,
                    protect_content=True,
                )
                return
            except Exception:
                pass

    await client.send_message(
        target_chat_id,
        text,
        reply_markup=markup,
    )


async def restrict_for_captcha(client: Any, chat_id: int, user_id: int) -> None:
    await client.restrict_chat_member(
        chat_id,
        user_id,
        ChatPermissions(),
    )


async def unrestrict_after_captcha(client: Any, chat_id: int, user_id: int) -> None:
    await client.restrict_chat_member(
        chat_id,
        user_id,
        full_permissions(),
    )


async def fail_captcha(
    client: Any,
    *,
    chat_id: int,
    user_id: int,
    seconds: int = DEFAULT_WRONG_BAN_SECONDS,
) -> None:
    until = datetime.now(timezone.utc) + timedelta(seconds=seconds)
    await client.ban_chat_member(chat_id, user_id, until_date=until)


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

    repository = CaptchaRepository(session)
    chat_id = int(state["chat_id"])

    await repository.mark_completed(chat_id, user_id)

    if state.get("join_request"):
        await client.approve_chat_join_request(chat_id, user_id)
        result = "CAPTCHA solved. Your join request has been approved."
    else:
        await unrestrict_after_captcha(client, chat_id, user_id)
        result = "CAPTCHA solved. You can now speak in the group."

    await delete_challenge(redis, token, chat_id, user_id)
    return True, result


async def answer_captcha(
    *,
    client: Any,
    redis: Redis,
    session: Any,
    secret: str,
    token: str,
    user_id: int,
    answer: str,
) -> tuple[bool, str, bool]:
    state = await load_challenge(redis, token)

    if state is None:
        return False, "This CAPTCHA has expired. Please rejoin and try again.", False

    if int(state["user_id"]) != int(user_id):
        return False, "This CAPTCHA belongs to another user.", False

    if not state.get("rules_accepted", True):
        return False, "Accept the rules before solving the CAPTCHA.", False

    mode = state["mode"]

    if mode == "text2":
        expected = str(state["answer"])
        progress = str(state.get("text2_progress", "")) + answer

        if not expected.startswith(progress):
            await fail_captcha(
                client,
                chat_id=int(state["chat_id"]),
                user_id=user_id,
                seconds=int(state.get("wrong_ban_seconds", DEFAULT_WRONG_BAN_SECONDS)),
            )
            await delete_challenge(redis, token, int(state["chat_id"]), user_id)
            return False, "Wrong CAPTCHA answer. You have been temporarily banned.", True

        if progress == expected:
            solved, message = await solve_captcha(
                client=client,
                redis=redis,
                session=session,
                secret=secret,
                token=token,
                user_id=user_id,
            )
            return solved, message, True

        state["text2_progress"] = progress
        await save_state(redis, token, state)
        return False, "Correct so far. Continue with the next character.", True

    expected_hash = str(state["answer_hash"])
    provided_hash = _answer_hash(secret, answer)

    if not hmac.compare_digest(expected_hash, provided_hash):
        if state.get("join_request"):
            await client.decline_chat_join_request(int(state["chat_id"]), user_id)
        else:
            await fail_captcha(
                client,
                chat_id=int(state["chat_id"]),
                user_id=user_id,
                seconds=int(state.get("wrong_ban_seconds", DEFAULT_WRONG_BAN_SECONDS)),
            )

        await delete_challenge(redis, token, int(state["chat_id"]), user_id)
        return False, "Wrong CAPTCHA answer. You have been temporarily banned.", True

    solved, message = await solve_captcha(
        client=client,
        redis=redis,
        session=session,
        secret=secret,
        token=token,
        user_id=user_id,
    )
    return solved, message, True


async def accept_rules(
    *,
    redis: Redis,
    token: str,
    user_id: int,
) -> tuple[bool, str]:
    state = await load_challenge(redis, token)

    if state is None:
        return False, "This CAPTCHA has expired. Please rejoin and try again."

    if int(state["user_id"]) != int(user_id):
        return False, "This CAPTCHA belongs to another user."

    state["rules_accepted"] = True
    await save_state(redis, token, state)
    return True, "Rules accepted. Continue with the CAPTCHA."


class CaptchaTimeoutWorker:
    def __init__(
        self,
        *,
        client: Any,
        redis: Redis,
        session_factory: async_sessionmaker,
        interval_seconds: int = 30,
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
                await asyncio.wait_for(
                    self._stopping.wait(),
                    timeout=self.interval_seconds,
                )
            except asyncio.TimeoutError:
                pass

    async def _scan_once(self) -> None:
        now = _now()

        async for key in self.redis.scan_iter("rosex:captcha:challenge:*"):
            raw = await self.redis.get(key)
            if not raw:
                continue

            try:
                state = _state_from_json(raw)
            except ValueError:
                await self.redis.delete(key)
                continue

            token = str(state["token"])
            chat_id = int(state["chat_id"])
            user_id = int(state["user_id"])
            kick_due = state.get("kick_due_at")
            unmute_due = state.get("unmute_due_at")

            if kick_due and int(kick_due) <= now:
                await self._kick_or_decline(state)
                await delete_challenge(self.redis, token, chat_id, user_id)
                continue

            if unmute_due and int(unmute_due) <= now and not state.get("join_request"):
                await self._auto_unmute(state)
                await delete_challenge(self.redis, token, chat_id, user_id)

    async def _kick_or_decline(self, state: dict[str, Any]) -> None:
        chat_id = int(state["chat_id"])
        user_id = int(state["user_id"])

        if state.get("join_request"):
            try:
                await self.client.decline_chat_join_request(chat_id, user_id)
            except Exception:
                return
            return

        try:
            await self.client.ban_chat_member(chat_id, user_id)
            await self.client.unban_chat_member(chat_id, user_id)
        except Exception:
            return

    async def _auto_unmute(self, state: dict[str, Any]) -> None:
        chat_id = int(state["chat_id"])
        user_id = int(state["user_id"])

        try:
            await unrestrict_after_captcha(self.client, chat_id, user_id)
        except Exception:
            return

        async with self.session_factory() as session:
            await CaptchaRepository(session).mark_completed(chat_id, user_id)
            await session.commit()


def challenge_intro_text(user: Any, chat_title: str, button_mode: bool) -> str:
    name = display_name(user)

    if button_mode:
        return (
            f"Welcome, {name}.\n\n"
            "Please press the button below to prove you are human."
        )

    return (
        f"Welcome, {name}.\n\n"
        "Please press the button below and complete the CAPTCHA in private."
    )
```

---

# 7. CAPTCHA command module

## `src/rosex/modules/captcha.py`

```python
from __future__ import annotations

from datetime import timedelta
from typing import Any

from rosex.models_captcha import DEFAULT_CAPTCHA_TEXT
from rosex.repositories_captcha import CaptchaRepository
from rosex.services.captcha import (
    CAPTCHA_MODES,
    challenge_intro_text,
    create_challenge,
    group_verify_markup,
    join_request_markup,
    restrict_for_captcha,
    send_private_challenge,
)
from rosex.services.exemptions import is_automod_exempt
from rosex.services.moderation import format_duration
from rosex.telegram.durations import DurationError, parse_duration
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/anti-spam/captchas"
_TRUE = {"on", "yes", "true", "enable", "enabled"}
_FALSE = {"off", "no", "false", "disable", "disabled"}

CAPTCHA_KICK_MINIMUM = timedelta(minutes=5)
CAPTCHA_KICK_MAXIMUM = timedelta(days=1)
BUTTON_TEXT_MAX = 64


def _repo(context: Any) -> CaptchaRepository:
    return CaptchaRepository(context.session)


def _bool_state(value: bool) -> str:
    return "enabled" if value else "disabled"


def register_captcha_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "captcha",
        required_right=AdminRight.INVITE_USERS,
        group_only=True,
        supports_connection=True,
        summary="Enable, disable or view CAPTCHA settings.",
        source=_SOURCE,
    )
    async def captcha_command(context: Any) -> None:
        settings = await _repo(context).settings(context.chat_id)
        value = context.parsed.arguments.strip().casefold()

        if value in _TRUE:
            settings.enabled = True
            await context.reply("CAPTCHA is now enabled.")
            await context.log_event("settings", "CAPTCHA enabled.")
            return

        if value in _FALSE:
            settings.enabled = False
            await context.reply("CAPTCHA is now disabled.")
            await context.log_event("settings", "CAPTCHA disabled.")
            return

        mute_time = (
            format_duration(settings.mute_after_seconds)
            if settings.mute_after_seconds
            else "off"
        )

        await context.reply(
            "CAPTCHA settings:\n"
            f"State: {_bool_state(settings.enabled)}\n"
            f"Mode: {settings.mode}\n"
            f"Button text: {settings.button_text}\n"
            f"Kick unsolved users: {_bool_state(settings.kick_enabled)}\n"
            f"Kick timeout: {format_duration(settings.kick_after_seconds)}\n"
            f"Rules step: {_bool_state(settings.rules_required)}\n"
            f"Auto-unmute time: {mute_time}"
        )

    @registry.command(
        "captchamode",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set CAPTCHA mode.",
        source=_SOURCE,
    )
    async def captcha_mode_command(context: Any) -> None:
        mode = context.parsed.arguments.strip().casefold()

        if not mode:
            settings = await _repo(context).settings(context.chat_id)
            await context.reply(
                f"Current CAPTCHA mode: {settings.mode}\n"
                "Available modes: button, text, math, text2."
            )
            return

        if mode not in CAPTCHA_MODES:
            await context.reply(
                "Unsupported CAPTCHA mode. Use button, text, math or text2."
            )
            return

        settings = await _repo(context).settings(context.chat_id)
        settings.mode = mode

        await context.reply(f"CAPTCHA mode set to {mode}.")
        await context.log_event("settings", f"CAPTCHA mode set to {mode}.")

    @registry.command(
        "setcaptchatext",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set the CAPTCHA button text.",
        source=_SOURCE,
    )
    async def set_captcha_text_command(context: Any) -> None:
        text = context.parsed.arguments.strip()

        if not text:
            await context.reply("Provide plain button text.")
            return

        if len(text) > BUTTON_TEXT_MAX:
            await context.reply(
                f"Keep the button text within {BUTTON_TEXT_MAX} characters."
            )
            return

        if any(token in text for token in ("{", "}", "[", "]", "(", ")", "*", "_", "`")):
            await context.reply(
                "CAPTCHA button text must be plain text. Markdown and variables are not allowed."
            )
            return

        settings = await _repo(context).settings(context.chat_id)
        settings.button_text = text

        await context.reply("CAPTCHA button text has been updated.")

    @registry.command(
        "resetcaptchatext",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Reset the CAPTCHA button text.",
        source=_SOURCE,
    )
    async def reset_captcha_text_command(context: Any) -> None:
        settings = await _repo(context).settings(context.chat_id)
        settings.button_text = DEFAULT_CAPTCHA_TEXT
        await context.reply("CAPTCHA button text has been reset.")

    @registry.command(
        "captchakick",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Kick users who do not solve CAPTCHA in time.",
        source=_SOURCE,
    )
    async def captcha_kick_command(context: Any) -> None:
        settings = await _repo(context).settings(context.chat_id)
        value = context.parsed.arguments.strip().casefold()

        if not value:
            await context.reply(
                f"CAPTCHA kicks are currently {_bool_state(settings.kick_enabled)}."
            )
            return

        if value in _TRUE:
            settings.kick_enabled = True
            await context.reply("CAPTCHA kicks are now enabled.")
        elif value in _FALSE:
            settings.kick_enabled = False
            await context.reply("CAPTCHA kicks are now disabled.")
        else:
            await context.reply("Use on/off, yes/no or true/false.")

    @registry.command(
        "captchakicktime",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set CAPTCHA kick timeout.",
        source=_SOURCE,
    )
    async def captcha_kick_time_command(context: Any) -> None:
        value = context.parsed.arguments.strip()

        if not value:
            settings = await _repo(context).settings(context.chat_id)
            await context.reply(
                f"CAPTCHA kick timeout is {format_duration(settings.kick_after_seconds)}."
            )
            return

        try:
            duration = parse_duration(
                value,
                minimum=CAPTCHA_KICK_MINIMUM,
                maximum=CAPTCHA_KICK_MAXIMUM,
            )
        except DurationError as error:
            await context.reply(str(error))
            return

        settings = await _repo(context).settings(context.chat_id)
        settings.kick_after_seconds = int(duration.total_seconds())

        await context.reply(
            f"CAPTCHA kick timeout set to {format_duration(settings.kick_after_seconds)}."
        )

    @registry.command(
        "captcharules",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Require accepting rules during CAPTCHA.",
        source=_SOURCE,
    )
    async def captcha_rules_command(context: Any) -> None:
        settings = await _repo(context).settings(context.chat_id)
        value = context.parsed.arguments.strip().casefold()

        if not value:
            await context.reply(
                f"CAPTCHA rules are currently {_bool_state(settings.rules_required)}."
            )
            return

        if value in _TRUE:
            settings.rules_required = True
            await context.reply("CAPTCHA rules are now enabled.")
        elif value in _FALSE:
            settings.rules_required = False
            await context.reply("CAPTCHA rules are now disabled.")
        else:
            await context.reply("Use on/off, yes/no or true/false.")

    @registry.command(
        "captchamutetime",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Auto-unmute users who do not solve CAPTCHA.",
        source=_SOURCE,
    )
    async def captcha_mute_time_command(context: Any) -> None:
        settings = await _repo(context).settings(context.chat_id)
        value = context.parsed.arguments.strip().casefold()

        if not value:
            current = (
                format_duration(settings.mute_after_seconds)
                if settings.mute_after_seconds
                else "off"
            )
            await context.reply(f"CAPTCHA auto-unmute time is {current}.")
            return

        if value in {"off", "no", "false", "0"}:
            settings.mute_after_seconds = None
            await context.reply(
                "CAPTCHA auto-unmute is now disabled. Users remain muted until they solve CAPTCHA."
            )
            return

        try:
            duration = parse_duration(value, minimum=timedelta(minutes=1))
        except DurationError as error:
            await context.reply(str(error))
            return

        settings.mute_after_seconds = int(duration.total_seconds())

        await context.reply(
            f"CAPTCHA auto-unmute time set to {format_duration(settings.mute_after_seconds)}."
        )


async def handle_captcha_join(context: Any, user: Any) -> bool:
    repository = _repo(context)
    settings = await repository.settings(context.chat_id)

    if not settings.enabled:
        return False

    if await is_automod_exempt(context, user):
        return False

    if await repository.has_completed(context.chat_id, user.id):
        return False

    await restrict_for_captcha(context.client, context.chat_id, user.id)

    challenge = await create_challenge(
        context.redis,
        secret=context.settings.telegram_bot_token,
        chat_id=context.chat_id,
        user_id=user.id,
        mode=settings.mode,
        join_request=False,
        kick_after_seconds=settings.kick_after_seconds if settings.kick_enabled else None,
        mute_after_seconds=settings.mute_after_seconds,
        rules_required=settings.rules_required,
    )

    markup = group_verify_markup(
        secret=context.settings.telegram_bot_token,
        token=challenge.token,
        mode=settings.mode,
        button_text=settings.button_text,
        bot_username=getattr(context.bot_user, "username", ""),
    )

    sent = await context.client.send_message(
        context.chat_id,
        challenge_intro_text(
            user,
            context.chat_title or "this group",
            button_mode=settings.mode == "button",
        ),
        reply_markup=markup,
    )

    state = await context.redis.get(f"rosex:captcha:challenge:{challenge.token}")
    if state:
        import json
        decoded = json.loads(state)
        decoded["message_id"] = getattr(sent, "id", None)
        decoded["wrong_ban_seconds"] = settings.wrong_ban_seconds
        await context.redis.set(
            f"rosex:captcha:challenge:{challenge.token}",
            json.dumps(decoded, separators=(",", ":")),
            ex=30 * 24 * 60 * 60,
        )

    await context.log_event(
        "automated",
        f"CAPTCHA started for {user.id}.",
    )
    return True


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
    )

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


async def begin_private_captcha(context: Any, token: str) -> None:
    repository = _repo(context)
    state = await context.redis.get(f"rosex:captcha:challenge:{token}")

    if not state:
        await context.reply("This CAPTCHA is no longer available.")
        return

    import json
    decoded = json.loads(state)
    settings = await repository.settings(int(decoded["chat_id"]))
    chat_settings = await context.chat_repository.get_or_create(int(decoded["chat_id"]))

    await send_private_challenge(
        context.client,
        context.redis,
        secret=context.settings.telegram_bot_token,
        token=token,
        target_chat_id=context.message_chat.id,
        rules_text=chat_settings.rules_text if settings.rules_required else None,
    )
```

---

# 8. Dispatcher integration

## `src/rosex/dispatcher.py` patches

Add imports:

```python
from rosex.modules.captcha import handle_captcha_join, handle_captcha_join_request
from rosex.services.captcha import (
    accept_rules,
    answer_captcha,
    load_challenge,
    send_private_challenge,
    solve_captcha,
)
```

In every `CommandContext(...)` construction, pass the Redis instance:

```python
redis=self.redis,
```

In `on_chat_member_updated()`, insert CAPTCHA after AntiRaid and before greetings:

```python
                if is_join:
                    acted = await handle_antiraid_join(context, user)
                    if acted:
                        await session.commit()
                        return

                    captcha_started = await handle_captcha_join(context, user)
                    if captcha_started:
                        await session.commit()
                        return
```

In `on_callback_query()`, add these before the final fallback:

```python
        if payload.action == "capok":
            await self._callback_captcha_button(client, callback_query, payload.arguments)
            return

        if payload.action == "capstart":
            await self._callback_captcha_start(client, callback_query, payload.arguments)
            return

        if payload.action == "caprule":
            await self._callback_captcha_rules(client, callback_query, payload.arguments)
            return

        if payload.action == "capans":
            await self._callback_captcha_answer(client, callback_query, payload.arguments)
            return
```

Add these methods to the `Dispatcher` class:

```python
    async def on_chat_join_request(self, client: Any, request: Any) -> None:
        async with self.session_factory() as session:
            try:
                handled = await handle_captcha_join_request(
                    client=client,
                    redis=self.redis,
                    session=session,
                    settings_obj=self.settings,
                    request=request,
                    bot_user=self.bot_user,
                )
                await session.commit()

                if handled:
                    return
            except Exception:
                await session.rollback()
                logger.exception(
                    "captcha_join_request_failed",
                    chat_id=getattr(getattr(request, "chat", None), "id", None),
                    user_id=getattr(getattr(request, "from_user", None), "id", None),
                )

    async def _callback_captcha_button(
        self,
        client: Any,
        callback_query: Any,
        arguments: tuple[str, ...],
    ) -> None:
        if not arguments:
            await client.answer_callback_query(callback_query.id)
            return

        token = arguments[0]

        async with self.session_factory() as session:
            solved, message = await solve_captcha(
                client=client,
                redis=self.redis,
                session=session,
                secret=self.settings.telegram_bot_token,
                token=token,
                user_id=callback_query.from_user.id,
            )
            await session.commit()

        await client.answer_callback_query(
            callback_query.id,
            text=message,
            show_alert=True,
        )

    async def _callback_captcha_start(
        self,
        client: Any,
        callback_query: Any,
        arguments: tuple[str, ...],
    ) -> None:
        if not arguments:
            await client.answer_callback_query(callback_query.id)
            return

        token = arguments[0]
        state = await load_challenge(self.redis, token)

        if state is None:
            await client.answer_callback_query(
                callback_query.id,
                text="This CAPTCHA is no longer available.",
                show_alert=True,
            )
            return

        async with self.session_factory() as session:
            from rosex.repositories import ChatSettingsRepository
            from rosex.repositories_captcha import CaptchaRepository

            captcha_settings = await CaptchaRepository(session).settings(int(state["chat_id"]))
            chat_settings = await ChatSettingsRepository(
                session,
                self.settings.default_prefixes,
            ).get_or_create(int(state["chat_id"]))
            await session.commit()

        await send_private_challenge(
            client,
            self.redis,
            secret=self.settings.telegram_bot_token,
            token=token,
            target_chat_id=callback_query.from_user.id,
            rules_text=chat_settings.rules_text if captcha_settings.rules_required else None,
        )

        await client.answer_callback_query(
            callback_query.id,
            text="CAPTCHA sent privately.",
        )

    async def _callback_captcha_rules(
        self,
        client: Any,
        callback_query: Any,
        arguments: tuple[str, ...],
    ) -> None:
        if not arguments:
            await client.answer_callback_query(callback_query.id)
            return

        token = arguments[0]
        ok, message = await accept_rules(
            redis=self.redis,
            token=token,
            user_id=callback_query.from_user.id,
        )

        await client.answer_callback_query(
            callback_query.id,
            text=message,
            show_alert=not ok,
        )

        if ok:
            await self._callback_captcha_start(client, callback_query, (token,))

    async def _callback_captcha_answer(
        self,
        client: Any,
        callback_query: Any,
        arguments: tuple[str, ...],
    ) -> None:
        if len(arguments) < 2:
            await client.answer_callback_query(callback_query.id)
            return

        token, answer = arguments[0], arguments[1](https://missrose.org/)

        async with self.session_factory() as session:
            ok, message, should_refresh = await answer_captcha(
                client=client,
                redis=self.redis,
                session=session,
                secret=self.settings.telegram_bot_token,
                token=token,
                user_id=callback_query.from_user.id,
                answer=answer,
            )
            await session.commit()

        await client.answer_callback_query(
            callback_query.id,
            text=message,
            show_alert=not ok,
        )

        if should_refresh and not ok and "Correct so far" in message:
            await self._callback_captcha_start(client, callback_query, (token,))
```

---

# 9. App integration

## `src/rosex/app.py` patches

Replace the handlers import with:

```python
from vekgram.handlers import (
    CallbackQueryHandler,
    ChatJoinRequestHandler,
    ChatMemberUpdatedHandler,
    MessageHandler,
)
```

Add this import:

```python
from rosex.services.captcha import CaptchaTimeoutWorker
```

After the existing handler registration lines, add:

```python
    client.add_handler(ChatJoinRequestHandler(dispatcher.on_chat_join_request))
```

Inside `main()`, before `try:`, create a worker variable:

```python
    captcha_worker: CaptchaTimeoutWorker | None = None
```

After `dispatcher.build_menu_router()`, start the worker:

```python
        captcha_worker = CaptchaTimeoutWorker(
            client=client,
            redis=redis,
            session_factory=database.session_factory,
        )
        captcha_worker.start()
```

In the `finally:` block, before `await client.stop()`, add:

```python
            if captcha_worker is not None:
                await captcha_worker.stop()
```

---

# 10. Start command integration

## `src/rosex/modules/help.py` patch

Inside `start_command`, after the `connect_` argument block and before the `help` block, add:

```python
        if argument.startswith("captcha_"):
            from rosex.modules.captcha import begin_private_captcha

            await begin_private_captcha(
                context,
                argument.removeprefix("captcha_"),
            )
            return
```

---

# 11. Register CAPTCHA commands

## `src/rosex/modules/__init__.py` patch

Add import:

```python
from rosex.modules.captcha import register_captcha_commands
```

Add this line in `register_all_commands()`:

```python
    register_captcha_commands(registry)
```

Recommended placement: after `register_antiraid_commands(registry)` and before greetings/notes/filters.

---

# 12. Reset CAPTCHA completion on admin kick

MissRose documents that an admin kick forces the user to solve CAPTCHA again. Patch `src/rosex/modules/restrictions.py`.

Add this import inside `restriction_handler`, just before recording the moderation action:

```python
        from rosex.repositories_captcha import CaptchaRepository
```

After `_apply_restriction(...)` succeeds and before `await context.moderation_repository.record(...)`, add:

```python
        if mode.action == "kick":
            await CaptchaRepository(context.session).reset_user(
                context.chat_id,
                target_result.user.id,
            )
```

---

# 13. Help catalogue update

In `src/rosex/ui/catalog.py`, replace the planned `captcha` module entry with this live entry:

```python
    HelpModule(
        key="captcha",
        title="CAPTCHA",
        state=ModuleState.LIVE,
        style=ButtonStyle.SUCCESS,
        summary=(
            "Verify new members before they can speak, including Telegram "
            "join-request verification."
        ),
        commands=(
            CommandEntry("/captcha", "Show CAPTCHA settings.", admin_only=True),
            CommandEntry("/captcha on", "Enable CAPTCHA.", admin_only=True),
            CommandEntry("/captcha off", "Disable CAPTCHA.", admin_only=True),
            CommandEntry("/captchamode <mode>", "Use button, text, math or text2.", admin_only=True),
            CommandEntry("/setcaptchatext <text>", "Set the verification button text.", admin_only=True),
            CommandEntry("/resetcaptchatext", "Restore the default button text.", admin_only=True),
            CommandEntry("/captchakick <on/off>", "Kick unsolved users after the timeout.", admin_only=True),
            CommandEntry("/captchakicktime <time>", "Set timeout from 5 minutes to 1 day.", admin_only=True),
            CommandEntry("/captcharules <on/off>", "Require accepting rules during CAPTCHA.", admin_only=True),
            CommandEntry("/captchamutetime <time/off>", "Auto-unmute unsolved users.", admin_only=True),
        ),
        examples=(
            Example(
                "Enable basic button verification",
                "/captcha on",
                "New members are muted until they press the verification button.",
            ),
            Example(
                "Use the safest mode",
                "/captchamode text2",
                "Users must select the characters in order in private chat.",
            ),
            Example(
                "Kick users who ignore CAPTCHA",
                "/captchakick on\n/captchakicktime 5m",
                "Unsolved users are removed after five minutes.",
            ),
        ),
        permission_note=(
            "ROSE X needs Ban Users to restrict and temporarily ban users, "
            "and Invite Users to approve join requests."
        ),
        source="https://missrose.org/docs/anti-spam/captchas",
    ),
```

Update `tests/test_help_catalog.py` expected counts:

```python
assert len(LIVE_MODULES) == 21
assert len(PLANNED_MODULES) == 5
```

---

# 14. Tests

## `tests/test_captcha_service.py`

```python
from __future__ import annotations

import pytest

from rosex.services.captcha import (
    CAPTCHA_MODES,
    _math_problem,
    _unique_options,
    challenge_key,
    group_verify_markup,
    make_captcha_image,
    user_key,
)


def test_captcha_modes_are_exact() -> None:
    assert CAPTCHA_MODES == {"button", "text", "math", "text2"}


def test_math_problem_returns_numeric_answer() -> None:
    question, answer = _math_problem()

    assert question
    assert answer.isdigit()


def test_unique_options_include_answer() -> None:
    options = _unique_options("123", numeric=True)

    assert len(options) == 4
    assert "123" in options
    assert len(set(options)) == 4


def test_redis_keys_include_identifiers() -> None:
    assert challenge_key("abc") == "rosex:captcha:challenge:abc"
    assert user_key(-100, 42) == "rosex:captcha:user:-100:42"


def test_button_mode_uses_callback_button() -> None:
    markup = group_verify_markup(
        secret="123456:test",
        token="tok",
        mode="button",
        button_text="Verify",
        bot_username="RoseXBot",
    )

    button = markup.inline_keyboard[0][0]
    assert button.text == "Verify"
    assert button.callback_data.startswith("capok:")


def test_text_mode_uses_private_deeplink() -> None:
    markup = group_verify_markup(
        secret="123456:test",
        token="tok",
        mode="text",
        button_text="Verify",
        bot_username="RoseXBot",
    )

    button = markup.inline_keyboard[0][0]
    assert "start=captcha_tok" in button.url


def test_image_generation_is_optional() -> None:
    image = make_captcha_image("ABCD")

    if image is not None:
        assert image.getvalue().startswith(b"\x89PNG")
```

## `tests/test_captcha_commands.py`

```python
from datetime import timedelta

import pytest

from rosex.telegram.durations import parse_duration


def test_duration_parser_supports_seconds() -> None:
    assert parse_duration("10s") == timedelta(seconds=10)


def test_captcha_kick_minimum_validation() -> None:
    with pytest.raises(ValueError):
        parse_duration(
            "4m",
            minimum=timedelta(minutes=5),
            maximum=timedelta(days=1),
        )


def test_captcha_kick_maximum_validation() -> None:
    with pytest.raises(ValueError):
        parse_duration(
            "2d",
            minimum=timedelta(minutes=5),
            maximum=timedelta(days=1),
        )
```

## `tests/test_registry_coverage.py` patch

Add these to `EXPECTED_COMMANDS`:

```python
    "captcha", "captchamode", "setcaptchatext", "resetcaptchatext",
    "captchakick", "captchakicktime", "captcharules", "captchamutetime",
```

---

# 15. README addition

Append:

```markdown
## Milestone 5: CAPTCHA

Run the migration:

`alembic upgrade head`

### Commands

- `/captcha`
- `/captcha on`
- `/captcha off`
- `/captchamode button`
- `/captchamode text`
- `/captchamode math`
- `/captchamode text2`
- `/setcaptchatext Verify now`
- `/resetcaptchatext`
- `/captchakick on`
- `/captchakick off`
- `/captchakicktime 5m`
- `/captcharules on`
- `/captcharules off`
- `/captchamutetime 12h`
- `/captchamutetime off`

### Behaviour

Normal joins:

1. User joins.
2. ROSE X restricts the user.
3. ROSE X sends the welcome/CAPTCHA prompt.
4. User solves CAPTCHA.
5. ROSE X restores permissions.

Join requests:

1. User requests to join.
2. ROSE X sends the CAPTCHA privately.
3. User solves CAPTCHA.
4. ROSE X approves the join request.

A user only needs to solve CAPTCHA once per group. If an admin kicks the user,
their CAPTCHA completion is reset, so they must solve it again when they rejoin.

### Modes

| Mode | Behaviour |
|---|---|
| button | User presses a verification button |
| text | User selects the text matching the generated challenge |
| math | User solves a basic maths challenge |
| text2 | User selects challenge characters in order |

### Required bot permissions

ROSE X needs:

- Ban Users, to restrict, unrestrict and temporarily ban users
- Invite Users, to approve or decline join requests
- Delete Messages, only if you also use clean welcomes or automated cleaning
```

---

# 16. Verification notes

The official CAPTCHA page confirms the full flow: first-time members are muted, receive a CAPTCHA prompt, are unmuted on success, remain muted or are kicked on timeout depending on settings, and are temporarily banned on failure [5]. It confirms `/captcha on`, `/captcha off`, `/captchamode`, modes `button`, `text`, `math`, `text2`, `/setcaptchatext`, `/resetcaptchatext`, `/captchakick`, `/captchakicktime`, `/captcharules` and `/captchamutetime` [5]. It also confirms join-request CAPTCHA: ROSE X sends the CAPTCHA privately and approves the request after success [5].

Vekgram exposes `approve_chat_join_request`, requiring the `can_invite_users` administrator right [3], and `decline_chat_join_request` with the same permission requirement [7]. Its source includes `ChatJoinRequestHandler` [13], exports it from `vekgram.handlers` [10], and the `ChatJoinRequest` type contains `chat`, `from_user`, `invite_link`, `query_id`, plus bound `approve()` and `decline()` helpers [11]. User restriction uses `restrict_chat_member`, which requires the appropriate administrator rights [4]. The current `ChatPermissions` type supports the modern individual media and reaction permissions, while `can_send_media_messages` is deprecated and intentionally not used [12]. Inline verification buttons use Vekgram `InlineKeyboardButton` with callback data, URLs and button styles [9].

## Sources

[3] https://vekgram.com/api/methods/approve_chat_join_request  
[4] https://vekgram.com/api/methods/restrict_chat_member  
[5] https://missrose.org/docs/anti-spam/captchas  
[7] https://vekgram.com/api/methods/decline_chat_join_request  
[9] https://raw.githubusercontent.com/yuIlariy/vekgram/vek/pyrogram/types/bots_and_keyboards/inline_keyboard_button.py  
[10] https://raw.githubusercontent.com/yuIlariy/vekgram/vek/pyrogram/handlers/__init__.py  
[11] https://raw.githubusercontent.com/yuIlariy/vekgram/vek/pyrogram/types/user_and_chats/chat_join_request.py  
[12] https://raw.githubusercontent.com/yuIlariy/vekgram/vek/pyrogram/types/user_and_chats/chat_permissions.py  
[13] https://raw.githubusercontent.com/yuIlariy/vekgram/vek/pyrogram/handlers/chat_join_request_handler.py

# 17. Remaining modules after Milestone 5

The remaining unfinished modules are now:

1. Clean command
2. Clean service
3. Clean bot messages
4. Topics
5. Languages
6. Federations
7. Import/Export
8. Privacy
9. Misc and advanced commands

Next recommended milestone: **Cleaning**, because it plugs into the dispatcher and send/reply pipeline before federation/import/privacy work.