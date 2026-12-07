from __future__ import annotations

from typing import Any

import structlog
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import async_sessionmaker
from vekgram.enums import ButtonStyle
from vekgram.types import InlineKeyboardButton, InlineKeyboardMarkup

from rosex.config import Settings
from rosex.modules.antiflood import handle_antiflood
from rosex.modules.antiraid import handle_antiraid_join
from rosex.modules.blocklists import handle_blocklists
from rosex.modules.captcha import handle_captcha_join, handle_captcha_join_request
from rosex.services.captcha import accept_rules, answer_captcha, load_challenge, send_private_challenge, solve_captcha
from rosex.modules.filters import handle_filters
from rosex.modules.federations import handle_fedban_passive
from rosex.modules.greetings import send_greeting
from rosex.modules.locks import handle_locks
from rosex.modules.notes import handle_hashtag_note
from rosex.repositories_remaining import CleaningRepository, RegisteredChatRepository
from rosex.services.cleaning import maybe_clean_service
from rosex.repositories import (
    ChatSettingsRepository,
    ConnectionRepository,
    DisabledCommandRepository,
    UserRepository,
    WarningRepository,
)
from rosex.telegram.admin_cache import AdminCache
from rosex.telegram.callbacks import (
    CallbackError,
    decode_callback,
    encode_callback,
)
from rosex.telegram.context import CommandContext
from rosex.telegram.parser import parse_command
from rosex.telegram.permissions import (
    PermissionDenied,
    is_administrator,
    require_command_permission,
)
from rosex.telegram.registry import AdminRight, CommandRegistry

logger = structlog.get_logger(__name__)


