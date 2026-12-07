from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession
from vekgram.types import ReplyParameters

from rosex.config import Settings
from rosex.models import ChatSettings
from rosex.repositories import (
    ApprovalRepository,
    ChatSettingsRepository,
    ConnectionRepository,
    DisabledCommandRepository,
    LogChannelRepository,
    ModerationRepository,
    PurgeMarkerRepository,
    UserRepository,
    WarningRepository,
)
from rosex.telegram.admin_cache import AdminCache
from rosex.telegram.parser import ParsedCommand
from rosex.telegram.registry import CommandSpec


@dataclass(slots=True)
class CommandContext:
    client: Any
    message: Any
    parsed: ParsedCommand
    spec: CommandSpec
    session: AsyncSession
    settings: Settings
    bot_user: Any
    admin_cache: AdminCache
    logger: Any
    chat_id: int
    chat_title: str | None
    redis: Any
    is_connected: bool = False
    _chat_settings: ChatSettings | None = field(default=None, repr=False)

    @property
    def message_chat(self) -> Any:
        return self.message.chat

    @property
    def chat(self) -> Any:
        """Return the command's target chat, including private connections."""
        if self.is_connected:
            from types import SimpleNamespace

            return SimpleNamespace(id=self.chat_id, title=self.chat_title)
        return self.message_chat

    @property
    def actor(self) -> Any:
        return self.message.from_user

    @property
    def is_private_message(self) -> bool:
        return "private" in str(
            getattr(self.message_chat, "type", "")
        ).lower()

    @property
    def chat_repository(self) -> ChatSettingsRepository:
        return ChatSettingsRepository(
            self.session,
            self.settings.default_prefixes,
        )

    @property
    def user_repository(self) -> UserRepository:
        return UserRepository(self.session)

    @property
    def moderation_repository(self) -> ModerationRepository:
        return ModerationRepository(self.session)

    @property
    def approval_repository(self) -> ApprovalRepository:
        return ApprovalRepository(self.session)

    @property
    def warning_repository(self) -> WarningRepository:
        return WarningRepository(self.session)

    @property
    def disabled_repository(self) -> DisabledCommandRepository:
        return DisabledCommandRepository(self.session)

    @property
    def connection_repository(self) -> ConnectionRepository:
        return ConnectionRepository(self.session)

    @property
    def log_repository(self) -> LogChannelRepository:
        return LogChannelRepository(self.session)

    @property
    def purge_repository(self) -> PurgeMarkerRepository:
        return PurgeMarkerRepository(self.session)

    async def chat_settings(self) -> ChatSettings:
        if self._chat_settings is None:
            self._chat_settings = await self.chat_repository.get_or_create(
                self.chat_id,
                self.chat_title,
            )
        return self._chat_settings

    async def action_topic_id(self) -> int | None:
        if self.is_private_message:
            return None
        from rosex.repositories_remaining import TopicRepository
        settings = await TopicRepository(self.session).settings(self.chat_id)
        return settings.action_topic_id

    async def reply(
        self,
        text: str,
        *,
        clean_type: str | None = None,
        **kwargs: Any,
    ) -> Any:
        if "reply_to_message_id" in kwargs:
            message_id = kwargs.pop("reply_to_message_id")
            kwargs["reply_parameters"] = ReplyParameters(message_id=message_id)
        if "message_thread_id" not in kwargs and not self.is_private_message:
            from rosex.repositories_remaining import TopicRepository
            topic = await TopicRepository(self.session).settings(self.chat_id)
            if topic.action_topic_id is not None:
                kwargs["message_thread_id"] = topic.action_topic_id

        from rosex.services.i18n import translate_outgoing_text

        text = await translate_outgoing_text(self, text)
        sent = await self.message.reply(text, **kwargs)

        if clean_type is None:
            from rosex.services.cleaning import infer_clean_message_type

            clean_type = infer_clean_message_type(self.spec.name)

        if clean_type is not None:
            from rosex.services.cleaning import schedule_bot_message_cleanup

            await schedule_bot_message_cleanup(self, sent, clean_type)

        return sent


    async def send_action_message(
        self, text: str, *, clean_type: str | None = "action", **kwargs: Any
    ) -> Any:
        if "message_thread_id" not in kwargs and not self.is_private_message:
            from rosex.repositories_remaining import TopicRepository
            topic = await TopicRepository(self.session).settings(self.chat_id)
            if topic.action_topic_id is not None:
                kwargs["message_thread_id"] = topic.action_topic_id
        from rosex.services.i18n import translate_outgoing_text

        text = await translate_outgoing_text(self, text)
        sent = await self.client.send_message(self.chat_id, text, **kwargs)
        if clean_type is not None:
            from rosex.services.cleaning import schedule_bot_message_cleanup
            await schedule_bot_message_cleanup(self, sent, clean_type)
        return sent

    async def delete_command(self) -> None:
        try:
            await self.message.delete()
        except Exception:
            return

    async def log_event(self, category: str, text: str) -> None:
        from rosex.services.logging import send_log_entry

        await send_log_entry(self, category, text)
