from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from vekgram.types import ChatPermissions

from rosex.services.moderation import apply_warn_punishment, display_name


async def apply_action(
    context: Any,
    *,
    user: Any,
    mode: str,
    mode_seconds: int | None,
    reason: str,
    source: str,
    delete_message: bool = True,
    silent: bool = False,
) -> bool:
    """Delete the offending message and apply a moderation action."""
    if delete_message:
        try:
            await context.message.delete()
        except Exception:
            pass

    expires_at: datetime | None = None

    if mode in {"tban", "tmute"} and mode_seconds:
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=mode_seconds)

    if mode == "warn":
        settings = await context.chat_settings()

        await context.warning_repository.purge_expired(
            context.chat_id,
            user.id,
            settings.warn_expiry_seconds,
        )
        await context.warning_repository.add(
            chat_id=context.chat_id,
            user_id=user.id,
            issued_by=context.bot_user.id,
            reason=reason,
        )
        count = await context.warning_repository.count(context.chat_id, user.id)

        if count >= settings.warn_limit:
            await context.warning_repository.reset(context.chat_id, user.id)
            punishment = await apply_warn_punishment(
                context.client,
                context.chat_id,
                user.id,
                settings.warn_mode,
                settings.warn_mode_duration,
            )
            await context.log_event(
                "automated",
                f"{display_name(user)} reached the warning limit after {source} "
                f"and was {punishment}. Reason: {reason}",
            )
        elif not silent:
            await context.send_action_message(
                f"{display_name(user)} has been warned "
                f"({count}/{settings.warn_limit}).\nReason: {reason}"
            )

        await _record(context, user, f"{source}_warn", reason, None)
        return True

    if mode == "kick":
        await context.client.ban_chat_member(context.chat_id, user.id)
        await context.client.unban_chat_member(context.chat_id, user.id)
    elif mode == "ban":
        await context.client.ban_chat_member(context.chat_id, user.id)
    elif mode == "tban":
        await context.client.ban_chat_member(
            context.chat_id,
            user.id,
            until_date=expires_at,
        )
    elif mode == "mute":
        await context.client.restrict_chat_member(
            context.chat_id,
            user.id,
            ChatPermissions(),
        )
    elif mode == "tmute":
        await context.client.restrict_chat_member(
            context.chat_id,
            user.id,
            ChatPermissions(),
            until_date=expires_at,
        )
    elif mode == "nothing":
        pass
    else:
        raise ValueError(f"Unsupported automated action: {mode}")

    await _record(context, user, f"{source}_{mode}", reason, expires_at)

    if mode != "nothing" and not silent:
        await context.send_action_message(
            f"Automated action applied to {display_name(user)}.\n"
            f"Action: {mode}\nReason: {reason}"
        )

    await context.log_event(
        "automated",
        f"{source} matched {display_name(user)} ({user.id}). "
        f"Action: {mode}. Reason: {reason}",
    )

    return True


async def _record(
    context: Any,
    user: Any,
    action: str,
    reason: str,
    expires_at: datetime | None,
) -> None:
    await context.moderation_repository.record(
        chat_id=context.chat_id,
        actor_id=context.bot_user.id,
        target_id=user.id,
        action=action,
        reason=reason,
        expires_at=expires_at,
        source_message_id=getattr(context.message, "id", None),
    )
