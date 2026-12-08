from __future__ import annotations

from typing import Any

from rosex.models import DEFAULT_LOG_CATEGORIES, LogChannel
from rosex.services.logging import (
    CATEGORY_DESCRIPTIONS,
    VALID_CATEGORIES,
)
from rosex.telegram.permissions import is_owner
from rosex.telegram.registry import AdminRight, CommandRegistry


_SOURCE = "https://missrose.org/docs/moderation/log-channels"
_TRUE_VALUES = {"on", "yes", "true", "enable", "enabled"}
_FALSE_VALUES = {"off", "no", "false", "disable", "disabled"}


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


async def _is_owner(context: Any) -> bool:
    try:
        member = await context.client.get_chat_member(
            context.chat_id,
            context.actor.id,
        )
    except Exception:
        return False

    return is_owner(getattr(member, "status", None))


async def _may_configure_logs(context: Any) -> bool:
    if await _is_owner(context):
        return True

    settings = await context.chat_settings()

    if settings.admins_can_set_log:
        return True

    await context.reply(
        "**Logging is owner-controlled here**\n"
        "\n"
        "The group owner has restricted log channel configuration to "
        "themselves.\n"
        "\n"
        f"• **Your user ID:** `{context.actor.id}`\n"
        f"• **Chat ID:** `{context.chat_id}`\n"
        "\n"
        "The owner can allow admins again with `/logadmins on`."
    )
    return False


async def _get_or_create_log(
    context: Any,
    *,
    channel_id: int,
    channel_title: str | None,
) -> LogChannel:
    record = await context.session.get(LogChannel, context.chat_id)

    if record is None:
        record = LogChannel(
            chat_id=context.chat_id,
            channel_id=channel_id,
            channel_title=channel_title,
            categories=list(DEFAULT_LOG_CATEGORIES),
        )
        context.session.add(record)
        await context.session.flush()
    else:
        record.channel_id = channel_id
        record.channel_title = channel_title

        if not record.categories:
            record.categories = list(DEFAULT_LOG_CATEGORIES)

    return record


async def _current_log(context: Any) -> LogChannel | None:
    return await context.session.get(LogChannel, context.chat_id)


def _category_list(categories: list[str] | tuple[str, ...]) -> str:
    if not categories:
        return "none"

    return ", ".join(f"`{category}`" for category in categories)


def _invalid_categories(values: set[str]) -> set[str]:
    return values.difference(VALID_CATEGORIES)


