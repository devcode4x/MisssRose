from dataclasses import dataclass

from rosex.services.lock_detection import is_lock_match


@dataclass
class Message:
    text: str | None = None
    caption: str | None = None
    sticker: object | None = None
    photo: object | None = None
    video: object | None = None
    voice: object | None = None
    document: object | None = None
    entities: list | None = None
    caption_entities: list | None = None
    forward_origin: object | None = None
    via_bot: object | None = None
    media_group_id: str | None = None


def test_url_lock() -> None:
    assert is_lock_match("url", Message(text="Visit https://example.com"))


def test_invitelink_lock() -> None:
    assert is_lock_match("invitelink", Message(text="Join t.me/+abcdef"))


def test_botlink_lock() -> None:
    assert is_lock_match("botlink", Message(text="Use t.me/examplebot"))


def test_command_lock() -> None:
    assert is_lock_match("command", Message(text="/start hello"))


def test_cyrillic_lock() -> None:
    assert is_lock_match("cyrillic", Message(text="Привет"))


def test_zalgo_lock() -> None:
    assert is_lock_match("zalgo", Message(text="h̷e̵l̸l̵o̵"))
