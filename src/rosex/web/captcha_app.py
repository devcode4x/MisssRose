from __future__ import annotations

import html
import json
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from rosex.services.captcha import (
    accept_rules,
    answer_captcha,
    load_challenge,
    render_challenge_text,
)
from rosex.services.webapp_auth import WebAppAuthError, verify_telegram_webapp_init_data


class CaptchaAnswerPayload(BaseModel):
    init_data: str = Field(max_length=16_384)
    answer: str = Field(max_length=128)


class CaptchaRulesPayload(BaseModel):
    init_data: str = Field(max_length=16_384)


def build_captcha_router(
    *, client: Any, redis: Any, session_factory: Any, settings: Any
) -> APIRouter:
    router = APIRouter()

    @router.get("/captcha/{token}", response_class=HTMLResponse)
    async def captcha_page(token: str) -> HTMLResponse:
        state = await load_challenge(redis, token)
        if state is None:
            return HTMLResponse(
                _page("Expired CAPTCHA", "<p>This CAPTCHA is no longer available.</p>"),
                status_code=410,
            )

        question = await redis.get(f"rosex:captcha:question:{token}") or ""
        if isinstance(question, bytes):
            question = question.decode("utf-8", errors="replace")
        challenge_text = render_challenge_text(state, str(question), None)
        mode = str(state.get("mode", "button"))

        if not state.get("rules_accepted", True):
            buttons = '<button class="primary" onclick="acceptRules()">I accept the rules</button>'
        elif mode == "text2":
            buttons = _character_buttons(state)
        else:
            buttons = _answer_buttons(state)

        token_js = json.dumps(token)
        body = f"""
            <p class="lead">{html.escape(challenge_text)}</p>
            <div id="buttons">{buttons}</div>
            <p id="status" class="status" role="status"></p>
            <script src="https://telegram.org/js/telegram-web-app.js"></script>
            <script>
              const token = {token_js};
              const tg = window.Telegram.WebApp;
              tg.ready();
              async function post(path, body) {{
                const response = await fetch(path, {{
                  method: 'POST',
                  headers: {{'Content-Type': 'application/json'}},
                  body: JSON.stringify({{...body, init_data: tg.initData}})
                }});
                const data = await response.json();
                document.getElementById('status').innerText = data.message || data.detail || 'Done.';
                if (data.done) tg.close();
                if (data.reload) setTimeout(() => location.reload(), 650);
              }}
              function answer(value) {{ post(`/captcha/${{token}}/answer`, {{answer: value}}); }}
              function acceptRules() {{ post(`/captcha/${{token}}/rules`, {{}}); }}
            </script>
        """
        return HTMLResponse(_page("ROSE X CAPTCHA", body))

    @router.post("/captcha/{token}/rules")
    async def captcha_rules(token: str, payload: CaptchaRulesPayload) -> JSONResponse:
        user_id = _verified_user_id(payload.init_data, settings.telegram_bot_token)
        ok, message = await accept_rules(redis=redis, token=token, user_id=user_id)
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

        done = ok or "declined" in message.casefold() or "banned" in message.casefold()
        return JSONResponse(
            {
                "ok": ok,
                "done": done,
                "reload": should_refresh and not ok and "Correct so far" in message,
                "message": message,
            }
        )

    return router


def _verified_user_id(init_data: str, bot_token: str) -> int:
    try:
        verified = verify_telegram_webapp_init_data(init_data, bot_token=bot_token)
    except WebAppAuthError as error:
        raise HTTPException(status_code=401, detail=str(error)) from error
    user = verified["user"]
    if not isinstance(user, dict) or not isinstance(user.get("id"), int):
        raise HTTPException(status_code=401, detail="Invalid Telegram user data.")
    return int(user["id"])


def _answer_buttons(state: dict[str, Any]) -> str:
    return "".join(
        f'<button type="button" onclick="answer({json.dumps(str(option))})">{html.escape(str(option))}</button>'
        for option in state.get("options", [])
    )


def _character_buttons(state: dict[str, Any]) -> str:
    answer = str(state.get("answer", ""))
    progress = str(state.get("text2_progress", ""))
    index = min(len(progress), max(len(answer) - 1, 0))
    correct = answer[index : index + 1]
    pool = sorted(set("ABCDEFGHJKLMNPQRSTUVWXYZ23456789"[:16] + correct))
    return "".join(
        f'<button type="button" onclick="answer({json.dumps(char)})">{html.escape(char)}</button>'
        for char in pool
    )


def _page(title: str, body: str) -> str:
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><style>
:root {{ color-scheme:light; --bg:#f7f7fb; --card:#fff; --text:#171724; --muted:#64647a; --accent:#6B3FE7; --danger:#c62828; }}
body {{ margin:0; min-height:100vh; display:grid; place-items:center; background:var(--bg); font-family:Inter,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; color:var(--text); padding:20px; }}
main {{ width:min(520px,100%); background:var(--card); border-radius:24px; box-shadow:0 20px 60px rgba(28,27,51,.12); padding:24px; box-sizing:border-box; }}
h1 {{ margin:0 0 12px; font-size:24px; letter-spacing:-.03em; }} .lead {{ color:var(--muted); line-height:1.5; white-space:pre-wrap; }}
#buttons {{ display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; margin-top:20px; }}
button {{ border:0; border-radius:14px; padding:14px 16px; background:#ece8ff; color:var(--accent); font-weight:700; cursor:pointer; font-size:16px; }}
button.primary {{ grid-column:1/-1; background:var(--accent); color:white; }} .status {{ min-height:22px; margin-top:16px; color:var(--danger); font-weight:600; }}
</style></head><body><main><h1>{html.escape(title)}</h1>{body}</main></body></html>"""
