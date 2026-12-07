from __future__ import annotations

from typing import Any

from rosex.telegram.permissions import is_administrator


async def is_automod_exempt(context: Any, user: Any) -> bool:
    if user is None:
        return True

    if getattr(user, "id", None) == getattr(context.bot_user, "id", None):
        return True

    try:
        member = await context.client.get_chat_member(context.chat_id, user.id)
        if is_administrator(getattr(member, "status", None)):
            return True
    except Exception:
        pass

    try:
        return await context.approval_repository.is_approved(context.chat_id, user.id)
    except Exception:
        return False
