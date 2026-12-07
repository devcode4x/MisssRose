from __future__ import annotations

from typing import Any

from rosex.repositories_remaining import TopicRepository


async def action_topic_id(session: Any, chat_id: int) -> int | None:
    settings = await TopicRepository(session).settings(chat_id)
    return settings.action_topic_id


async def action_send_kwargs(context: Any) -> dict[str, Any]:
    topic_id = await context.action_topic_id()
    if topic_id is None:
        return {}
    return {"message_thread_id": topic_id}
