from __future__ import annotations

import time
from typing import Any

from rosex.repositories_automod import AntifloodRepository
from rosex.services.action_modes import parse_mode_tokens
from rosex.services.automod_actions import apply_action
from rosex.services.exemptions import is_automod_exempt
from rosex.services.moderation import format_duration
from rosex.telegram.durations import DurationError, parse_duration
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/anti-spam/antiflood"
_TRUE = {"on", "yes", "true"}
_FALSE = {"off", "no", "false"}


def _repo(context: Any) -> AntifloodRepository:
    return AntifloodRepository(context.session)


def _last_key(chat_id: int) -> str:
    return f"rosex:flood:last:{chat_id}"


def _count_key(chat_id: int, user_id: int) -> str:
    return f"rosex:flood:count:{chat_id}:{user_id}"


def _list_key(chat_id: int, user_id: int) -> str:
    return f"rosex:flood:ids:{chat_id}:{user_id}"


def _timer_key(chat_id: int, user_id: int) -> str:
    return f"rosex:flood:timer:{chat_id}:{user_id}"


def _punish_key(chat_id: int, user_id: int) -> str:
    return f"rosex:flood:punish:{chat_id}:{user_id}"


def register_antiflood_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "flood",
        aliases=("antiflood",),
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Show antiflood settings.",
        source=_SOURCE,
    )
    async def flood_command(context: Any) -> None:
        settings = await _repo(context).get_or_create(context.chat_id)

        consecutive = (
            str(settings.consecutive_limit)
            if settings.consecutive_limit
            else "disabled"
        )
        timer = (
            f"{settings.timer_limit} messages in {format_duration(settings.timer_seconds)}"
            if settings.timer_limit and settings.timer_seconds
            else "disabled"
        )
        mode = settings.mode
        if settings.mode_seconds:
            mode += f" {format_duration(settings.mode_seconds)}"

        await context.reply(
            "Antiflood settings:\n"
            f"Consecutive: {consecutive}\n"
            f"Timed: {timer}\n"
            f"Mode: {mode}\n"
            f"Clear flood: {'on' if settings.clear_flood else 'off'}"
        )

    @registry.command(
        "setflood",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set the consecutive flood limit.",
        source=_SOURCE,
    )
    async def set_flood_command(context: Any) -> None:
        value = context.parsed.arguments.strip().casefold()
        settings = await _repo(context).get_or_create(context.chat_id)

        if value in {"off", "no", "0"}:
            settings.consecutive_limit = None
            await context.reply("Consecutive antiflood is now disabled.")
            return

        if not value.isdigit():
            await context.reply("Provide a number, for example: /setflood 5")
            return

        limit = int(value)

        if not 2 <= limit <= 100:
            await context.reply("The flood limit must be between 2 and 100.")
            return

        settings.consecutive_limit = limit
        await context.reply(f"Consecutive antiflood limit set to {limit}.")

    @registry.command(
        "setfloodtimer",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set timed antiflood.",
        source=_SOURCE,
    )
    async def set_flood_timer_command(context: Any) -> None:
        tokens = context.parsed.tokens
        settings = await _repo(context).get_or_create(context.chat_id)

        if tokens and tokens[0].casefold() in {"off", "no", "0"}:
            settings.timer_limit = None
            settings.timer_seconds = None
            await context.reply("Timed antiflood is now disabled.")
            return

        if len(tokens) != 2 or not tokens[0].isdigit():
            await context.reply("Use: /setfloodtimer <number> <duration>")
            return

        limit = int(tokens[0])

        if not 2 <= limit <= 100:
            await context.reply("The timed flood limit must be between 2 and 100.")
            return

        try:
            seconds = int(parse_duration(tokens[1]).total_seconds())
        except DurationError as error:
            await context.reply(str(error))
            return

        settings.timer_limit = limit
        settings.timer_seconds = seconds

        await context.reply(
            f"Timed antiflood set to {limit} messages in {format_duration(seconds)}."
        )

    @registry.command(
        "setfloodmode",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set the antiflood action.",
        source=_SOURCE,
    )
    async def set_flood_mode_command(context: Any) -> None:
        try:
            mode = parse_mode_tokens(context.parsed.tokens)
        except ValueError as error:
            await context.reply(str(error))
            return

        if mode.mode in {"nothing", "warn"}:
            await context.reply("Antiflood mode must be kick, ban, tban, mute or tmute.")
            return

        if mode.silent:
            from rosex.services.silent_actions import require_silent_allowed
            if not await require_silent_allowed(context, True):
                return
        settings = await _repo(context).get_or_create(context.chat_id)
        settings.mode = mode.mode
        settings.mode_seconds = mode.seconds
        settings.silent = mode.silent
        settings.silent_requested = mode.silent

        await context.reply(f"Antiflood mode set to {mode.mode}.")

    @registry.command(
        "clearflood",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Delete all messages in a flood burst.",
        source=_SOURCE,
    )
    async def clear_flood_command(context: Any) -> None:
        settings = await _repo(context).get_or_create(context.chat_id)
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = "enabled" if settings.clear_flood else "disabled"
            await context.reply(f"Clearflood is currently {state}.")
            return

        if value in _TRUE:
            settings.clear_flood = True
            await context.reply("Clearflood is now enabled.")
        elif value in _FALSE:
            settings.clear_flood = False
            await context.reply("Clearflood is now disabled.")
        else:
            await context.reply("Use on/off, yes/no or true/false.")


