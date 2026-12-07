import hashlib
import hmac
import json
from urllib.parse import urlencode

import pytest

from rosex.services.webapp_auth import WebAppAuthError, verify_telegram_webapp_init_data


def make_init_data(bot_token: str, payload: dict[str, str]) -> str:
    check = "\n".join(f"{key}={value}" for key, value in sorted(payload.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    digest = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode({**payload, "hash": digest})


def test_verify_webapp_init_data() -> None:
    token = "123:test"
    data = make_init_data(
        token,
        {"auth_date": "1000", "user": json.dumps({"id": 42}), "query_id": "abc"},
    )
    result = verify_telegram_webapp_init_data(data, bot_token=token, now=1200)
    assert result["user"]["id"] == 42
    assert result["query_id"] == "abc"


def test_rejects_tampered_webapp_data() -> None:
    token = "123:test"
    data = make_init_data(token, {"auth_date": "1000", "user": json.dumps({"id": 42})})
    with pytest.raises(WebAppAuthError):
        verify_telegram_webapp_init_data(data + "&user=%7B%22id%22%3A43%7D", bot_token=token, now=1200)
