from __future__ import annotations

from typing import Any

from vekgram.types import InlineKeyboardMarkup

from rosex.repositories_remaining import BotReviewRepository
from rosex.ui.buttons import signed_button


async def create_bot_review(
    context: Any,
    *,
    command_text: str,
) -> None:
    replied = getattr(context.message, "reply_to_message", None)
    review = await BotReviewRepository(context.session).create(
        chat_id=context.chat_id,
        bot_id=context.actor.id,
        command_text=command_text,
        requested_by=context.actor.id,
        source_message_id=getattr(context.message, "id", None),
        reply_to_message_id=getattr(replied, "id", None),
    )

    keyboard = InlineKeyboardMarkup(
        [
            [
                signed_button(context.settings, "Approve", "botok", review.token),
                signed_button(context.settings, "Deny", "botno", review.token),
            ]
        ]
    )

    await context.reply(
        "**Bot command review required**\n"
        "\n"
        "Another bot tried to run an administrator command. Review the command "
        "before ROSE X executes it.\n"
        "\n"
        f"**Bot ID:** `{context.actor.id}`\n"
        f"**Command:** `{command_text}`",
        reply_markup=keyboard,
    )
