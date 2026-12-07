from __future__ import annotations

from typing import Any

from rosex.services.content_delivery import classify_media, deliver
from rosex.services.formatting import render
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/greetings"
_TRUE = {"on", "yes", "true", "enable", "enabled"}
_FALSE = {"off", "no", "false", "disable", "disabled"}

DEFAULT_WELCOME = (
    "Hey there {first}, and welcome to {chatname}! How are you?"
)
DEFAULT_GOODBYE = "Nice knowing you!"

CLEAN_WELCOME_KEY = "rosex:cleanwelcome:{chat_id}"
CLEAN_WELCOME_TTL = 300


def _reply_media(message: Any) -> tuple[str | None, str | None]:
    replied = getattr(message, "reply_to_message", None)
    if replied is None:
        return None, None
    return classify_media(replied)


def _reply_caption(message: Any) -> str:
    replied = getattr(message, "reply_to_message", None)
    if replied is None:
        return ""
    return (
        getattr(replied, "text", None)
        or getattr(replied, "caption", None)
        or ""
    ).strip()


def register_greeting_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "welcome",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Toggle or view the welcome message.",
        source=_SOURCE,
    )
    async def welcome_command(context: Any) -> None:
        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if value in _TRUE:
            settings.welcome_enabled = True
            await context.reply("Welcome messages are now enabled.")
            return
        if value in _FALSE:
            settings.welcome_enabled = False
            await context.reply("Welcome messages are now disabled.")
            return

        raw = settings.welcome_text or DEFAULT_WELCOME
        state = "enabled" if settings.welcome_enabled else "disabled"

        if value == "noformat":
            await context.reply(
                f"Welcome messages are {state}.\n\nRaw welcome:\n{raw}"
            )
            return

        from vekgram.enums import ParseMode

        rendered = render(
            raw,
            user=context.actor,
            chat_title=getattr(context.message_chat, "title", None)
            or "this chat",
        )
        from rosex.services.formatting import build_keyboard

        await context.reply(
            f"Welcome messages are {state}. Preview:\n\n{rendered.text}",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=build_keyboard(
                rendered.buttons,
                context.settings.telegram_bot_token,
            ),
        )

    @registry.command(
        "setwelcome",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set a custom welcome message.",
        source=_SOURCE,
    )
    async def set_welcome_command(context: Any) -> None:
        settings = await context.chat_settings()
        text = context.parsed.arguments.strip()
        media_type, media_id = _reply_media(context.message)

        if not text and media_id:
            text = _reply_caption(context.message)

        if not text and not media_id:
            await context.reply(
                "Provide welcome text, or reply to an attachment."
            )
            return

        settings.welcome_text = text or None
        settings.welcome_media_type = media_type
        settings.welcome_media_id = media_id
        settings.welcome_enabled = True

        await context.reply("The welcome message has been updated.")
        await context.log_event("settings", "Welcome message updated.")

    @registry.command(
        "resetwelcome",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Restore the default welcome message.",
        source=_SOURCE,
    )
    async def reset_welcome_command(context: Any) -> None:
        settings = await context.chat_settings()
        settings.welcome_text = None
        settings.welcome_media_type = None
        settings.welcome_media_id = None

        await context.reply("The welcome message has been reset to default.")

    @registry.command(
        "goodbye",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Toggle or view the goodbye message.",
        source=_SOURCE,
    )
    async def goodbye_command(context: Any) -> None:
        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if value in _TRUE:
            settings.goodbye_enabled = True
            await context.reply("Goodbye messages are now enabled.")
            return
        if value in _FALSE:
            settings.goodbye_enabled = False
            await context.reply("Goodbye messages are now disabled.")
            return

        raw = settings.goodbye_text or DEFAULT_GOODBYE
        state = "enabled" if settings.goodbye_enabled else "disabled"

        if value == "noformat":
            await context.reply(
                f"Goodbye messages are {state}.\n\nRaw goodbye:\n{raw}"
            )
            return

        from vekgram.enums import ParseMode

        rendered = render(
            raw,
            user=context.actor,
            chat_title=getattr(context.message_chat, "title", None)
            or "this chat",
        )
        from rosex.services.formatting import build_keyboard

        await context.reply(
            f"Goodbye messages are {state}. Preview:\n\n{rendered.text}",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=build_keyboard(
                rendered.buttons,
                context.settings.telegram_bot_token,
            ),
        )

    @registry.command(
        "setgoodbye",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set a custom goodbye message.",
        source=_SOURCE,
    )
    async def set_goodbye_command(context: Any) -> None:
        settings = await context.chat_settings()
        text = context.parsed.arguments.strip()
        media_type, media_id = _reply_media(context.message)

        if not text and media_id:
            text = _reply_caption(context.message)

        if not text and not media_id:
            await context.reply(
                "Provide goodbye text, or reply to an attachment."
            )
            return

        settings.goodbye_text = text or None
        settings.goodbye_media_type = media_type
        settings.goodbye_media_id = media_id
        settings.goodbye_enabled = True

        await context.reply("The goodbye message has been updated.")
        await context.log_event("settings", "Goodbye message updated.")

    @registry.command(
        "resetgoodbye",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Restore the default goodbye message.",
        source=_SOURCE,
    )
    async def reset_goodbye_command(context: Any) -> None:
        settings = await context.chat_settings()
        settings.goodbye_text = None
        settings.goodbye_media_type = None
        settings.goodbye_media_id = None

        await context.reply("The goodbye message has been reset to default.")

    @registry.command(
        "cleanwelcome",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Delete the previous welcome when a new one is sent.",
        source=_SOURCE,
    )
    async def clean_welcome_command(context: Any) -> None:
        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = "enabled" if settings.clean_welcome else "disabled"
            await context.reply(
                f"Welcome cleaning is currently {state}. "
                "Old greetings are removed after 5 minutes."
            )
            return

        if value in _TRUE:
            settings.clean_welcome = True
            await context.reply("Welcome cleaning is now enabled.")
        elif value in _FALSE:
            settings.clean_welcome = False
            await context.reply("Welcome cleaning is now disabled.")
        else:
            await context.reply("Use on/off, yes/no or true/false.")
            return

        await context.log_event(
            "settings",
            f"Welcome cleaning set to {settings.clean_welcome}.",
        )


