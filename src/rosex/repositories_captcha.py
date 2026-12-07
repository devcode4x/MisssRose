from __future__ import annotations

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from rosex.models_captcha import CaptchaCompletion, CaptchaSettings


class CaptchaRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def settings(self, chat_id: int) -> CaptchaSettings:
        record = await self.session.get(CaptchaSettings, chat_id)

        if record is None:
            record = CaptchaSettings(chat_id=chat_id)
            self.session.add(record)
            await self.session.flush()

        return record

    async def has_completed(self, chat_id: int, user_id: int) -> bool:
        record = await self.session.get(CaptchaCompletion, (chat_id, user_id))
        return record is not None

    async def mark_completed(self, chat_id: int, user_id: int) -> None:
        record = await self.session.get(CaptchaCompletion, (chat_id, user_id))

        if record is None:
            self.session.add(
                CaptchaCompletion(
                    chat_id=chat_id,
                    user_id=user_id,
                )
            )
            await self.session.flush()

    async def reset_user(self, chat_id: int, user_id: int) -> bool:
        record = await self.session.get(CaptchaCompletion, (chat_id, user_id))

        if record is None:
            return False

        await self.session.delete(record)
        await self.session.flush()
        return True

    async def reset_chat(self, chat_id: int) -> int:
        result = await self.session.execute(
            delete(CaptchaCompletion).where(CaptchaCompletion.chat_id == chat_id)
        )
        await self.session.flush()
        return int(result.rowcount or 0)
