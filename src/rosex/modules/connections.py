from __future__ import annotations

from typing import Any

from rosex.telegram.permissions import is_administrator
from rosex.telegram.registry import CommandRegistry
from rosex.ui.buttons import danger_button
from rosex.ui.connect_panel import panel_keyboard, panel_text, resolve_access

from vekgram.types import InlineKeyboardMarkup

_SOURCE = "https://missrose.org/docs/basics/connections"


def _display_name(user: Any) -> str:
    first = getattr(user, "first_name", "") or ""
    last = getattr(user, "last_name", "") or ""
    return f"{first} {last}".strip() or "Unknown"


async def _user_is_admin(client: Any, chat_id: int, user_id: int) -> bool:
    try:
        member = await client.get_chat_member(chat_id, user_id)
    except Exception:
        return False

    return is_administrator(getattr(member, "status", None))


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


def register_connection_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "connect",
        disableable=True,
        summary="Connect your private chat to a group and open its panel.",
        source=_SOURCE,
    )
    async def connect_command(context: Any) -> None:
        target = context.parsed.arguments.strip()

        if not context.is_private_message:
            chat_id = context.message_chat.id
            chat_title = getattr(context.message_chat, "title", None)

            if target:
                identifier: int | str = (
                    int(target) if target.lstrip("-").isdigit() else target
                )

                try:
                    chat = await context.client.get_chat(identifier)
                except Exception:
                    await context.reply(
                        "**Chat not found**\n\n"
                        "Check the ID. Supergroup IDs begin with `-100`."
                    )
                    return

                if "group" not in str(getattr(chat, "type", "")).lower():
                    await context.reply("You can only connect to a group.")
                    return

                if not await _user_is_admin(
                    context.client, chat.id, context.actor.id
                ):
                    await context.reply(
                        "Only administrators of that group can connect to it."
                    )
                    return

                chat_id = chat.id
                chat_title = getattr(chat, "title", None)

            if not await _user_is_admin(context.client, chat_id, context.actor.id):
                await context.reply(
                    "**Connection declined**\n\n"
                    "Only administrators of this group can connect to it.\n\n"
                    f"**Your user ID:** `{context.actor.id}`"
                )
                return

            await context.connection_repository.connect(
                user_id=context.actor.id,
                chat_id=chat_id,
                chat_title=chat_title,
            )

            username = getattr(context.bot_user, "username", "")
            keyboard = InlineKeyboardMarkup(
                [
                    [
                        danger_button(
                            "Open the control panel",
                            url=(
                                f"https://t.me/{username}"
                                f"?start=connect_{chat_id}"
                            ),
                        )
                    ]
                ]
            )

            await context.reply(
                "**Connection ready**\n"
                "\n"
                f"• **Group:** {chat_title or chat_id}\n"
                f"• **Chat ID:** `{chat_id}`\n"
                f"• **Connected as:** {_display_name(context.actor)} "
                f"(`{context.actor.id}`)\n"
                "\n"
                "Tap the button below to continue privately, where you will "
                "see every command your rights allow.",
                reply_markup=keyboard,
            )
            return

        if not target:
            record = await context.connection_repository.get(context.actor.id)

            if record is None:
                await context.reply(
                    "**No group selected**\n\n"
                    "Send the group ID, for example:\n"
                    "`/connect -1001234567890`\n\n"
                    "Or run `/connect` inside the group itself."
                )
                return

            if not await _user_is_admin(
                context.client, record.chat_id, context.actor.id
            ):
                await context.connection_repository.disconnect(context.actor.id)
                await context.reply(
                    "You are no longer an administrator in that group, so the "
                    "connection was removed."
                )
                return

            await _send_panel(context, record.chat_id, record.chat_title)
            return

        identifier = int(target) if target.lstrip("-").isdigit() else target

        try:
            chat = await context.client.get_chat(identifier)
        except Exception:
            await context.reply(
                "**Chat not found**\n\n"
                "Check the ID. Supergroup IDs begin with `-100`."
            )
            return

        if "group" not in str(getattr(chat, "type", "")).lower():
            await context.reply("You can only connect to a group.")
            return

        if not await _user_is_admin(context.client, chat.id, context.actor.id):
            await context.reply(
                "Only administrators of that group can connect to it."
            )
            return

        await context.connection_repository.connect(
            user_id=context.actor.id,
            chat_id=chat.id,
            chat_title=getattr(chat, "title", None),
        )

        await _send_panel(context, chat.id, getattr(chat, "title", None))

    @registry.command(
        "disconnect",
        private_only=True,
        summary="Disconnect from the connected group.",
        source=_SOURCE,
    )
    async def disconnect_command(context: Any) -> None:
        record = await context.connection_repository.disconnect(context.actor.id)

        if record is None:
            await context.reply("You are not connected to any group.")
            return

        await context.reply(
            "**Disconnected**\n\n"
            f"• **Group:** {record.chat_title or record.chat_id}\n"
            f"• **Chat ID:** `{record.chat_id}`"
        )

    @registry.command(
        "connection",
        disableable=True,
        summary="Show your current connection and its command panel.",
        source=_SOURCE,
    )
    async def connection_command(context: Any) -> None:
        record = await context.connection_repository.get(context.actor.id)

        if record is None:
            await context.reply(
                "You are not connected to any group. Use `/connect` inside a "
                "group, or `/connect <chat id>` here."
            )
            return

        await _send_panel(context, record.chat_id, record.chat_title)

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
                "There is no previous connection to restore. Use `/connect` "
                "with a group ID."
            )
            return

        if not await _user_is_admin(
            context.client, record.chat_id, context.actor.id
        ):
            await context.connection_repository.disconnect(context.actor.id)
            await context.reply(
                "You are no longer an administrator in that group, so the "
                "connection was removed."
            )
            return

        await _send_panel(context, record.chat_id, record.chat_title)
