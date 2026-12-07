from __future__ import annotations

from typing import Any

from vekgram.enums import ButtonStyle
from vekgram.types import InlineKeyboardButton, InlineKeyboardMarkup

from rosex.services.moderation import (
    WARN_MODES,
    apply_warn_punishment,
    display_name,
    format_duration,
)
from rosex.telegram.callbacks import encode_callback
from rosex.telegram.durations import DurationError, parse_duration
from rosex.telegram.permissions import is_administrator
from rosex.telegram.registry import AdminRight, CommandRegistry
from rosex.telegram.targets import TargetError, resolve_target

_SOURCE = "https://missrose.org/docs/moderation/warnings"


async def _warn(context: Any, *, delete: bool, silent: bool) -> None:
    try:
        target = await resolve_target(
            context.client,
            context.message,
            context.parsed.arguments,
        )
    except TargetError as error:
        await context.reply(str(error))
        return

    assert target is not None
    settings = await context.chat_settings()

    member = await context.client.get_chat_member(
        context.chat_id,
        target.user.id,
    )

    if is_administrator(getattr(member, "status", None)):
        await context.reply("Administrators cannot be warned.")
        return

    if target.user.id == context.bot_user.id:
        await context.reply("ROSE X cannot warn itself.")
        return

    if delete:
        replied = getattr(context.message, "reply_to_message", None)
        if replied is None:
            await context.reply(
                "Reply to the message you want removed with this command."
            )
            return
        try:
            await replied.delete()
        except Exception:
            pass

    reason = target.remaining_arguments or None

    await context.warning_repository.purge_expired(
        context.chat_id,
        target.user.id,
        settings.warn_expiry_seconds,
    )

    record = await context.warning_repository.add(
        chat_id=context.chat_id,
        user_id=target.user.id,
        issued_by=context.actor.id,
        reason=reason,
    )
    count = await context.warning_repository.count(
        context.chat_id,
        target.user.id,
    )

    if count >= settings.warn_limit:
        await context.warning_repository.reset(
            context.chat_id,
            target.user.id,
        )
        description = await apply_warn_punishment(
            context.client,
            context.chat_id,
            target.user.id,
            settings.warn_mode,
            settings.warn_mode_duration,
        )

        await context.moderation_repository.record(
            chat_id=context.chat_id,
            actor_id=context.actor.id,
            target_id=target.user.id,
            action=f"warnlimit_{settings.warn_mode}",
            reason=reason,
            expires_at=None,
            source_message_id=getattr(context.message, "id", None),
        )

        text = (
            f"{display_name(target.user)} reached the warning limit "
            f"of {settings.warn_limit} and was {description}."
        )
        if reason:
            text += f"\nReason: {reason}"

        if silent:
            await context.delete_command()
        else:
            await context.reply(text)

        await context.log_event("admin", text)
        return

    await context.moderation_repository.record(
        chat_id=context.chat_id,
        actor_id=context.actor.id,
        target_id=target.user.id,
        action="warn",
        reason=reason,
        expires_at=None,
        source_message_id=getattr(context.message, "id", None),
    )

    log_text = (
        f"{display_name(context.actor)} warned "
        f"{display_name(target.user)} ({count}/{settings.warn_limit})."
    )
    if reason:
        log_text += f"\nReason: {reason}"

    await context.log_event("admin", log_text)

    if silent:
        await context.delete_command()
        return

    keyboard = InlineKeyboardMarkup(
        [[
            InlineKeyboardButton(
                "Remove warn",
                callback_data=encode_callback(
                    context.settings.telegram_bot_token,
                    "rmwarn",
                    record.id,
                ),
                style=ButtonStyle.DANGER,
            )
        ]]
    )

    text = (
        f"{display_name(target.user)} has been warned "
        f"({count}/{settings.warn_limit})."
    )
    if reason:
        text += f"\nReason: {reason}"

    await context.reply(text, reply_markup=keyboard)


