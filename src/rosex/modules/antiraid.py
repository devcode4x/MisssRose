from __future__ import annotations

from datetime import datetime, timedelta, timezone
import time
from typing import Any

from rosex.repositories_automod import AntiRaidRepository
from rosex.services.exemptions import is_automod_exempt
from rosex.services.moderation import display_name, format_duration
from rosex.telegram.durations import DurationError, parse_duration
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/anti-spam/antiraid"


def _repo(context: Any) -> AntiRaidRepository:
    return AntiRaidRepository(context.session)


def _active_key(chat_id: int) -> str:
    return f"rosex:antiraid:active:{chat_id}"


def _joins_key(chat_id: int) -> str:
    return f"rosex:antiraid:joins:{chat_id}"


def register_antiraid_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "antiraid",
        required_right=AdminRight.RESTRICT_MEMBERS,
        group_only=True,
        supports_connection=True,
        summary="Show, enable or disable AntiRaid.",
        source=_SOURCE,
    )
    async def antiraid_command(context: Any) -> None:
        settings = await _repo(context).get_or_create(context.chat_id)
        value = context.parsed.arguments.strip().casefold()
        redis = context.redis

        if not value:
            ttl = await redis.ttl(_active_key(context.chat_id))
            state = f"active for {format_duration(ttl)}" if ttl and ttl > 0 else "inactive"
            await context.reply(
                "AntiRaid status:\n"
                f"State: {state}\n"
                f"Default duration: {format_duration(settings.raid_duration_seconds)}\n"
                f"Ban duration: {format_duration(settings.raid_action_seconds)}\n"
                f"Auto threshold: {settings.auto_threshold or 'disabled'}"
            )
            return

        if value in {"off", "no", "false"}:
            await redis.delete(_active_key(context.chat_id))
            await context.reply("AntiRaid is now disabled.")
            return

        seconds = settings.raid_duration_seconds

        if value not in {"on", "yes", "true"}:
            try:
                seconds = int(parse_duration(value).total_seconds())
            except DurationError as error:
                await context.reply(str(error))
                return

        await redis.set(_active_key(context.chat_id), "1", ex=seconds)
        await context.reply(f"AntiRaid is now active for {format_duration(seconds)}.")
        await context.log_event("settings", f"AntiRaid enabled for {format_duration(seconds)}.")

    @registry.command(
        "raidtime",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set the default AntiRaid active duration.",
        source=_SOURCE,
    )
    async def raid_time_command(context: Any) -> None:
        value = context.parsed.arguments.strip()

        if not value:
            settings = await _repo(context).get_or_create(context.chat_id)
            await context.reply(
                f"AntiRaid duration is {format_duration(settings.raid_duration_seconds)}."
            )
            return

        try:
            seconds = int(parse_duration(value).total_seconds())
        except DurationError as error:
            await context.reply(str(error))
            return

        settings = await _repo(context).get_or_create(context.chat_id)
        settings.raid_duration_seconds = seconds

        await context.reply(f"AntiRaid duration set to {format_duration(seconds)}.")

    @registry.command(
        "raidactiontime",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set how long raid joiners are temporarily banned.",
        source=_SOURCE,
    )
    async def raid_action_time_command(context: Any) -> None:
        value = context.parsed.arguments.strip()

        if not value:
            settings = await _repo(context).get_or_create(context.chat_id)
            await context.reply(
                f"Raid action duration is {format_duration(settings.raid_action_seconds)}."
            )
            return

        try:
            seconds = int(parse_duration(value).total_seconds())
        except DurationError as error:
            await context.reply(str(error))
            return

        settings = await _repo(context).get_or_create(context.chat_id)
        settings.raid_action_seconds = seconds

        await context.reply(f"Raid action duration set to {format_duration(seconds)}.")

    @registry.command(
        "autoantiraid",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Automatically enable AntiRaid after many joins.",
        source=_SOURCE,
    )
    async def auto_antiraid_command(context: Any) -> None:
        value = context.parsed.arguments.strip().casefold()
        settings = await _repo(context).get_or_create(context.chat_id)

        if not value:
            await context.reply(
                f"Auto AntiRaid threshold: {settings.auto_threshold or 'disabled'}"
            )
            return

        if value in {"off", "no", "0"}:
            settings.auto_threshold = None
            await context.reply("Auto AntiRaid is now disabled.")
            return

        if not value.isdigit():
            await context.reply("Use a number or off, for example: /autoantiraid 10")
            return

        threshold = int(value)

        if not 2 <= threshold <= 200:
            await context.reply("Auto AntiRaid threshold must be between 2 and 200.")
            return

        settings.auto_threshold = threshold
        await context.reply(
            f"Auto AntiRaid will activate after {threshold} joins in one minute."
        )


async def handle_antiraid_join(context: Any, user: Any) -> bool:
    settings = await _repo(context).get_or_create(context.chat_id)
    redis = context.redis
    active_key = _active_key(context.chat_id)

    if await is_automod_exempt(context, user):
        return False

    active = await redis.exists(active_key)

    if not active and settings.auto_threshold:
        now = int(time.time())
        joins_key = _joins_key(context.chat_id)
        await redis.zadd(joins_key, {str(user.id): now})
        await redis.zremrangebyscore(joins_key, 0, now - 60)
        await redis.expire(joins_key, 90)
        count = await redis.zcard(joins_key)

        if int(count) >= settings.auto_threshold:
            await redis.set(active_key, "1", ex=settings.raid_duration_seconds)
            active = True
            await context.log_event(
                "automated",
                f"Auto AntiRaid enabled after {count} joins in one minute.",
            )

    if not active:
        return False

    until = datetime.now(timezone.utc) + timedelta(seconds=settings.raid_action_seconds)

    await context.client.ban_chat_member(
        context.chat_id,
        user.id,
        until_date=until,
    )

    await context.moderation_repository.record(
        chat_id=context.chat_id,
        actor_id=context.bot_user.id,
        target_id=user.id,
        action="antiraid_tban",
        reason="AntiRaid active",
        expires_at=until,
        source_message_id=None,
    )

    await context.log_event(
        "automated",
        f"{display_name(user)} ({user.id}) was temporarily banned by AntiRaid.",
    )
    return True
