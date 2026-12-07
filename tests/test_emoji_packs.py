from dataclasses import dataclass

from rosex.services.emoji_packs import custom_emoji_ids


@dataclass
class Entity:
    custom_emoji_id: str | None = None


@dataclass
class Message:
    entities: list
    caption_entities: list | None = None


def test_custom_emoji_ids_from_entities() -> None:
    message = Message(entities=[Entity("123"), Entity(None)])
    assert custom_emoji_ids(message) == ["123"]
