from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from vekgram.types import ChatPermissions

WARN_MODES: tuple[str, ...] = ("kick", "ban", "tban", "mute", "tmute")
TIMED_WARN_MODES: frozenset[str] = frozenset({"tban", "tmute"})


def full_permissions() -> ChatPermissions:
    return ChatPermissions(
        can_send_messages=True,
        can_send_audios=True,
        can_send_documents=True,
        can_send_photos=True,
        can_send_videos=True,
        can_send_video_notes=True,
        can_send_voice_notes=True,
        can_send_polls=True,
        can_send_other_messages=True,
        can_add_web_page_previews=True,
        can_react_to_messages=True,
        can_change_info=True,
        can_invite_users=True,
        can_pin_messages=True,
        can_manage_topics=True,
    )


def display_name(user: Any) -> str:
    first_name = getattr(user, "first_name", "") or ""
    last_name = getattr(user, "last_name", "") or ""
    full = f"{first_name} {last_name}".strip()
    return full or str(getattr(user, "id", "unknown"))


async def apply_warn_punishment(
    client: Any,
    chat_id: int,
    user_id: int,
    mode: str,
    duration_seconds: int | None,
) -> str:
    """Apply the configured warn punishment and describe it."""
    until: datetime | None = None

    if mode in TIMED_WARN_MODES and duration_seconds:
        until = datetime.now(timezone.utc) + timedelta(
            seconds=duration_seconds
        )

    if mode == "kick":
        await client.ban_chat_member(chat_id, user_id)
        await client.unban_chat_member(chat_id, user_id)
        return "removed from the group"

    if mode == "ban":
        await client.ban_chat_member(chat_id, user_id)
        return "banned"

    if mode == "tban":
        await client.ban_chat_member(chat_id, user_id, until_date=until)
        return "temporarily banned"

    if mode == "mute":
        await client.restrict_chat_member(
            chat_id,
            user_id,
            ChatPermissions(),
        )
        return "muted"

    if mode == "tmute":
        await client.restrict_chat_member(
            chat_id,
            user_id,
            ChatPermissions(),
            until_date=until,
        )
        return "temporarily muted"

    raise ValueError(f"Unsupported warn mode: {mode}")


def format_duration(seconds: int) -> str:
    if seconds % 604800 == 0:
        return f"{seconds // 604800}w"
    if seconds % 86400 == 0:
        return f"{seconds // 86400}d"
    if seconds % 3600 == 0:
        return f"{seconds // 3600}h"
    return f"{max(seconds // 60, 1)}m"
