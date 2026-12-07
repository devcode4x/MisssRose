from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Literal

from vekgram.types import ChatPermissions

from rosex.telegram.durations import DurationError, parse_duration
from rosex.telegram.registry import AdminRight, CommandRegistry
from rosex.telegram.targets import (
    TargetError,
    ensure_restrictable_target,
    resolve_target,
)

_SOURCE = "https://missrose.org/docs/moderation/restrictions/"


@dataclass(frozen=True, slots=True)
class RestrictionMode:
    action: Literal["ban", "mute", "kick", "unban", "unmute"]
    timed: bool = False
    delete_replied: bool = False
    silent: bool = False


MODES: dict[str, RestrictionMode] = {
    "ban": RestrictionMode("ban"),
    "tban": RestrictionMode("ban", timed=True),
    "dban": RestrictionMode("ban", delete_replied=True),
    "sban": RestrictionMode("ban", delete_replied=True, silent=True),
    "unban": RestrictionMode("unban"),
    "mute": RestrictionMode("mute"),
    "tmute": RestrictionMode("mute", timed=True),
    "dmute": RestrictionMode("mute", delete_replied=True),
    "smute": RestrictionMode("mute", delete_replied=True, silent=True),
    "unmute": RestrictionMode("unmute"),
    "kick": RestrictionMode("kick"),
    "dkick": RestrictionMode("kick", delete_replied=True),
    "skick": RestrictionMode("kick", delete_replied=True, silent=True),
}


def _full_permissions() -> ChatPermissions:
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
        can_edit_tag=True,
        can_change_info=True,
        can_invite_users=True,
        can_pin_messages=True,
        can_manage_topics=True,
        can_manage_linked_peers=True,
    )


def _name(user: Any) -> str:
    first_name = getattr(user, "first_name", "") or ""
    last_name = getattr(user, "last_name", "") or ""
    return f"{first_name} {last_name}".strip() or str(user.id)


async def _delete_replied_message(context: Any) -> None:
    replied = getattr(context.message, "reply_to_message", None)
    if replied is None:
        raise TargetError(
            "This command must be used as a reply to the message being removed."
        )
    await replied.delete()


async def _apply_restriction(
    context: Any,
    mode: RestrictionMode,
    target: Any,
    expires_at: datetime | None,
) -> None:
    chat_id = context.chat.id

    if mode.action == "ban":
        await context.client.ban_chat_member(
            chat_id,
            target.id,
            until_date=expires_at,
        )
        return

    if mode.action == "unban":
        await context.client.unban_chat_member(chat_id, target.id)
        return

    if mode.action == "mute":
        await context.client.restrict_chat_member(
            chat_id,
            target.id,
            ChatPermissions(),
            until_date=expires_at,
        )
        return

    if mode.action == "unmute":
        await context.client.restrict_chat_member(
            chat_id,
            target.id,
            _full_permissions(),
        )
        return

    if mode.action == "kick":
        await context.client.ban_chat_member(chat_id, target.id)
        await context.client.unban_chat_member(chat_id, target.id)
        return

    raise RuntimeError(f"Unsupported restriction action: {mode.action}")


def _success_text(
    mode: RestrictionMode,
    target: Any,
    expires_at: datetime | None,
    reason: str | None,
) -> str:
    verb = {
        "ban": "banned",
        "unban": "unbanned",
        "mute": "muted",
        "unmute": "unmuted",
        "kick": "removed",
    }[mode.action]

    lines = [
        f"{_name(target)} was {verb}.",
        f"User ID: {target.id}",
    ]

    if expires_at is not None:
        lines.append(
            "Until: "
            + expires_at.astimezone(timezone.utc).strftime(
                "%Y-%m-%d %H:%M:%S UTC"
            )
        )

    if reason:
        lines.append(f"Reason: {reason}")

    return "\n".join(lines)


async def restriction_handler(context: Any) -> None:
    mode = MODES[context.spec.name]

    try:
        target_result = await resolve_target(
            context.client,
            context.message,
            context.parsed.arguments,
            required=True,
        )
        assert target_result is not None

        if mode.action not in {"unban", "unmute"}:
            await ensure_restrictable_target(
                context.client,
                context.chat.id,
                target_result.user,
                context.bot_user.id,
            )

        remainder = target_result.remaining_arguments
        expires_at: datetime | None = None

        if mode.timed:
            duration_token, separator, reason = remainder.partition(" ")
            if not duration_token:
                raise DurationError(
                    "Provide a duration such as 30m, 2h, 3d or 1w."
                )
            duration = parse_duration(duration_token)
            expires_at = datetime.now(timezone.utc) + duration
            remainder = reason.strip() if separator else ""

        if mode.delete_replied:
            await _delete_replied_message(context)

        await _apply_restriction(
            context,
            mode,
            target_result.user,
            expires_at,
        )

        reason = remainder or None

        await context.moderation_repository.record(
            chat_id=context.chat.id,
            actor_id=context.actor.id,
            target_id=target_result.user.id,
            action=context.spec.name,
            reason=reason,
            expires_at=expires_at,
            source_message_id=getattr(context.message, "id", None),
        )

        if mode.silent:
            await context.delete_command()
            return

        await context.reply(
            _success_text(
                mode,
                target_result.user,
                expires_at,
                reason,
            )
        )

    except (TargetError, DurationError) as error:
        await context.reply(str(error))


def register_restriction_commands(registry: CommandRegistry) -> None:
    for command_name in MODES:
        registry.register(
            spec=_build_spec(command_name)
        )


def _build_spec(command_name: str) -> Any:
    from rosex.telegram.registry import CommandSpec

    return CommandSpec(
        name=command_name,
        handler=restriction_handler,
        required_right=AdminRight.RESTRICT_MEMBERS,
        group_only=True,
        summary=f"Apply the documented {command_name} moderation action.",
        source=_SOURCE,
    )
