from typing import Any

import pytest

from rosex.services.moderation import (
    apply_warn_punishment,
    format_duration,
)


class Client:
    def __init__(self) -> None:
        self.calls: list[tuple[str, Any]] = []

    async def ban_chat_member(self, chat_id, user_id, until_date=None):
        self.calls.append(("ban", until_date))

    async def unban_chat_member(self, chat_id, user_id):
        self.calls.append(("unban", None))

    async def restrict_chat_member(
        self,
        chat_id,
        user_id,
        permissions,
        until_date=None,
    ):
        self.calls.append(("restrict", until_date))


@pytest.mark.asyncio
async def test_kick_bans_then_unbans() -> None:
    client = Client()
    description = await apply_warn_punishment(client, 1, 2, "kick", None)

    assert description == "removed from the group"
    assert [call[0] for call in client.calls] == ["ban", "unban"]


@pytest.mark.asyncio
async def test_ban_is_permanent() -> None:
    client = Client()
    await apply_warn_punishment(client, 1, 2, "ban", None)

    assert client.calls == [("ban", None)]


@pytest.mark.asyncio
async def test_tmute_sets_expiry() -> None:
    client = Client()
    await apply_warn_punishment(client, 1, 2, "tmute", 3600)

    action, until = client.calls[0]
    assert action == "restrict"
    assert until is not None


@pytest.mark.asyncio
async def test_rejects_unknown_mode() -> None:
    with pytest.raises(ValueError):
        await apply_warn_punishment(Client(), 1, 2, "explode", None)


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [(604800, "1w"), (86400, "1d"), (7200, "2h"), (1800, "30m")],
)
def test_format_duration(seconds: int, expected: str) -> None:
    assert format_duration(seconds) == expected
