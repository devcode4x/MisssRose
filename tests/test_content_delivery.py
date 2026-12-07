from dataclasses import dataclass, field
from typing import Any

import pytest

from rosex.services.content_delivery import classify_media, deliver
from rosex.services.formatting import render


@dataclass
class Media:
    file_id: str


@dataclass
class IncomingMessage:
    photo: Media | None = None
    sticker: Media | None = None
    text: str | None = None


class Client:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []

    async def send_message(self, chat_id, text, **kwargs):
        self.calls.append(("send_message", {"text": text, **kwargs}))
        return type("M", (), {"id": 11})()

    async def send_photo(self, chat_id, media, **kwargs):
        self.calls.append(("send_photo", {"media": media, **kwargs}))
        return type("M", (), {"id": 12})()

    async def send_sticker(self, chat_id, media, **kwargs):
        self.calls.append(("send_sticker", {"media": media, **kwargs}))
        return type("M", (), {"id": 13})()


@dataclass
class User:
    id: int = 1
    first_name: str = "Ada"
    last_name: str = ""
    username: str | None = None


def test_classify_photo() -> None:
    media_type, file_id = classify_media(
        IncomingMessage(photo=Media("abc"))
    )
    assert media_type == "photo"
    assert file_id == "abc"


def test_classify_text_only() -> None:
    assert classify_media(IncomingMessage(text="hi")) == (None, None)


@pytest.mark.asyncio
async def test_text_note_uses_send_message() -> None:
    client = Client()
    rendered = render("Hello", user=User(), chat_title="X")

    await deliver(
        client,
        -100,
        rendered=rendered,
        media_type=None,
        media_id=None,
        secret="s",
    )

    assert client.calls[0][0] == "send_message"


@pytest.mark.asyncio
async def test_photo_note_uses_send_photo_with_caption() -> None:
    client = Client()
    rendered = render("A caption", user=User(), chat_title="X")

    await deliver(
        client,
        -100,
        rendered=rendered,
        media_type="photo",
        media_id="file123",
        secret="s",
    )

    assert client.calls[0][0] == "send_photo"
    assert client.calls[0][1]["caption"] == "A caption"


@pytest.mark.asyncio
async def test_sticker_sends_text_separately() -> None:
    client = Client()
    rendered = render("Extra text", user=User(), chat_title="X")

    await deliver(
        client,
        -100,
        rendered=rendered,
        media_type="sticker",
        media_id="sticker123",
        secret="s",
    )

    methods = [call[0] for call in client.calls]
    assert methods == ["send_sticker", "send_message"]
    assert "caption" not in client.calls[0][1]
