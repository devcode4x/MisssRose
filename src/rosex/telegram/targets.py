from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from vekgram.enums import ChatMemberStatus


class TargetError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class ResolvedTarget:
    user: Any
    remaining_arguments: str
    from_reply: bool


def _reply_user(message: Any) -> Any | None:
    replied = getattr(message, "reply_to_message", None)
    if replied is None:
        return None
    return getattr(replied, "from_user", None)


async def resolve_target(
    client: Any,
    message: Any,
    arguments: str,
    *,
    required: bool = True,
) -> ResolvedTarget | None:
    replied_user = _reply_user(message)

    if replied_user is not None:
        return ResolvedTarget(
            user=replied_user,
            remaining_arguments=arguments.strip(),
            from_reply=True,
        )

    stripped = arguments.strip()

    if not stripped:
        if required:
            raise TargetError(
                "Reply to a user or provide a username or numeric user ID."
            )
        return None

    target_token, separator, remainder = stripped.partition(" ")

    is_numeric_id = target_token.isdigit()
    is_username = target_token.startswith("@") and len(target_token) > 1

    if not is_numeric_id and not is_username:
        if required:
            raise TargetError(
                "Reply to a user or provide a username or numeric user ID."
            )
        return None

    identifier: int | str
    identifier = int(target_token) if is_numeric_id else target_token

    try:
        user = await client.get_users(identifier)
    except (ValueError, KeyError):
        raise TargetError(
            "I could not resolve that user. Use a reply, username or user ID."
        ) from None

    return ResolvedTarget(
        user=user,
        remaining_arguments=remainder.strip() if separator else "",
        from_reply=False,
    )


async def ensure_restrictable_target(
    client: Any,
    chat_id: int,
    target: Any,
    bot_user_id: int,
) -> None:
    if target.id == bot_user_id:
        raise TargetError("ROSE X cannot restrict itself.")

    if bool(getattr(target, "is_bot", False)):
        raise TargetError(
            "Use Telegram's administrator controls to remove another bot."
        )

    member = await client.get_chat_member(chat_id, target.id)
    status = getattr(member, "status", None)
    normalised_status = str(status).lower()

    if (
        status == ChatMemberStatus.OWNER
        or normalised_status.endswith("owner")
    ):
        raise TargetError("The group owner cannot be restricted.")

    if (
        status == ChatMemberStatus.ADMINISTRATOR
        or normalised_status.endswith("administrator")
    ):
        raise TargetError(
            "An administrator must be demoted before being restricted."
        )
