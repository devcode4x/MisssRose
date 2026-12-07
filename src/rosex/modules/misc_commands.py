from __future__ import annotations

import random
from typing import Any

from rosex.telegram.registry import CommandRegistry

_SOURCE_DISABLE = "https://missrose.org/docs/moderation/disabling"

RUN_RESPONSES = (
    "Runs away quietly.",
    "Zoom.",
    "Not today.",
    "I am already gone.",
    "Too late, I escaped.",
)


def register_misc_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "kickme",
        group_only=True,
        disableable=True,
        summary="Let a user remove themselves from the group.",
        source=_SOURCE_DISABLE,
    )
    async def kickme(context: Any) -> None:
        actor = context.actor

        if actor is None:
            return

        await context.client.ban_chat_member(context.chat_id, actor.id)
        await context.client.unban_chat_member(context.chat_id, actor.id)
        await context.log_event("user", f"{actor.id} used /kickme.")

    @registry.command(
        "runs",
        group_only=True,
        disableable=True,
        summary="Send a small fun response.",
        source=_SOURCE_DISABLE,
    )
    async def runs(context: Any) -> None:
        await context.reply(random.choice(RUN_RESPONSES))
