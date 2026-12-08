from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from rosex.models_audit import AuditEvent


class AuditRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        *,
        chat_id: int,
        chat_title: str | None,
        actor_id: int | None,
        actor_name: str | None,
        target_id: int | None,
        target_name: str | None,
        category: str,
        action: str,
        command: str | None,
        status: str,
        reason: str | None,
        details: dict[str, Any],
        source_message_id: int | None,
    ) -> AuditEvent:
        event = AuditEvent(
            chat_id=chat_id,
            chat_title=chat_title,
            actor_id=actor_id,
            actor_name=actor_name,
            target_id=target_id,
            target_name=target_name,
            category=category,
            action=action,
            command=command,
            status=status,
            reason=reason,
            details=details,
            source_message_id=source_message_id,
        )
        self.session.add(event)
        await self.session.flush()
        return event
