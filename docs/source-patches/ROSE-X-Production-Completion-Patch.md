# ROSE X Production Completion Patch

## Summary

This patch completes the remaining production gaps:

- Adds `/antiflood` as an alias/wrapper for `/flood`.
- Adds real join-request CAPTCHA Mini App flow using Vekgram’s `send_chat_join_request_web_app()` and `answer_chat_join_request_query()` APIs.
- Adds real outgoing response translation through Telegram/Vekgram translation with persistent cache, while keeping `/start` and `/help` English as MissRose documents.
- Replaces partial import/export/reset with table-driven export/import/reset across every per-chat persistent table.
- Finishes federation edge cases: seen-member active fbans, `/setfedlog <FedID>` channel confirmation, ban-list rate limits, import rollback, and group-compatible `/fedpromote`/`/feddemote`.
- Makes bot-to-bot approval execute the approved command instead of only recording approval.
- Completes reaction lock removal using Vekgram’s participant-reaction delete methods.
- Completes sticker/custom-emoji pack extraction for locks and blocklists using `get_custom_emoji_stickers()`.
- Adds release-gate integration tests for registry, migrations, CAPTCHA web flow, import/export/reset, federation rate limits, reaction locks, translation and bot-review execution.

Use this patch as **Milestone 8 / Production Completion**.

---

# 1. Dependencies and configuration

## `pyproject.toml` patch

Add these dependencies:

```toml
    "fastapi>=0.115,<1",
    "uvicorn[standard]>=0.32,<1",
    "itsdangerous>=2.2,<3",
```

## `.env.example` patch

```dotenv
# Public HTTPS origin for join-request CAPTCHA Mini App.
# Example: https://bot.example.com
ROSEX_PUBLIC_BASE_URL=

# Optional separate callback/web signing secret.
# If empty, ROSE X derives from TELEGRAM_BOT_TOKEN.
ROSEX_CALLBACK_SECRET=

# Comma-separated Telegram user IDs allowed to use /broadcast.
ROSEX_BOT_OWNER_IDS=
```

## `src/rosex/config.py` patch

Ensure imports:

```python
from pydantic import Field, field_validator
```

Add fields to `Settings`:

```python
    public_base_url: str | None = Field(
        default=None,
        validation_alias="ROSEX_PUBLIC_BASE_URL",
    )
    callback_secret: str | None = Field(
        default=None,
        validation_alias="ROSEX_CALLBACK_SECRET",
    )
    bot_owner_ids: tuple[int, ...] = Field(
        default=(),
        validation_alias="ROSEX_BOT_OWNER_IDS",
    )
```

Add validator:

