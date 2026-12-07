from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from rosex.models_automod import (
    AntiRaidSettings,
    AntifloodSettings,
    BlocklistEntry,
    BlocklistSettings,
    LockAllowlist,
    LockSetting,
)


class AntifloodRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_or_create(self, chat_id: int) -> AntifloodSettings:
        settings = await self.session.get(AntifloodSettings, chat_id)

        if settings is None:
            settings = AntifloodSettings(chat_id=chat_id)
            self.session.add(settings)
            await self.session.flush()

        return settings


class AntiRaidRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_or_create(self, chat_id: int) -> AntiRaidSettings:
        settings = await self.session.get(AntiRaidSettings, chat_id)

        if settings is None:
            settings = AntiRaidSettings(chat_id=chat_id)
            self.session.add(settings)
            await self.session.flush()

        return settings


class LockRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def set_lock(
        self,
        *,
        chat_id: int,
        lock_type: str,
        mode: str = "nothing",
        mode_seconds: int | None = None,
        reason: str | None = None,
    ) -> LockSetting:
        lock_type = lock_type.casefold()
        record = await self.session.get(LockSetting, (chat_id, lock_type))

        if record is None:
            record = LockSetting(
                chat_id=chat_id,
                lock_type=lock_type,
                mode=mode,
                mode_seconds=mode_seconds,
                reason=reason,
            )
            self.session.add(record)
        else:
            record.mode = mode
            record.mode_seconds = mode_seconds
            record.reason = reason

        await self.session.flush()
        return record

    async def unlock(self, chat_id: int, lock_type: str) -> bool:
        record = await self.session.get(LockSetting, (chat_id, lock_type.casefold()))

        if record is None:
            return False

        await self.session.delete(record)
        await self.session.flush()
        return True

    async def list_locks(self, chat_id: int) -> list[LockSetting]:
        result = await self.session.execute(
            select(LockSetting)
            .where(LockSetting.chat_id == chat_id)
            .order_by(LockSetting.lock_type)
        )
        return list(result.scalars().all())

    async def allowlist_add(self, chat_id: int, item: str) -> bool:
        item = item.casefold()
        existing = await self.session.get(LockAllowlist, (chat_id, item))

        if existing is not None:
            return False

        self.session.add(LockAllowlist(chat_id=chat_id, item=item))
        await self.session.flush()
        return True

    async def allowlist_remove(self, chat_id: int, item: str) -> bool:
        item = item.casefold()
        existing = await self.session.get(LockAllowlist, (chat_id, item))

        if existing is None:
            return False

        await self.session.delete(existing)
        await self.session.flush()
        return True

    async def allowlist_clear(self, chat_id: int) -> int:
        result = await self.session.execute(
            delete(LockAllowlist).where(LockAllowlist.chat_id == chat_id)
        )
        await self.session.flush()
        return int(result.rowcount or 0)

    async def allowlist_items(self, chat_id: int) -> set[str]:
        result = await self.session.execute(
            select(LockAllowlist.item)
            .where(LockAllowlist.chat_id == chat_id)
            .order_by(LockAllowlist.item)
        )
        return set(result.scalars().all())


class BlocklistRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def settings(self, chat_id: int) -> BlocklistSettings:
        settings = await self.session.get(BlocklistSettings, chat_id)

        if settings is None:
            settings = BlocklistSettings(chat_id=chat_id)
            self.session.add(settings)
            await self.session.flush()

        return settings

    async def upsert(
        self,
        *,
        chat_id: int,
        trigger: str,
        match_mode: str,
        entry_type: str,
        reason: str | None,
        mode: str | None,
        mode_seconds: int | None,
        silent: bool,
    ) -> BlocklistEntry:
        trigger = trigger.casefold()

        result = await self.session.execute(
            select(BlocklistEntry).where(
                BlocklistEntry.chat_id == chat_id,
                BlocklistEntry.trigger == trigger,
                BlocklistEntry.entry_type == entry_type,
            )
        )
        record = result.scalar_one_or_none()

        if record is None:
            record = BlocklistEntry(
                chat_id=chat_id,
                trigger=trigger,
                match_mode=match_mode,
                entry_type=entry_type,
                reason=reason,
                mode=mode,
                mode_seconds=mode_seconds,
                silent=silent,
            )
            self.session.add(record)
        else:
            record.match_mode = match_mode
            record.reason = reason
            record.mode = mode
            record.mode_seconds = mode_seconds
            record.silent = silent

        await self.session.flush()
        return record

    async def list_entries(self, chat_id: int) -> list[BlocklistEntry]:
        result = await self.session.execute(
            select(BlocklistEntry)
            .where(BlocklistEntry.chat_id == chat_id)
            .order_by(BlocklistEntry.entry_type, BlocklistEntry.trigger)
        )
        return list(result.scalars().all())

    async def delete(self, chat_id: int, trigger: str) -> int:
        trigger = trigger.casefold()
        result = await self.session.execute(
            delete(BlocklistEntry).where(
                BlocklistEntry.chat_id == chat_id,
                BlocklistEntry.trigger == trigger,
            )
        )
        await self.session.flush()
        return int(result.rowcount or 0)

    async def delete_all(self, chat_id: int) -> int:
        result = await self.session.execute(
            delete(BlocklistEntry).where(BlocklistEntry.chat_id == chat_id)
        )
        await self.session.flush()
        return int(result.rowcount or 0)
