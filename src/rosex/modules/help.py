from __future__ import annotations

from typing import Any

from rosex.telegram.registry import CommandRegistry
from rosex.ui import keyboards, pages
from rosex.ui.catalog import LIVE_MODULES, PLANNED_MODULES
from rosex.ui.widget import WidgetTooLargeError, build_status_widget

_SOURCE = "https://missrose.org/docs/basics"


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

        argument = context.parsed.arguments.strip()

        if argument.startswith("connect_"):
            await context.reply(
                "Send /connect followed by the group ID to finish "
                "connecting, for example:\n"
                f"/connect {argument.removeprefix('connect_')}"
            )
            return

        if argument.casefold() == "help":
            await _send_help_home(context, page=0)
            return

        await context.reply(
            pages.start_text(
                "ROSE X",
                getattr(context.message_chat, "title", None),
                prefixes,
            ),
            reply_markup=keyboards.start_keyboard(
                context.settings.telegram_bot_token,
                getattr(context.bot_user, "username", None),
            ),
        )

    @registry.command(
        "help",
        aliases=("commands", "menu"),
        disableable=True,
        summary="Open the interactive help centre.",
        source=_SOURCE,
    )
    async def help_command(context: Any) -> None:
        query = context.parsed.arguments.strip().casefold()

        if query:
            from rosex.ui.catalog import MODULES_BY_KEY

            match = MODULES_BY_KEY.get(query)

            if match is None:
                match = next(
                    (
                        module
                        for module in LIVE_MODULES + PLANNED_MODULES
                        if module.title.casefold() == query
                    ),
                    None,
                )

            if match is not None and match.is_live:
                settings = await context.chat_settings()
                total = _module_pages(match)

                await context.reply(
                    pages.module_text(
                        match,
                        tuple(settings.prefixes),
                        0,
                        total,
                    ),
                    reply_markup=keyboards.module_keyboard(
                        context.settings.telegram_bot_token,
                        match,
                        0,
                        total,
                    ),
                )
                return

            if match is not None:
                await context.reply(pages.planned_module_text(match))
                return

        await _send_help_home(context, page=0)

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
                "The status widget could not be prepared right now."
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
                "Your Telegram app or this account does not support HTML "
                "widgets yet. Use /help for the full command menu."
            )


def _command_count(context: Any) -> int:
    counted = getattr(context, "registry_command_count", None)
    if isinstance(counted, int) and counted > 0:
        return counted
    return sum(len(module.commands) for module in LIVE_MODULES)


def _module_pages(module: Any) -> int:
    total = len(module.commands)
    per_page = pages.COMMANDS_PER_PAGE
    return max(1, (total + per_page - 1) // per_page)


async def _send_help_home(context: Any, page: int) -> None:
    settings = await context.chat_settings()
    chunks = keyboards.chunk_modules(LIVE_MODULES)
    page = max(0, min(page, len(chunks) - 1))

    await context.reply(
        pages.help_home_text(
            len(LIVE_MODULES),
            len(PLANNED_MODULES),
            tuple(settings.prefixes),
            page,
            len(chunks),
        ),
        reply_markup=keyboards.help_home_keyboard(
            context.settings.telegram_bot_token,
            chunks[page],
            page,
            len(chunks),
        ),
    )
