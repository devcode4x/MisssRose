from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/moderation/purges"
_MAX_PURGE = 1000
_DELETE_WINDOW = timedelta(days=2)


def _too_old(message: Any) -> bool:
    date = getattr(message, "date", None)

    if date is None:
        return False

    if date.tzinfo is None:
        date = date.replace(tzinfo=timezone.utc)

    return datetime.now(timezone.utc) - date > _DELETE_WINDOW


async def _delete_range(context: Any, start_id: int, end_id: int) -> int:
    message_ids = list(range(start_id, end_id + 1))
    deleted = 0

    for index in range(0, len(message_ids), 100):
        chunk = message_ids[index:index + 100]
        try:
            deleted += int(
                await context.client.delete_messages(context.chat_id, chunk)
                or 0
            )
        except Exception:
            continue

    return deleted


async def _purge(context: Any, *, silent: bool) -> None:
    replied = getattr(context.message, "reply_to_message", None)

    if replied is None:
        await context.reply(
            "Reply to the message where the purge should begin."
        )
        return

    if _too_old(replied):
        await context.reply(
            "Telegram does not allow bots to delete messages that are "
            "more than two days old."
        )
        return

    start_id = replied.id
    end_id = context.message.id
    argument = context.parsed.arguments.strip()

    if argument:
        if not argument.isdigit():
            await context.reply(
                "Provide a whole number of messages, for example: /purge 15"
            )
            return

        amount = int(argument)

        if not 1 <= amount <= _MAX_PURGE:
            await context.reply(
                f"The purge amount must be between 1 and {_MAX_PURGE}."
            )
            return

        end_id = min(start_id + amount - 1, context.message.id)

    deleted = await _delete_range(context, start_id, end_id)
    await context.delete_command()

    await context.log_event(
        "admin",
        f"{context.actor.id} purged {deleted} messages.",
    )

    if not silent:
        await context.client.send_message(
            context.chat_id,
            f"Purge complete. {deleted} messages were deleted.",
        )


def register_purge_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "del",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        requires_reply=True,
        summary="Delete the message you replied to.",
        source=_SOURCE,
    )
    async def delete_command(context: Any) -> None:
        replied = getattr(context.message, "reply_to_message", None)

        if replied is None:
            await context.reply("Reply to the message you want to delete.")
            return

        try:
            await replied.delete()
        except Exception:
            await context.reply("I could not delete that message.")
            return

        await context.delete_command()

    @registry.command(
        "purge",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        requires_reply=True,
        summary="Delete every message from the replied message onwards.",
        source=_SOURCE,
    )
    async def purge_command(context: Any) -> None:
        await _purge(context, silent=False)

    @registry.command(
        "spurge",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        requires_reply=True,
        summary="Purge without a confirmation message.",
        source=_SOURCE,
    )
    async def silent_purge_command(context: Any) -> None:
        await _purge(context, silent=True)

    @registry.command(
        "purgefrom",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        requires_reply=True,
        summary="Mark where a ranged purge should start.",
        source=_SOURCE,
    )
    async def purge_from_command(context: Any) -> None:
        replied = getattr(context.message, "reply_to_message", None)

        if replied is None:
            await context.reply(
                "Reply to the oldest message you want to delete."
            )
            return

        await context.purge_repository.set_marker(
            chat_id=context.chat_id,
            user_id=context.actor.id,
            from_message_id=replied.id,
        )

        await context.reply(
            "Purge start marked. Now reply to the last message with /purgeto."
        )

    @registry.command(
        "purgeto",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        requires_reply=True,
        summary="Complete a ranged purge.",
        source=_SOURCE,
    )
    async def purge_to_command(context: Any) -> None:
        replied = getattr(context.message, "reply_to_message", None)

        if replied is None:
            await context.reply(
                "Reply to the last message you want to delete."
            )
            return

        start_id = await context.purge_repository.take_marker(
            context.chat_id,
            context.actor.id,
        )

        if start_id is None:
            await context.reply(
                "Use /purgefrom on the first message before using /purgeto."
            )
            return

        if replied.id < start_id:
            await context.reply(
                "The /purgeto message must come after the /purgefrom message."
            )
            return

        deleted = await _delete_range(context, start_id, replied.id)
        await context.delete_command()

        await context.client.send_message(
            context.chat_id,
            f"Purge complete. {deleted} messages were deleted.",
        )

        await context.log_event(
            "admin",
            f"{context.actor.id} completed a ranged purge of "
            f"{deleted} messages.",
        )
