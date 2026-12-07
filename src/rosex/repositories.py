from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from rosex.models import (
    Approval,
    ChatSettings,
    Connection,
    DisabledCommand,
    LogChannel,
    ModerationAction,
    ObservedUser,
    PurgeMarker,
    Warning,
)


class ChatSettingsRepository:
    def __init__(
        self,
        session: AsyncSession,
        default_prefixes: tuple[str, ...],
    ) -> None:
        self.session = session
        self.default_prefixes = default_prefixes

    async def get_or_create(
        self,
        chat_id: int,
        title: str | None = None,
    ) -> ChatSettings:
        settings = await self.session.get(ChatSettings, chat_id)

        if settings is None:
            settings = ChatSettings(
                chat_id=chat_id,
                title=title,
                prefixes=list(self.default_prefixes),
            )
            self.session.add(settings)
            await self.session.flush()
        elif title and settings.title != title:
            settings.title = title

        return settings

    async def get_prefixes(self, chat_id: int) -> tuple[str, ...]:
        settings = await self.session.get(ChatSettings, chat_id)
        if settings is None:
            return self.default_prefixes
        return tuple(settings.prefixes)

    async def set_prefixes(
        self,
        chat_id: int,
        prefixes: tuple[str, ...],
    ) -> ChatSettings:
        settings = await self.get_or_create(chat_id)
        settings.prefixes = list(prefixes)
        await self.session.flush()
        return settings


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def observe(self, user: Any) -> None:
        if user is None:
            return

        record = await self.session.get(ObservedUser, user.id)

        if record is None:
            record = ObservedUser(
                user_id=user.id,
                username=getattr(user, "username", None),
                first_name=getattr(user, "first_name", "") or "Unknown",
                last_name=getattr(user, "last_name", None),
                is_bot=bool(getattr(user, "is_bot", False)),
            )
            self.session.add(record)
            return

        record.username = getattr(user, "username", None)
        record.first_name = getattr(user, "first_name", "") or "Unknown"
        record.last_name = getattr(user, "last_name", None)
        record.is_bot = bool(getattr(user, "is_bot", False))
        record.last_seen_at = datetime.now(timezone.utc)

    async def find_by_username(self, username: str) -> ObservedUser | None:
        normalised = username.removeprefix("@").lower()
        result = await self.session.execute(
            select(ObservedUser).where(ObservedUser.username.ilike(normalised))
        )
        return result.scalar_one_or_none()


class ModerationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def record(
        self,
        *,
        chat_id: int,
        actor_id: int,
        target_id: int,
        action: str,
        reason: str | None,
        expires_at: datetime | None,
        source_message_id: int | None,
    ) -> ModerationAction:
        entry = ModerationAction(
            chat_id=chat_id,
            actor_id=actor_id,
            target_id=target_id,
            action=action,
            reason=reason,
            expires_at=expires_at,
            source_message_id=source_message_id,
        )
        self.session.add(entry)
        await self.session.flush()
        return entry


class ApprovalRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def approve(
        self,
        *,
        chat_id: int,
        user_id: int,
        approved_by: int,
        reason: str | None,
    ) -> Approval:
        record = await self.session.get(Approval, (chat_id, user_id))

        if record is None:
            record = Approval(
                chat_id=chat_id,
                user_id=user_id,
                approved_by=approved_by,
                reason=reason,
            )
            self.session.add(record)
        else:
            record.approved_by = approved_by
            record.reason = reason

        await self.session.flush()
        return record

    async def get(self, chat_id: int, user_id: int) -> Approval | None:
        return await self.session.get(Approval, (chat_id, user_id))

    async def is_approved(self, chat_id: int, user_id: int) -> bool:
        return await self.get(chat_id, user_id) is not None

    async def unapprove(self, chat_id: int, user_id: int) -> bool:
        record = await self.get(chat_id, user_id)
        if record is None:
            return False
        await self.session.delete(record)
        await self.session.flush()
        return True

    async def list_approved(self, chat_id: int) -> list[Approval]:
        result = await self.session.execute(
            select(Approval)
            .where(Approval.chat_id == chat_id)
            .order_by(Approval.created_at)
        )
        return list(result.scalars().all())

    async def clear(self, chat_id: int) -> int:
        result = await self.session.execute(
            delete(Approval).where(Approval.chat_id == chat_id)
        )
        await self.session.flush()
        return int(result.rowcount or 0)


class WarningRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def purge_expired(
        self,
        chat_id: int,
        user_id: int,
        expiry_seconds: int | None,
    ) -> None:
        if not expiry_seconds:
            return

        cutoff = datetime.now(timezone.utc) - timedelta(seconds=expiry_seconds)
        await self.session.execute(
            delete(Warning).where(
                Warning.chat_id == chat_id,
                Warning.user_id == user_id,
                Warning.created_at < cutoff,
            )
        )
        await self.session.flush()

    async def add(
        self,
        *,
        chat_id: int,
        user_id: int,
        issued_by: int,
        reason: str | None,
    ) -> Warning:
        record = Warning(
            chat_id=chat_id,
            user_id=user_id,
            issued_by=issued_by,
            reason=reason,
        )
        self.session.add(record)
        await self.session.flush()
        return record

    async def count(self, chat_id: int, user_id: int) -> int:
        result = await self.session.execute(
            select(func.count())
            .select_from(Warning)
            .where(Warning.chat_id == chat_id, Warning.user_id == user_id)
        )
        return int(result.scalar_one())

    async def list_for_user(
        self,
        chat_id: int,
        user_id: int,
    ) -> list[Warning]:
        result = await self.session.execute(
            select(Warning)
            .where(Warning.chat_id == chat_id, Warning.user_id == user_id)
            .order_by(Warning.created_at)
        )
        return list(result.scalars().all())

    async def remove_latest(self, chat_id: int, user_id: int) -> bool:
        result = await self.session.execute(
            select(Warning)
            .where(Warning.chat_id == chat_id, Warning.user_id == user_id)
            .order_by(Warning.created_at.desc())
            .limit(1)
        )
        record = result.scalar_one_or_none()

        if record is None:
            return False

        await self.session.delete(record)
        await self.session.flush()
        return True

    async def remove_by_id(self, warning_id: int) -> bool:
        record = await self.session.get(Warning, warning_id)
        if record is None:
            return False
        await self.session.delete(record)
        await self.session.flush()
        return True

    async def reset(self, chat_id: int, user_id: int) -> int:
        result = await self.session.execute(
            delete(Warning).where(
                Warning.chat_id == chat_id,
                Warning.user_id == user_id,
            )
        )
        await self.session.flush()
        return int(result.rowcount or 0)


class DisabledCommandRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def disable(self, chat_id: int, command: str) -> bool:
        existing = await self.session.get(
            DisabledCommand,
            (chat_id, command),
        )
        if existing is not None:
            return False

        self.session.add(
            DisabledCommand(chat_id=chat_id, command=command)
        )
        await self.session.flush()
        return True

    async def enable(self, chat_id: int, command: str) -> bool:
        existing = await self.session.get(
            DisabledCommand,
            (chat_id, command),
        )
        if existing is None:
            return False

        await self.session.delete(existing)
        await self.session.flush()
        return True

    async def list_disabled(self, chat_id: int) -> list[str]:
        result = await self.session.execute(
            select(DisabledCommand.command)
            .where(DisabledCommand.chat_id == chat_id)
            .order_by(DisabledCommand.command)
        )
        return list(result.scalars().all())

    async def is_disabled(self, chat_id: int, command: str) -> bool:
        record = await self.session.get(
            DisabledCommand,
            (chat_id, command),
        )
        return record is not None


class ConnectionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def connect(
        self,
        *,
        user_id: int,
        chat_id: int,
        chat_title: str | None,
    ) -> Connection:
        record = await self.session.get(Connection, user_id)

        if record is None:
            record = Connection(
                user_id=user_id,
                chat_id=chat_id,
                chat_title=chat_title,
            )
            self.session.add(record)
        else:
            record.chat_id = chat_id
            record.chat_title = chat_title
            record.connected_at = datetime.now(timezone.utc)

        await self.session.flush()
        return record

    async def get(self, user_id: int) -> Connection | None:
        return await self.session.get(Connection, user_id)

    async def disconnect(self, user_id: int) -> Connection | None:
        record = await self.get(user_id)
        if record is None:
            return None
        await self.session.delete(record)
        await self.session.flush()
        return record


class LogChannelRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def set_channel(
        self,
        *,
        chat_id: int,
        channel_id: int,
        channel_title: str | None,
    ) -> LogChannel:
        record = await self.session.get(LogChannel, chat_id)

        if record is None:
            record = LogChannel(
                chat_id=chat_id,
                channel_id=channel_id,
                channel_title=channel_title,
            )
            self.session.add(record)
        else:
            record.channel_id = channel_id
            record.channel_title = channel_title

        await self.session.flush()
        return record

    async def get(self, chat_id: int) -> LogChannel | None:
        return await self.session.get(LogChannel, chat_id)

    async def unset(self, chat_id: int) -> bool:
        record = await self.get(chat_id)
        if record is None:
            return False
        await self.session.delete(record)
        await self.session.flush()
        return True


class PurgeMarkerRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def set_marker(
        self,
        *,
        chat_id: int,
        user_id: int,
        from_message_id: int,
    ) -> None:
        record = await self.session.get(PurgeMarker, (chat_id, user_id))

        if record is None:
            self.session.add(
                PurgeMarker(
                    chat_id=chat_id,
                    user_id=user_id,
                    from_message_id=from_message_id,
                )
            )
        else:
            record.from_message_id = from_message_id
            record.created_at = datetime.now(timezone.utc)

        await self.session.flush()

    async def take_marker(
        self,
        chat_id: int,
        user_id: int,
    ) -> int | None:
        record = await self.session.get(PurgeMarker, (chat_id, user_id))
        if record is None:
            return None

        message_id = record.from_message_id
        await self.session.delete(record)
        await self.session.flush()
        return message_id
