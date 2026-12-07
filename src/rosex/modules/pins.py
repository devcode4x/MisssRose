from __future__ import annotations

from typing import Any

from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/moderation/pins"
_TRUE = {"on", "yes", "true"}
_FALSE = {"off", "no", "false"}


def register_pin_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "pin",
        required_right=AdminRight.PIN_MESSAGES,
        group_only=True,
        requires_reply=True,
        summary="Pin the replied message, optionally with a notification.",
        source=_SOURCE,
    )
    async def pin_command(context: Any) -> None:
        replied = getattr(context.message, "reply_to_message", None)

        if replied is None:
            await context.reply("Reply to the message you want pinned.")
            return

        argument = context.parsed.arguments.strip().casefold()
        loud = argument in {"loud", "notify", "violent"}

        if argument and not loud:
            await context.reply(
                "The only supported argument is 'loud'."
            )
            return

        try:
            await context.client.pin_chat_message(
                context.chat_id,
                replied.id,
                disable_notification=not loud,
            )
        except Exception:
            await context.reply("I could not pin that message.")
            return

        await context.log_event(
            "admin",
            f"{context.actor.id} pinned message {replied.id} "
            f"({'loud' if loud else 'silent'}).",
        )

    @registry.command(
        "permapin",
        required_right=AdminRight.PIN_MESSAGES,
        group_only=True,
        summary="Send a new message and pin it.",
        source=_SOURCE,
    )
    async def permapin_command(context: Any) -> None:
        text = context.parsed.arguments.strip()

        if not text:
            await context.reply(
                "Provide the message you want pinned, "
                "for example: /permapin Read the rules."
            )
            return

        if len(text) > 4000:
            await context.reply(
                "Keep the pinned message within 4,000 characters."
            )
            return

        sent = await context.client.send_message(context.chat_id, text)

        try:
            await context.client.pin_chat_message(
                context.chat_id,
                sent.id,
                disable_notification=True,
            )
        except Exception:
            await context.reply(
                "The message was sent, but I could not pin it."
            )
            return

        await context.log_event(
            "admin",
            f"{context.actor.id} created a permapin.",
        )

    @registry.command(
        "unpin",
        required_right=AdminRight.PIN_MESSAGES,
        group_only=True,
        summary="Unpin the latest or replied message.",
        source=_SOURCE,
    )
    async def unpin_command(context: Any) -> None:
        replied = getattr(context.message, "reply_to_message", None)

        try:
            if replied is not None:
                await context.client.unpin_chat_message(
                    context.chat_id,
                    replied.id,
                )
            else:
                await context.client.unpin_chat_message(context.chat_id)
        except Exception:
            await context.reply("I could not unpin that message.")
            return

        await context.reply("The message has been unpinned.")
        await context.log_event("admin", f"{context.actor.id} unpinned a message.")

    @registry.command(
        "unpinall",
        required_right=AdminRight.OWNER,
        group_only=True,
        summary="Unpin every pinned message.",
        source=_SOURCE,
    )
    async def unpin_all_command(context: Any) -> None:
        try:
            await context.client.unpin_all_chat_messages(context.chat_id)
        except Exception:
            await context.reply("I could not unpin the messages.")
            return

        await context.reply("All pinned messages have been unpinned.")
        await context.log_event(
            "admin",
            f"{context.actor.id} unpinned all messages.",
        )

    @registry.command(
        "antichannelpin",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Stop linked channel posts from being pinned.",
        source=_SOURCE,
    )
    async def anti_channel_pin_command(context: Any) -> None:
        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = "enabled" if settings.anti_channel_pin else "disabled"
            await context.reply(f"Anti channel pin is currently {state}.")
            return

        if value in _TRUE:
            settings.anti_channel_pin = True
            await context.reply(
                "Linked channel posts will now be unpinned automatically."
            )
        elif value in _FALSE:
            settings.anti_channel_pin = False
            await context.reply(
                "Linked channel posts will stay pinned."
            )
        else:
            await context.reply("Use on/off, yes/no or true/false.")
            return

        await context.log_event(
            "settings",
            f"Anti channel pin set to {settings.anti_channel_pin}.",
        )

    @registry.command(
        "cleanlinked",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Delete posts forwarded from the linked channel.",
        source=_SOURCE,
    )
    async def clean_linked_command(context: Any) -> None:
        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = "enabled" if settings.clean_linked else "disabled"
            await context.reply(f"Clean linked is currently {state}.")
            return

        if value in _TRUE:
            settings.clean_linked = True
            await context.reply(
                "Posts from the linked channel will now be deleted."
            )
        elif value in _FALSE:
            settings.clean_linked = False
            await context.reply(
                "Posts from the linked channel will be kept."
            )
        else:
            await context.reply("Use on/off, yes/no or true/false.")
            return

        await context.log_event(
            "settings",
            f"Clean linked set to {settings.clean_linked}.",
        )
