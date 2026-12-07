from __future__ import annotations

from typing import Any

VALID_CATEGORIES: tuple[str, ...] = (
    "settings",
    "admin",
    "user",
    "automated",
    "reports",
    "other",
)

CATEGORY_DESCRIPTIONS: dict[str, str] = {
    "settings": "Bot settings which can be toggled or edited.",
    "admin": "Admin actions such as bans, mutes, kicks and warns.",
    "user": "User actions such as kickme, or joining and leaving.",
    "automated": "Automated actions taken by locks, blocklists or antiflood.",
    "reports": "Reports from users through @admin or /report.",
    "other": "Extra features such as notes and filters.",
}


async def send_log_entry(
    context: Any,
    category: str,
    text: str,
) -> None:
    """Deliver a log entry to the configured channel, if enabled."""
    if category not in VALID_CATEGORIES:
        raise ValueError(f"Unknown log category: {category}")

    record = await context.log_repository.get(context.chat_id)

    if record is None or category not in record.categories:
        return

    title = context.chat_title or str(context.chat_id)
    body = f"#{category.upper()}\nChat: {title} ({context.chat_id})\n\n{text}"

    try:
        await context.client.send_message(record.channel_id, body)
    except Exception:
        context.logger.warning(
            "log_delivery_failed",
            chat_id=context.chat_id,
            channel_id=record.channel_id,
        )
