from __future__ import annotations

import random
from typing import Any

from rosex.telegram.permissions import is_administrator
from rosex.telegram.registry import CommandRegistry
from rosex.ui import pages

_SOURCE_DISABLE = "https://missrose.org/docs/moderation/disabling"

RUN_RESPONSES = (
    "Runs away quietly.",
    "Zoom.",
    "Not today.",
    "I am already gone.",
    "Too late, I escaped.",
)


def _display_name(user: Any) -> str:
    first_name = getattr(user, "first_name", "") or ""
    last_name = getattr(user, "last_name", "") or ""
    return f"{first_name} {last_name}".strip() or "User"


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

        try:
            member = await context.client.get_chat_member(
                context.chat_id,
                actor.id,
            )
        except Exception:
            member = None

        if is_administrator(getattr(member, "status", None)):
            await context.reply(
                "**Self-removal declined**\n\n"
                "Administrators cannot be removed with `/kickme`.\n\n"
                f"**User ID:** `{actor.id}`\n"
                "Leave the group manually, or ask the owner to demote you first."
            )
            return

        try:
            await context.client.unban_chat_member(
                context.chat_id,
                actor.id,
            )

            await context.client.ban_chat_member(
                context.chat_id,
                actor.id,
            )

            await context.client.unban_chat_member(
                context.chat_id,
                actor.id,
            )

        except Exception as error:
            await context.reply(
                "**Self-removal failed**\n\n"
                "I could not remove you from this group.\n"
                "Please check my permissions and try again."
            )
            return

        await context.reply(
            pages.action_text(
                action="Self-removal completed",
                target_name=_display_name(actor),
                target_id=actor.id,
                actor_name="Requested by the user",
                reason="The user ran /kickme.",
                extra=(
                    "The user was removed without a permanent ban "
                    "and can rejoin using a valid invite link."
                ),
            )
        )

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
