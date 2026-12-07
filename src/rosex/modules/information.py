from __future__ import annotations

from typing import Any

from rosex.telegram.registry import CommandRegistry
from rosex.telegram.targets import TargetError, resolve_target

_SOURCE = "https://missrose.org/docs/basics/info/"


def _display_name(user: Any) -> str:
    first_name = getattr(user, "first_name", "") or ""
    last_name = getattr(user, "last_name", "") or ""
    full_name = f"{first_name} {last_name}".strip()
    return full_name or "Unknown"


def register_information_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "id",
        group_only=False,
        disableable=True,
        summary="Show a user or chat ID.",
        source=_SOURCE,
    )
    async def id_command(context: Any) -> None:
        try:
            target = await resolve_target(
                context.client,
                context.message,
                context.parsed.arguments,
                required=False,
            )
        except TargetError as error:
            await context.reply(str(error))
            return

        if target is not None:
            await context.user_repository.observe(target.user)
            await context.reply(
                f"User: {_display_name(target.user)}\n"
                f"User ID: {target.user.id}"
            )
            return

        await context.reply(
            f"Chat: {getattr(context.chat, 'title', None) or 'Private chat'}\n"
            f"Chat ID: {context.chat.id}"
        )

    @registry.command(
        "info",
        group_only=False,
        disableable=True,
        summary="Show available information about a user.",
        source=_SOURCE,
    )
    async def info_command(context: Any) -> None:
        try:
            target = await resolve_target(
                context.client,
                context.message,
                context.parsed.arguments,
                required=False,
            )
        except TargetError as error:
            await context.reply(str(error))
            return

        user = target.user if target is not None else context.actor

        if user is None:
            await context.reply(
                "I could not identify the user behind this message."
            )
            return

        await context.user_repository.observe(user)

        username = getattr(user, "username", None)
        lines = [
            f"Name: {_display_name(user)}",
            f"User ID: {user.id}",
            f"Username: @{username}" if username else "Username: Not set",
            f"Bot account: {'Yes' if getattr(user, 'is_bot', False) else 'No'}",
        ]

        if context.is_group:
            try:
                member = await context.client.get_chat_member(
                    context.chat.id,
                    user.id,
                )
                lines.append(
                    f"Chat status: {str(member.status).split('.')[-1].title()}"
                )
                custom_title = getattr(member, "custom_title", None)
                if custom_title:
                    lines.append(f"Administrator title: {custom_title}")
            except Exception:
                lines.append("Chat status: Unavailable")

        await context.reply("\n".join(lines))
