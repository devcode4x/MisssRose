from __future__ import annotations

import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl


class WebAppAuthError(ValueError):
    """Raised when Telegram Mini App init data is invalid or expired."""


def verify_telegram_webapp_init_data(
    init_data: str,
    *,
    bot_token: str,
    max_age_seconds: int = 600,
    now: int | None = None,
) -> dict[str, object]:
    if not init_data or len(init_data) > 16_384:
        raise WebAppAuthError("Invalid init data.")

    parsed = dict(parse_qsl(init_data, keep_blank_values=True, strict_parsing=False))
    received_hash = parsed.pop("hash", None)
    if not received_hash:
        raise WebAppAuthError("Missing hash.")

    try:
        auth_date = int(parsed.get("auth_date", "0") or "0")
    except (TypeError, ValueError) as error:
        raise WebAppAuthError("Invalid auth date.") from error

    current = int(time.time()) if now is None else int(now)
    age = current - auth_date
    if auth_date <= 0 or age < -30 or age > max_age_seconds:
        raise WebAppAuthError("Expired init data.")

    check_string = "\n".join(f"{key}={value}" for key, value in sorted(parsed.items()))
    secret_key = hmac.new(
        b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256
    ).digest()
    expected = hmac.new(
        secret_key, check_string.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(expected, str(received_hash)):
        raise WebAppAuthError("Invalid init data hash.")

    user_raw = parsed.get("user")
    if not user_raw:
        raise WebAppAuthError("Missing user.")
    try:
        user = json.loads(user_raw)
    except json.JSONDecodeError as error:
        raise WebAppAuthError("Invalid Telegram user data.") from error
    if not isinstance(user, dict) or not isinstance(user.get("id"), int):
        raise WebAppAuthError("Invalid Telegram user data.")

    return {"user": user, "auth_date": auth_date, "query_id": parsed.get("query_id")}
