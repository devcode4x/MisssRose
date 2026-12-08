from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from rosex.models import PurgeMarker
from rosex.telegram.permissions import is_owner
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
    if end_id < start_id:
        start_id, end_id = end_id, start_id

    total = end_id - start_id + 1

    if total > _MAX_PURGE:
        end_id = start_id + _MAX_PURGE - 1

    deleted = 0
    message_ids = list(range(start_id, end_id + 1))

    for index in range(0, len(message_ids), 100):
        chunk = message_ids[index : index + 100]

        try:
            result = await context.client.delete_messages(context.chat_id, chunk)
        except Exception:
            continue

        if isinstance(result, int):
            deleted += result
        else:
            deleted += len(chunk)

    return deleted


async def _send_purge_complete(context: Any, deleted: int) -> None:
    await context.client.send_message(
        context.chat_id,
        "**Purge complete**\n"
        "\n"
        f"• **Messages deleted:** `{deleted}`\n"
        f"• **Requested by:** `{context.actor.id}`",
    )


async def _purge(context: Any, *, silent: bool) -> None:
    replied = getattr(context.message, "reply_to_message", None)

    if replied is None:
        await context.reply("Reply to the message where the purge should begin.")
        return

    if _too_old(replied):
        await context.reply(
            "I cannot purge from that message because Telegram does not allow "
            "bots to delete messages older than two days."
        )
        return

    argument = context.parsed.arguments.strip()
    start_id = replied.id
    end_id = context.message.id

    if argument:
        try:
            amount = int(argument)
        except ValueError:
            await context.reply("Use `/purge` or `/purge <number>`.")
            return

        if amount <= 0:
            await context.reply("The purge count must be greater than zero.")
            return

        end_id = min(context.message.id, replied.id + amount - 1)

    deleted = await _delete_range(context, start_id, end_id)
    await context.delete_command()

    if not silent:
        await _send_purge_complete(context, deleted)

    await context.log_event(
        "admin",
        f"{context.actor.id} purged {deleted} messages.",
    )


def register_purge_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "del",
        aliases=("delete",),
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        requires_reply=True,
        summary="Delete the replied message.",
        source=_SOURCE,
    )
    async def delete_command(context: Any) -> None:
        replied = getattr(context.message, "reply_to_message", None)

        if replied is None:
            await context.reply("Reply to the message you want me to delete.")
            return

        try:
            await replied.delete()
        except Exception:
            await context.reply("I could not delete that message.")
            return

        await context.delete_command()

        await context.log_event(
            "admin",
            f"{context.actor.id} deleted message {replied.id}.",
        )

    @registry.command(
        "purge",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        requires_reply=True,
        summary="Delete messages from the replied message up to the command.",
        source=_SOURCE,
    )
    async def purge_command(context: Any) -> None:
        await _purge(context, silent=False)

    @registry.command(
        "spurge",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        requires_reply=True,
        summary="Silently purge messages.",
        source=_SOURCE,
    )
    async def silent_purge_command(context: Any) -> None:
        await _purge(context, silent=True)

    @registry.command(
        "purgefrom",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        requires_reply=True,
        summary="Mark where a ranged purge should begin.",
        source=_SOURCE,
    )
    async def purge_from_command(context: Any) -> None:
        replied = getattr(context.message, "reply_to_message", None)

        if replied is None:
            await context.reply("Reply to the first message in the purge range.")
            return

        if _too_old(replied):
            await context.reply(
                "I cannot start from that message because it is older than "
                "Telegram's two-day deletion limit."
            )
            return

        marker = await context.session.get(
            PurgeMarker,
            (context.chat_id, context.actor.id),
        )

        if marker is None:
            marker = PurgeMarker(
                chat_id=context.chat_id,
                user_id=context.actor.id,
                from_message_id=replied.id,
            )
            context.session.add(marker)
        else:
            marker.from_message_id = replied.id

        await context.delete_command()

        await context.reply(
            "**Purge start saved**\n"
            "\n"
            f"• **Start message ID:** `{replied.id}`\n"
            "\n"
            "Reply to the last message with `/purgeto` to delete the range."
        )

    @registry.command(
        "purgeto",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        requires_reply=True,
        summary="Delete from a saved purge marker to the replied message.",
        source=_SOURCE,
    )
    async def purge_to_command(context: Any) -> None:
        replied = getattr(context.message, "reply_to_message", None)

        if replied is None:
            await context.reply("Reply to the last message in the purge range.")
            return

        marker = await context.session.get(
            PurgeMarker,
            (context.chat_id, context.actor.id),
        )

        if marker is None:
            await context.reply(
                "No purge start is saved. Reply to the first message with "
                "`/purgefrom` first."
            )
            return

        deleted = await _delete_range(
            context,
            marker.from_message_id,
            replied.id,
        )
        await context.session.delete(marker)
        await context.delete_command()
        await _send_purge_complete(context, deleted)

        await context.log_event(
            "admin",
            f"{context.actor.id} ranged-purged {deleted} messages.",
        )

    @registry.command(
        "purgeall",
        required_right=AdminRight.OWNER,
        group_only=True,
        summary="Delete every recent removable message. Group owner only.",
        source=_SOURCE,
    )
    async def purge_all_command(context: Any) -> None:
        try:
            member = await context.client.get_chat_member(
                context.chat_id,
                context.actor.id,
            )
        except Exception:
            await context.reply("I could not verify your owner permissions.")
            return

        if not is_owner(getattr(member, "status", None)):
            await context.reply(
                "**Purge declined**\n"
                "\n"
                "`/purgeall` is restricted to the group owner because it can "
                "remove every recent message ROSE X is able to delete.\n"
                "\n"
                f"• **Your user ID:** `{context.actor.id}`\n"
                f"• **Chat ID:** `{context.chat_id}`"
            )
            return

        if context.parsed.arguments.strip().casefold() != "confirm":
            await context.reply(
                "**Confirm full purge**\n"
                "\n"
                "This will delete every recent message ROSE X can remove in "
                "this chat, up to Telegram's two-day deletion limit.\n"
                "\n"
                "Send `/purgeall confirm` to continue."
            )
            return

        end_id = context.message.id
        start_id = max(1, end_id - _MAX_PURGE + 1)

        deleted = await _delete_range(context, start_id, end_id)
        await context.delete_command()

        await context.client.send_message(
            context.chat_id,
            "**Full purge complete**\n"
            "\n"
            f"• **Messages deleted:** `{deleted}`\n"
            f"• **Requested by:** `{context.actor.id}`\n"
            "\n"
            "Telegram does not allow bots to delete messages older than two "
            "days, so older messages were skipped.",
        )

        await context.log_event(
            "admin",
            f"{context.actor.id} ran /purgeall and deleted {deleted} messages.",
    )
