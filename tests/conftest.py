from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest


@dataclass
class FakeUser:
    id: int
    first_name: str = "Test"
    last_name: str | None = None
    username: str | None = None
    is_bot: bool = False


@dataclass
class FakeMessage:
    text: str
    from_user: FakeUser | None = None
    reply_to_message: Any | None = None


@pytest.fixture
def user() -> FakeUser:
    return FakeUser(
        id=1001,
        first_name="Ada",
        last_name="Lovelace",
        username="ada",
    )
