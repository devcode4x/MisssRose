from __future__ import annotations

from typing import Any

from vekgram.enums import ChatMemberStatus

from rosex.telegram.registry import AdminRight


class PermissionDenied(RuntimeError):
    """Raised when the caller or ROSE X lacks a required Telegram right."""

    def __init__(self, message: str, *, silent: bool = False) -> None:
        super().__init__(message)
        self.silent = silent


RIGHT_TO_ATTRIBUTE: dict[AdminRight, str] = {
    AdminRight.CHANGE_INFO: "can_change_info",
    AdminRight.DELETE_MESSAGES: "can_delete_messages",
    AdminRight.RESTRICT_MEMBERS: "can_restrict_members",
    AdminRight.PROMOTE_MEMBERS: "can_promote_members",
    AdminRight.PIN_MESSAGES: "can_pin_messages",
    AdminRight.INVITE_USERS: "can_invite_users",
    AdminRight.MANAGE_TOPICS: "can_manage_topics",
}

RIGHT_LABELS: dict[AdminRight, str] = {
    AdminRight.CHANGE_INFO: "Change Group Info",
    AdminRight.DELETE_MESSAGES: "Delete Messages",
    AdminRight.RESTRICT_MEMBERS: "Ban Users",
    AdminRight.PROMOTE_MEMBERS: "Add New Admins",
    AdminRight.PIN_MESSAGES: "Pin Messages",
    AdminRight.INVITE_USERS: "Invite Users",
    AdminRight.MANAGE_TOPICS: "Manage Topics",
    AdminRight.OWNER: "Group Owner",
}


def privileges_to_dict(privileges: Any) -> dict[str, bool]:
    if privileges is None:
        return {}

    return {
        attribute: bool(getattr(privileges, attribute, False))
        for attribute in RIGHT_TO_ATTRIBUTE.values()
    }


def status_is(status: Any, expected: ChatMemberStatus) -> bool:
    if status == expected:
        return True
    return str(status).lower().endswith(expected.name.lower())


def is_owner(status: Any) -> bool:
    return status_is(status, ChatMemberStatus.OWNER)


def is_administrator(status: Any) -> bool:
    return is_owner(status) or status_is(
        status,
        ChatMemberStatus.ADMINISTRATOR,
    )


def member_has_right(member: Any, right: AdminRight) -> bool:
    if right is AdminRight.NONE:
        return True

    status = getattr(member, "status", None)

    if is_owner(status):
        return True

    if right is AdminRight.OWNER:
        return False

    if not status_is(status, ChatMemberStatus.ADMINISTRATOR):
        return False

    attribute = RIGHT_TO_ATTRIBUTE.get(right)
    privileges = getattr(member, "privileges", None)

    if attribute is None or privileges is None:
        return False

    return bool(getattr(privileges, attribute, False))


def cached_entry_has_right(
    entry: dict[str, Any] | None,
    right: AdminRight,
) -> bool:
    if right is AdminRight.NONE:
        return True

    if entry is None:
        return False

    status = entry.get("status", "")

    if is_owner(status):
        return True

    if right is AdminRight.OWNER:
        return False

    attribute = RIGHT_TO_ATTRIBUTE.get(right)
    if attribute is None:
        return False

    return bool(entry.get("privileges", {}).get(attribute, False))


async def require_command_permission(context: Any) -> None:
    right = context.spec.required_right

    if right is AdminRight.NONE:
        return

    label = RIGHT_LABELS.get(right, right.value)
    settings = await context.chat_settings()
    silent = not settings.admin_error

    if context.actor is None:
        raise PermissionDenied(
            "This command cannot be used by an unidentified sender.",
            silent=silent,
        )

    administrators = await context.admin_cache.load(
        context.client,
        context.chat_id,
    )
    actor_entry = administrators.get(context.actor.id)

    if actor_entry is None:
        actor_member = await context.client.get_chat_member(
            context.chat_id,
            context.actor.id,
        )
        if not member_has_right(actor_member, right):
            raise PermissionDenied(
                f"You need the Telegram {label} permission to use this command.",
                silent=silent,
            )
    elif not cached_entry_has_right(actor_entry, right):
        raise PermissionDenied(
            f"You need the Telegram {label} permission to use this command.",
            silent=silent,
        )

    bot_entry = administrators.get(context.bot_user.id)

    if bot_entry is None:
        bot_member = await context.client.get_chat_member(
            context.chat_id,
            context.bot_user.id,
        )
        if not member_has_right(bot_member, right):
            raise PermissionDenied(
                f"ROSE X needs the Telegram {label} permission "
                "to perform this action."
            )
    elif not cached_entry_has_right(bot_entry, right):
        raise PermissionDenied(
            f"ROSE X needs the Telegram {label} permission "
            "to perform this action."
        )
