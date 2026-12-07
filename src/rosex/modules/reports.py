from __future__ import annotations

from typing import Any

from vekgram.enums import ChatMembersFilter

from rosex.services.moderation import display_name
from rosex.telegram.permissions import is_administrator
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/moderation/reports"
_TRUE = {"on", "yes", "true"}
_FALSE = {"off", "no", "false"}


async def _report(context: Any) -> None:
    settings = await context.chat_settings()

    if not settings.reports_enabled:
        return

    member = await context.client.get_chat_member(
        context.chat_id,
        context.actor.id,
    )

    if is_administrator(getattr(member, "status", None)):
        return

    replied = getattr(context.message, "reply_to_message", None)

    if replied is None:
        await context.reply(
            "Reply to the message you want to report."
        )
        return

    reported = getattr(replied, "from_user", None)

    if reported is None:
        await context.reply("I could not identify the reported user.")
        return

    if reported.id == context.bot_user.id:
        await context.reply("ROSE X cannot be reported.")
        return

    reported_member = await context.client.get_chat_member(
        context.chat_id,
        reported.id,
    )

    if is_administrator(getattr(reported_member, "status", None)):
        await context.reply("Administrators cannot be reported.")
        return

    mentions: list[str] = []

    async for admin in context.client.get_chat_members(
        context.chat_id,
        filter=ChatMembersFilter.ADMINISTRATORS,
    ):
        user = getattr(admin, "user", None)
        if user is None or getattr(user, "is_bot", False):
            continue
        if getattr(admin, "privileges", None) and getattr(
            admin.privileges, "is_anonymous", False
        ):
            continue
        mentions.append(f"[\u2060](tg://user?id={user.id})")

    await replied.reply(
        "".join(mentions)
        + f"\nReported by {display_name(context.actor)}.\n"
        "The administrators have been notified."
    )

    await context.log_event(
        "reports",
        f"{display_name(context.actor)} reported "
        f"{display_name(reported)} ({reported.id}).",
    )


def register_report_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "report",
        group_only=True,
        requires_reply=True,
        summary="Notify the administrators about a message.",
        source=_SOURCE,
    )
    async def report_command(context: Any) -> None:
        await _report(context)

    @registry.command(
        "admin",
        group_only=True,
        requires_reply=True,
        summary="Notify the administrators about a message.",
        source=_SOURCE,
    )
    async def admin_report_command(context: Any) -> None:
        await _report(context)

    @registry.command(
        "reports",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Enable or disable user reports.",
        source=_SOURCE,
    )
    async def reports_command(context: Any) -> None:
        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = "enabled" if settings.reports_enabled else "disabled"
            await context.reply(f"User reports are currently {state}.")
            return

        if value in _TRUE:
            settings.reports_enabled = True
            await context.reply("User reports are now enabled.")
        elif value in _FALSE:
            settings.reports_enabled = False
            await context.reply("User reports are now disabled.")
        else:
            await context.reply("Use on/off, yes/no or true/false.")
            return

        await context.log_event(
            "settings",
            f"User reports set to {settings.reports_enabled}.",
        )
