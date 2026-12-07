from __future__ import annotations

from datetime import timedelta
from typing import Any

from rosex.models_captcha import DEFAULT_CAPTCHA_TEXT
from rosex.repositories_captcha import CaptchaRepository
from rosex.services.captcha import (
    CAPTCHA_MODES,
    challenge_intro_text,
    create_challenge,
    group_verify_markup,
    join_request_markup,
    restrict_for_captcha,
    send_private_challenge,
)
from rosex.services.exemptions import is_automod_exempt
from rosex.services.moderation import format_duration
from rosex.telegram.durations import DurationError, parse_duration
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/anti-spam/captchas"
_TRUE = {"on", "yes", "true", "enable", "enabled"}
_FALSE = {"off", "no", "false", "disable", "disabled"}

CAPTCHA_KICK_MINIMUM = timedelta(minutes=5)
CAPTCHA_KICK_MAXIMUM = timedelta(days=1)
BUTTON_TEXT_MAX = 64


def _repo(context: Any) -> CaptchaRepository:
    return CaptchaRepository(context.session)


def _bool_state(value: bool) -> str:
    return "enabled" if value else "disabled"


def register_captcha_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "captcha",
        required_right=AdminRight.INVITE_USERS,
        group_only=True,
        supports_connection=True,
        summary="Enable, disable or view CAPTCHA settings.",
        source=_SOURCE,
    )
    async def captcha_command(context: Any) -> None:
        settings = await _repo(context).settings(context.chat_id)
        value = context.parsed.arguments.strip().casefold()

        if value in _TRUE:
            settings.enabled = True
            await context.reply("CAPTCHA is now enabled.")
            await context.log_event("settings", "CAPTCHA enabled.")
            return

        if value in _FALSE:
            settings.enabled = False
            await context.reply("CAPTCHA is now disabled.")
            await context.log_event("settings", "CAPTCHA disabled.")
            return

        mute_time = (
            format_duration(settings.mute_after_seconds)
            if settings.mute_after_seconds
            else "off"
        )

        await context.reply(
            "CAPTCHA settings:\n"
            f"State: {_bool_state(settings.enabled)}\n"
            f"Mode: {settings.mode}\n"
            f"Button text: {settings.button_text}\n"
            f"Kick unsolved users: {_bool_state(settings.kick_enabled)}\n"
            f"Kick timeout: {format_duration(settings.kick_after_seconds)}\n"
            f"Rules step: {_bool_state(settings.rules_required)}\n"
            f"Auto-unmute time: {mute_time}"
        )

    @registry.command(
        "captchamode",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set CAPTCHA mode.",
        source=_SOURCE,
    )
    async def captcha_mode_command(context: Any) -> None:
        mode = context.parsed.arguments.strip().casefold()

        if not mode:
            settings = await _repo(context).settings(context.chat_id)
            await context.reply(
                f"Current CAPTCHA mode: {settings.mode}\n"
                "Available modes: button, text, math, text2."
            )
            return

        if mode not in CAPTCHA_MODES:
            await context.reply(
                "Unsupported CAPTCHA mode. Use button, text, math or text2."
            )
            return

        settings = await _repo(context).settings(context.chat_id)
        settings.mode = mode

        await context.reply(f"CAPTCHA mode set to {mode}.")
        await context.log_event("settings", f"CAPTCHA mode set to {mode}.")

    @registry.command(
        "setcaptchatext",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set the CAPTCHA button text.",
        source=_SOURCE,
    )
    async def set_captcha_text_command(context: Any) -> None:
        text = context.parsed.arguments.strip()

        if not text:
            await context.reply("Provide plain button text.")
            return

        if len(text) > BUTTON_TEXT_MAX:
            await context.reply(
                f"Keep the button text within {BUTTON_TEXT_MAX} characters."
            )
            return

        if any(token in text for token in ("{", "}", "[", "]", "(", ")", "*", "_", "`")):
            await context.reply(
                "CAPTCHA button text must be plain text. Markdown and variables are not allowed."
            )
            return

        settings = await _repo(context).settings(context.chat_id)
        settings.button_text = text

        await context.reply("CAPTCHA button text has been updated.")

    @registry.command(
        "resetcaptchatext",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Reset the CAPTCHA button text.",
        source=_SOURCE,
    )
    async def reset_captcha_text_command(context: Any) -> None:
        settings = await _repo(context).settings(context.chat_id)
        settings.button_text = DEFAULT_CAPTCHA_TEXT
        await context.reply("CAPTCHA button text has been reset.")

    @registry.command(
        "captchakick",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Kick users who do not solve CAPTCHA in time.",
        source=_SOURCE,
    )
    async def captcha_kick_command(context: Any) -> None:
        settings = await _repo(context).settings(context.chat_id)
        value = context.parsed.arguments.strip().casefold()

        if not value:
            await context.reply(
                f"CAPTCHA kicks are currently {_bool_state(settings.kick_enabled)}."
            )
            return

        if value in _TRUE:
            settings.kick_enabled = True
            await context.reply("CAPTCHA kicks are now enabled.")
        elif value in _FALSE:
            settings.kick_enabled = False
            await context.reply("CAPTCHA kicks are now disabled.")
        else:
            await context.reply("Use on/off, yes/no or true/false.")

    @registry.command(
        "captchakicktime",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set CAPTCHA kick timeout.",
        source=_SOURCE,
    )
    async def captcha_kick_time_command(context: Any) -> None:
        value = context.parsed.arguments.strip()

        if not value:
            settings = await _repo(context).settings(context.chat_id)
            await context.reply(
                f"CAPTCHA kick timeout is {format_duration(settings.kick_after_seconds)}."
            )
            return

        try:
            duration = parse_duration(
                value,
                minimum=CAPTCHA_KICK_MINIMUM,
                maximum=CAPTCHA_KICK_MAXIMUM,
            )
        except DurationError as error:
            await context.reply(str(error))
            return

        settings = await _repo(context).settings(context.chat_id)
        settings.kick_after_seconds = int(duration.total_seconds())

        await context.reply(
            f"CAPTCHA kick timeout set to {format_duration(settings.kick_after_seconds)}."
        )

    @registry.command(
        "captcharules",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Require accepting rules during CAPTCHA.",
        source=_SOURCE,
    )
    async def captcha_rules_command(context: Any) -> None:
        settings = await _repo(context).settings(context.chat_id)
        value = context.parsed.arguments.strip().casefold()

        if not value:
            await context.reply(
                f"CAPTCHA rules are currently {_bool_state(settings.rules_required)}."
            )
            return

        if value in _TRUE:
            settings.rules_required = True
            await context.reply("CAPTCHA rules are now enabled.")
        elif value in _FALSE:
            settings.rules_required = False
            await context.reply("CAPTCHA rules are now disabled.")
        else:
            await context.reply("Use on/off, yes/no or true/false.")

    @registry.command(
        "captchamutetime",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Auto-unmute users who do not solve CAPTCHA.",
        source=_SOURCE,
    )
    async def captcha_mute_time_command(context: Any) -> None:
        settings = await _repo(context).settings(context.chat_id)
        value = context.parsed.arguments.strip().casefold()

        if not value:
            current = (
                format_duration(settings.mute_after_seconds)
                if settings.mute_after_seconds
                else "off"
            )
            await context.reply(f"CAPTCHA auto-unmute time is {current}.")
            return

        if value in {"off", "no", "false", "0"}:
            settings.mute_after_seconds = None
            await context.reply(
                "CAPTCHA auto-unmute is now disabled. Users remain muted until they solve CAPTCHA."
            )
            return

        try:
            duration = parse_duration(value, minimum=timedelta(minutes=1))
        except DurationError as error:
            await context.reply(str(error))
            return

        settings.mute_after_seconds = int(duration.total_seconds())

        await context.reply(
            f"CAPTCHA auto-unmute time set to {format_duration(settings.mute_after_seconds)}."
        )


