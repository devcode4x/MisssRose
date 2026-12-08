from __future__ import annotations

from typing import Any

from rosex.modules.languages import callback_secret
from rosex.telegram.permissions import is_administrator
from rosex.telegram.registry import CommandRegistry
from rosex.ui import keyboards, pages
from rosex.ui.catalog import LIVE_MODULES, MODULES_BY_KEY, PLANNED_MODULES
from rosex.ui.connect_panel import panel_keyboard, panel_text, resolve_access
from rosex.ui.widget import WidgetTooLargeError, build_status_widget


_SOURCE = "https://missrose.org/docs/basics"


def _is_group_chat(chat: Any) -> bool:
    return "group" in str(getattr(chat, "type", "")).lower()


def _display_name(user: Any) -> str:
    first = getattr(user, "first_name", "") or ""
    last = getattr(user, "last_name", "") or ""
    return f"{first} {last}".strip() or "Unknown"


def _identifier(value: str) -> int | str:
    value = value.strip()

    if value.lstrip("-").isdigit():
        return int(value)

    return value


async def _send_connection_panel_from_start(context: Any, token: str) -> None:
    if context.actor is None:
        await context.reply("I could not identify your account.")
        return

    try:
        chat = await context.client.get_chat(_identifier(token))
    except Exception:
        await context.reply(
            "**Connection failed**\n"
            "\n"
            "I could not find that group. Check the group ID and try again."
        )
        return

    if not _is_group_chat(chat):
        await context.reply("Connections can only be created for groups.")
        return

    try:
        member = await context.client.get_chat_member(chat.id, context.actor.id)
    except Exception:
        await context.reply(
            "**Connection declined**\n"
            "\n"
            "I could not verify that you are an administrator in that group."
        )
        return

    if not is_administrator(getattr(member, "status", None)):
        await context.reply(
            "**Connection declined**\n"
            "\n"
            "Only group administrators can connect ROSE X to a group.\n"
            "\n"
            f"• **Your user ID:** `{context.actor.id}`\n"
            f"• **Chat ID:** `{chat.id}`"
        )
        return

    await context.connection_repository.connect(
        user_id=context.actor.id,
        chat_id=chat.id,
        chat_title=getattr(chat, "title", None),
    )

    access = await resolve_access(context.client, chat.id, context.actor.id)

    await context.reply(
        panel_text(
            chat_title=getattr(chat, "title", None),
            chat_id=chat.id,
            access=access,
            user_name=_display_name(context.actor),
            user_id=context.actor.id,
        ),
        reply_markup=panel_keyboard(context.settings, chat.id, access),
    )


def register_help_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "start",
        disableable=True,
        summary="Show the ROSE X welcome panel.",
        source=_SOURCE,
    )
    async def start_command(context: Any) -> None:
        settings = await context.chat_settings()
        prefixes = tuple(settings.prefixes)
        secret = callback_secret(context.settings)
        argument = context.parsed.arguments.strip()

        if argument.startswith("connect_"):
            token = argument.removeprefix("connect_").strip()

            if not token:
                await context.reply("The connection link is missing a group ID.")
                return

            await _send_connection_panel_from_start(context, token)
            return

        if argument.casefold() == "help":
            await _send_help_home(context)
            return

        await context.reply(
            pages.start_text(
                "ROSE X",
                getattr(context.message_chat, "title", None),
                prefixes,
            ),
            reply_markup=keyboards.start_keyboard(
                secret,
                getattr(context.bot_user, "username", None),
                in_group=_is_group_chat(context.message_chat),
            ),
        )

    @registry.command(
        "help",
        aliases=("commands", "menu"),
        disableable=True,
        summary="Open the complete one-page Help centre.",
        source=_SOURCE,
    )
    async def help_command(context: Any) -> None:
        query = context.parsed.arguments.strip().casefold()
        secret = callback_secret(context.settings)

        if query:
            match = MODULES_BY_KEY.get(query)

            if match is None:
                match = next(
                    (
                        module
                        for module in (*LIVE_MODULES, *PLANNED_MODULES)
                        if module.title.casefold() == query
                    ),
                    None,
                )

            if match is not None and match.is_live:
                settings = await context.chat_settings()

                await context.reply(
                    pages.module_text(
                        match,
                        tuple(settings.prefixes),
                        0,
                        1,
                    ),
                    reply_markup=keyboards.module_keyboard(
                        secret,
                        match,
                        0,
                        1,
                    ),
                )
                return

            if match is not None:
                await context.reply(
                    pages.planned_module_text(match),
                    reply_markup=keyboards.planned_keyboard(secret),
                )
                return

            await context.reply(
                "**Help module not found**\n"
                "\n"
                f"I could not find a Help module named `{query}`.\n"
                "\n"
                "Use `/help` to open the complete Help centre."
            )
            return

        await _send_help_home(context)

    @registry.command(
        "widget",
        private_only=True,
        disableable=True,
        summary="Show the ROSE X status widget.",
        source=_SOURCE,
    )
    async def widget_command(context: Any) -> None:
        try:
            html = build_status_widget(
                module_count=len(LIVE_MODULES),
                command_count=_command_count(context),
                prefix_count=len(context.settings.default_prefixes),
            )
        except WidgetTooLargeError as error:
            context.logger.warning("widget_build_failed", error=str(error))
            await context.reply(
                "**Widget unavailable**\n"
                "\n"
                "The ROSE X status widget could not be prepared right now.\n"
                "\n"
                "Use `/help` to open the full command menu instead."
            )
            return

        try:
            await context.client.send_widget(
                context.message_chat.id,
                html,
                height=190,
                caption="ROSE X status",
                allow_queries=False,
            )
        except Exception:
            context.logger.warning("widget_send_failed")
            await context.reply(
                "**Widget not supported**\n"
                "\n"
                "Your Telegram app or account does not support HTML widgets yet.\n"
                "\n"
                "Use `/help` to open the complete ROSE X Help centre."
            )


def _command_count(context: Any) -> int:
    counted = getattr(context, "registry_command_count", None)

    if isinstance(counted, int) and counted > 0:
        return counted

    return sum(len(module.commands) for module in LIVE_MODULES)


async def _send_help_home(context: Any, page: int = 0) -> None:
    del page

    settings = await context.chat_settings()
    secret = callback_secret(context.settings)

    await context.reply(
        pages.help_home_text(
            len(LIVE_MODULES),
            len(PLANNED_MODULES),
            tuple(settings.prefixes),
            0,
            1,
        ),
        reply_markup=keyboards.help_home_keyboard(
            secret,
            LIVE_MODULES,
            0,
            1,
            planned=PLANNED_MODULES,
        ),
    )
