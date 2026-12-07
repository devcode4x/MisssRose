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

        chat_title = getattr(context.chat, "title", "this group")

        if not settings.rules_text:
            await context.reply(
                "**No rules have been configured yet**\n\n"
                f"This group is **{chat_title}**.\n\n"
                "An administrator can set rules with:\n"
                "`/setrules <rules text>`\n\n"
                "Tip: reply to a formatted message with `/setrules` to save "
                "that message as the group rules."
            )
            return

        rules_body = (
            f"**Rules for {chat_title}**\n\n"
            f"{settings.rules_text}\n\n"
            f"**Chat ID:** `{context.chat.id}`"
        )

        if settings.private_rules and context.actor is not None:
            try:
                await context.client.send_message(context.actor.id, rules_body)
            except Exception:
                await context.reply(
                    "**I could not send the rules privately**\n\n"
                    "Please open a private chat with me first, then run `/rules` again."
                )
                return

            await context.reply(
                "**Rules sent privately**\n\n"
                f"I sent the rules for **{chat_title}** to your private chat."
            )
            return

        await context.reply(rules_body)

    @registry.command(
        "setrules",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set the group's rules.",
        source=_SOURCE,
    )
    async def setrules_command(context: Any) -> None:
        text = context.parsed.arguments.strip() or _reply_text(context.message)

        if not text:
            await context.reply(
                "**Rules text missing**\n\n"
                "Use one of these formats:\n"
                "`/setrules Be kind. No spam. Follow admin instructions.`\n\n"
                "Or reply to a message containing the rules with:\n"
                "`/setrules`"
            )
            return

        settings = await context.chat_repository.get_or_create(
            context.chat.id,
            getattr(context.chat, "title", None),
        )
        settings.rules_text = text

        await context.reply(
            "**Rules updated**\n\n"
            f"The rules for **{getattr(context.chat, 'title', 'this group')}** "
            "have been saved successfully.\n\n"
            f"**Length:** `{len(text)}` characters\n"
            f"**Chat ID:** `{context.chat.id}`\n\n"
            "Members can view them with `/rules`."
        )

    @registry.command(
        "clearrules",
        aliases=("resetrules",),
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Remove the group's rules.",
        source=_SOURCE,
    )
    async def clearrules_command(context: Any) -> None:
        settings = await context.chat_repository.get_or_create(
            context.chat.id,
            getattr(context.chat, "title", None),
        )
        settings.rules_text = None

        await context.reply(
            "**Rules cleared**\n\n"
            "This group no longer has saved rules. Administrators can add new "
            "rules at any time with `/setrules`."
        )

    @registry.command(
        "privaterules",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Choose whether /rules sends rules privately.",
        source=_SOURCE,
    )
    async def private_rules_command(context: Any) -> None:
        argument = context.parsed.arguments.strip().casefold()
        settings = await context.chat_repository.get_or_create(
            context.chat.id,
            getattr(context.chat, "title", None),
        )

        if not argument:
            state = "enabled" if settings.private_rules else "disabled"
            await context.reply(
                "**Private rules delivery**\n\n"
                f"Current state: **{state}**\n\n"
                "Use `/privaterules on` to send rules privately, or "
                "`/privaterules off` to show rules in the group."
            )
            return

        if argument in _TRUE_VALUES:
            settings.private_rules = True
        elif argument in _FALSE_VALUES:
            settings.private_rules = False
        else:
            await context.reply(
                "**Invalid setting**\n\n"
                "Use `/privaterules on` or `/privaterules off`."
            )
            return

        await context.reply(
            "**Private rules delivery updated**\n\n"
            "Rules will now be sent privately."
            if settings.private_rules
            else "**Private rules delivery updated**\n\n"
            "Rules will now be shown in the group."
        )