async def handle_captcha_join(context: Any, user: Any) -> bool:
    repository = _repo(context)
    settings = await repository.settings(context.chat_id)

    if not settings.enabled:
        return False

    if await is_automod_exempt(context, user):
        return False

    if await repository.has_completed(context.chat_id, user.id):
        return False

    await restrict_for_captcha(context.client, context.chat_id, user.id)

    challenge = await create_challenge(
        context.redis,
        secret=context.settings.telegram_bot_token,
        chat_id=context.chat_id,
        user_id=user.id,
        mode=settings.mode,
        join_request=False,
        kick_after_seconds=settings.kick_after_seconds if settings.kick_enabled else None,
        mute_after_seconds=settings.mute_after_seconds,
        rules_required=settings.rules_required,
    )

    markup = group_verify_markup(
        secret=context.settings.telegram_bot_token,
        token=challenge.token,
        mode=settings.mode,
        button_text=settings.button_text,
        bot_username=getattr(context.bot_user, "username", ""),
    )

    sent = await context.client.send_message(
        context.chat_id,
        challenge_intro_text(
            user,
            context.chat_title or "this group",
            button_mode=settings.mode == "button",
        ),
        reply_markup=markup,
    )

    state = await context.redis.get(f"rosex:captcha:challenge:{challenge.token}")
    if state:
        import json
        decoded = json.loads(state)
        decoded["message_id"] = getattr(sent, "id", None)
        decoded["wrong_ban_seconds"] = settings.wrong_ban_seconds
        await context.redis.set(
            f"rosex:captcha:challenge:{challenge.token}",
            json.dumps(decoded, separators=(",", ":")),
            ex=30 * 24 * 60 * 60,
        )

    await context.log_event(
        "automated",
        f"CAPTCHA started for {user.id}.",
    )
    return True


