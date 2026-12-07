from __future__ import annotations

from typing import Any

from rosex.repositories_remaining import RegisteredChatRepository
from rosex.services.formatting import render
from rosex.services.content_delivery import deliver
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE_BOT2BOT = "https://missrose.org/docs/advanced/bot-to-bot"
_SOURCE_SILENT = "https://missrose.org/docs/advanced/silent-actions"
_SOURCE_ECHO = "https://missrose.org/docs/echo"


def register_advanced_misc_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "bot2bot",
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        summary="Control whether bots can trigger ROSE X commands.",
        source=_SOURCE_BOT2BOT,
    )
    async def bot2bot(context: Any) -> None:
        value = context.parsed.arguments.strip().casefold()
        settings = await context.chat_settings()

        if not value:
            await context.reply(f"Bot-to-bot mode is currently {settings.bot2bot_mode}.")
            return

        if value not in {"off", "admin", "all"}:
            await context.reply("Use off, admin or all.")
            return

        settings.bot2bot_mode = value
        await context.reply(f"Bot-to-bot mode set to {value}.")

    @registry.command(
        "bot2botskipreview",
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        summary="Skip admin review for trusted bot commands.",
        source=_SOURCE_BOT2BOT,
    )
    async def bot2bot_skip_review(context: Any) -> None:
        value = context.parsed.arguments.strip().casefold()
        settings = await context.chat_settings()

        if value == "on":
            settings.bot2bot_skip_review = True
        elif value == "off":
            settings.bot2bot_skip_review = False
        else:
            await context.reply(f"Bot command skip-review is currently {'on' if settings.bot2bot_skip_review else 'off'}.")
            return

        await context.reply(f"Bot command skip-review is now {'on' if settings.bot2bot_skip_review else 'off'}.")

    @registry.command(
        "silentactions",
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        summary="Enable or disable silent automated actions.",
        source=_SOURCE_SILENT,
    )
    async def silentactions(context: Any) -> None:
        value = context.parsed.arguments.strip().casefold()
        settings = await context.chat_settings()

        if value == "on":
            log = await context.log_repository.get(context.chat_id)
            if log is None:
                await context.reply("A log channel is required before enabling silent actions.")
                return
            settings.silent_actions = True
        elif value == "off":
            settings.silent_actions = False
        else:
            await context.reply(f"Silent actions are currently {'on' if settings.silent_actions else 'off'}.")
            return

        await context.reply(f"Silent actions are now {'on' if settings.silent_actions else 'off'}.")

    @registry.command(
        "echo",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        summary="Send formatted text through ROSE X.",
        source=_SOURCE_ECHO,
    )
    async def echo(context: Any) -> None:
        text = context.parsed.arguments.strip()
        if not text:
            await context.reply("Provide text to echo.")
            return

        rendered = render(text, user=context.actor, chat_title=context.chat_title or "this chat")
        await deliver(
            context.client,
            context.chat_id,
            rendered=rendered,
            media_type=None,
            media_id=None,
            secret=context.settings.telegram_bot_token,
        )

    @registry.command(
        "say",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        summary="Alias of echo.",
        source=_SOURCE_ECHO,
    )
    async def say(context: Any) -> None:
        await echo(context)

    @registry.command(
        "broadcast",
        private_only=True,
        summary="Bot-owner broadcast to registered groups.",
        source=_SOURCE_ECHO,
    )
    async def broadcast(context: Any) -> None:
        if context.actor.id not in context.settings.bot_owner_ids:
            await context.reply("Only a configured bot owner can broadcast.")
            return

        text = context.parsed.arguments.strip()
        if not text:
            await context.reply("Provide a broadcast message.")
            return

        chat_ids = await RegisteredChatRepository(context.session).list_chat_ids()
        sent = 0
        failed = 0

        for chat_id in chat_ids:
            try:
                await context.client.send_message(chat_id, text)
                sent += 1
            except Exception:
                failed += 1

        await context.reply(f"Broadcast complete.\nSent: {sent}\nFailed: {failed}")
