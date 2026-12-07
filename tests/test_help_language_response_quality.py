from __future__ import annotations

from vekgram.enums import ButtonStyle

from rosex.modules.languages import DEFAULT_LANGUAGE, LANGUAGES, normalise_code
from rosex.telegram.callbacks import decode_callback
from rosex.ui import keyboards, pages
from rosex.ui.catalog import LIVE_MODULES, PLANNED_MODULES
from rosex.ui.router import MenuRouter


SECRET = "unit-test-secret"


def _buttons(markup):
    return [button for row in markup.inline_keyboard for button in row]


def test_help_shows_every_module_without_pagination() -> None:
    markup = keyboards.help_home_keyboard(
        SECRET,
        LIVE_MODULES,
        planned=PLANNED_MODULES,
    )

    payloads = [
        decode_callback(SECRET, button.callback_data)
        for button in _buttons(markup)
        if getattr(button, "callback_data", None)
    ]

    module_keys = {
        payload.arguments[0]
        for payload in payloads
        if payload.action in {"mod", "soon"}
    }

    assert module_keys == {module.key for module in (*LIVE_MODULES, *PLANNED_MODULES)}
    assert all(payload.action != "next" for payload in payloads)
    assert all(payload.action != "prev" for payload in payloads)


def test_all_help_and_language_buttons_are_danger_style() -> None:
    markups = [
        keyboards.help_home_keyboard(SECRET, LIVE_MODULES, planned=PLANNED_MODULES),
        keyboards.language_keyboard(SECRET, LANGUAGES, DEFAULT_LANGUAGE),
        keyboards.module_keyboard(SECRET, LIVE_MODULES[0]),
    ]

    for markup in markups:
        for button in _buttons(markup):
            assert button.style == ButtonStyle.DANGER


def test_language_router_actions_are_supported() -> None:
    router = MenuRouter(SECRET, "MisssroseYBot")

    for action in ("lang", "lset", "help", "mod", "ex", "close", "nop"):
        assert router.handles(action)


def test_every_language_callback_is_signed_and_small() -> None:
    markup = keyboards.language_keyboard(SECRET, LANGUAGES, DEFAULT_LANGUAGE)

    seen_codes: set[str] = set()

    for button in _buttons(markup):
        data = getattr(button, "callback_data", None)

        if not data:
            continue

        assert len(data.encode("utf-8")) <= 64

        payload = decode_callback(SECRET, data)

        if payload.action == "lset":
            seen_codes.add(payload.arguments[0])

    assert seen_codes == set(LANGUAGES)


def test_language_code_normalisation() -> None:
    assert normalise_code("en") == "EN-GB"
    assert normalise_code("en_gb") == "EN-GB"
    assert normalise_code("fr") == "FR"
    assert normalise_code("Türkçe") == "TR"
    assert normalise_code("not-a-language") is None


def test_user_info_text_is_copyable_and_detailed() -> None:
    text = pages.user_info_text(
        user_id=6264372980,
        full_name="ROSE X Owner",
        username="owner",
        is_bot=False,
        chat_id=-1001234567890,
        chat_title="ROSE X Support",
        status="Administrator",
        warning_count=1,
        warning_limit=3,
    )

    assert "`6264372980`" in text
    assert "`-1001234567890`" in text
    assert "@owner" in text
    assert "Warnings" in text


def test_action_text_contains_target_actor_reason_and_id() -> None:
    text = pages.action_text(
        action="User muted",
        target_name="Example User",
        target_id=123456789,
        actor_name="Admin",
        reason="Spam after warning",
        duration="1 hour",
        expires_at="2026-12-07 12:00",
    )

    assert "`123456789`" in text
    assert "Spam after warning" in text
    assert "1 hour" in text
    assert "2026-12-07 12:00 UTC" in text