def register_log_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "setlog",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Connect a log channel to this group.",
        source=_SOURCE,
    )
    async def set_log_command(context: Any) -> None:
        if not await _may_configure_logs(context):
            return

        forwarded = _forwarded_channel(context.message)

        if forwarded is None:
            await context.reply(
                "**Forward a channel message**\n"
                "\n"
                "To connect a log channel:\n"
                "1. Add ROSE X to the channel as an administrator.\n"
                "2. Send `/setlog` inside that channel.\n"
                "3. Forward that `/setlog` message here.\n"
                "4. Run `/setlog` in this group by replying to the forwarded message."
            )
            return

        channel_id, channel_title = forwarded
        await _get_or_create_log(
            context,
            channel_id=channel_id,
            channel_title=channel_title,
        )

        await context.reply(
            "**Log channel connected**\n"
            "\n"
            f"• **Channel:** {channel_title or channel_id}\n"
            f"• **Channel ID:** `{channel_id}`\n"
            f"• **Group ID:** `{context.chat_id}`\n"
            "\n"
            "ROSE X will now send configured log categories to that channel."
        )

        await context.log_event(
            "settings",
            f"{context.actor.id} connected log channel {channel_id}.",
        )

    @registry.command(
        "unsetlog",
        aliases=("clearlog",),
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Disconnect the log channel from this group.",
        source=_SOURCE,
    )
    async def unset_log_command(context: Any) -> None:
        if not await _may_configure_logs(context):
            return

        record = await _current_log(context)

        if record is None:
            await context.reply("This group does not have a log channel configured.")
            return

        await context.session.delete(record)

        await context.reply(
            "**Log channel disconnected**\n"
            "\n"
            f"• **Old channel ID:** `{record.channel_id}`\n"
            f"• **Group ID:** `{context.chat_id}`"
        )

    @registry.command(
        "logchannel",
        aliases=("logchat",),
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Show the current log channel.",
        source=_SOURCE,
    )
    async def log_channel_command(context: Any) -> None:
        record = await _current_log(context)

        if record is None:
            await context.reply(
                "**No log channel configured**\n"
                "\n"
                "Use `/setlog` with a forwarded channel message to configure one."
            )
            return

        await context.reply(
            "**Current log channel**\n"
            "\n"
            f"• **Channel:** {record.channel_title or record.channel_id}\n"
            f"• **Channel ID:** `{record.channel_id}`\n"
            f"• **Enabled categories:** {_category_list(record.categories)}"
        )

    @registry.command(
        "logcategories",
        aliases=("logtypes",),
        group_only=True,
        disableable=True,
        summary="Show available log categories.",
        source=_SOURCE,
    )
    async def log_categories_command(context: Any) -> None:
        lines = ["**Available log categories**", ""]

        for category in VALID_CATEGORIES:
            lines.append(f"• `{category}` — {CATEGORY_DESCRIPTIONS[category]}")

        lines.extend(
            [
                "",
                "Use `/log <category>` to enable categories and "
                "`/nolog <category>` to disable them.",
            ]
        )

        await context.reply("\n".join(lines))

    @registry.command(
        "log",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Enable log categories.",
        source=_SOURCE,
    )
    async def log_command(context: Any) -> None:
        if not await _may_configure_logs(context):
            return

        record = await _current_log(context)

        if record is None:
            await context.reply(
                "No log channel is configured. Use `/setlog` first."
            )
            return

        requested = {
            token.casefold()
            for token in context.parsed.tokens
        }

        if not requested:
            await context.reply(
                "**Enabled log categories**\n"
                "\n"
                f"{_category_list(record.categories)}"
            )
            return

        invalid = _invalid_categories(requested)

        if invalid:
            await context.reply(
                "Unknown log categories: "
                + ", ".join(f"`{category}`" for category in sorted(invalid))
            )
            return

        enabled = set(record.categories or [])
        enabled.update(requested)
        record.categories = sorted(enabled)

        await context.reply(
            "**Log categories enabled**\n"
            "\n"
            f"• **Enabled:** {_category_list(record.categories)}"
        )

        await context.log_event(
            "settings",
            f"{context.actor.id} enabled log categories: {', '.join(sorted(requested))}.",
        )

    @registry.command(
        "nolog",
        aliases=("unlog",),
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Disable log categories.",
        source=_SOURCE,
    )
    async def no_log_command(context: Any) -> None:
        if not await _may_configure_logs(context):
            return

        record = await _current_log(context)

        if record is None:
            await context.reply(
                "No log channel is configured. Use `/setlog` first."
            )
            return

        requested = {
            token.casefold()
            for token in context.parsed.tokens
        }

        if not requested:
            await context.reply(
                "Use `/nolog <category>` to disable one or more categories."
            )
            return

        invalid = _invalid_categories(requested)

        if invalid:
            await context.reply(
                "Unknown log categories: "
                + ", ".join(f"`{category}`" for category in sorted(invalid))
            )
            return

        enabled = set(record.categories or [])
        enabled.difference_update(requested)
        record.categories = sorted(enabled)

        await context.reply(
            "**Log categories disabled**\n"
            "\n"
            f"• **Still enabled:** {_category_list(record.categories)}"
        )

        await context.log_event(
            "settings",
            f"{context.actor.id} disabled log categories: {', '.join(sorted(requested))}.",
        )

    @registry.command(
        "logadmins",
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        summary="Control whether admins can configure log channels.",
        source=_SOURCE,
    )
    async def log_admins_command(context: Any) -> None:
        if not await _is_owner(context):
            await context.reply(
                "**Permission denied**\n"
                "\n"
                "Only the group owner can decide who configures logging."
            )
            return

        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = "allowed" if settings.admins_can_set_log else "blocked"
            await context.reply(
                "**Log configuration permissions**\n"
                "\n"
                f"• **Administrators:** {state}\n"
                f"• **Chat ID:** `{context.chat_id}`\n"
                "\n"
                "Use `/logadmins off` to restrict log configuration to the "
                "owner only, or `/logadmins on` to allow administrators with "
                "Change Group Info to configure logging."
            )
            return

        if value in _TRUE_VALUES:
            settings.admins_can_set_log = True
        elif value in _FALSE_VALUES:
            settings.admins_can_set_log = False
        else:
            await context.reply("Use `/logadmins on` or `/logadmins off`.")
            return

        state = "allowed" if settings.admins_can_set_log else "blocked"

        await context.reply(
            "**Log configuration updated**\n"
            "\n"
            f"• **Administrators:** {state}\n"
            f"• **Changed by:** `{context.actor.id}`"
        )

        await context.log_event(
            "settings",
            f"{context.actor.id} set admin log configuration to {state}.",
        )