async def handle_captcha_join_request(
    *, client: Any, redis: Any, session: Any, settings_obj: Any,
    request: Any, bot_user: Any,
) -> bool:
    chat, user = request.chat, request.from_user
    repository = CaptchaRepository(session)
    settings = await repository.settings(chat.id)
    if not settings.enabled:
        return False
    query_id = getattr(request, "query_id", None)
    if await repository.has_completed(chat.id, user.id):
        if query_id:
            from vekgram.enums import ChatJoinRequestQueryResult
            await client.answer_chat_join_request_query(query_id, ChatJoinRequestQueryResult.APPROVE)
        else:
            await client.approve_chat_join_request(chat.id, user.id)
        return True
    challenge = await create_challenge(
        redis, secret=settings_obj.telegram_bot_token, chat_id=chat.id,
        user_id=user.id, mode=settings.mode, join_request=True,
        kick_after_seconds=settings.kick_after_seconds if settings.kick_enabled else None,
        mute_after_seconds=None, rules_required=settings.rules_required,
        query_id=query_id,
    )
    if query_id:
        if settings_obj.public_base_url:
            await client.send_chat_join_request_web_app(
                query_id, f"{settings_obj.public_base_url.rstrip('/')}/captcha/{challenge.token}"
            )
        else:
            from vekgram.enums import ChatJoinRequestQueryResult
            await client.answer_chat_join_request_query(query_id, ChatJoinRequestQueryResult.QUEUE)
        return True
    markup = join_request_markup(
        secret=settings_obj.telegram_bot_token, token=challenge.token,
        mode=settings.mode, button_text=settings.button_text,
    )
    try:
        await client.send_message(
            user.id,
            f"Please complete the CAPTCHA to join {getattr(chat, 'title', 'the group')}.",
            reply_markup=markup,
        )
    except Exception:
        return True
    return True


async def begin_private_captcha(context: Any, token: str) -> None:
    repository = _repo(context)
    state = await context.redis.get(f"rosex:captcha:challenge:{token}")

    if not state:
        await context.reply("This CAPTCHA is no longer available.")
        return

    import json
    decoded = json.loads(state)
    settings = await repository.settings(int(decoded["chat_id"]))
    chat_settings = await context.chat_repository.get_or_create(int(decoded["chat_id"]))

    await send_private_challenge(
        context.client,
        context.redis,
        secret=context.settings.telegram_bot_token,
        token=token,
        target_chat_id=context.message_chat.id,
        rules_text=chat_settings.rules_text if settings.rules_required else None,
    )
