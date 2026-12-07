from __future__ import annotations

from typing import Any

from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/basics/rules/"
_TRUE_VALUES = {"on", "yes", "true"}
_FALSE_VALUES = {"off", "no", "false"}


def _reply_text(message: Any) -> str | None:
    replied = getattr(message, "reply_to_message", None)
    if replied is None:
        return None
    return getattr(replied, "text", None) or getattr(replied, "caption", None)


def register_rule_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "rules",
        group_only=True,
        disableable=True,
        summary="Show the group's rules.",
        source=_SOURCE,
    )
    async def rules_command(context: Any) -> None:
        settings = await context.chat_repository.get_or_create(
            context.chat.id,
            getattr(context.chat, "title", None),
        )

        if not settings.rules_text:
            await context.reply("No rules have been configured for this group.")
            return

        if settings.private_rules and context.actor is not None:
            try:
                await context.client.send_message(
                    context.actor.id,
                    f"Rules for {getattr(context.chat, 'title', 'this group')}:\n\n"
                    f"{settings.rules_text}",
                )
                await context.reply("I sent the group rules to you privately.")
                return
            except Exception:
                await context.reply(
                    "I could not message you privately. Start the bot in a private "
                    "chat, then request the rules again."
                )
                return

        await context.reply(settings.rules_text)

    @registry.command(
        "setrules",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        summary="Set the group's rules.",
        source=_SOURCE,
    )
    async def set_rules_command(context: Any) -> None:
        rules_text = (
            context.parsed.arguments.strip()
            or (_reply_text(context.message) or "").strip()
        )

        if not rules_text:
            await context.reply(
                "Provide the rules after the command or reply to a text message."
            )
            return

        if len(rules_text) > 4000:
            await context.reply(
                "The rules are too long. Keep them within 4,000 characters."
            )
            return

        settings = await context.chat_repository.get_or_create(
            context.chat.id,
            getattr(context.chat, "title", None),
        )
        settings.rules_text = rules_text

        await context.reply("The group rules have been updated.")

    @registry.command(
        "privaterules",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        summary="Choose whether rules are delivered privately.",
        source=_SOURCE,
    )
    async def private_rules_command(context: Any) -> None:
        value = context.parsed.arguments.strip().casefold()

        settings = await context.chat_repository.get_or_create(
            context.chat.id,
            getattr(context.chat, "title", None),
        )

        if not value:
            state = "enabled" if settings.private_rules else "disabled"
            await context.reply(
                f"Private rule delivery is currently {state}."
            )
            return

        if value in _TRUE_VALUES:
            settings.private_rules = True
            await context.reply(
                "Rules will now be delivered privately."
            )
            return

        if value in _FALSE_VALUES:
            settings.private_rules = False
            await context.reply(
                "Rules will now be sent in the group."
            )
            return

        await context.reply(
            "Use on/off, yes/no or true/false."
        )
