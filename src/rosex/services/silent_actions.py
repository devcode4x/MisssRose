from __future__ import annotations

from typing import Any


async def silent_allowed(context: Any) -> bool:
    settings = await context.chat_settings()

    if not settings.silent_actions:
        return False

    log = await context.log_repository.get(context.chat_id)
    return log is not None


async def require_silent_allowed(context: Any, requested: bool) -> bool:
    if not requested:
        return True

    if await silent_allowed(context):
        return True

    await context.reply(
        "Silent actions require /silentactions on and a configured log channel."
    )
    return False