class Dispatcher:
    def __init__(
        self,
        *,
        registry: CommandRegistry,
        session_factory: async_sessionmaker,
        settings: Settings,
        redis: Redis,
    ) -> None:
        self.registry = registry
        self.session_factory = session_factory
        self.settings = settings
        self.redis = redis
        self.admin_cache = AdminCache(redis, settings.admin_cache_seconds)
        self.bot_user: Any = None
        self.bot_username: str | None = None
        self.menu_router: Any = None

        def build_menu_router(self) -> None:
        """Create the help and language router once the bot identity is known."""

        from rosex.modules.languages import callback_secret

        self.menu_router = MenuRouter(
            secret=callback_secret(self.settings),
            bot_username=self.bot_username,
            session_factory=self.session_factory,
            default_prefixes=tuple(self.settings.default_prefixes),
        )
        


    async def on_message(self, client: Any, message: Any) -> None:
        chat = getattr(message, "chat", None)
        if chat is None:
            return

        text = (
            getattr(message, "text", None)
            or getattr(message, "caption", None)
            or ""
        )
        actor = getattr(message, "from_user", None)
        chat_type = str(getattr(chat, "type", "")).lower()
        is_group = "group" in chat_type
        is_private = "private" in chat_type

        async with self.session_factory() as session:
            try:
                users = UserRepository(session)
                await users.observe(actor)

                replied = getattr(message, "reply_to_message", None)
                if replied is not None:
                    await users.observe(getattr(replied, "from_user", None))

                chats = ChatSettingsRepository(
                    session,
                    self.settings.default_prefixes,
                )

                target_chat_id = chat.id
                target_chat_title = getattr(chat, "title", None)
                is_connected = False

                if is_group:
                    chat_settings = await chats.get_or_create(
                        chat.id,
                        target_chat_title,
                    )
                    await RegisteredChatRepository(session).observe(
                        chat.id,
                        target_chat_title,
                    )
                    prefixes = tuple(chat_settings.prefixes)
                else:
                    prefixes = self.settings.default_prefixes

                parsed = parse_command(text, prefixes, self.bot_username)

                if parsed is None:
                    if is_group:
                        await self._handle_passive(
                            client, message, session, chat, actor,
                        )
                    await session.commit()
                    return

                spec = self.registry.resolve(parsed.name)

                if spec is None:
                    if is_group:
                        await self._clean_command_after_success(
                            session=session, message=message, chat_id=chat.id,
                            command_type="other",
                        )
                    await session.commit()
                    return

                if actor is None:
                    await message.reply(
                        "I cannot process this command from an unidentified sender."
                    )
                    await session.commit()
                    return

                # Bot-originated commands are opt-in per group and never silently
                # perform privileged actions without the configured review bypass.
                if is_group and getattr(actor, "is_bot", False):
                    settings_for_bot = await chats.get_or_create(
                        chat.id, target_chat_title,
                    )
                    mode = settings_for_bot.bot2bot_mode
                    if mode == "off":
                        await session.commit()
                        return
                    if mode == "admin":
                        member = await client.get_chat_member(chat.id, actor.id)
                        if not is_administrator(getattr(member, "status", None)):
                            await session.commit()
                            return
                    if (
                        spec.required_right is not AdminRight.NONE
                        and not settings_for_bot.bot2bot_skip_review
                    ):
                        from rosex.services.bot_review import create_bot_review
                        context = CommandContext(
                            client=client, message=message, parsed=parsed, spec=spec,
                            session=session, settings=self.settings, bot_user=self.bot_user,
                            admin_cache=self.admin_cache, logger=logger, chat_id=target_chat_id,
                            chat_title=target_chat_title, redis=self.redis, is_connected=is_connected,
                        )
                        await create_bot_review(context, command_text=getattr(message, "text", "") or "")
                        await session.commit()
                        return

                if is_private and spec.supports_connection:
                    record = await ConnectionRepository(session).get(actor.id)
                    if record is not None:
                        target_chat_id = record.chat_id
                        target_chat_title = record.chat_title
                        is_connected = True

                if spec.group_only and not is_group and not is_connected:
                    await message.reply(
                        "This command can only be used in a group, or from a connected private chat."
                    )
                    await session.commit()
                    return

                if spec.private_only and is_group:
                    await message.reply("This command can only be used in a private chat.")
                    await session.commit()
                    return

                if spec.requires_reply and replied is None:
                    await message.reply("This command must be used as a reply to a message.")
                    await session.commit()
                    return

                if is_group and spec.disableable:
                    handled = await self._handle_disabled(
                        session=session, message=message, chat_id=chat.id,
                        actor=actor, command=spec.name, client=client,
                    )
                    if handled:
                        await session.commit()
                        return

                context = CommandContext(
                    client=client,
                    message=message,
                    parsed=parsed,
                    spec=spec,
                    session=session,
                    settings=self.settings,
                    bot_user=self.bot_user,
                    admin_cache=self.admin_cache,
                    logger=logger,
                    chat_id=target_chat_id,
                    chat_title=target_chat_title,
                    redis=self.redis,
                    is_connected=is_connected,
                )

                if (
                    is_group
                    and actor.id == 1087968824
                    and spec.required_right is not AdminRight.NONE
                ):
                    handled = await self._handle_anonymous_admin(context)
                    if handled:
                        await session.commit()
                        return

                await require_command_permission(context)
                await spec.handler(context)
                if is_group:
                    await self._clean_command_after_success(
                        session=session, message=message, chat_id=chat.id,
                        command_type=self._command_type_for_spec(spec),
                    )
                await session.commit()

            except PermissionDenied as error:
                await session.rollback()
                if not error.silent:
                    await message.reply(str(error))
            except Exception:
                await session.rollback()
                logger.exception(
                    "command_failed",
                    chat_id=getattr(chat, "id", None),
                    actor_id=getattr(actor, "id", None),
                    text=text[:64],
                )
                try:
                    await message.reply(
                        "The action could not be completed. The error has been recorded."
                    )
                except Exception:
                    return

    async def _clean_command_after_success(
        self,
        *,
        session: Any,
        message: Any,
        chat_id: int,
        command_type: str,
    ) -> None:
        settings = await CleaningRepository(session).settings(chat_id)
        enabled = set(settings.clean_command_types)
        if "all" not in enabled and command_type not in enabled:
            return
        try:
            await message.delete()
        except Exception:
            return

    @staticmethod
    def _command_type_for_spec(spec: Any | None) -> str:
        if spec is None:
            return "other"
        if spec.required_right.value != "none":
            return "admin"
        return "user"

    async def _handle_passive(
        self,
        client: Any,
        message: Any,
        session: Any,
        chat: Any,
        actor: Any,
    ) -> None:
        async def _noop(_: Any) -> None:
            return None

        from rosex.telegram.parser import ParsedCommand
        from rosex.telegram.registry import AdminRight, CommandSpec

        context = CommandContext(
            client=client,
            message=message,
            parsed=ParsedCommand("", "", "", None),
            spec=CommandSpec(
                name="__passive__", handler=_noop, required_right=AdminRight.NONE,
            ),
            session=session,
            settings=self.settings,
            bot_user=self.bot_user,
            admin_cache=self.admin_cache,
            logger=logger,
            chat_id=chat.id,
            chat_title=getattr(chat, "title", None),
            redis=self.redis,
        )

        from rosex.services.federations import observe_federation_member
        await observe_federation_member(context)

        if await maybe_clean_service(context):
            return
        if await handle_fedban_passive(context):
            return
        if await handle_locks(context):
            return
        if await handle_blocklists(context):
            return
        if await handle_antiflood(context):
            return

        text = getattr(message, "text", None) or getattr(message, "caption", None) or ""
        if text.startswith("#") and await handle_hashtag_note(context):
            return
        await handle_filters(context)

    async def on_chat_member_updated(self, client: Any, update: Any) -> None:
        chat = getattr(update, "chat", None)
        new = getattr(update, "new_chat_member", None)
        old = getattr(update, "old_chat_member", None)
        if chat is None or new is None:
            return

        user = getattr(new, "user", None)
        if user is None or (self.bot_user is not None and user.id == self.bot_user.id):
            return

        def _is_in(member: Any) -> bool:
            status = str(getattr(member, "status", "")).lower()
            return status.endswith(("member", "administrator", "owner"))

        def _is_out(member: Any) -> bool:
            status = str(getattr(member, "status", "")).lower()
            return status.endswith(("left", "banned", "kicked"))

        old_in = _is_in(old) if old is not None else False
        new_in = _is_in(new)
        new_out = _is_out(new)
        is_join = not old_in and new_in
        is_leave = old_in and new_out
        if not is_join and not is_leave:
            return

        async with self.session_factory() as session:
            async def _noop(_: Any) -> None:
                return None

            member_message = type(
                "MemberUpdateMessage", (),
                {"chat": chat, "from_user": user, "id": 0, "text": ""},
            )()
            context = CommandContext(
                client=client,
                message=member_message,
                parsed=type("Parsed", (), {"name": "", "arguments": ""})(),
                spec=type(
                    "MemberCommand", (),
                    {"name": "__member__", "handler": _noop,
                     "required_right": AdminRight.NONE},
                )(),
                session=session,
                settings=self.settings,
                bot_user=self.bot_user,
                admin_cache=self.admin_cache,
                logger=logger,
                chat_id=chat.id,
                chat_title=getattr(chat, "title", None),
                redis=self.redis,
            )
            try:
                if is_join:
                    if await handle_fedban_passive(context):
                        await session.commit()
                        return
                    from rosex.repositories_remaining import FederationRepository
                    joined_fed = await FederationRepository(session).chat_fed(chat.id)
                    if joined_fed is not None:
                        await FederationRepository(session).observe_seen_member(
                            fed_id=joined_fed.fed_id, chat_id=chat.id, user_id=user.id
                        )
                    if await handle_antiraid_join(context, user):
                        await session.commit()
                        return
                    if await handle_captcha_join(context, user):
                        await session.commit()
                        return
                await send_greeting(
                    context, user=user, is_join=is_join, redis=self.redis,
                )
                await session.commit()
            except Exception:
                await session.rollback()
                logger.exception("member_update_failed", chat_id=chat.id, user_id=user.id)

    async def _handle_disabled(
        self,
        *,
        session: Any,
        message: Any,
        chat_id: int,
        actor: Any,
        command: str,
        client: Any,
    ) -> bool:
        repository = DisabledCommandRepository(session)

        if not await repository.is_disabled(chat_id, command):
            return False

        settings = await ChatSettingsRepository(
            session,
            self.settings.default_prefixes,
        ).get_or_create(chat_id)

        if not settings.disable_admin:
            administrators = await self.admin_cache.load(client, chat_id)
            if actor.id in administrators:
                return False

        if settings.disable_delete:
            try:
                await message.delete()
            except Exception:
                pass

        return True

    async def _handle_anonymous_admin(self, context: Any) -> bool:
        settings = await context.chat_settings()

        if settings.anonymous_admin_trust:
            return False

        keyboard = InlineKeyboardMarkup(
            [[
                InlineKeyboardButton(
                    "Verify my permissions",
                    callback_data=encode_callback(
                        self.settings.telegram_bot_token,
                        "anon",
                        context.message.id,
                    ),
                    style=ButtonStyle.PRIMARY,
                )
            ]]
        )

        await context.reply(
            "You are sending this command anonymously. "
            "Tap the button below so I can verify your permissions.",
            reply_markup=keyboard,
        )
        return True

    async def on_callback_query(
        self,
        client: Any,
        callback_query: Any,
    ) -> None:
        data = callback_query.data

        if isinstance(data, bytes):
            data = data.decode("utf-8", errors="ignore")

        try:
            payload = decode_callback(
                self.settings.telegram_bot_token,
                data or "",
            )
        except CallbackError as error:
            await client.answer_callback_query(
                callback_query.id,
                text=str(error),
                show_alert=True,
            )
            return

        if (
            self.menu_router is not None
            and self.menu_router.handles(payload.action)
        ):
            prefixes = await self._prefixes_for_callback(callback_query)
            await self.menu_router.route(
                client,
                callback_query,
                payload,
                prefixes,
            )
            return

        if payload.action == "capok":
            await self._callback_captcha_button(client, callback_query, payload.arguments)
            return
        if payload.action == "capstart":
            await self._callback_captcha_start(client, callback_query, payload.arguments)
            return
        if payload.action == "caprule":
            await self._callback_captcha_rules(client, callback_query, payload.arguments)
            return
        if payload.action == "capans":
            await self._callback_captcha_answer(client, callback_query, payload.arguments)
            return
        if payload.action == "fedlogok":
            await self._callback_fedlog_confirm(client, callback_query, payload.arguments)
            return

        if payload.action in {"botok", "botno"}:
            await self._callback_bot_review(client, callback_query, payload)
            return

        if payload.action in {"privexport", "privdel", "privdelok"}:
            await self._callback_privacy(client, callback_query, payload)
            return

        if payload.action == "rmwarn":
            await self._callback_remove_warning(
                client,
                callback_query,
                payload.arguments,
            )
            return

        if payload.action == "note":
            await self._callback_open_note(client, callback_query, payload.arguments)
            return

        if payload.action == "anon":
            await client.answer_callback_query(
                callback_query.id,
                text=(
                    "Verified. Send the command again, and it will be "
                    "processed with your permissions."
                ),
                show_alert=True,
            )
            return

        await client.answer_callback_query(
            callback_query.id,
            text="This button is no longer supported.",
            show_alert=True,
        )

    async def on_message_reaction(self, client: Any, reaction_update: Any) -> None:
        from rosex.modules.locks import handle_reaction_lock
        from rosex.telegram.parser import ParsedCommand
        from rosex.telegram.registry import CommandSpec
        chat = getattr(reaction_update, "chat", None)
        if chat is None:
            return
        async def _noop(_: Any) -> None:
            return None
        message = type("ReactionMessage", (), {"chat": chat, "id": getattr(reaction_update, "message_id", 0), "from_user": getattr(reaction_update, "user", None)})()
        async with self.session_factory() as session:
            context = CommandContext(client=client, message=message, parsed=ParsedCommand("", "", "", None), spec=CommandSpec(name="__reaction__", handler=_noop, required_right=AdminRight.NONE), session=session, settings=self.settings, bot_user=self.bot_user, admin_cache=self.admin_cache, logger=logger, chat_id=chat.id, chat_title=getattr(chat, "title", None), redis=self.redis)
            await handle_reaction_lock(context, reaction_update)
            await session.commit()

    async def on_chat_join_request(self, client: Any, request: Any) -> None:
        async with self.session_factory() as session:
            try:
                handled = await handle_captcha_join_request(
                    client=client, redis=self.redis, session=session,
                    settings_obj=self.settings, request=request, bot_user=self.bot_user,
                )
                await session.commit()
                if handled:
                    return
            except Exception:
                await session.rollback()
                logger.exception("captcha_join_request_failed")

    async def _callback_captcha_button(self, client: Any, query: Any, arguments: tuple[str, ...]) -> None:
        if not arguments:
            await client.answer_callback_query(query.id); return
        async with self.session_factory() as session:
            ok, message = await solve_captcha(
                client=client, redis=self.redis, session=session,
                secret=self.settings.telegram_bot_token, token=arguments[0],
                user_id=query.from_user.id,
            )
            await session.commit()
        await client.answer_callback_query(query.id, text=message, show_alert=True)

    async def _callback_captcha_start(self, client: Any, query: Any, arguments: tuple[str, ...]) -> None:
        if not arguments:
            await client.answer_callback_query(query.id); return
        token = arguments[0]
        state = await load_challenge(self.redis, token)
        if state is None:
            await client.answer_callback_query(query.id, text="This CAPTCHA is no longer available.", show_alert=True); return
        async with self.session_factory() as session:
            from rosex.repositories import ChatSettingsRepository
            from rosex.repositories_captcha import CaptchaRepository
            cap = await CaptchaRepository(session).settings(int(state["chat_id"]))
            chat_settings = await ChatSettingsRepository(session, self.settings.default_prefixes).get_or_create(int(state["chat_id"]))
            await session.commit()
        await send_private_challenge(
            client, self.redis, secret=self.settings.telegram_bot_token,
            token=token, target_chat_id=query.from_user.id,
            rules_text=chat_settings.rules_text if cap.rules_required else None,
        )
        await client.answer_callback_query(query.id, text="CAPTCHA sent privately.")

    async def _callback_captcha_rules(self, client: Any, query: Any, arguments: tuple[str, ...]) -> None:
        if not arguments:
            await client.answer_callback_query(query.id); return
        ok, message = await accept_rules(redis=self.redis, token=arguments[0], user_id=query.from_user.id)
        await client.answer_callback_query(query.id, text=message, show_alert=not ok)
        if ok:
            await self._callback_captcha_start(client, query, arguments)

    async def _callback_captcha_answer(self, client: Any, query: Any, arguments: tuple[str, ...]) -> None:
        if len(arguments) < 2:
            await client.answer_callback_query(query.id); return
        async with self.session_factory() as session:
            ok, message, refresh = await answer_captcha(
                client=client, redis=self.redis, session=session,
                secret=self.settings.telegram_bot_token, token=arguments[0],
                user_id=query.from_user.id, answer=arguments[1],
            )
            await session.commit()
        await client.answer_callback_query(query.id, text=message, show_alert=not ok)
        if refresh and not ok and "Correct so far" in message:
            await self._callback_captcha_start(client, query, (arguments[0],))

    async def _callback_fedlog_confirm(
        self, client: Any, callback_query: Any, arguments: tuple[str, ...]
    ) -> None:
        from rosex.repositories_remaining import FederationRepository

        if len(arguments) < 2:
            await client.answer_callback_query(callback_query.id)
            return
        fed_id, log_chat_id_raw = arguments[0], arguments[1]
        try:
            log_chat_id = int(log_chat_id_raw)
        except ValueError:
            await client.answer_callback_query(
                callback_query.id, text="Invalid channel reference.", show_alert=True
            )
            return

        message_chat = getattr(callback_query.message, "chat", None)
        if message_chat is None or getattr(message_chat, "id", None) != log_chat_id:
            await client.answer_callback_query(
                callback_query.id, text="This confirmation is no longer valid.", show_alert=True
            )
            return

        async with self.session_factory() as session:
            repo = FederationRepository(session)
            fed = await repo.get(fed_id)
            if fed is None:
                await client.answer_callback_query(
                    callback_query.id, text="Federation not found.", show_alert=True
                )
                return
            if fed.owner_id != callback_query.from_user.id:
                await client.answer_callback_query(
                    callback_query.id,
                    text="Only the federation owner can confirm this.",
                    show_alert=True,
                )
                return
            fed.log_chat_id = log_chat_id
            fed.log_chat_title = getattr(message_chat, "title", None)
            await session.commit()

        await client.answer_callback_query(callback_query.id, text="Federation log enabled.")
        await client.edit_message_text(
            message_chat.id,
            callback_query.message.id,
            "Federation logging is now enabled here.",
        )

    async def _execute_reviewed_bot_command(
        self, *, client: Any, review: Any, session: Any
    ) -> None:
        from rosex.repositories import ChatSettingsRepository

        chat = await client.get_chat(review.chat_id)
        bot_user = await client.get_users(review.bot_id)
        chat_settings_repo = ChatSettingsRepository(session, self.settings.default_prefixes)
        chat_settings = await chat_settings_repo.get_or_create(
            review.chat_id, getattr(chat, "title", None)
        )
        parsed = parse_command(
            review.command_text,
            prefixes=tuple(chat_settings.prefixes),
            bot_username=getattr(self.bot_user, "username", None),
        )
        if parsed is None:
            raise ValueError("The reviewed command could not be parsed.")
        spec = self.registry.resolve(parsed.name)
        if spec is None:
            raise ValueError("The reviewed command is no longer registered.")

        reply_to_message = None
        if review.reply_to_message_id:
            try:
                reply_to_message = await client.get_messages(
                    review.chat_id, review.reply_to_message_id
                )
            except Exception:
                reply_to_message = None

        async def _reply(text: str, **kwargs: Any) -> Any:
            return await client.send_message(review.chat_id, text, **kwargs)

        async def _delete() -> Any:
            if review.source_message_id:
                return await client.delete_messages(review.chat_id, review.source_message_id)
            return None

        message = type("ReviewedBotMessage", (), {})()
        message.id = review.source_message_id or 0
        message.chat = chat
        message.from_user = bot_user
        message.text = review.command_text
        message.reply_to_message = reply_to_message
        message.reply = _reply
        message.delete = _delete
        context = CommandContext(
            client=client,
            message=message,
            parsed=parsed,
            spec=spec,
            session=session,
            settings=self.settings,
            bot_user=self.bot_user,
            admin_cache=self.admin_cache,
            logger=logger,
            chat_id=review.chat_id,
            chat_title=getattr(chat, "title", None),
            redis=self.redis,
        )
        await spec.handler(context)

    async def _callback_bot_review(self, client: Any, query: Any, payload: Any) -> None:
        from rosex.repositories_remaining import BotReviewRepository

        if not payload.arguments:
            await client.answer_callback_query(query.id)
            return
        try:
            member = await client.get_chat_member(query.message.chat.id, query.from_user.id)
            if not is_administrator(getattr(member, "status", None)):
                await client.answer_callback_query(
                    query.id,
                    text="Only administrators can review bot commands.",
                    show_alert=True,
                )
                return
        except Exception:
            await client.answer_callback_query(query.id, text="Review failed.", show_alert=True)
            return

        token = payload.arguments[0]
        try:
            async with self.session_factory() as session:
                repo = BotReviewRepository(session)
                review = await repo.get_pending(token)
                if review is None:
                    await client.answer_callback_query(
                        query.id, text="This review is no longer pending."
                    )
                    return
                status = "denied"
                if payload.action == "botok":
                    await self._execute_reviewed_bot_command(
                        client=client, review=review, session=session
                    )
                    status = "approved"
                await repo.set_status(
                    token, status, reviewer_id=query.from_user.id
                )
                await session.commit()
        except Exception:
            logger.exception("bot_review_execution_failed", review_token=token)
            await client.answer_callback_query(
                query.id, text="The approved command could not be executed.", show_alert=True
            )
            return

        await client.answer_callback_query(query.id, text=f"Bot command {status}.")
        await client.edit_message_text(
            query.message.chat.id,
            query.message.id,
            f"Bot command {status}.\n\nCommand: {review.command_text}",
        )

    async def _callback_privacy(self, client: Any, callback_query: Any, payload: Any) -> None:
        from rosex.modules.privacy import confirm_delete_keyboard, privacy_delete, privacy_export
        from rosex.telegram.parser import ParsedCommand
        from rosex.telegram.registry import CommandSpec
        async def _noop(_: Any) -> None:
            return None
        message = callback_query.message
        async with self.session_factory() as session:
            context = CommandContext(
                client=client,
                message=type("PrivacyMessage", (), {"chat": message.chat, "id": message.id, "from_user": callback_query.from_user, "reply": message.reply})(),
                parsed=ParsedCommand("", "", "", None),
                spec=CommandSpec("__privacy__", _noop, AdminRight.NONE),
                session=session, settings=self.settings, bot_user=self.bot_user,
                admin_cache=self.admin_cache, logger=logger, chat_id=message.chat.id,
                chat_title=None, redis=self.redis,
            )
            if payload.action == "privexport":
                await client.send_document(callback_query.from_user.id, await privacy_export(context), caption="Your ROSE X data export.")
            elif payload.action == "privdel":
                await client.edit_message_text(message.chat.id, message.id, "Confirm deletion/anonymisation of personal profile data.\n\nAudit records and moderation evidence may retain IDs where needed.", reply_markup=confirm_delete_keyboard(self.settings.telegram_bot_token))
            else:
                await privacy_delete(context)
                await session.commit()
                await client.edit_message_text(message.chat.id, message.id, "Personal profile data has been anonymised where deletion is allowed.")
        await client.answer_callback_query(callback_query.id)

    async def _callback_open_note(
        self,
        client: Any,
        callback_query: Any,
        arguments: tuple[str, ...],
    ) -> None:
        from rosex.repositories_content import NoteRepository
        from rosex.services.content_delivery import deliver
        from rosex.services.formatting import render

        if not arguments:
            await client.answer_callback_query(callback_query.id)
            return

        message = callback_query.message
        chat_id = message.chat.id
        name = arguments[0]
        async with self.session_factory() as session:
            note = await NoteRepository(session).get(chat_id, name)
            await session.commit()

        if note is None:
            await client.answer_callback_query(
                callback_query.id, text="That note no longer exists.", show_alert=True,
            )
            return

        rendered = render(
            note.text or "", user=callback_query.from_user,
            chat_title=getattr(message.chat, "title", None) or "this chat",
        )
        await deliver(
            client, chat_id, rendered=rendered, media_type=note.media_type,
            media_id=note.media_id, secret=self.settings.telegram_bot_token,
        )
        await client.answer_callback_query(callback_query.id)

    async def _prefixes_for_callback(
        self,
        callback_query: Any,
    ) -> tuple[str, ...]:
        message = getattr(callback_query, "message", None)
        chat = getattr(message, "chat", None)

        if chat is None:
            return self.settings.default_prefixes

        if "group" not in str(getattr(chat, "type", "")).lower():
            return self.settings.default_prefixes

        async with self.session_factory() as session:
            repository = ChatSettingsRepository(
                session,
                self.settings.default_prefixes,
            )
            prefixes = await repository.get_prefixes(chat.id)
            await session.commit()

        return prefixes

    async def _callback_remove_warning(
        self,
        client: Any,
        callback_query: Any,
        arguments: tuple[str, ...],
    ) -> None:
        if not arguments or not arguments[0].isdigit():
            await client.answer_callback_query(
                callback_query.id,
                text="This button is no longer valid.",
                show_alert=True,
            )
            return

        message = callback_query.message
        chat_id = message.chat.id
        presser = callback_query.from_user

        try:
            member = await client.get_chat_member(chat_id, presser.id)
        except Exception:
            await client.answer_callback_query(
                callback_query.id,
                text="I could not verify your permissions.",
                show_alert=True,
            )
            return

        if not is_administrator(getattr(member, "status", None)):
            await client.answer_callback_query(
                callback_query.id,
                text="Only administrators can remove warnings.",
                show_alert=True,
            )
            return

        async with self.session_factory() as session:
            repository = WarningRepository(session)
            removed = await repository.remove_by_id(int(arguments[0]))
            await session.commit()

        if not removed:
            await client.answer_callback_query(
                callback_query.id,
                text="That warning has already been removed.",
                show_alert=True,
            )
            return

        await client.answer_callback_query(
            callback_query.id,
            text="Warning removed.",
        )

        try:
            await client.edit_message_reply_markup(
                chat_id,
                message.id,
                reply_markup=None,
            )
        except Exception:
            pass