async def send_greeting(
    context: Any,
    *,
    user: Any,
    is_join: bool,
    redis: Any,
) -> None:
    """Send a welcome or goodbye for a join or leave event."""
    settings = await context.chat_settings()

    if is_join and not settings.welcome_enabled:
        return
    if not is_join and not settings.goodbye_enabled:
        return

    if is_join:
        raw = settings.welcome_text or DEFAULT_WELCOME
        media_type = settings.welcome_media_type
        media_id = settings.welcome_media_id
    else:
        raw = settings.goodbye_text or DEFAULT_GOODBYE
        media_type = settings.goodbye_media_type
        media_id = settings.goodbye_media_id

    rendered = render(
        raw,
        user=user,
        chat_title=getattr(context.message_chat, "title", None)
        or "this chat",
    )

    sent = await deliver(
        context.client,
        context.chat_id,
        rendered=rendered,
        media_type=media_type,
        media_id=media_id,
        secret=context.settings.telegram_bot_token,
        clean_context=context,
    )

    if is_join and settings.clean_welcome and sent is not None:
        key = CLEAN_WELCOME_KEY.format(chat_id=context.chat_id)
        previous = await redis.getset(key, str(sent.id))
        await redis.expire(key, CLEAN_WELCOME_TTL)

        if previous:
            try:
                await context.client.delete_messages(
                    context.chat_id,
                    int(previous),
                )
            except Exception:
                pass
