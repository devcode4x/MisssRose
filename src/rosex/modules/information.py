from __future__ import annotations

from typing import Any

from rosex.telegram.registry import CommandRegistry
from rosex.telegram.targets import TargetError, resolve_target
from rosex.ui import keyboards, pages

_SOURCE = "https://missrose.org/docs/basics/info/"


def _display_name(user: Any) -> str:
    first_name = getattr(user, "first_name", "") or ""
    last_name = getattr(user, "last_name", "") or ""
    full_name = f"{first_name} {last_name}".strip()
    return full_name or "Unknown"


async def _member_status(context: Any, user_id: int) -> str | None:
    if context.is_private_message:
        return None

    try:
        member = await context.client.get_chat_member(context.chat_id, user_id)
    except Exception:
        return None

    status = getattr(member, "status", None)

    return str(status).split(".")[-1].replace("_", " ").title() if status is not None else None


def register_information_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "id",
        group_only=False,
        disableable=True,
        summary="Show copyable user, chat and message identifiers.",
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

        user = target.user if target is not None else context.actor

        if user is None:
            await context.reply(
                "**User not found**\n\n"
                "Reply to a message, pass a numeric user ID, or use a username."
            )
            return

        await context.user_repository.observe(user)

        chat = context.chat
        chat_id = getattr(chat, "id", None)
        chat_title = getattr(chat, "title", None) or getattr(chat, "first_name", None)

        await context.reply(
            pages.user_info_text(
                user_id=user.id,
                full_name=_display_name(user),
                username=getattr(user, "username", None),
                is_bot=bool(getattr(user, "is_bot", False)),
                chat_id=chat_id,
                chat_title=chat_title,
                status=await _member_status(context, user.id),
            ),
            reply_markup=keyboards.info_keyboard(
                context.settings.telegram_bot_token,
                user_id=user.id,
                chat_id=chat_id,
            ),
        )

    @registry.command(
        "info",
        aliases=("userinfo",),
        group_only=False,
        disableable=True,
        summary="Show detailed information about a user.",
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
                "**User not found**\n\n"
                "Reply to a message, pass a numeric user ID, or use a username."
            )
            return

        await context.user_repository.observe(user)

        chat = context.chat
        chat_id = getattr(chat, "id", None)

        warning_count: int | None = None
        warning_limit: int | None = None

        if chat_id is not None and not context.is_private_message:
            settings = await context.chat_settings()
            warning_count = await context.warning_repository.count_active(
                chat_id,
                user.id,
            )
            warning_limit = settings.warn_limit

        await context.reply(
            pages.user_info_text(
                user_id=user.id,
                full_name=_display_name(user),
                username=getattr(user, "username", None),
                is_bot=bool(getattr(user, "is_bot", False)),
                chat_id=chat_id,
                chat_title=getattr(chat, "title", None),
                status=await _member_status(context, user.id),
                warning_count=warning_count,
                warning_limit=warning_limit,
            ),
            reply_markup=keyboards.info_keyboard(
                context.settings.telegram_bot_token,
                user_id=user.id,
                chat_id=chat_id,
            ),
                        )
