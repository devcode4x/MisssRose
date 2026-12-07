from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest

from rosex.telegram.targets import TargetError, resolve_target


@dataclass
class User:
    id: int
    username: str | None = None
    first_name: str = "User"


@dataclass
class RepliedMessage:
    from_user: User


@dataclass
class Message:
    reply_to_message: RepliedMessage | None = None


class Client:
    def __init__(self) -> None:
        self.requested: Any = None

    async def get_users(self, identifier: Any) -> User:
        self.requested = identifier
        if identifier == "@missing":
            raise ValueError("not found")
        return User(
            id=identifier if isinstance(identifier, int) else 9001,
            username=identifier.removeprefix("@")
            if isinstance(identifier, str)
            else None,
        )


@pytest.mark.asyncio
async def test_reply_target_has_priority() -> None:
    client = Client()
    replied_user = User(id=42)

    result = await resolve_target(
        client,
        Message(RepliedMessage(replied_user)),
        "@ignored reason",
    )

    assert result is not None
    assert result.user.id == 42
    assert result.remaining_arguments == "@ignored reason"
    assert result.from_reply is True


@pytest.mark.asyncio
async def test_numeric_user_id() -> None:
    client = Client()

    result = await resolve_target(
        client,
        Message(),
        "123456 reason",
    )

    assert result is not None
    assert client.requested == 123456
    assert result.remaining_arguments == "reason"


@pytest.mark.asyncio
async def test_username() -> None:
    client = Client()

    result = await resolve_target(
        client,
        Message(),
        "@alice repeated spam",
    )

    assert result is not None
    assert client.requested == "@alice"
    assert result.user.username == "alice"
    assert result.remaining_arguments == "repeated spam"


@pytest.mark.asyncio
async def test_rejects_missing_target() -> None:
    with pytest.raises(TargetError):
        await resolve_target(
            Client(),
            Message(),
            "",
        )


@pytest.mark.asyncio
async def test_rejects_unresolved_username() -> None:
    with pytest.raises(TargetError):
        await resolve_target(
            Client(),
            Message(),
            "@missing reason",
        )
