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
        "cp",
        "cc",
        "cdis",
        "ltog",
        "ltp",
    }
)

_NOT_IN_GROUP = {"unknown", "left", "kicked", "banned"}


class MenuRouter:
    """Renders Help, language, connection and lock-type callback screens."""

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
            await self._answer(client, callback_query, "Done.")
            return

        if action == "close":
            await self._close(client, callback_query)
            return

        if action in {"cp", "cc", "cdis"}:
            await self._connection_panel(client, callback_query, action, arguments)
            return

        if action in {"ltog", "ltp"}:
            await self._locktypes_panel(client, callback_query, action, arguments)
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

        await self._answer(
            client,
            callback_query,
            "This button is no longer supported. Please reopen the menu.",
            alert=True,
        )

    # ----- language -----

    async def _show_language_menu(self, client: Any, callback_query: Any) -> None:
        from rosex.modules.languages import LANGUAGES

        message = callback_query.message
        current = await self._current_language(message.chat.id)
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

    async def _set_language(self, client: Any, callback_query: Any, code: str) -> None:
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
                "You need the Change Group Info permission to change my language.",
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

        await self._edit(
            client,
            message,
            pages.language_updated_text(
                code,
                LANGUAGES[code],
                getattr(message.chat, "title", None),
                getattr(actor, "first_name", None),
            ),
            keyboards.language_keyboard(self.secret, LANGUAGES, code),
        )
        await self._answer(client, callback_query, f"Language set to {LANGUAGES[code]}.")

    async def _current_language(self, chat_id: int) -> str:
        if self.session_factory is None:
            return "EN-GB"

        from rosex.repositories import ChatSettingsRepository

        async with self.session_factory() as session:
            repository = ChatSettingsRepository(session, self.default_prefixes)
            settings_row = await repository.get_or_create(chat_id)
            await session.commit()
            return getattr(settings_row, "language_code", "EN-GB") or "EN-GB"

    async def _can_change_language(self, client: Any, callback_query: Any) -> bool:
        chat = callback_query.message.chat

        if "private" in str(getattr(chat, "type", "")).lower():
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

    # ----- connection panel -----

    async def _connection_panel(
        self,
        client: Any,
        callback_query: Any,
        action: str,
        arguments: tuple[str, ...],
    ) -> None:
        from rosex.ui.connect_panel import (
            CATEGORIES_BY_KEY,
            category_keyboard,
            category_text,
            panel_keyboard,
            panel_text,
            resolve_access,
        )

        actor = getattr(callback_query, "from_user", None)
        message = callback_query.message

        if not arguments or actor is None:
            await self._answer(client, callback_query, "This panel has expired.", alert=True)
            return

        try:
            chat_id = int(arguments[0])
        except ValueError:
            await self._answer(client, callback_query, "This panel has expired.", alert=True)
            return

        access = await resolve_access(client, chat_id, actor.id)

        if access.status.casefold() in _NOT_IN_GROUP:
            await self._answer(
                client,
                callback_query,
                "You are no longer a member of that group.",
                alert=True,
            )
            return

        try:
            chat = await client.get_chat(chat_id)
            chat_title = getattr(chat, "title", None)
        except Exception:
            chat_title = None

        router_settings = _RouterSettings(self.secret)

        if action == "cdis":
            if self.session_factory is not None:
                from rosex.repositories import ConnectionRepository

                async with self.session_factory() as session:
                    await ConnectionRepository(session).disconnect(actor.id)
                    await session.commit()

            await self._edit(
                client,
                message,
                "**Disconnected**\n"
                "\n"
                f"• **Group:** {chat_title or chat_id}\n"
                f"• **Chat ID:** `{chat_id}`",
                None,
            )
            await self._answer(client, callback_query, "Disconnected.")
            return

        if action == "cc":
            category = CATEGORIES_BY_KEY.get(arguments[1] if len(arguments) > 1 else "")

            if category is None:
                await self._answer(
                    client,
                    callback_query,
                    "That section no longer exists.",
                    alert=True,
                )
                return

            await self._edit(
                client,
                message,
                category_text(
                    category=category,
                    access=access,
                    chat_title=chat_title,
                    chat_id=chat_id,
                ),
                category_keyboard(router_settings, chat_id),
            )
            await self._answer(client, callback_query)
            return

        first = getattr(actor, "first_name", "") or ""
        last = getattr(actor, "last_name", "") or ""

        await self._edit(
            client,
            message,
            panel_text(
                chat_title=chat_title,
                chat_id=chat_id,
                access=access,
                user_name=f"{first} {last}".strip() or "Unknown",
                user_id=actor.id,
            ),
            panel_keyboard(router_settings, chat_id, access),
        )
        await self._answer(client, callback_query)

    # ----- lock types panel -----

    async def _locktypes_panel(
        self,
        client: Any,
        callback_query: Any,
        action: str,
        arguments: tuple[str, ...],
    ) -> None:
        from rosex.repositories_automod import LockRepository
        from rosex.services.lock_detection import SUPPORTED_LOCK_TYPES
        from rosex.telegram.permissions import member_has_right
        from rosex.telegram.registry import AdminRight
        from rosex.ui.locktypes_panel import locktypes_keyboard, locktypes_text

        actor = getattr(callback_query, "from_user", None)
        message = callback_query.message

        if self.session_factory is None:
            await self._answer(
                client,
                callback_query,
                "The lock settings store is unavailable.",
                alert=True,
            )
            return

        if not arguments or actor is None:
            await self._answer(client, callback_query, "This panel has expired.", alert=True)
            return

        try:
            chat_id = int(arguments[0])
        except ValueError:
            await self._answer(client, callback_query, "This panel has expired.", alert=True)
            return

        toggled: str | None = None
        enabled_now = False

        if action == "ltog":
            lock_type = arguments[1].casefold() if len(arguments) > 1 else ""

            if lock_type not in SUPPORTED_LOCK_TYPES:
                await self._answer(
                    client,
                    callback_query,
                    "That lock type is no longer supported.",
                    alert=True,
                )
                return

            try:
                member = await client.get_chat_member(chat_id, actor.id)
            except Exception:
                await self._answer(
                    client,
                    callback_query,
                    "I could not verify your permissions.",
                    alert=True,
                )
                return

            if not member_has_right(member, AdminRight.DELETE_MESSAGES):
                await self._answer(
                    client,
                    callback_query,
                    "You need the Delete Messages permission to change locks.",
                    alert=True,
                )
                return

            toggled = lock_type

        async with self.session_factory() as session:
            repository = LockRepository(session)

            if toggled is not None:
                active = {record.lock_type for record in await repository.list_locks(chat_id)}

                if toggled in active:
                    await repository.unlock(chat_id, toggled)
                    enabled_now = False
                else:
                    await repository.set_lock(
                        chat_id=chat_id,
                        lock_type=toggled,
                        mode="nothing",
                        mode_seconds=None,
                        reason=None,
                    )
                    enabled_now = True

            records = await repository.list_locks(chat_id)
            await session.commit()

        active_types = {record.lock_type for record in records}

        try:
            chat = await client.get_chat(chat_id)
            chat_title = getattr(chat, "title", None)
        except Exception:
            chat_title = None

        await self._edit(
            client,
            message,
            locktypes_text(
                chat_title=chat_title,
                chat_id=chat_id,
                active_types=active_types,
            ),
            locktypes_keyboard(
                self.secret,
                chat_id=chat_id,
                active_types=active_types,
            ),
        )

        if toggled is not None:
            await self._answer(
                client,
                callback_query,
                f"{toggled} is now {'ON' if enabled_now else 'OFF'}.",
            )
        else:
            await self._answer(client, callback_query, "Refreshed.")

    # ----- helpers -----

    async def _edit(self, client: Any, message: Any, text: str, markup: Any) -> None:
        try:
            await client.edit_message_text(
                message.chat.id,
                message.id,
                text,
                reply_markup=markup,
            )
        except Exception:
            try:
                await message.edit_text(text, reply_markup=markup)
            except Exception:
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


class _RouterSettings:
    """Lets panel builders that expect a settings object reuse the router secret."""

    def __init__(self, secret: str) -> None:
        self.callback_secret = secret
        self.telegram_bot_token = secret