async def handle_antiflood(context: Any) -> bool:
    actor = context.actor

    if actor is None or await is_automod_exempt(context, actor):
        return False

    settings = await _repo(context).get_or_create(context.chat_id)

    if not settings.consecutive_limit and not (settings.timer_limit and settings.timer_seconds):
        return False

    redis = context.redis
    now = int(time.time())
    message_id = getattr(context.message, "id", None)

    if message_id is None:
        return False

    triggered = False
    ids_to_delete = [message_id]

    if settings.consecutive_limit:
        last = await redis.get(_last_key(context.chat_id))
        current = f"{actor.id}"

        if last == current:
            count = await redis.incr(_count_key(context.chat_id, actor.id))
        else:
            await redis.set(_last_key(context.chat_id), current, ex=3600)
            await redis.set(_count_key(context.chat_id, actor.id), 1, ex=3600)
            await redis.delete(_list_key(context.chat_id, actor.id))
            count = 1

        await redis.rpush(_list_key(context.chat_id, actor.id), message_id)
        await redis.expire(_list_key(context.chat_id, actor.id), 3600)

        if int(count) > settings.consecutive_limit:
            triggered = True
            if settings.clear_flood:
                ids_to_delete = [
                    int(item)
                    for item in await redis.lrange(_list_key(context.chat_id, actor.id), 0, -1)
                ]

    if settings.timer_limit and settings.timer_seconds:
        timer_key = _timer_key(context.chat_id, actor.id)
        await redis.zadd(timer_key, {str(message_id): now})
        await redis.zremrangebyscore(timer_key, 0, now - settings.timer_seconds)
        await redis.expire(timer_key, settings.timer_seconds + 30)
        total = await redis.zcard(timer_key)

        if int(total) > settings.timer_limit:
            triggered = True
            if settings.clear_flood:
                ids_to_delete = [int(item) for item in await redis.zrange(timer_key, 0, -1)]

    if not triggered:
        return False

    lock_acquired = await redis.set(
        _punish_key(context.chat_id, actor.id),
        "1",
        ex=10,
        nx=True,
    )

    if not lock_acquired:
        return True

    for item in ids_to_delete:
        try:
            await context.client.delete_messages(context.chat_id, item)
        except Exception:
            pass

    await apply_action(
        context,
        user=actor,
        mode=settings.mode,
        mode_seconds=settings.mode_seconds,
        reason="Flooding",
        source="antiflood",
        delete_message=False,
        silent=getattr(settings, "silent", False),
    )

    await redis.delete(_count_key(context.chat_id, actor.id))
    await redis.delete(_list_key(context.chat_id, actor.id))
    await redis.delete(_timer_key(context.chat_id, actor.id))

    return True