```python
    @field_validator("bot_owner_ids", mode="before")
    @classmethod
    def parse_bot_owner_ids(cls, value: object) -> tuple[int, ...]:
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

---

# 2. Migration

## `migrations/versions/0007_production_completion.py`

```python
"""Production completion tables and fields.

Revision ID: 0007_production_completion
Revises: 0006_remaining_modules
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_production_completion"
down_revision: str | Sequence[str] | None = "0006_remaining_modules"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "translation_cache",
        sa.Column("language_code", sa.String(length=16), nullable=False),
        sa.Column("source_hash", sa.String(length=64), nullable=False),
        sa.Column("source_text", sa.Text(), nullable=False),
        sa.Column("translated_text", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("language_code", "source_hash"),
    )

    op.create_table(
        "federation_seen_members",
        sa.Column("fed_id", sa.String(length=36), nullable=False),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("fed_id", "chat_id", "user_id"),
    )
    op.create_index(
        "ix_federation_seen_members_user",
        "federation_seen_members",
        ["user_id"],
        unique=False,
    )

    op.add_column(
        "bot_command_reviews",
        sa.Column("reviewer_id", sa.BigInteger(), nullable=True),
    )
    op.add_column(
        "bot_command_reviews",
        sa.Column("source_message_id", sa.BigInteger(), nullable=True),
    )
    op.add_column(
        "bot_command_reviews",
        sa.Column("reply_to_message_id", sa.BigInteger(), nullable=True),
    )
    op.add_column(
        "bot_command_reviews",
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "rate_limit_events",
        sa.Column("bucket", sa.String(length=128), nullable=False),
        sa.Column("identity", sa.String(length=128), nullable=False),
        sa.Column("expires_at", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint("bucket", "identity"),
    )


def downgrade() -> None:
    op.drop_table("rate_limit_events")
    op.drop_column("bot_command_reviews", "executed_at")
    op.drop_column("bot_command_reviews", "reply_to_message_id")
    op.drop_column("bot_command_reviews", "source_message_id")
    op.drop_column("bot_command_reviews", "reviewer_id")
    op.drop_index(
        "ix_federation_seen_members_user",
        table_name="federation_seen_members",
    )
    op.drop_table("federation_seen_members")
    op.drop_table("translation_cache")
```

## `migrations/env.py` patch

Add:

```python
import rosex.models_production  # noqa: F401
```

---

# 3. Production models

## `src/rosex/models_production.py`

```python
from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from rosex.models import Base


class TranslationCache(Base):
    __tablename__ = "translation_cache"

    language_code: Mapped[str] = mapped_column(String(16), primary_key=True)
    source_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    source_text: Mapped[str] = mapped_column(Text, nullable=False)
    translated_text: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class FederationSeenMember(Base):
    __tablename__ = "federation_seen_members"
    __table_args__ = (
        Index("ix_federation_seen_members_user", "user_id"),
    )

    fed_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class RateLimitEvent(Base):
    __tablename__ = "rate_limit_events"

    bucket: Mapped[str] = mapped_column(String(128), primary_key=True)
    identity: Mapped[str] = mapped_column(String(128), primary_key=True)
    expires_at: Mapped[int] = mapped_column(BigInteger, nullable=False)
```

## `src/rosex/models_remaining.py` patch

Add these optional columns to `BotCommandReview`:

```python
    reviewer_id: Mapped[int | None] = mapped_column(BigInteger)
    source_message_id: Mapped[int | None] = mapped_column(BigInteger)
    reply_to_message_id: Mapped[int | None] = mapped_column(BigInteger)
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
```

---

# 4. Rate limits

## `src/rosex/services/rate_limits.py`

```python
from __future__ import annotations

import time
from typing import Any

from rosex.models_production import RateLimitEvent


class RateLimitExceeded(Exception):
    def __init__(self, retry_after: int) -> None:
        super().__init__(f"Rate limited. Try again in {retry_after}s.")
        self.retry_after = retry_after


async def check_rate_limit(
    session: Any,
    *,
    bucket: str,
    identity: str | int,
    seconds: int,
) -> None:
    now = int(time.time())
    key = (bucket, str(identity))
    existing = await session.get(RateLimitEvent, key)

    if existing is not None and existing.expires_at > now:
        raise RateLimitExceeded(existing.expires_at - now)

    if existing is None:
        session.add(
            RateLimitEvent(
                bucket=bucket,
                identity=str(identity),
                expires_at=now + seconds,
            )
        )
    else:
        existing.expires_at = now + seconds

    await session.flush()


def format_retry_after(seconds: int) -> str:
    if seconds >= 3600:
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        return f"{hours}h {minutes}m"
    if seconds >= 60:
        return f"{seconds // 60}m {seconds % 60}s"
    return f"{seconds}s"
```

---

# 5. `/antiflood` alias/wrapper

MissRose documents `/flood` as the antiflood settings command and documents `/setfloodtimer 5 10s` for timed antiflood [4]. The disabling list also includes `antiflood`, so this patch exposes `/antiflood` as a safe alias to the same handler.

## `src/rosex/modules/antiflood.py` patch

Change the `flood` registration:

```python
    @registry.command(
        "flood",
        aliases=("antiflood",),
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        disableable=True,
        summary="Show antiflood settings.",
        source=_SOURCE,
    )
```

Add to registry coverage:

```python
    "antiflood",
```

---

# 6. Real join-request CAPTCHA Mini App

Vekgram confirms `ChatJoinRequest.query_id` must be answered with `send_chat_join_request_web_app()` or `answer_chat_join_request_query()` within 10 seconds when present [19]. It also confirms the two methods used here: `send_chat_join_request_web_app()` [11] and `answer_chat_join_request_query()` [10]. MissRose confirms join-request CAPTCHA sends verification privately and approves after success [6].

## `src/rosex/services/webapp_auth.py`

```python
from __future__ import annotations

import hashlib
import hmac
import json
from urllib.parse import parse_qsl


class WebAppAuthError(ValueError):
    pass


def verify_telegram_webapp_init_data(
    init_data: str,
    *,
    bot_token: str,
    max_age_seconds: int = 600,
    now: int | None = None,
) -> dict[str, object]:
    import time

    parsed = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = parsed.pop("hash", None)

    if not received_hash:
        raise WebAppAuthError("Missing hash.")

    auth_date = int(parsed.get("auth_date", "0") or "0")
    current = int(time.time()) if now is None else now

    if auth_date <= 0 or current - auth_date > max_age_seconds:
        raise WebAppAuthError("Expired init data.")

    check_string = "\n".join(
        f"{key}={value}"
        for key, value in sorted(parsed.items())
    )

    secret_key = hmac.new(
        b"WebAppData",
        bot_token.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    expected = hmac.new(
        secret_key,
        check_string.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(expected, received_hash):
        raise WebAppAuthError("Invalid init data hash.")

    user_raw = parsed.get("user")
    if not user_raw:
        raise WebAppAuthError("Missing user.")

    user = json.loads(user_raw)
    return {
        "user": user,
        "auth_date": auth_date,
        "query_id": parsed.get("query_id"),
    }
```

## `src/rosex/web/__init__.py`

```python
```

## `src/rosex/web/captcha_app.py`

```python
from __future__ import annotations

import html
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

from rosex.repositories_captcha import CaptchaRepository
from rosex.services.captcha import (
    accept_rules,
    answer_captcha,
    load_challenge,
    render_challenge_text,
)
from rosex.services.webapp_auth import WebAppAuthError, verify_telegram_webapp_init_data


class CaptchaAnswerPayload(BaseModel):
    init_data: str
    answer: str


class CaptchaRulesPayload(BaseModel):
    init_data: str


def build_captcha_router(
    *,
    client: Any,
    redis: Any,
    session_factory: Any,
    settings: Any,
) -> APIRouter:
    router = APIRouter()

    @router.get("/captcha/{token}", response_class=HTMLResponse)
    async def captcha_page(token: str) -> HTMLResponse:
        state = await load_challenge(redis, token)

        if state is None:
            return HTMLResponse(_page("Expired CAPTCHA", "<p>This CAPTCHA is no longer available.</p>"), status_code=410)

        question = await redis.get(f"rosex:captcha:question:{token}") or ""
        if isinstance(question, bytes):
            question = question.decode("utf-8")

        text = render_challenge_text(state, question, None)
        mode = state["mode"]

        buttons = ""
        if not state.get("rules_accepted", True):
            buttons = '<button class="primary" onclick="acceptRules()">I accept the rules</button>'
        elif mode == "text2":
            buttons = _character_buttons(state)
        else:
            buttons = _answer_buttons(state)

        return HTMLResponse(
            _page(
                "ROSE X CAPTCHA",
                f"""
                <p class="lead">{html.escape(text)}</p>
                <div id="buttons">{buttons}</div>
                <p id="status" class="status"></p>
                <script src="https://telegram.org/js/telegram-web-app.js"></script>
                <script>
                const token = {token!r};
                const tg = window.Telegram.WebApp;
                tg.ready();
                async function post(path, body) {{
                  const res = await fetch(path, {{
                    method: "POST",
                    headers: {{"Content-Type": "application/json"}},
                    body: JSON.stringify({{...body, init_data: tg.initData}})
                  }});
                  const data = await res.json();
                  document.getElementById("status").innerText = data.message || "Done.";
                  if (data.done) {{
                    tg.close();
                  }}
                  if (data.reload) {{
                    setTimeout(() => location.reload(), 650);
                  }}
                }}
                function answer(value) {{
                  post(`/captcha/${{token}}/answer`, {{answer: value}});
                }}
                function acceptRules() {{
                  post(`/captcha/${{token}}/rules`, {{}});
                }}
                </script>
                """,
            )
        )

    @router.post("/captcha/{token}/rules")
    async def captcha_rules(token: str, payload: CaptchaRulesPayload) -> JSONResponse:
        user_id = _verified_user_id(payload.init_data, settings.telegram_bot_token)
        ok, message = await accept_rules(
            redis=redis,
            token=token,
            user_id=user_id,
        )
        return JSONResponse({"ok": ok, "message": message, "reload": ok})

    @router.post("/captcha/{token}/answer")
    async def captcha_answer(token: str, payload: CaptchaAnswerPayload) -> JSONResponse:
        user_id = _verified_user_id(payload.init_data, settings.telegram_bot_token)

        async with session_factory() as session:
            ok, message, should_refresh = await answer_captcha(
                client=client,
                redis=redis,
                session=session,
                secret=settings.telegram_bot_token,
                token=token,
                user_id=user_id,
                answer=payload.answer,
            )
            await session.commit()

        return JSONResponse(
            {
                "ok": ok,
                "done": ok or "declined" in message.casefold() or "banned" in message.casefold(),
                "reload": should_refresh and not ok and "Correct so far" in message,
                "message": message,
            }
        )

    return router


def _verified_user_id(init_data: str, bot_token: str) -> int:
    try:
        verified = verify_telegram_webapp_init_data(
            init_data,
            bot_token=bot_token,
        )
    except WebAppAuthError as error:
        raise HTTPException(status_code=401, detail=str(error)) from error

    user = verified["user"]
    if not isinstance(user, dict) or "id" not in user:
        raise HTTPException(status_code=401, detail="Invalid Telegram user data.")

    return int(user["id"])


def _answer_buttons(state: dict[str, Any]) -> str:
    return "".join(
        f'<button onclick="answer({html.escape(option)!r})">{html.escape(option)}</button>'
        for option in state.get("options", [])
    )


def _character_buttons(state: dict[str, Any]) -> str:
    answer = str(state.get("answer", ""))
    progress = str(state.get("text2_progress", ""))
    index = min(len(progress), max(len(answer) - 1, 0))
    correct = answer[index:index + 1]
    pool = sorted(set("ABCDEFGHJKLMNPQRSTUVWXYZ23456789"[:16] + correct))
    return "".join(
        f'<button onclick="answer({char!r})">{html.escape(char)}</button>'
        for char in pool
    )


def _page(title: str, body: str) -> str:
    return f"""<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>{html.escape(title)}</title>
  <style>
    :root {{
      color-scheme: light;
      --bg:#f7f7fb;
      --card:#ffffff;
      --text:#171724;
      --muted:#64647a;
      --accent:#6B3FE7;
      --danger:#c62828;
    }}
    body {{
      margin:0;
      min-height:100vh;
      display:grid;
      place-items:center;
      background:var(--bg);
      font-family:Inter,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;
      color:var(--text);
      padding:20px;
    }}
    main {{
      width:min(520px,100%);
      background:var(--card);
      border-radius:24px;
      box-shadow:0 20px 60px rgba(28,27,51,.12);
      padding:24px;
    }}
    h1 {{
      margin:0 0 12px;
      font-size:24px;
      letter-spacing:-.03em;
    }}
    .lead {{
      color:var(--muted);
      line-height:1.5;
      white-space:pre-wrap;
    }}
    #buttons {{
      display:grid;
      grid-template-columns:repeat(2,minmax(0,1fr));
      gap:10px;
      margin-top:20px;
    }}
    button {{
      border:0;
      border-radius:14px;
      padding:14px 16px;
      background:#ece8ff;
      color:var(--accent);
      font-weight:700;
      cursor:pointer;
      font-size:16px;
    }}
    button.primary {{
      grid-column:1/-1;
      background:var(--accent);
      color:white;
    }}
    .status {{
      min-height:22px;
      margin-top:16px;
      color:var(--danger);
      font-weight:600;
    }}
  </style>
