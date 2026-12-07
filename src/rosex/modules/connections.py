from __future__ import annotations

from typing import Any

from vekgram.enums import ButtonStyle
from vekgram.types import InlineKeyboardButton, InlineKeyboardMarkup

from rosex.telegram.permissions import is_administrator
from rosex.telegram.registry import CommandRegistry

_SOURCE = "https://missrose.org/docs/basics/connections"


async def _user_is_admin(client: Any, chat_id: int, user_id: int) -> bool:
    try:
        member = await client.get_chat_member(chat_id, user_id)
    except Exception:
        return False
    return is_administrator(getattr(member, "status", None))


def register_connection_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "connect",
        disableable=True,
        summary="Connect your private chat to a group.",
        source=_SOURCE,
    )
    async def connect_command(context: Any) -> None:
        target = context.parsed.arguments.strip()

        if not context.is_private_message:
            if not target:
                username = getattr(context.bot_user, "username", "")
                keyboard = InlineKeyboardMarkup(
                    [[
                        InlineKeyboardButton(
                            "Connect in private",
                            url=(
                                f"https://t.me/{username}"
                                f"?start=connect_{context.chat_id}"
                            ),
                            style=ButtonStyle.PRIMARY,
                        )
                    ]]
                )
                await context.connection_repository.connect(
                    user_id=context.actor.id,
                    chat_id=context.chat_id,
                    chat_title=context.chat_title,
                )
                await context.reply(
                    "Tap the button below to continue in a private chat.",
                    reply_markup=keyboard,
                )
                return

            await context.reply(
                "Use /connect without arguments inside a group, "
                "or provide the group ID in a private chat."
            )
            return

        if not target:
            await context.reply(
                "Provide the group ID or username, for example:\n"
                "/connect -1001234567890"
            )
            return

        identifier: int | str = (
            int(target)
            if target.lstrip("-").isdigit()
            else target
        )

        try:
            chat = await context.client.get_chat(identifier)
        except Exception:
            await context.reply(
                "Chat not found. Remember that group IDs begin with -100."
            )
            return

        if "group" not in str(getattr(chat, "type", "")).lower():
            await context.reply("You can only connect to a group.")
            return

        if not await _user_is_admin(
            context.client,
            chat.id,
            context.actor.id,
        ):
            await context.reply(
                "Only administrators of that group can connect to it."
            )
            return

        await context.connection_repository.connect(
            user_id=context.actor.id,
            chat_id=chat.id,
            chat_title=getattr(chat, "title", None),
        )

        await context.reply(
            f"Connected to {getattr(chat, 'title', chat.id)}.\n"
            "Configuration commands sent here now apply to that group."
        )

    @registry.command(
        "disconnect",
        private_only=True,
        summary="Disconnect from the connected group.",
        source=_SOURCE,
    )
    async def disconnect_command(context: Any) -> None:
        record = await context.connection_repository.disconnect(
            context.actor.id
        )

        if record is None:
            await context.reply("You are not connected to any group.")
            return

        await context.reply(
            f"Disconnected from {record.chat_title or record.chat_id}."
        )

    @registry.command(
        "connection",
        disableable=True,
        summary="Show your current connection.",
        source=_SOURCE,
    )
    async def connection_command(context: Any) -> None:
        record = await context.connection_repository.get(context.actor.id)

        if record is None:
            await context.reply("You are not connected to any group.")
            return

        await context.reply(
            "Current connection:\n"
            f"Group: {record.chat_title or 'Unknown'}\n"
            f"Chat ID: {record.chat_id}"
        )

    @registry.command(
        "reconnect",
        private_only=True,
        summary="Reconnect to your most recent group.",
        source=_SOURCE,
    )
    async def reconnect_command(context: Any) -> None:
        record = await context.connection_repository.get(context.actor.id)

        if record is None:
            await context.reply(
                "There is no previous connection to restore. "
                "Use /connect with a group ID."
            )
            return

        if not await _user_is_admin(
            context.client,
            record.chat_id,
            context.actor.id,
        ):
            await context.connection_repository.disconnect(context.actor.id)
            await context.reply(
                "You are no longer an administrator in that group, "
                "so the connection was removed."
            )
            return

        await context.reply(
            f"Still connected to {record.chat_title or record.chat_id}."
        )
