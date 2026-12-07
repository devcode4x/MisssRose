from __future__ import annotations

from typing import Any

from rosex.telegram.callbacks import CallbackPayload
from rosex.ui import keyboards, pages
from rosex.ui.catalog import (
    LIVE_MODULES,
    MODULES_BY_KEY,
    PLANNED_MODULES,
)

HANDLED_ACTIONS = frozenset(
    {
        "help",
        "mod",
        "ex",
        "soon",
        "soonlist",
        "page",
        "lang",
        "lset",
        "close",
        "nop",
    }
)


class MenuRouter:
    """Renders every help screen and answers its callback queries."""

    def __init__(
        self,
        secret: str,
        bot_username: str | None,
        session_factory: Any | None = None,
        default_prefixes: tuple[str, ...] = ("/", "!", "."),
    ) -> None:
        self.secret = secret
        self.bot_username = bot_username
        self.session_factory = session_factory
        self.default_prefixes = default_prefixes

    def handles(self, action: str) -> bool:
        return action in HANDLED_ACTIONS

    async def route(
        self,
        client: Any,
        callback_query: Any,
        payload: CallbackPayload,
        prefixes: tuple[str, ...],
    ) -> None:
        action = payload.action
        arguments = payload.arguments
        message = callback_query.message

        if action == "nop":
            await self._answer(client, callback_query, "Copied.")
            return

        if action == "close":
            await self._close(client, callback_query)
            return

        if action == "soon":
            module = MODULES_BY_KEY.get(arguments[0] if arguments else "")
            text = (
                pages.planned_module_text(module)
                if module is not None
                else "This module is not available yet."
            )
            await self._answer(client, callback_query, text, alert=True)
            return

        if action in {"help", "page"}:
            await self._edit(
                client,
                message,
                pages.help_home_text(
                    len(LIVE_MODULES),
                    len(PLANNED_MODULES),
                    prefixes,
                ),
                keyboards.help_home_keyboard(
                    self.secret,
                    LIVE_MODULES,
                    planned=PLANNED_MODULES,
                ),
            )
            await self._answer(client, callback_query)
            return

        if action == "soonlist":
            await self._edit(
                client,
                message,
                pages.planned_list_text(PLANNED_MODULES),
                keyboards.planned_keyboard(self.secret),
            )
            await self._answer(client, callback_query)
            return

        if action == "mod":
            module = MODULES_BY_KEY.get(arguments[0] if arguments else "")

            if module is None:
                await self._answer(
                    client,
                    callback_query,
                    "That module no longer exists.",
                    alert=True,
                )
                return

            await self._edit(
                client,
                message,
                pages.module_text(module, prefixes),
                keyboards.module_keyboard(self.secret, module),
            )
            await self._answer(client, callback_query)
            return

        if action == "ex":
            module = MODULES_BY_KEY.get(arguments[0] if arguments else "")

            if module is None or not module.examples:
                await self._answer(
                    client,
                    callback_query,
                    "This module has no examples yet.",
                    alert=True,
                )
                return

            await self._edit(
                client,
                message,
                pages.examples_text(module, prefixes),
                keyboards.examples_keyboard(self.secret, module),
            )
            await self._answer(client, callback_query)
            return

        if action == "lang":
            await self._show_language_menu(client, callback_query)
            return

        if action == "lset":
            await self._set_language(
                client,
                callback_query,
                arguments[0] if arguments else "",
            )
            return

    # ----- language -------------------------------------------------

    async def _show_language_menu(
        self,
        client: Any,
        callback_query: Any,
    ) -> None:
        from rosex.modules.languages import LANGUAGES

        message = callback_query.message
        chat_id = message.chat.id
        current = await self._current_language(chat_id)
        can_change = await self._can_change_language(client, callback_query)

        await self._edit(
            client,
            message,
            pages.language_text(
                current,
                LANGUAGES.get(current, current),
                len(LANGUAGES),
                chat_title=getattr(message.chat, "title", None),
                can_change=can_change,
            ),
            keyboards.language_keyboard(self.secret, LANGUAGES, current),
        )
        await self._answer(client, callback_query)

    async def _set_language(
        self,
        client: Any,
        callback_query: Any,
        code: str,
    ) -> None:
        from rosex.modules.languages import LANGUAGES

        if code not in LANGUAGES:
            await self._answer(
                client,
                callback_query,
                "That language is not supported.",
                alert=True,
            )
            return

        if not await self._can_change_language(client, callback_query):
            await self._answer(
                client,
                callback_query,
                "You need the Change Group Info permission to change my "
                "language in this chat.",
                alert=True,
            )
            return

        if self.session_factory is None:
            await self._answer(
                client,
                callback_query,
                "The language store is unavailable. Please try again later.",
                alert=True,
            )
            return

        from rosex.repositories import ChatSettingsRepository

        message = callback_query.message
        chat_id = message.chat.id

        async with self.session_factory() as session:
            repository = ChatSettingsRepository(session, self.default_prefixes)
            settings_row = await repository.get_or_create(
                chat_id,
                getattr(message.chat, "title", None),
            )
            settings_row.language_code = code
            await session.commit()

        actor = getattr(callback_query, "from_user", None)
        actor_name = getattr(actor, "first_name", None)

        await self._edit(
            client,
            message,
            pages.language_updated_text(
                code,
                LANGUAGES[code],
                getattr(message.chat, "title", None),
                actor_name,
            ),
            keyboards.language_keyboard(self.secret, LANGUAGES, code),
        )
        await self._answer(
            client,
            callback_query,
            f"Language set to {LANGUAGES[code]}.",
        )

    async def _current_language(self, chat_id: int) -> str:
        if self.session_factory is None:
            return "EN-GB"

        from rosex.repositories import ChatSettingsRepository

        async with self.session_factory() as session:
            repository = ChatSettingsRepository(session, self.default_prefixes)
            settings_row = await repository.get_or_create(chat_id)
            return getattr(settings_row, "language_code", "EN-GB") or "EN-GB"

    async def _can_change_language(
        self,
        client: Any,
        callback_query: Any,
    ) -> bool:
        message = callback_query.message
        chat = message.chat
        chat_type = str(getattr(chat, "type", "")).lower()

        if "private" in chat_type:
            return True

        actor = getattr(callback_query, "from_user", None)

        if actor is None:
            return False

        try:
            member = await client.get_chat_member(chat.id, actor.id)
        except Exception:
            return False

        from rosex.telegram.permissions import member_has_right
        from rosex.telegram.registry import AdminRight

        return member_has_right(member, AdminRight.CHANGE_INFO)

    # ----- helpers --------------------------------------------------

    async def _edit(
        self,
        client: Any,
        message: Any,
        text: str,
        markup: Any,
    ) -> None:
        try:
            await client.edit_message_text(
                message.chat.id,
                message.id,
                text,
                reply_markup=markup,
            )
        except Exception:
            # Telegram rejects an edit when nothing changed; that is harmless.
            pass

    async def _answer(
        self,
        client: Any,
        callback_query: Any,
        text: str | None = None,
        *,
        alert: bool = False,
    ) -> None:
        try:
            await client.answer_callback_query(
                callback_query.id,
                text=text,
                show_alert=alert,
            )
        except Exception:
            pass

    async def _close(self, client: Any, callback_query: Any) -> None:
        message = callback_query.message

        try:
            await client.delete_messages(message.chat.id, message.id)
        except Exception:
            await self._edit(client, message, "Closed.", None)

        await self._answer(client, callback_query)
        
