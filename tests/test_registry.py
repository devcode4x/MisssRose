from typing import Any

import pytest

from rosex.telegram.registry import (
    CommandRegistry,
    CommandSpec,
)


async def handler(context: Any) -> None:
    return None


def test_resolves_command_and_alias() -> None:
    registry = CommandRegistry()
    registry.register(
        CommandSpec(
            name="information",
            aliases=("info",),
            handler=handler,
        )
    )

    assert registry.resolve("information") is not None
    assert registry.resolve("INFO") is not None
    assert registry.resolve("info").name == "information"


def test_rejects_duplicate_alias() -> None:
    registry = CommandRegistry()
    registry.register(
        CommandSpec(
            name="first",
            aliases=("shared",),
            handler=handler,
        )
    )

    with pytest.raises(ValueError):
        registry.register(
            CommandSpec(
                name="second",
                aliases=("shared",),
                handler=handler,
            )
        )
