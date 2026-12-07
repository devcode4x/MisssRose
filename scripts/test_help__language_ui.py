from __future__ import annotations

import pytest

from rosex.modules.languages import (
    DEFAULT_LANGUAGE,
    LANGUAGES,
    normalise_code,
)
from rosex.telegram.callbacks import decode_callback
from rosex.ui import keyboards
from rosex.ui.catalog import LIVE_MODULES, PLANNED_MODULES
from rosex.ui.router import MenuRouter

SECRET = "1234567890:test-token"


def flatten(markup):
    return [button for row in markup.inline_keyboard for button in row]


def test_help_home_has_no_pagination() -> None:
    markup = keyboards.help_home_keyboard(
        SECRET,
        LIVE_MODULES,
        planned=PLANNED_MODULES,
    )

    actions = [
        decode_callback(SECRET, button.callback_data).action
        for button in flatten(markup)
        if getattr(button, "callback_data", None)
    ]

    assert "page" not in actions


def test_every_live_module_is_on_one_screen() -> None:
    markup = keyboards.help_home_keyboard(SECRET, LIVE_MODULES)

    module_keys = {
        decode_callback(SECRET, button.callback_data).arguments[0]
        for button in flatten(markup)
        if getattr(button, "callback_data", None)
        and button.callback_data.startswith("mod:")
    }

    assert module_keys == {module.key for module in LIVE_MODULES}


def test_every_button_uses_the_danger_style() -> None:
    markups = [
        keyboards.help_home_keyboard(SECRET, LIVE_MODULES),
        keyboards.language_keyboard(SECRET, LANGUAGES, DEFAULT_LANGUAGE),
        keyboards.planned_keyboard(SECRET),
    ]

    for markup in markups:
        for button in flatten(markup):
            assert button.style == keyboards.STYLE


def test_callbacks_stay_within_the_telegram_limit() -> None:
    markup = keyboards.language_keyboard(SECRET, LANGUAGES, DEFAULT_LANGUAGE)

    for button in flatten(markup):
        data = getattr(button, "callback_data", None)

        if data:
            assert len(data.encode("utf-8")) <= 64


def test_router_handles_language_actions() -> None:
    router = MenuRouter(SECRET, "RoseXBot")

    for action in ("help", "mod", "ex", "soon", "lang", "lset", "close"):
        assert router.handles(action)


def test_every_language_button_decodes_to_a_known_code() -> None:
    markup = keyboards.language_keyboard(SECRET, LANGUAGES, DEFAULT_LANGUAGE)

    codes = [
        decode_callback(SECRET, button.callback_data).arguments[0]
        for button in flatten(markup)
        if getattr(button, "callback_data", None)
        and button.callback_data.startswith("lset:")
    ]

    assert len(codes) == len(LANGUAGES)
    assert set(codes) == set(LANGUAGES)


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("en", "EN-GB"),
        ("EN-GB", "EN-GB"),
        ("en_gb", "EN-GB"),
        ("ru", "RU"),
        ("Türkçe", "TR"),
    ],
)
def test_language_code_normalisation(given: str, expected: str) -> None:
    assert normalise_code(given) == expected


def test_unknown_language_is_rejected() -> None:
    assert normalise_code("klingon") is None
