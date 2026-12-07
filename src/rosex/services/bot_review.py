from __future__ import annotations

from typing import Any

from vekgram.enums import ButtonStyle
from vekgram.types import InlineKeyboardButton, InlineKeyboardMarkup

from rosex.repositories_remaining import BotReviewRepository
from rosex.telegram.callbacks import encode_callback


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
        [[
            InlineKeyboardButton(
                "Approve",
                callback_data=encode_callback(context.settings.telegram_bot_token, "botok", review.token),
                style=ButtonStyle.SUCCESS,
            ),
            InlineKeyboardButton(
                "Deny",
                callback_data=encode_callback(context.settings.telegram_bot_token, "botno", review.token),
                style=ButtonStyle.DANGER,
            ),
        ]]
    )

    await context.client.send_message(
        context.chat_id,
        "A bot requested an admin command.\n\n"
        f"Bot ID: {context.actor.id}\n"
        f"Command: {command_text}\n\n"
        "An administrator must approve it.",
        reply_markup=keyboard,
    )