def register_warning_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "warn",
        required_right=AdminRight.RESTRICT_MEMBERS,
        group_only=True,
        summary="Warn a user.",
        source=_SOURCE,
    )
    async def warn_command(context: Any) -> None:
        await _warn(context, delete=False, silent=False)

    @registry.command(
        "dwarn",
        required_right=AdminRight.RESTRICT_MEMBERS,
        group_only=True,
        requires_reply=True,
        summary="Warn a user and delete their message.",
        source=_SOURCE,
    )
    async def dwarn_command(context: Any) -> None:
        await _warn(context, delete=True, silent=False)

    @registry.command(
        "swarn",
        required_right=AdminRight.RESTRICT_MEMBERS,
        group_only=True,
        summary="Warn a user silently.",
        source=_SOURCE,
    )
    async def swarn_command(context: Any) -> None:
        await _warn(context, delete=True, silent=True)

    @registry.command(
        "rmwarn",
        required_right=AdminRight.RESTRICT_MEMBERS,
        group_only=True,
        summary="Remove a user's most recent warning.",
        source=_SOURCE,
    )
    async def rmwarn_command(context: Any) -> None:
        try:
            target = await resolve_target(
                context.client,
                context.message,
                context.parsed.arguments,
            )
        except TargetError as error:
            await context.reply(str(error))
            return

        assert target is not None
        removed = await context.warning_repository.remove_latest(
            context.chat_id,
            target.user.id,
        )

        if not removed:
            await context.reply(
                f"{display_name(target.user)} has no warnings to remove."
            )
            return

        count = await context.warning_repository.count(
            context.chat_id,
            target.user.id,
        )
        settings = await context.chat_settings()

        await context.reply(
            f"Removed one warning from {display_name(target.user)} "
            f"({count}/{settings.warn_limit})."
        )
        await context.log_event(
            "admin",
            f"{display_name(context.actor)} removed a warning from "
            f"{display_name(target.user)}.",
        )

    @registry.command(
        "resetwarn",
        aliases=("resetwarns",),
        required_right=AdminRight.RESTRICT_MEMBERS,
        group_only=True,
        summary="Remove every warning from a user.",
        source=_SOURCE,
    )
    async def resetwarn_command(context: Any) -> None:
        try:
            target = await resolve_target(
                context.client,
                context.message,
                context.parsed.arguments,
            )
        except TargetError as error:
            await context.reply(str(error))
            return

        assert target is not None
        removed = await context.warning_repository.reset(
            context.chat_id,
            target.user.id,
        )

        if removed == 0:
            await context.reply(
                f"{display_name(target.user)} had no warnings."
            )
            return

        await context.reply(
            f"Removed all {removed} warnings from "
            f"{display_name(target.user)}."
        )
        await context.log_event(
            "admin",
            f"{display_name(context.actor)} reset warnings for "
            f"{display_name(target.user)}.",
        )

    @registry.command(
        "warns",
        group_only=True,
        disableable=True,
        summary="View a user's warnings.",
        source=_SOURCE,
    )
    async def warns_command(context: Any) -> None:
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
        settings = await context.chat_settings()

        await context.warning_repository.purge_expired(
            context.chat_id,
            user.id,
            settings.warn_expiry_seconds,
        )
        records = await context.warning_repository.list_for_user(
            context.chat_id,
            user.id,
        )

        if not records:
            await context.reply(
                f"{display_name(user)} has no warnings in this chat."
            )
            return

        lines = [
            f"{display_name(user)} has {len(records)}/"
            f"{settings.warn_limit} warnings:"
        ]

        for index, record in enumerate(records, start=1):
            reason = record.reason or "No reason given"
            lines.append(f"{index}. {reason}")

        await context.reply("\n".join(lines[:40]))

    @registry.command(
        "warnings",
        group_only=True,
        disableable=True,
        supports_connection=True,
        summary="Show the warning configuration.",
        source=_SOURCE,
    )
    async def warnings_command(context: Any) -> None:
        settings = await context.chat_settings()

        mode = settings.warn_mode
        if settings.warn_mode_duration:
            mode += f" {format_duration(settings.warn_mode_duration)}"

        expiry = (
            format_duration(settings.warn_expiry_seconds)
            if settings.warn_expiry_seconds
            else "Disabled"
        )

        await context.reply(
            "Warning configuration:\n"
            f"Limit: {settings.warn_limit}\n"
            f"Mode: {mode}\n"
            f"Expiry: {expiry}"
        )

    @registry.command(
        "setwarnlimit",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set the warning limit.",
        source=_SOURCE,
    )
    async def set_warn_limit_command(context: Any) -> None:
        value = context.parsed.arguments.strip()

        if not value.isdigit():
            await context.reply(
                "Provide a whole number, for example: /setwarnlimit 5"
            )
            return

        limit = int(value)

        if not 1 <= limit <= 100:
            await context.reply("The warning limit must be between 1 and 100.")
            return

        settings = await context.chat_settings()
        settings.warn_limit = limit

        await context.reply(f"The warning limit is now {limit}.")
        await context.log_event("settings", f"Warn limit set to {limit}.")

    @registry.command(
        "setwarnmode",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set the punishment applied at the warning limit.",
        source=_SOURCE,
    )
    async def set_warn_mode_command(context: Any) -> None:
        tokens = context.parsed.tokens

        if not tokens:
            await context.reply(
                "Provide a mode: kick, ban, mute, tban TIME or tmute TIME."
            )
            return

        mode = tokens[0].casefold()

        if mode not in WARN_MODES:
            await context.reply(
                "Unsupported mode. Use kick, ban, mute, tban or tmute."
            )
            return

        duration_seconds: int | None = None

        if mode in {"tban", "tmute"}:
            if len(tokens) < 2:
                await context.reply(
                    f"Provide a duration, for example: /setwarnmode {mode} 1w"
                )
                return
            try:
                duration_seconds = int(
                    parse_duration(tokens[1]).total_seconds()
                )
            except DurationError as error:
                await context.reply(str(error))
                return

        settings = await context.chat_settings()
        settings.warn_mode = mode
        settings.warn_mode_duration = duration_seconds

        description = mode
        if duration_seconds:
            description += f" {format_duration(duration_seconds)}"

        await context.reply(f"The warn mode is now: {description}.")
        await context.log_event(
            "settings",
            f"Warn mode set to {description}.",
        )

    @registry.command(
        "setwarntime",
        aliases=("warntime",),
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set how long warnings last before expiring.",
        source=_SOURCE,
    )
    async def set_warn_time_command(context: Any) -> None:
        value = context.parsed.arguments.strip().casefold()
        settings = await context.chat_settings()

        if not value:
            current = (
                format_duration(settings.warn_expiry_seconds)
                if settings.warn_expiry_seconds
                else "disabled"
            )
            await context.reply(f"Warning expiry is currently {current}.")
            return

        if value in {"off", "no", "false", "0"}:
            settings.warn_expiry_seconds = None
            await context.reply("Warnings will no longer expire.")
            await context.log_event("settings", "Warn expiry disabled.")
            return

        try:
            duration = parse_duration(value)
        except DurationError as error:
            await context.reply(str(error))
            return

        settings.warn_expiry_seconds = int(duration.total_seconds())

        await context.reply(
            f"Warnings will now expire after {format_duration(settings.warn_expiry_seconds)}."
        )
        await context.log_event(
            "settings",
            f"Warn expiry set to {format_duration(settings.warn_expiry_seconds)}.",
        )
