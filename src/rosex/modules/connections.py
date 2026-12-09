from __future__ import annotations

from typing import Any

from rosex.telegram.registry import CommandRegistry
from rosex.ui.connect_panel import (
    panel_keyboard,
    panel_text,
    resolve_access,
)


_SOURCE = "https://missrose.org/docs/basics/connections"


def _display_name(user: Any) -> str:
    first = getattr(user, "first_name", "") or ""
    last = getattr(user, "last_name", "") or ""
    return f"{first} {last}".strip() or "Unknown"


def _is_group(chat: Any) -> bool:
    return "group" in str(getattr(chat, "type", "")).lower()


def _identifier(value: str) -> int | str:
    value = value.strip()

    if value.lstrip("-").isdigit():
        return int(value)

    return value


async def _get_group(client: Any, identifier: int | str) -> Any | None:
    try:
        chat = await client.get_chat(identifier)
    except Exception:
        return None

    if not _is_group(chat):
        return None

    return chat


async def _user_can_see_group(client: Any, chat_id: int, user_id: int) -> bool:
    """Allow members, admins and owners to connect.

    Telegram returns a chat-member object for users who are in the group.
    Left, kicked, banned and missing users are rejected.
    """

    try:
        member = await client.get_chat_member(chat_id, user_id)
    except Exception:
        return False

    status = str(getattr(member, "status", "")).casefold()

    if any(blocked in status for blocked in ("left", "kicked", "banned")):
        return False

    return bool(status)


async def _send_panel(context: Any, chat_id: int, chat_title: str | None) -> None:
    access = await resolve_access(context.client, chat_id, context.actor.id)

    await context.reply(
        panel_text(
            chat_title=chat_title,
            chat_id=chat_id,
            access=access,
            user_name=_display_name(context.actor),
            user_id=context.actor.id,
        ),
        reply_markup=panel_keyboard(context.settings, chat_id, access),
    )


async def _connect_to_chat(context: Any, chat: Any) -> None:
    if not await _user_can_see_group(context.client, chat.id, context.actor.id):
        await context.reply(
            "**Connection declined**\n"
            "\n"
            "You must be a member of the target group to open its ROSE X "
            "command panel.\n"
            "\n"
            f"• **Your user ID:** `{context.actor.id}`\n"
            f"• **Chat ID:** `{chat.id}`"
        )
        return

    await context.connection_repository.connect(
        user_id=context.actor.id,
        chat_id=chat.id,
        chat_title=getattr(chat, "title", None),
    )

    await _send_panel(context, chat.id, getattr(chat, "title", None))


def register_connection_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "connect",
        disableable=True,
        summary="Connect your private chat to a group and open its command panel.",
        source=_SOURCE,
    )
    async def connect_command(context: Any) -> None:
        target = context.parsed.arguments.strip()

        if context.actor is None:
            await context.reply("I could not identify your account.")
            return

        if not context.is_private_message:
            if target:
                chat = await _get_group(context.client, _identifier(target))

                if chat is None:
                    await context.reply(
                        "**Group not found**\n"
                        "\n"
                        "Use a valid group ID or username. Supergroup IDs "
                        "usually begin with `-100`."
                    )
                    return
            else:
                chat = context.message_chat

            if not _is_group(chat):
                await context.reply("This command can only connect to a group.")
                return

            if not await _user_can_see_group(context.client, chat.id, context.actor.id):
                await context.reply(
                    "**Connection declined**\n"
                    "\n"
                    "Only current group members can open this group's ROSE X "
                    "command panel.\n"
                    "\n"
                    f"• **Your user ID:** `{context.actor.id}`\n"
                    f"• **Chat ID:** `{chat.id}`"
                )
                return

            await context.connection_repository.connect(
                user_id=context.actor.id,
                chat_id=chat.id,
                chat_title=getattr(chat, "title", None),
            )

            await _send_panel(context, chat.id, getattr(chat, "title", None))
            return

        if target:
            chat = await _get_group(context.client, _identifier(target))

            if chat is None:
                await context.reply(
                    "**Group not found**\n"
                    "\n"
                    "Use a valid group ID or username. Example:\n"
                    "`/connect -1001234567890`"
                )
                return

            await _connect_to_chat(context, chat)
            return

        record = await context.connection_repository.get(context.actor.id)

        if record is None:
            await context.reply(
                "**No connected group**\n"
                "\n"
                "Connect to a group with one of these methods:\n"
                "\n"
                "• Run `/connect` inside the group.\n"
                "• Send `/connect <group_id>` here in private.\n"
                "\n"
                "Example:\n"
                "`/connect -1001234567890`"
            )
            return

        if not await _user_can_see_group(context.client, record.chat_id, context.actor.id):
            await context.connection_repository.disconnect(context.actor.id)
            await context.reply(
                "**Connection removed**\n"
                "\n"
                "You are no longer a member of the connected group, so ROSE X "
                "removed the connection."
            )
            return

        await _send_panel(context, record.chat_id, record.chat_title)

    @registry.command(
        "disconnect",
        private_only=True,
        summary="Disconnect your private chat from the selected group.",
        source=_SOURCE,
    )
    async def disconnect_command(context: Any) -> None:
        if context.actor is None:
            await context.reply("I could not identify your account.")
            return

        record = await context.connection_repository.disconnect(context.actor.id)

        if record is None:
            await context.reply("You are not connected to any group.")
            return

        await context.reply(
            "**Disconnected**\n"
            "\n"
            f"• **Group:** {record.chat_title or record.chat_id}\n"
            f"• **Chat ID:** `{record.chat_id}`"
        )

    @registry.command(
        "connection",
        disableable=True,
        summary="Show the current connection and permission-based command panel.",
        source=_SOURCE,
    )
    async def connection_command(context: Any) -> None:
        if context.actor is None:
            await context.reply("I could not identify your account.")
            return

        record = await context.connection_repository.get(context.actor.id)

        if record is None:
            await context.reply(
                "**No connected group**\n"
                "\n"
                "Use `/connect` inside a group, or send "
                "`/connect <group_id>` here in private."
            )
            return

        if not await _user_can_see_group(context.client, record.chat_id, context.actor.id):
            await context.connection_repository.disconnect(context.actor.id)
            await context.reply(
                "**Connection removed**\n"
                "\n"
                "You are no longer a member of that group."
            )
            return

        await _send_panel(context, record.chat_id, record.chat_title)

    @registry.command(
        "reconnect",
        private_only=True,
        summary="Reopen the connected group panel.",
        source=_SOURCE,
    )
    async def reconnect_command(context: Any) -> None:
        if context.actor is None:
            await context.reply("I could not identify your account.")
            return

        record = await context.connection_repository.get(context.actor.id)

        if record is None:
            await context.reply(
                "There is no previous connection to restore. Use "
                "`/connect <group_id>` first."
            )
            return

        if not await _user_can_see_group(context.client, record.chat_id, context.actor.id):
            await context.connection_repository.disconnect(context.actor.id)
            await context.reply(
                "**Connection removed**\n"
                "\n"
                "You are no longer a member of that group."
            )
            return

        await _send_panel(context, record.chat_id, record.chat_title)
