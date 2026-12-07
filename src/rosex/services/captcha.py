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
from vekgram.enums import ButtonStyle, ParseMode, ChatJoinRequestQueryResult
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
    query_id: str | None = None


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
        "query_id": challenge.query_id,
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
    query_id: str | None = None,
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
        query_id=query_id,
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

    if state.get("join_request") and state.get("query_id"):
        await client.answer_chat_join_request_query(
            state["query_id"], ChatJoinRequestQueryResult.APPROVE,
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
        if state.get("join_request") and state.get("query_id"):
            await client.answer_chat_join_request_query(
                state["query_id"], ChatJoinRequestQueryResult.DECLINE,
            )
        elif state.get("join_request"):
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
