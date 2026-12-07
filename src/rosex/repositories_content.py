from __future__ import annotations

from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from rosex.models_content import Filter, Note


class NoteRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def save(
        self,
        *,
        chat_id: int,
        name: str,
        text: str | None,
        media_type: str | None,
        media_id: str | None,
    ) -> Note:
        name = name.casefold()
        result = await self.session.execute(
            select(Note).where(
                Note.chat_id == chat_id,
                Note.name == name,
            )
        )
        note = result.scalar_one_or_none()

        if note is None:
            note = Note(
                chat_id=chat_id,
                name=name,
                text=text,
                media_type=media_type,
                media_id=media_id,
            )
            self.session.add(note)
        else:
            note.text = text
            note.media_type = media_type
            note.media_id = media_id

        await self.session.flush()
        return note

    async def get(self, chat_id: int, name: str) -> Note | None:
        result = await self.session.execute(
            select(Note).where(
                Note.chat_id == chat_id,
                Note.name == name.casefold(),
            )
        )
        return result.scalar_one_or_none()

    async def list_names(self, chat_id: int) -> list[str]:
        result = await self.session.execute(
            select(Note.name)
            .where(Note.chat_id == chat_id)
            .order_by(Note.name)
        )
        return list(result.scalars().all())

    async def delete(self, chat_id: int, name: str) -> bool:
        note = await self.get(chat_id, name)
        if note is None:
            return False
        await self.session.delete(note)
        await self.session.flush()
        return True

    async def delete_all(self, chat_id: int) -> int:
        result = await self.session.execute(
            delete(Note).where(Note.chat_id == chat_id)
        )
        await self.session.flush()
        return int(result.rowcount or 0)


class FilterRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def save(
        self,
        *,
        chat_id: int,
        trigger: str,
        match_mode: str,
        text: str | None,
        media_type: str | None,
        media_id: str | None,
    ) -> Filter:
        trigger = trigger.casefold()
        result = await self.session.execute(
            select(Filter).where(
                Filter.chat_id == chat_id,
                Filter.trigger == trigger,
            )
        )
        record = result.scalar_one_or_none()

        if record is None:
            record = Filter(
                chat_id=chat_id,
                trigger=trigger,
                match_mode=match_mode,
                text=text,
                media_type=media_type,
                media_id=media_id,
            )
            self.session.add(record)
        else:
            record.match_mode = match_mode
            record.text = text
            record.media_type = media_type
            record.media_id = media_id

        await self.session.flush()
        return record

    async def list_for_chat(self, chat_id: int) -> list[Filter]:
        result = await self.session.execute(
            select(Filter)
            .where(Filter.chat_id == chat_id)
            .order_by(Filter.trigger)
        )
        return list(result.scalars().all())

    async def delete(self, chat_id: int, trigger: str) -> bool:
        result = await self.session.execute(
            select(Filter).where(
                Filter.chat_id == chat_id,
                Filter.trigger == trigger.casefold(),
            )
        )
        record = result.scalar_one_or_none()
        if record is None:
            return False
        await self.session.delete(record)
        await self.session.flush()
        return True

    async def delete_all(self, chat_id: int) -> int:
        result = await self.session.execute(
            delete(Filter).where(Filter.chat_id == chat_id)
        )
        await self.session.flush()
        return int(result.rowcount or 0)
