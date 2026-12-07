from __future__ import annotations

from typing import Any

from rosex.services.logging import (
    CATEGORY_DESCRIPTIONS,
    VALID_CATEGORIES,
)
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/moderation/log-channels"


def _forwarded_channel(message: Any) -> tuple[int, str | None] | None:
    origin = getattr(message, "forward_origin", None)

    if origin is None:
        return None

    chat = getattr(origin, "chat", None)

    if chat is None:
        return None

    if "channel" not in str(getattr(chat, "type", "")).lower():
        return None

    return chat.id, getattr(chat, "title", None)


def register_log_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "setlog",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        summary="Connect a log channel to this group.",
        source=_SOURCE,
    )
    async def set_log_command(context: Any) -> None:
        forwarded = _forwarded_channel(context.message)

        if forwarded is None:
            await context.reply(
                "Send /setlog inside your log channel, then forward that "
                "message into this group."
            )
            return

        channel_id, channel_title = forwarded

        try:
            member = await context.client.get_chat_member(
                channel_id,
                context.bot_user.id,
            )
        except Exception:
            await context.reply(
                "I am not in that channel. Add ROSE X as a channel "
                "administrator and try again."
            )
            return

        from rosex.telegram.permissions import is_administrator

        if not is_administrator(getattr(member, "status", None)):
            await context.reply(
                "ROSE X must be an administrator in the log channel."
            )
            return

        await context.log_repository.set_channel(
            chat_id=context.chat_id,
            channel_id=channel_id,
            channel_title=channel_title,
        )

        await context.reply(
            f"Logging is now enabled in {channel_title or channel_id}."
        )

    @registry.command(
        "unsetlog",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Stop logging this group.",
        source=_SOURCE,
    )
    async def unset_log_command(context: Any) -> None:
        removed = await context.log_repository.unset(context.chat_id)

        if not removed:
            await context.reply("This chat is not being logged.")
            return

        settings = await context.chat_settings()
        settings.silent_actions = False
        from sqlalchemy import select
        from rosex.models_automod import AntifloodSettings, BlocklistEntry, LockSetting
        antiflood = await context.session.get(AntifloodSettings, context.chat_id)
        if antiflood is not None:
            antiflood.silent = False
            antiflood.silent_requested = False
        lock_rows = await context.session.execute(select(LockSetting).where(LockSetting.chat_id == context.chat_id))
        for lock in lock_rows.scalars().all():
            if lock.mode.startswith("s"):
                lock.mode = lock.mode[1:]
        block_rows = await context.session.execute(select(BlocklistEntry).where(BlocklistEntry.chat_id == context.chat_id))
        for entry in block_rows.scalars().all():
            entry.silent = False
        await context.reply("This chat will no longer be logged.")

    @registry.command(
        "logchannel",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Show the current log channel.",
        source=_SOURCE,
    )
    async def log_channel_command(context: Any) -> None:
        record = await context.log_repository.get(context.chat_id)

        if record is None:
            await context.reply("This chat is not being logged.")
            return

        categories = ", ".join(record.categories) or "none"

        await context.reply(
            "Log channel:\n"
            f"Name: {record.channel_title or 'Unknown'}\n"
            f"Channel ID: {record.channel_id}\n"
            f"Categories: {categories}"
        )

    @registry.command(
        "logcategories",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="List the available log categories.",
        source=_SOURCE,
    )
    async def log_categories_command(context: Any) -> None:
        lines = ["Available log categories:"]

        for category in VALID_CATEGORIES:
            lines.append(f"- {category}: {CATEGORY_DESCRIPTIONS[category]}")

        await context.reply("\n".join(lines))

    @registry.command(
        "log",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Enable one or more log categories.",
        source=_SOURCE,
    )
    async def log_command(context: Any) -> None:
        record = await context.log_repository.get(context.chat_id)

        if record is None:
            await context.reply(
                "Set a log channel with /setlog before changing categories."
            )
            return

        requested = [token.casefold() for token in context.parsed.tokens]

        if not requested:
            await context.reply(
                "Provide one or more categories, for example: /log admin user"
            )
            return

        unknown = [item for item in requested if item not in VALID_CATEGORIES]

        if unknown:
            await context.reply(
                f"Unknown categories: {', '.join(unknown)}"
            )
            return

        categories = set(record.categories) | set(requested)
        record.categories = [
            category
            for category in VALID_CATEGORIES
            if category in categories
        ]

        await context.reply(
            f"Now logging: {', '.join(record.categories)}"
        )

    @registry.command(
        "nolog",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Disable one or more log categories.",
        source=_SOURCE,
    )
    async def no_log_command(context: Any) -> None:
        record = await context.log_repository.get(context.chat_id)

        if record is None:
            await context.reply(
                "Set a log channel with /setlog before changing categories."
            )
            return

        requested = [token.casefold() for token in context.parsed.tokens]

        if not requested:
            await context.reply(
                "Provide one or more categories, "
                "for example: /nolog settings"
            )
            return

        unknown = [item for item in requested if item not in VALID_CATEGORIES]

        if unknown:
            await context.reply(
                f"Unknown categories: {', '.join(unknown)}"
            )
            return

        remaining = set(record.categories) - set(requested)
        record.categories = [
            category
            for category in VALID_CATEGORIES
            if category in remaining
        ]

        await context.reply(
            "Now logging: "
            + (", ".join(record.categories) or "nothing")
        )
