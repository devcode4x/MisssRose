from typing import Any

import pytest

from rosex.telegram.callbacks import CallbackPayload
from rosex.ui.router import MenuRouter

SECRET = "1234567890:test-token"
PREFIXES = ("/", "!", ".")


class Chat:
    id = -1001234567890
    type = "ChatType.SUPERGROUP"


class Message:
    def __init__(self) -> None:
        self.chat = Chat()
        self.id = 42
        self.text = "old text"
        self.reply_markup = None


class CallbackQuery:
    def __init__(self) -> None:
        self.id = "cb-1"
        self.message = Message()


class Client:
    def __init__(self) -> None:
        self.edits: list[tuple[int, int, str]] = []
        self.answers: list[dict[str, Any]] = []

    async def edit_message_text(
        self,
        chat_id,
        message_id,
        text,
        reply_markup=None,
    ):
        self.edits.append((chat_id, message_id, text))

    async def answer_callback_query(
        self,
        callback_id,
        text=None,
        show_alert=False,
    ):
        self.answers.append(
            {"id": callback_id, "text": text, "alert": show_alert}
        )


def router() -> MenuRouter:
    return MenuRouter(SECRET, "RoseXBot")


def test_router_claims_only_menu_actions() -> None:
    instance = router()

    for action in ("help", "mod", "ex", "soon", "soonlist", "page"):
        assert instance.handles(action)

    assert not instance.handles("rmwarn")
    assert not instance.handles("anon")


@pytest.mark.asyncio
async def test_help_home_renders() -> None:
    client = Client()
    await router().route(
        client,
        CallbackQuery(),
        CallbackPayload("help", ("0",)),
        PREFIXES,
    )

    assert len(client.edits) == 1
    assert "ROSE X Help Centre" in client.edits[0][2]
    assert client.answers[0]["text"] is None


@pytest.mark.asyncio
async def test_module_page_renders_commands() -> None:
    client = Client()
    await router().route(
        client,
        CallbackQuery(),
        CallbackPayload("mod", ("warnings", "0")),
        PREFIXES,
    )

    text = client.edits[0][2]
    assert "Warnings" in text
    assert "/setwarnlimit" in text


@pytest.mark.asyncio
async def test_example_page_renders() -> None:
    client = Client()
    await router().route(
        client,
        CallbackQuery(),
        CallbackPayload("ex", ("bans", "0")),
        PREFIXES,
    )

    text = client.edits[0][2]
    assert "example 1 of 3" in text
    assert "/dban advertising" in text


@pytest.mark.asyncio
async def test_planned_module_answers_with_alert() -> None:
    client = Client()
    await router().route(
        client,
        CallbackQuery(),
        CallbackPayload("soon", ("captcha",)),
        PREFIXES,
    )

    assert client.edits == []
    assert client.answers[0]["alert"] is True
    assert "planned" in client.answers[0]["text"]


@pytest.mark.asyncio
async def test_unknown_module_is_rejected() -> None:
    client = Client()
    await router().route(
        client,
        CallbackQuery(),
        CallbackPayload("mod", ("invented", "0")),
        PREFIXES,
    )

    assert client.edits == []
    assert client.answers[0]["alert"] is True


@pytest.mark.asyncio
async def test_out_of_range_page_is_clamped() -> None:
    client = Client()
    await router().route(
        client,
        CallbackQuery(),
        CallbackPayload("help", ("99",)),
        PREFIXES,
    )

    assert "Page 2 of 2" in client.edits[0][2]


@pytest.mark.asyncio
async def test_static_pages_render() -> None:
    client = Client()

    for key, marker in (
        ("setup", "Quick setup"),
        ("prefixes", "Commands and prefixes"),
        ("about", "About ROSE X"),
        ("start", "Modern group management"),
    ):
        await router().route(
            client,
            CallbackQuery(),
            CallbackPayload("page", (key,)),
            PREFIXES,
        )

    assert len(client.edits) == 4
    assert "Quick setup" in client.edits[0][2]
    assert "About ROSE X" in client.edits[2][2]