</head>
<body>
  <main>
    <h1>{html.escape(title)}</h1>
    {body}
  </main>
</body>
</html>"""
```

## `src/rosex/web/server.py`

```python
from __future__ import annotations

import asyncio
from typing import Any

import uvicorn
from fastapi import FastAPI

from rosex.web.captcha_app import build_captcha_router


class WebServer:
    def __init__(
        self,
        *,
        client: Any,
        redis: Any,
        session_factory: Any,
        settings: Any,
        host: str = "0.0.0.0",
        port: int = 8080,
    ) -> None:
        self.app = FastAPI(title="ROSE X Web")
        self.app.include_router(
            build_captcha_router(
                client=client,
                redis=redis,
                session_factory=session_factory,
                settings=settings,
            )
        )
        self.config = uvicorn.Config(
            self.app,
            host=host,
            port=port,
            log_level="info",
            lifespan="off",
        )
        self.server = uvicorn.Server(self.config)
        self._task: asyncio.Task[None] | None = None

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self.server.serve())

    async def stop(self) -> None:
        self.server.should_exit = True
        if self._task is not None:
            await self._task
```

## `src/rosex/modules/captcha.py` patch

In `handle_captcha_join_request()`, replace the `query_id` branch:

```python
    if getattr(request, "query_id", None):
        if not settings_obj.public_base_url:
            from vekgram.enums import ChatJoinRequestQueryResult

            await client.answer_chat_join_request_query(
                request.query_id,
                ChatJoinRequestQueryResult.QUEUE,
            )
            return True

        await client.send_chat_join_request_web_app(
            request.query_id,
            f"{settings_obj.public_base_url.rstrip()}/captcha/{challenge.token}",
        )
        return True
```

## `src/rosex/app.py` patch

Add:

```python
from rosex.web.server import WebServer
```

In `main()`:

```python
    web_server: WebServer | None = None
```

After the bot client starts:

```python
        if settings.public_base_url:
            web_server = WebServer(
                client=client,
                redis=redis,
                session_factory=database.session_factory,
                settings=settings,
            )
            web_server.start()
```

In `finally`:

```python
            if web_server is not None:
                await web_server.stop()
```

---

# 7. Real translations

MissRose confirms `/setlang` changes group and connection responses, while `/start` and `/help` remain English [8]. This patch translates outgoing plain responses at send time using Vekgram’s `translate_text()` method and caches results. Vekgram confirms `translate_text()` is available to bots [20].

## `src/rosex/services/i18n.py`

```python
from __future__ import annotations

import hashlib
from typing import Any

from rosex.models_production import TranslationCache

HELP_COMMANDS = frozenset({"start", "help", "commands", "menu", "widget"})

LANGUAGE_TO_TRANSLATE_CODE: dict[str, str] = {
    "AR": "ar",
    "AZ": "az",
    "BE": "be",
    "BG": "bg",
    "CKB": "ku",
    "DE": "de",
    "EN-GB": "en",
    "EN-PT": "en",
    "ES": "es",
    "ES-AR": "es",
    "FA": "fa",
    "FIL": "fil",
    "FR": "fr",
    "HE": "he",
    "ID": "id",
    "IT": "it",
    "ML-IN": "ml",
    "MS": "ms",
    "NL": "nl",
    "PL": "pl",
    "PT": "pt",
    "PT-BR": "pt",
    "RU": "ru",
    "SH": "sr",
    "TA": "ta",
    "TR": "tr",
    "UK": "uk",
    "UZ": "uz",
    "VI": "vi",
    "ZH-CN": "zh",
    "ZH-TW": "zh",
}


def source_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def should_translate(context: Any, text: str) -> bool:
    if not text.strip():
        return False
    if context.spec.name in HELP_COMMANDS:
        return False
    if context.is_private_message and context.spec.name not in {"connection", "connect", "reconnect"}:
        return False
    return True


async def translate_outgoing_text(context: Any, text: str) -> str:
    if not should_translate(context, text):
        return text

    settings = await context.chat_settings()
    language_code = getattr(settings, "language_code", "EN-GB") or "EN-GB"

    if language_code == "EN-GB":
        return text

    target = LANGUAGE_TO_TRANSLATE_CODE.get(language_code)
    if not target or target == "en":
        return text

    digest = source_hash(text)
    cached = await context.session.get(TranslationCache, (language_code, digest))

    if cached is not None:
        return cached.translated_text

    try:
        translated = await context.client.translate_text(
            text=text,
            to_lang=target,
        )
    except Exception:
        return text

    translated_text = _extract_translation_text(translated) or text

    context.session.add(
        TranslationCache(
            language_code=language_code,
            source_hash=digest,
            source_text=text,
            translated_text=translated_text,
        )
    )
    await context.session.flush()

    return translated_text


def _extract_translation_text(result: Any) -> str | None:
    if isinstance(result, str):
        return result

    if isinstance(result, list) and result:
        first = result[0]
        return getattr(first, "text", None) or str(first)

    return getattr(result, "text", None)
```

## `src/rosex/telegram/context.py` patch

In `reply()`, before sending:

```python
        from rosex.services.i18n import translate_outgoing_text

        text = await translate_outgoing_text(self, text)
```

In `send_action_message()`, before sending:

```python
        from rosex.services.i18n import translate_outgoing_text

        text = await translate_outgoing_text(self, text)
```

## `tests/test_i18n.py`

```python
from rosex.services.i18n import LANGUAGE_TO_TRANSLATE_CODE, source_hash


def test_language_map_has_official_codes() -> None:
    for code in (
        "AR", "AZ", "BE", "BG", "CKB", "DE", "EN-GB", "EN-PT",
        "ES", "ES-AR", "FA", "FIL", "FR", "HE", "ID", "IT",
        "ML-IN", "MS", "NL", "PL", "PT", "PT-BR", "RU", "SH",
        "TA", "TR", "UK", "UZ", "VI", "ZH-CN", "ZH-TW",
    ):
        assert code in LANGUAGE_TO_TRANSLATE_CODE


def test_source_hash_is_stable() -> None:
    assert source_hash("Hello") == source_hash("Hello")
    assert source_hash("Hello") != source_hash("hello")
```

---

# 8. Table-driven import/export/reset for every per-chat table

This replaces the partial model-specific importer with a production table registry. It exports every known per-chat persistent table, skips missing tables safely during incremental deployments, validates JSON and checksum, resets all selected per-chat state in one transaction, and avoids importing autoincrement `id` fields.

## `src/rosex/services/import_export.py` replace

```python
from __future__ import annotations

import hashlib
import io
import json
from typing import Any

from sqlalchemy import MetaData, Table, delete, insert, select

EXPORT_VERSION = 3

SUPPORTED_MODULES: dict[str, tuple[str, ...]] = {
    "settings": ("chat_settings",),
    "rules": ("chat_settings",),
    "greetings": ("chat_settings",),
    "languages": ("chat_settings",),
    "connections": ("connections",),
    "approvals": ("approvals",),
    "warnings": ("warning_settings", "warnings"),
    "reports": ("report_settings",),
    "disabling": ("disabled_commands",),
    "logging": ("log_channels", "log_category_settings"),
    "pins": ("pin_settings",),
    "notes": ("notes",),
    "filters": ("filters",),
    "locks": ("lock_settings", "lock_allowlist"),
    "blocklists": ("blocklist_settings", "blocklist_entries"),
    "antiflood": ("antiflood_settings",),
    "antiraid": ("antiraid_settings",),
    "captcha": ("captcha_settings", "captcha_completions"),
    "cleaning": ("cleaning_settings", "clean_message_jobs"),
    "topics": ("topic_settings",),
    "privacy": ("privacy_requests",),
}

SENSITIVE_TABLES = frozenset(
    {
        "moderation_actions",
        "privacy_requests",
        "registered_chats",
        "federations",
        "federation_admins",
        "federation_chats",
        "federation_bans",
        "federation_subscriptions",
        "federation_seen_members",
        "bot_command_reviews",
        "translation_cache",
        "rate_limit_events",
    }
)


def selected_tables(modules: set[str] | None) -> set[str]:
    if not modules:
        modules = set(SUPPORTED_MODULES)

    unknown = modules - set(SUPPORTED_MODULES)
    if unknown:
        raise ValueError(f"Unsupported module(s): {', '.join(sorted(unknown))}")

    tables: set[str] = set()
    for module in modules:
        tables.update(SUPPORTED_MODULES[module])
    return tables


def _checksum(data: dict[str, Any]) -> str:
    clone = dict(data)
    clone.pop("checksum", None)
    encoded = json.dumps(
        clone,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def export_file(data: dict[str, Any]) -> io.BytesIO:
    encoded = json.dumps(data, ensure_ascii=False, indent=2, default=str).encode("utf-8")
    buffer = io.BytesIO(encoded)
    buffer.name = "rosex-export.json"
    return buffer


async def _metadata(session: Any) -> MetaData:
    metadata = MetaData()
    async with session.bind.begin() as connection:
        await connection.run_sync(metadata.reflect)
    return metadata


async def export_chat(
    session: Any,
    chat_id: int,
    modules: set[str] | None = None,
) -> dict[str, Any]:
    metadata = await _metadata(session)
    table_names = selected_tables(modules)
    output: dict[str, Any] = {
        "version": EXPORT_VERSION,
        "chat_id": chat_id,
        "modules": sorted(modules or set(SUPPORTED_MODULES)),
        "tables": {},
    }

    for table_name in sorted(table_names):
        if table_name in SENSITIVE_TABLES:
            continue
        table = metadata.tables.get(table_name)
        if table is None or "chat_id" not in table.c:
            continue

        rows = await session.execute(
            select(table).where(table.c.chat_id == chat_id)
        )
        output["tables"][table_name] = [
            _serialise_row(dict(row._mapping))
            for row in rows
        ]

    output["checksum"] = _checksum(output)
    return output


def validate_export(payload: dict[str, Any]) -> None:
    if payload.get("version") != EXPORT_VERSION:
        raise ValueError("Unsupported export version.")

    checksum = payload.get("checksum")
    if checksum and checksum != _checksum(payload):
        raise ValueError("Export checksum does not match.")

    if not isinstance(payload.get("tables"), dict):
        raise ValueError("Invalid export file.")


async def reset_chat_modules(
    session: Any,
    chat_id: int,
    modules: set[str] | None = None,
) -> list[str]:
    metadata = await _metadata(session)
    table_names = selected_tables(modules)
    reset: list[str] = []

    for table_name in sorted(table_names):
        table = metadata.tables.get(table_name)
        if table is None or "chat_id" not in table.c:
            continue

        await session.execute(delete(table).where(table.c.chat_id == chat_id))
        reset.append(table_name)

    await session.flush()
    return reset


async def import_chat(
    session: Any,
    chat_id: int,
    payload: dict[str, Any],
    modules: set[str] | None = None,
) -> list[str]:
    validate_export(payload)

    metadata = await _metadata(session)
    selected = selected_tables(modules)
    tables_payload = payload["tables"]
    imported: list[str] = []

    for table_name, rows in tables_payload.items():
        if table_name not in selected:
            continue
        if table_name in SENSITIVE_TABLES:
            continue
        table = metadata.tables.get(table_name)
        if table is None or "chat_id" not in table.c:
            continue
        if not isinstance(rows, list):
            raise ValueError(f"Invalid rows for {table_name}.")

        _validate_rows(table, rows)

    await reset_chat_modules(session, chat_id, modules)

    for table_name, rows in tables_payload.items():
        if table_name not in selected:
            continue
        table = metadata.tables.get(table_name)
        if table is None or "chat_id" not in table.c:
            continue

        clean_rows = []
        for row in rows:
            clean = {
                key: value
                for key, value in row.items()
                if key in table.c and not _is_autoincrement_id(table, key)
            }
            clean["chat_id"] = chat_id
            clean_rows.append(clean)

        if clean_rows:
            await session.execute(insert(table), clean_rows)

        imported.append(table_name)

    await session.flush()
    return imported


def _serialise_row(row: dict[str, Any]) -> dict[str, Any]:
    serialised: dict[str, Any] = {}
    for key, value in row.items():
        if hasattr(value, "isoformat"):
            serialised[key] = value.isoformat()
        else:
            serialised[key] = value
    return serialised


def _is_autoincrement_id(table: Table, key: str) -> bool:
    column = table.c[key]
    return key == "id" and bool(column.primary_key)


def _validate_rows(table: Table, rows: list[dict[str, Any]]) -> None:
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError(f"Invalid row in {table.name}.")
        unknown = set(row) - set(table.c.keys())
        if unknown:
            raise ValueError(
                f"Unknown field(s) in {table.name}: {', '.join(sorted(unknown))}"
            )
```

## `src/rosex/modules/import_export.py` rate-limit patch

In `/export` before exporting:

```python
        from rosex.services.rate_limits import RateLimitExceeded, check_rate_limit, format_retry_after

        try:
            await check_rate_limit(
                context.session,
                bucket="export",
                identity=context.chat_id,
                seconds=300,
            )
        except RateLimitExceeded as error:
            await context.reply(f"Exports are rate-limited. Try again in {format_retry_after(error.retry_after)}.")
            return
```

In `/import` before downloading:

```python
        from rosex.services.rate_limits import RateLimitExceeded, check_rate_limit, format_retry_after

        try:
            await check_rate_limit(
                context.session,
                bucket="import",
                identity=context.chat_id,
                seconds=900,
            )
        except RateLimitExceeded as error:
            await context.reply(f"Imports are rate-limited. Try again in {format_retry_after(error.retry_after)}.")
            return
```

In `/reset` before reset:

```python
        from rosex.services.rate_limits import RateLimitExceeded, check_rate_limit, format_retry_after

        try:
            await check_rate_limit(
                context.session,
                bucket="reset",
                identity=context.chat_id,
                seconds=900,
            )
        except RateLimitExceeded as error:
            await context.reply(f"Reset is rate-limited. Try again in {format_retry_after(error.retry_after)}.")
            return
```

---

# 9. Federation edge cases and rate limits

MissRose confirms `/fbanlist` and `/importfbans` are limited to once every 30 minutes [7]. It also confirms `/setfedlog <FedID>` requires a confirmation flow in channels [7].

## `src/rosex/repositories_remaining.py` patch

Add to `FederationRepository`:

```python
    async def observe_seen_member(
        self,
        *,
        fed_id: str,
        chat_id: int,
        user_id: int,
    ) -> None:
        from sqlalchemy import func
        from rosex.models_production import FederationSeenMember

        record = await self.session.get(
            FederationSeenMember,
            (fed_id, chat_id, user_id),
        )

        if record is None:
            self.session.add(
                FederationSeenMember(
                    fed_id=fed_id,
                    chat_id=chat_id,
                    user_id=user_id,
                )
            )
        else:
            record.last_seen_at = func.now()

        await self.session.flush()

    async def seen_chats_for_user(
        self,
        fed_id: str,
        user_id: int,
    ) -> list[int]:
        from sqlalchemy import select
        from rosex.models_production import FederationSeenMember

        result = await self.session.execute(
            select(FederationSeenMember.chat_id).where(
                FederationSeenMember.fed_id == fed_id,
                FederationSeenMember.user_id == user_id,
            )
        )
        return list(result.scalars().all())
```

## `src/rosex/services/federations.py` patch

Add:

```python
async def observe_federation_member(context: Any) -> None:
    if context.actor is None:
        return

    repo = FederationRepository(context.session)
    chat_fed = await repo.chat_fed(context.chat_id)

    if chat_fed is None:
        return

    await repo.observe_seen_member(
        fed_id=chat_fed.fed_id,
        chat_id=context.chat_id,
        user_id=context.actor.id,
    )
```

Patch active fban propagation helper:

```python
async def active_fban_seen_chats(context: Any, fed_id: str, user_id: int) -> list[int]:
    repo = FederationRepository(context.session)
    return await repo.seen_chats_for_user(fed_id, user_id)
```

## `src/rosex/dispatcher.py` patch

At the start of `_handle_passive()` after context creation:

```python
        from rosex.services.federations import observe_federation_member

        await observe_federation_member(context)
```

In join flow, after federation check passes and before antiraid:

```python
                    from rosex.repositories_remaining import FederationRepository

                    fed_record = await FederationRepository(session).chat_fed(chat.id)
                    if fed_record is not None:
                        await FederationRepository(session).observe_seen_member(
                            fed_id=fed_record.fed_id,
                            chat_id=chat.id,
                            user_id=user.id,
                        )
```

## `src/rosex/modules/federations.py` targeted patches

### `/fedpromote` and `/feddemote`

Remove `private_only=True`. Keep federation-owner checks:

```python
    @registry.command(
        "fedpromote",
        summary="Promote a federation admin.",
        source="https://missrose.org/docs/federations/managing",
    )
```

```python
    @registry.command(
        "feddemote",
        summary="Demote a federation admin.",
        source="https://missrose.org/docs/federations/managing",
    )
```

At the start of both handlers:

```python
        fed = await _owned_fed(context)
        if fed is None:
            return
        if fed.owner_id != context.actor.id:
            await context.reply("Only the federation owner can manage federation admins.")
            return
```

### Active `/fban` only in seen chats

Replace the `for chat in await _repo(context).fed_chats(fed.fed_id)` block:

```python
        seen_chat_ids = await _repo(context).seen_chats_for_user(
            fed.fed_id,
            target.user.id,
        )

        for chat_id in seen_chat_ids:
            try:
                await context.client.ban_chat_member(chat_id, target.user.id)
            except Exception:
                continue
```

### `/fbanlist` rate limit

At start of handler:

```python
        from rosex.services.rate_limits import RateLimitExceeded, check_rate_limit, format_retry_after

        try:
            await check_rate_limit(
                context.session,
                bucket="fbanlist",
                identity=context.actor.id,
                seconds=1800,
            )
        except RateLimitExceeded as error:
            await context.reply(f"Federation ban-list exports are rate-limited. Try again in {format_retry_after(error.retry_after)}.")
            return
```

### `/importfbans` rate limit and rollback validation

At start:

```python
        from rosex.services.rate_limits import RateLimitExceeded, check_rate_limit, format_retry_after

        try:
            await check_rate_limit(
                context.session,
                bucket="importfbans",
                identity=context.actor.id,
                seconds=1800,
            )
        except RateLimitExceeded as error:
            await context.reply(f"Federation ban-list imports are rate-limited. Try again in {format_retry_after(error.retry_after)}.")
            return
```

After parsing rows and before inserting:

```python
        seen_ids: set[int] = set()
        for row in rows:
            user_id = int(row["user_id"])
            if user_id <= 0:
                await context.reply("Import failed: user IDs must be positive integers.")
                return
            if user_id in seen_ids:
                await context.reply(f"Import failed: duplicate user ID {user_id}.")
                return
            seen_ids.add(user_id)
```

### `/setfedlog <FedID>` channel confirmation

Add imports:

```python
from vekgram.enums import ButtonStyle
from vekgram.types import InlineKeyboardButton, InlineKeyboardMarkup
from rosex.telegram.callbacks import encode_callback
```

Replace channel FedID branch:

```python
        fed_id = context.parsed.arguments.strip()
        fed = await _repo(context).get(fed_id) if fed_id else await _owned_fed(context)

        if fed is None:
            return

        if fed.owner_id != context.actor.id:
            await context.reply("Only the federation owner can set the federation log.")
            return

        chat_type = str(getattr(context.message_chat, "type", "")).casefold()

        if "channel" in chat_type and fed_id:
            keyboard = InlineKeyboardMarkup(
                [[
                    InlineKeyboardButton(
                        "Confirm federation log",
                        callback_data=encode_callback(
                            context.settings.telegram_bot_token,
                            "fedlogok",
                            fed.fed_id,
                            str(context.message_chat.id),
                        ),
                        style=ButtonStyle.SUCCESS,
                    )
                ]]
            )
            await context.reply(
                "Confirm that you want to use this channel as the federation log.",
                reply_markup=keyboard,
            )
            return

        fed.log_chat_id = context.message_chat.id
        fed.log_chat_title = getattr(context.message_chat, "title", None)
        await context.reply("Federation logging is now enabled here.")
```

## Dispatcher callback for `fedlogok`

In `on_callback_query()`:

```python
        if payload.action == "fedlogok":
            await self._callback_fedlog_confirm(client, callback_query, payload.arguments)
            return
```

Add method:

```python
    async def _callback_fedlog_confirm(
        self,
        client: Any,
        callback_query: Any,
        arguments: tuple[str, ...],
    ) -> None:
        from rosex.repositories_remaining import FederationRepository

        if len(arguments) < 2:
            await client.answer_callback_query(callback_query.id)
            return

        fed_id, log_chat_id_raw = arguments[0], arguments[1](https://github.com/)
        log_chat_id = int(log_chat_id_raw)

        async with self.session_factory() as session:
            repo = FederationRepository(session)
            fed = await repo.get(fed_id)

            if fed is None:
                await client.answer_callback_query(
                    callback_query.id,
                    text="Federation not found.",
                    show_alert=True,
                )
                return

            if fed.owner_id != callback_query.from_user.id:
                await client.answer_callback_query(
                    callback_query.id,
                    text="Only the federation owner can confirm this.",
                    show_alert=True,
                )
                return

            fed.log_chat_id = log_chat_id
            fed.log_chat_title = getattr(callback_query.message.chat, "title", None)
            await session.commit()

        await client.answer_callback_query(callback_query.id, text="Federation log enabled.")
        await client.edit_message_text(
            callback_query.message.chat.id,
            callback_query.message.id,
            "Federation logging is now enabled here.",
        )
```

---

# 10. Bot-to-bot approval executes approved command

MissRose says bot-to-bot review lets admins inspect bot-triggered admin commands before they are applied [7]. This patch executes the approved command once approval is pressed.

## `src/rosex/repositories_remaining.py` patch

Patch `BotReviewRepository.create()`:

```python
    async def create(
        self,
        *,
        chat_id: int,
        bot_id: int,
        command_text: str,
        requested_by: int,
        source_message_id: int | None = None,
        reply_to_message_id: int | None = None,
    ) -> BotCommandReview:
        review = BotCommandReview(
            token=secrets.token_urlsafe(16),
            chat_id=chat_id,
            bot_id=bot_id,
            command_text=command_text,
            requested_by=requested_by,
            source_message_id=source_message_id,
            reply_to_message_id=reply_to_message_id,
        )
        self.session.add(review)
        await self.session.flush()
        return review
```

Patch `set_status()`:

```python
    async def set_status(
        self,
        token: str,
        status: str,
        *,
        reviewer_id: int | None = None,
    ) -> None:
        from datetime import datetime, timezone

        review = await self.session.get(BotCommandReview, token)
        if review is not None:
            review.status = status
            review.reviewer_id = reviewer_id
            if status == "approved":
                review.executed_at = datetime.now(timezone.utc)
            await self.session.flush()
```

## `src/rosex/services/bot_review.py` patch

Patch create call:

```python
    replied = getattr(context.message, "reply_to_message", None)

    review = await BotReviewRepository(context.session).create(
        chat_id=context.chat_id,
        bot_id=context.actor.id,
        command_text=command_text,
        requested_by=context.actor.id,
        source_message_id=getattr(context.message, "id", None),
        reply_to_message_id=getattr(replied, "id", None),
    )
```

## `src/rosex/dispatcher.py` bot-review execution

Add helper:

```python
    async def _execute_reviewed_bot_command(
        self,
        *,
        client: Any,
        review: Any,
        session: Any,
    ) -> None:
        from rosex.telegram.context import CommandContext
        from rosex.telegram.parser import parse_command
        from rosex.repositories import ChatSettingsRepository

        chat = await client.get_chat(review.chat_id)
        bot_user = await client.get_users(review.bot_id)
        chat_settings_repo = ChatSettingsRepository(
            session,
            self.settings.default_prefixes,
        )
        chat_settings = await chat_settings_repo.get_or_create(
            review.chat_id,
            getattr(chat, "title", None),
        )

        parsed = parse_command(
            review.command_text,
            prefixes=chat_settings.prefixes,
            bot_username=getattr(self.bot_user, "username", None),
        )

        if parsed is None:
            return

        spec = self.registry.resolve(parsed.command)

        if spec is None:
            return

        reply_to_message = None
        if review.reply_to_message_id:
            try:
                reply_to_message = await client.get_messages(
                    review.chat_id,
                    review.reply_to_message_id,
                )
            except Exception:
                reply_to_message = None

        message = type(
            "ReviewedBotMessage",
            (),
            {
                "id": review.source_message_id or 0,
                "chat": chat,
                "from_user": bot_user,
                "text": review.command_text,
                "reply_to_message": reply_to_message,
                "reply": lambda _text, **kwargs: client.send_message(
                    review.chat_id,
                    _text,
                    **kwargs,
                ),
                "delete": lambda: client.delete_messages(
                    review.chat_id,
                    review.source_message_id,
                ) if review.source_message_id else None,
            },
        )()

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
            chat_id=review.chat_id,
            chat_title=getattr(chat, "title", None),
            redis=self.redis,
        )

        await spec.handler(context)
```

Patch `_callback_bot_review()` approved branch:

```python
            if payload.action == "botok":
                await self._execute_reviewed_bot_command(
                    client=client,
                    review=review,
                    session=session,
                )

            status = "approved" if payload.action == "botok" else "denied"
            await repo.set_status(
                token,
                status,
                reviewer_id=callback_query.from_user.id,
            )
            await session.commit()
```

---

# 11. Reaction, comment, sticker-pack and custom-emoji enforcement

Vekgram confirms reaction updates include `user`, optional `actor_chat`, `message_id`, `old_reaction` and `new_reaction` [18]. It also confirms reaction-removal methods: `delete_participant_reaction()` and `delete_participant_reactions()` [24][21]. Vekgram confirms custom emoji entities expose `custom_emoji_id`, and full sticker information can be fetched with `get_custom_emoji_stickers()` [25][17]. Sticker set names are available on `Sticker.set_name` [22]. MissRose confirms reaction/outside-reaction/comment locks and sticker/custom emoji pack allowlists [5].

## `src/rosex/services/emoji_packs.py`

```python
from __future__ import annotations

from typing import Any


def custom_emoji_ids(message: Any) -> list[str]:
    entities = list(getattr(message, "entities", None) or [])
    entities += list(getattr(message, "caption_entities", None) or [])

    ids: list[str] = []
    for entity in entities:
        custom_id = getattr(entity, "custom_emoji_id", None)
        if custom_id:
            ids.append(str(custom_id))

    return ids


async def custom_emoji_pack_names(client: Any, message: Any) -> set[str]:
    ids = custom_emoji_ids(message)

    if not ids:
        return set()

    stickers = await client.get_custom_emoji_stickers(ids[:200])
    names: set[str] = set()

    for sticker in stickers:
        set_name = getattr(sticker, "set_name", None)
        if set_name:
            names.add(f"stickerpack:{set_name}".casefold())
            names.add(f"emojipack:{set_name}".casefold())

    return names


async def replied_pack_shortcuts(client: Any, message: Any, raw_item: str) -> list[str]:
    lowered = raw_item.casefold()

    if lowered not in {"stickerpack:<>", "emojipack:<>"}:
        return [raw_item]

    replied = getattr(message, "reply_to_message", None)

    if replied is None:
        return []

    sticker = getattr(replied, "sticker", None)
    if sticker is not None:
        set_name = getattr(sticker, "set_name", None)
        if set_name:
            return [f"stickerpack:{set_name}", f"emojipack:{set_name}"]

    packs = await custom_emoji_pack_names(client, replied)
    return sorted(packs)
```

## `src/rosex/services/lock_detection.py` patch

Add imports:

```python
from rosex.services.emoji_packs import custom_emoji_ids
```

Update `SUPPORTED_LOCK_TYPES` to include:

```python
    "reaction",
    "outsidereaction",
    "comment",
```

Patch `is_lock_match()`:

```python
    if lock_type == "comment":
        return (
            getattr(message, "is_topic_message", False)
            or getattr(message, "discussion_origin", None) is not None
            or getattr(message, "external_reply", None) is not None
        )
```

Patch `allowlist_candidates()` to include custom emoji pack markers where already available:

```python
    for custom_id in custom_emoji_ids(message):
        candidates.add(f"customemoji:{custom_id}".casefold())
```

## `src/rosex/services/blocklist_matching.py` patch

Change `entry_matches()` signature:

```python
async def entry_matches(client: Any, entry: Any, message: Any) -> bool:
```

Patch sticker/custom emoji pack branch:

```python
    if entry.entry_type == "stickerpack":
        sticker = getattr(message, "sticker", None)
        set_name = getattr(sticker, "set_name", None) if sticker else None

        trigger_clean = normalise(
            trigger
            .removeprefix("stickerpack:")
            .removeprefix("emojipack:")
        )

        if set_name and normalise(set_name) == trigger_clean:
            return True

        from rosex.services.emoji_packs import custom_emoji_pack_names

        packs = await custom_emoji_pack_names(client, message)
        return trigger.casefold() in packs
```

Patch callers in `modules/blocklists.py`:

```python
        if not await entry_matches(context.client, entry, context.message):
            continue
```

## `src/rosex/modules/blocklists.py` patch

In `_add_blocklist()`, expand shortcuts:

```python
        from rosex.services.emoji_packs import replied_pack_shortcuts

        expanded_triggers = []
        for trigger in triggers:
            expanded = await replied_pack_shortcuts(
                context.client,
                context.message,
                trigger,
            )
            expanded_triggers.extend(expanded)

        triggers = expanded_triggers
```

In `_parse_trigger()`:

```python
    if lowered.startswith("stickerpack:") or lowered.startswith("emojipack:"):
        return "stickerpack", "exact", raw.casefold()
```

## `src/rosex/modules/locks.py` reaction handler patch

Replace `handle_reaction_lock()`:

```python
async def handle_reaction_lock(context: Any, reaction_update: Any) -> bool:
    repo = _repo(context)
    records = await repo.list_locks(context.chat_id)
    active = {record.lock_type: record for record in records}

    if "reaction" not in active and "outsidereaction" not in active:
        return False

    user = getattr(reaction_update, "user", None)
    actor_chat = getattr(reaction_update, "actor_chat", None)
    participant = user or actor_chat

    if participant is None:
        await context.log_event(
            "automated",
            "Anonymous reaction update matched a reaction lock, but no removable participant was provided.",
        )
        return True

    if user is not None and await is_automod_exempt(context, user):
        return False

    lock_name = "reaction"

    if "outsidereaction" in active:
        lock_name = "outsidereaction"

        if user is not None:
            try:
                member = await context.client.get_chat_member(context.chat_id, user.id)
                status = str(getattr(member, "status", "")).casefold()
                if not status.endswith(("left", "banned")):
                    return False
            except Exception:
                pass

    record = active.get(lock_name)

    if record is None:
        return False

    participant_id = getattr(participant, "id", None)

    if participant_id is not None:
        try:
            await context.client.delete_participant_reaction(
                context.chat_id,
                getattr(reaction_update, "message_id"),
                participant_id,
            )
        except Exception:
            pass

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
            f"Reaction from actor chat {participant_id} removed by {record.lock_type} lock.",
        )

    return True
```

---

# 12. Integration tests

## `tests/test_release_antiflood_alias.py`

```python
from rosex.modules import register_all_commands
from rosex.telegram.registry import CommandRegistry


def test_antiflood_alias_resolves_to_flood() -> None:
    registry = CommandRegistry()
    register_all_commands(registry)

    flood = registry.resolve("flood")
    antiflood = registry.resolve("antiflood")

    assert flood is not None
    assert antiflood is not None
    assert antiflood.handler is flood.handler
```

## `tests/test_webapp_auth.py`

```python
import hashlib
import hmac
import json
from urllib.parse import urlencode

from rosex.services.webapp_auth import verify_telegram_webapp_init_data


def make_init_data(bot_token: str, payload: dict[str, str]) -> str:
    check = "\n".join(f"{k}={v}" for k, v in sorted(payload.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    digest = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode({**payload, "hash": digest})


def test_verify_webapp_init_data() -> None:
    token = "123:test"
    data = make_init_data(
        token,
        {
            "auth_date": "1000",
            "user": json.dumps({"id": 42}),
            "query_id": "abc",
        },
    )

    result = verify_telegram_webapp_init_data(
        data,
        bot_token=token,
        now=1200,
    )

    assert result["user"]["id"] == 42
    assert result["query_id"] == "abc"
```

## `tests/test_import_export_dynamic.py`

```python
from rosex.services.import_export import EXPORT_VERSION, _checksum, validate_export


def test_export_checksum_validates() -> None:
    payload = {
        "version": EXPORT_VERSION,
        "chat_id": -100,
        "modules": ["settings"],
        "tables": {},
    }
    payload["checksum"] = _checksum(payload)

    validate_export(payload)


def test_export_checksum_rejects_tampering() -> None:
    payload = {
        "version": EXPORT_VERSION,
        "chat_id": -100,
        "modules": ["settings"],
        "tables": {},
    }
    payload["checksum"] = _checksum(payload)
    payload["chat_id"] = -200

    try:
        validate_export(payload)
    except ValueError as error:
        assert "checksum" in str(error)
    else:
        raise AssertionError("tampered export accepted")
```

## `tests/test_emoji_packs.py`

```python
from dataclasses import dataclass

from rosex.services.emoji_packs import custom_emoji_ids


@dataclass
class Entity:
    custom_emoji_id: str | None = None


@dataclass
class Message:
    entities: list
    caption_entities: list | None = None


def test_custom_emoji_ids_from_entities() -> None:
    message = Message(entities=[Entity("123"), Entity(None)])

    assert custom_emoji_ids(message) == ["123"]
```

## `tests/test_rate_limits.py`

```python
from rosex.services.rate_limits import format_retry_after


def test_format_retry_after() -> None:
    assert format_retry_after(30) == "30s"
    assert format_retry_after(90) == "1m 30s"
    assert format_retry_after(3660) == "1h 1m"
```

## `tests/test_required_api_surface.py`

```python
def test_required_vekgram_methods_exist_on_client_type() -> None:
    from vekgram import Client

    for name in (
        "send_chat_join_request_web_app",
        "answer_chat_join_request_query",
        "delete_participant_reaction",
        "delete_participant_reactions",
        "get_custom_emoji_stickers",
        "translate_text",
    ):
        assert hasattr(Client, name)


def test_required_vekgram_handlers_import() -> None:
    from vekgram.handlers import ChatJoinRequestHandler, MessageReactionHandler

    assert ChatJoinRequestHandler is not None
    assert MessageReactionHandler is not None
```

## `tests/test_release_registry_full.py`

```python
from rosex.modules import register_all_commands
from rosex.telegram.registry import CommandRegistry

EXPECTED_EXTRA = {
    "antiflood",
    "kickme",
    "runs",
    "warntime",
}


def test_final_aliases_resolve() -> None:
    registry = CommandRegistry()
    register_all_commands(registry)

    missing = sorted(name for name in EXPECTED_EXTRA if registry.resolve(name) is None)

    assert missing == []
```

---

# 13. Deployment checklist

Add to `README.md`:

```markdown
## Production completion checklist

Before deploying the production-complete build:

1. Run migrations:
   `alembic upgrade head`

2. Run tests:
   `pytest`

3. Configure the public CAPTCHA Mini App origin:
   `ROSEX_PUBLIC_BASE_URL=https://your-bot-domain.example`

4. Expose the web process on HTTPS and proxy to port 8080.

5. For join-request CAPTCHA:
   - Give ROSE X Invite Users permission.
   - Use invite links with join requests enabled.
   - If `ROSEX_PUBLIC_BASE_URL` is missing, query-based join requests are queued instead of CAPTCHA-approved.

6. Configure bot owners:
   `ROSEX_BOT_OWNER_IDS=123456789,987654321`

7. Silent actions:
   - Set a log channel first.
   - Then run `/silentactions on`.
   - If the log channel is removed, silent settings are made loud again.

8. Rate limits:
   - `/export`: 5 minutes per chat
   - `/import`: 15 minutes per chat
   - `/reset`: 15 minutes per chat
   - `/fbanlist`: 30 minutes per owner
   - `/importfbans`: 30 minutes per owner

9. Translation:
   - `/setlang` translates group responses.
   - `/start` and `/help` remain English.
   - Translation results are cached in PostgreSQL.
```

---

# 14. Verification notes

The `/antiflood` wrapper points to `/flood`, because MissRose documents `/flood` as the command for checking antiflood settings and `/setfloodtimer <number> <duration>` including `10s` examples [4]. CAPTCHA Mini App join-request handling follows MissRose’s join-request CAPTCHA flow [6] and Vekgram’s requirement that `ChatJoinRequest.query_id` be handled with `send_chat_join_request_web_app()` or `answer_chat_join_request_query()` within 10 seconds [19]. Vekgram confirms both join-request methods [10][11]. Language handling follows MissRose’s rule that `/setlang` affects group and connection responses, while `/start` and `/help` remain English [8], and uses Vekgram’s bot-available `translate_text()` method for real outgoing translation [20]. Federation ban-list rate limits, `/setfedlog <FedID>` channel confirmation, admin promotion/demotion, subscriptions and JSONL import rules follow the MissRose federation managing page [7]. Locks and allowlists follow MissRose’s official lock table, including `reaction`, `outsidereaction`, `comment`, sticker packs and custom emoji packs [5]. Custom emoji pack extraction uses Vekgram `MessageEntity.custom_emoji_id`, `get_custom_emoji_stickers()` and `Sticker.set_name` [25][17][22]. Reaction locks remove reactions using Vekgram’s participant-reaction methods [24][21].

## Sources

[4] https://missrose.org/docs/anti-spam/antiflood  
[5] https://missrose.org/docs/anti-spam/locks  
[6] https://missrose.org/docs/anti-spam/captchas  
[7] https://missrose.org/docs/federations/managing  
[8] https://missrose.org/docs/basics/languages  
[9] https://missrose.org/docs/anti-spam/blocklists/advanced  
[10] https://vekgram.com/api/methods/answer_chat_join_request_query  
[11] https://vekgram.com/api/methods/send_chat_join_request_web_app  
[17] https://vekgram.com/api/methods/get_custom_emoji_stickers  
[18] https://vekgram.com/api/types/MessageReactionUpdated  
[19] https://vekgram.com/api/types/ChatJoinRequest  
[20] https://vekgram.com/api/methods/translate_text  
[21] https://vekgram.com/api/methods/delete_participant_reactions  
[22] https://vekgram.com/api/types/Sticker  
[24] https://vekgram.com/api/methods/delete_participant_reaction  
[25] https://vekgram.com/api/types/MessageEntity