from __future__ import annotations

from typing import Any

from rosex.telegram.callbacks import CallbackPayload
from rosex.ui import keyboards, pages
from rosex.ui.catalog import (
    LIVE_MODULES,
    MODULES_BY_KEY,
    PLANNED_MODULES,
)


class MenuRouter:
    """Renders every help screen and answers its callback queries."""

    def __init__(self, secret: str, bot_username: str | None) -> None:
        self.secret = secret
        self.bot_username = bot_username

    def handles(self, action: str) -> bool:
        return action in {"help", "mod", "ex", "soon", "soonlist", "page"}

    async def route(
        self,
        client: Any,
        callback_query: Any,
        payload: CallbackPayload,
        prefixes: tuple[str, ...],
    ) -> None:
        action = payload.action
        arguments = payload.arguments

        if action == "soon":
            module = MODULES_BY_KEY.get(arguments[0] if arguments else "")
            text = (
                pages.planned_module_text(module)
                if module is not None
                else "This module is not available yet."
            )
            await client.answer_callback_query(
                callback_query.id,
                text=text,
                show_alert=True,
            )
            return

        screen = self._render(action, arguments, prefixes)

        if screen is None:
            await client.answer_callback_query(
                callback_query.id,
                text="This menu is no longer available.",
                show_alert=True,
            )
            return

        text, markup = screen
        message = callback_query.message

        if keyboards.is_markup_equal(
            getattr(message, "reply_markup", None),
            markup,
        ) and (getattr(message, "text", None) or "") == text:
            await client.answer_callback_query(callback_query.id)
            return

        try:
            await client.edit_message_text(
                message.chat.id,
                message.id,
                text,
                reply_markup=markup,
            )
        except Exception:
            await client.answer_callback_query(
                callback_query.id,
                text="This menu could not be updated.",
                show_alert=True,
            )
            return

        await client.answer_callback_query(callback_query.id)

    def _render(
        self,
        action: str,
        arguments: tuple[str, ...],
        prefixes: tuple[str, ...],
    ) -> tuple[str, Any] | None:
        if action == "help":
            page = _as_int(arguments[0] if arguments else "0")
            chunks = keyboards.chunk_modules(LIVE_MODULES)
            page = max(0, min(page, len(chunks) - 1))

            return (
                pages.help_home_text(
                    len(LIVE_MODULES),
                    len(PLANNED_MODULES),
                    prefixes,
                    page,
                    len(chunks),
                ),
                keyboards.help_home_keyboard(
                    self.secret,
                    chunks[page],
                    page,
                    len(chunks),
                ),
            )

        if action == "soonlist":
            page = _as_int(arguments[0] if arguments else "0")
            chunks = keyboards.chunk_modules(PLANNED_MODULES)
            page = max(0, min(page, len(chunks) - 1))

            return (
                pages.planned_text(page, len(chunks)),
                keyboards.planned_keyboard(
                    self.secret,
                    chunks[page],
                    page,
                    len(chunks),
                ),
            )

        if action == "mod":
            if not arguments:
                return None

            module = MODULES_BY_KEY.get(arguments[0])

            if module is None or not module.is_live:
                return None

            page = _as_int(arguments[1] if len(arguments) > 1 else "0")
            per_page = pages.COMMANDS_PER_PAGE
            total = max(
                1,
                (len(module.commands) + per_page - 1) // per_page,
            )
            page = max(0, min(page, total - 1))

            return (
                pages.module_text(module, prefixes, page, total),
                keyboards.module_keyboard(
                    self.secret,
                    module,
                    page,
                    total,
                ),
            )

        if action == "ex":
            if not arguments:
                return None

            module = MODULES_BY_KEY.get(arguments[0])

            if module is None or not module.examples:
                return None

            index = _as_int(arguments[1] if len(arguments) > 1 else "0")
            index = max(0, min(index, len(module.examples) - 1))

            return (
                pages.example_text(module, index),
                keyboards.example_keyboard(
                    self.secret,
                    module,
                    index,
                    len(module.examples),
                    module.examples[index].command,
                ),
            )

        if action == "page":
            key = arguments[0] if arguments else ""

            if key == "start":
                return (
                    pages.start_text("ROSE X", None, prefixes),
                    keyboards.start_keyboard(self.secret, self.bot_username),
                )

            text = pages.PAGES.get(key)

            if text is None:
                return None

            return text, keyboards.page_keyboard(self.secret, key)

        return None


def _as_int(value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0
