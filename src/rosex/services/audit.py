from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from rosex.models import LogChannel
from rosex.repositories_audit import AuditRepository


def _display_name(user: Any) -> str | None:
    if user is None:
        return None

    first = getattr(user, "first_name", None) or ""
    last = getattr(user, "last_name", None) or ""
    full = f"{first} {last}".strip()

    return full or getattr(user, "username", None) or str(getattr(user, "id", ""))


def _chat_title(chat: Any, fallback: str | None = None) -> str | None:
    if chat is None:
        return fallback

    return getattr(chat, "title", None) or getattr(chat, "first_name", None) or fallback


def _format_details(details: dict[str, Any]) -> str:
    if not details:
        return "none"

    lines: list[str] = []

    for key, value in details.items():
        if value is None:
            continue

        label = key.replace("_", " ").title()
        lines.append(f"• {label}: {value}")

    return "\n".join(lines) if lines else "none"


def render_audit_message(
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
) -> str:
    created = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    lines = [
        f"#ROSEX_LOG #{category.upper()}",
        "",
        f"Action: {action}",
        f"Status: {status}",
        f"Time: {created}",
        "",
        "Chat",
        f"• Title: {chat_title or 'unknown'}",
        f"• Chat ID: `{chat_id}`",
        "",
        "Actor",
        f"• Name: {actor_name or 'unknown'}",
        f"• User ID: `{actor_id}`" if actor_id is not None else "• User ID: unknown",
    ]

    if target_id is not None or target_name is not None:
        lines.extend(
            [
                "",
                "Target",
                f"• Name: {target_name or 'unknown'}",
                f"• User ID: `{target_id}`" if target_id is not None else "• User ID: unknown",
            ]
        )

    lines.extend(
        [
            "",
            "Command",
            f"• Command: `{command}`" if command else "• Command: none",
            f"• Message ID: `{source_message_id}`" if source_message_id is not None else "• Message ID: unknown",
            "",
            "Reason",
            reason or "not provided",
            "",
            "Details",
            _format_details(details),
        ]
    )

    return "\n".join(lines)


async def record_audit_event(
    *,
    session: Any,
    client: Any,
    chat_id: int,
    chat_title: str | None,
    actor: Any = None,
    target: Any = None,
    category: str = "other",
    action: str,
    command: str | None = None,
    status: str = "success",
    reason: str | None = None,
    details: dict[str, Any] | None = None,
    source_message_id: int | None = None,
) -> None:
    details = details or {}

    actor_id = getattr(actor, "id", None)
    target_id = getattr(target, "id", None)

    event = await AuditRepository(session).create(
        chat_id=chat_id,
        chat_title=chat_title,
        actor_id=actor_id,
        actor_name=_display_name(actor),
        target_id=target_id,
        target_name=_display_name(target),
        category=category,
        action=action,
        command=command,
        status=status,
        reason=reason,
        details=details,
        source_message_id=source_message_id,
    )

    record = await session.get(LogChannel, chat_id)

    if record is None or getattr(record, "channel_id", None) is None:
        return

    text = render_audit_message(
        chat_id=chat_id,
        chat_title=chat_title,
        actor_id=actor_id,
        actor_name=_display_name(actor),
        target_id=target_id,
        target_name=_display_name(target),
        category=category,
        action=action,
        command=command,
        status=status,
        reason=reason,
        details=details,
        source_message_id=source_message_id,
    )

    try:
        await client.send_message(record.channel_id, text)
        event.log_channel_id = record.channel_id
        event.delivered_at = datetime.now(timezone.utc)
    except Exception as error:
        event.log_channel_id = record.channel_id
        event.delivery_error = str(error)[:2000]
