from __future__ import annotations

import inspect

from rosex.dispatcher import Dispatcher
from rosex.modules.languages import callback_secret


def test_dispatcher_has_real_build_menu_router_method() -> None:
    assert hasattr(Dispatcher, "build_menu_router")
    assert inspect.isfunction(Dispatcher.build_menu_router)


def test_callback_secret_falls_back_to_bot_token() -> None:
    class Settings:
        callback_secret = None
        telegram_bot_token = "123:abc"

    assert callback_secret(Settings()) == "123:abc"


def test_callback_secret_prefers_configured_secret() -> None:
    class Settings:
        callback_secret = "secret"
        telegram_bot_token = "123:abc"

    assert callback_secret(Settings()) == "secret"
