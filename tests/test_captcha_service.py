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
