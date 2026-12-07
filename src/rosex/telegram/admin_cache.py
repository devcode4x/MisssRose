from __future__ import annotations

import json
from typing import Any

from redis.asyncio import Redis

from rosex.telegram.permissions import privileges_to_dict


class AdminCache:
    """Caches Telegram administrator rights for a short period."""

    def __init__(self, redis: Redis, ttl_seconds: int) -> None:
        self.redis = redis
        self.ttl_seconds = ttl_seconds

    @staticmethod
    def _key(chat_id: int) -> str:
        return f"rosex:admins:{chat_id}"

    async def get(self, chat_id: int) -> dict[int, dict[str, Any]] | None:
        raw = await self.redis.get(self._key(chat_id))

        if raw is None:
            return None

        try:
            decoded = json.loads(raw)
        except (TypeError, ValueError):
            return None

        return {int(key): value for key, value in decoded.items()}

    async def store(
        self,
        chat_id: int,
        administrators: dict[int, dict[str, Any]],
    ) -> None:
        await self.redis.set(
            self._key(chat_id),
            json.dumps(
                {str(key): value for key, value in administrators.items()}
            ),
            ex=self.ttl_seconds,
        )

    async def invalidate(self, chat_id: int) -> None:
        await self.redis.delete(self._key(chat_id))

    async def load(
        self,
        client: Any,
        chat_id: int,
        *,
        force: bool = False,
    ) -> dict[int, dict[str, Any]]:
        if not force:
            cached = await self.get(chat_id)
            if cached is not None:
                return cached

        from vekgram.enums import ChatMembersFilter

        administrators: dict[int, dict[str, Any]] = {}

        async for member in client.get_chat_members(
            chat_id,
            filter=ChatMembersFilter.ADMINISTRATORS,
        ):
            user = getattr(member, "user", None)
            if user is None:
                continue

            administrators[user.id] = {
                "status": str(getattr(member, "status", "")),
                "title": getattr(member, "custom_title", None),
                "privileges": privileges_to_dict(
                    getattr(member, "privileges", None)
                ),
            }

        await self.store(chat_id, administrators)
        return administrators
