from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from vekgram.types import InlineKeyboardMarkup

from rosex.modules.languages import callback_secret
from rosex.telegram.callbacks import encode_callback
from rosex.telegram.permissions import is_administrator, is_owner
from rosex.telegram.registry import AdminRight
from rosex.ui.buttons import danger_button


RIGHT_ATTRIBUTES: dict[AdminRight, str] = {
    AdminRight.CHANGE_INFO: "can_change_info",
    AdminRight.DELETE_MESSAGES: "can_delete_messages",
    AdminRight.RESTRICT_MEMBERS: "can_restrict_members",
    AdminRight.PROMOTE_MEMBERS: "can_promote_members",
    AdminRight.PIN_MESSAGES: "can_pin_messages",
    AdminRight.INVITE_USERS: "can_invite_users",
    AdminRight.MANAGE_TOPICS: "can_manage_topics",
}


@dataclass(frozen=True, slots=True)
class PanelCommand:
    syntax: str
    description: str
    right: AdminRight = AdminRight.NONE


@dataclass(frozen=True, slots=True)
class PanelCategory:
    key: str
    title: str
    commands: tuple[PanelCommand, ...]
    minimum: str = "user"


@dataclass(frozen=True, slots=True)
class Access:
    """What the person pressing the button may actually do."""

    status: str
    is_owner: bool
    is_admin: bool
    rights: dict[str, bool]

    @property
    def label(self) -> str:
        if self.is_owner:
            return "Owner"

        if self.is_admin:
            return "Administrator"

        return "Member"

    def allows(self, right: AdminRight) -> bool:
        if right is AdminRight.NONE:
            return True

        if self.is_owner:
            return True

        if right is AdminRight.OWNER:
            return False

        if not self.is_admin:
            return False

        attribute = RIGHT_ATTRIBUTES.get(right)

        if attribute is None:
            return False

        return bool(self.rights.get(attribute, False))


CATEGORIES: tuple[PanelCategory, ...] = (
    PanelCategory(
        key="info",
        title="Information",
        commands=(
            PanelCommand("/id", "Show user, chat and message identifiers."),
            PanelCommand("/info", "Show a member's profile and status."),
            PanelCommand("/rules", "Read the group rules."),
            PanelCommand("/connection", "Show the group you are connected to."),
            PanelCommand("/disconnect", "End this connection."),
        ),
    ),
    PanelCategory(
        key="mod",
        title="Moderation",
        minimum="admin",
        commands=(
            PanelCommand("/ban <user> [reason]", "Ban a member.", AdminRight.RESTRICT_MEMBERS),
            PanelCommand("/tban <user> <time>", "Ban a member temporarily.", AdminRight.RESTRICT_MEMBERS),
            PanelCommand("/unban <user>", "Lift a ban.", AdminRight.RESTRICT_MEMBERS),
            PanelCommand("/mute <user>", "Stop a member from posting.", AdminRight.RESTRICT_MEMBERS),
            PanelCommand("/tmute <user> <time>", "Mute a member temporarily.", AdminRight.RESTRICT_MEMBERS),
            PanelCommand("/kick <user>", "Remove a member without banning.", AdminRight.RESTRICT_MEMBERS),
            PanelCommand("/del", "Delete the replied message.", AdminRight.DELETE_MESSAGES),
            PanelCommand("/purge [count]", "Delete a run of messages.", AdminRight.DELETE_MESSAGES),
            PanelCommand("/purgeall", "Delete every recent message.", AdminRight.OWNER),
        ),
    ),
    PanelCategory(
        key="warn",
        title="Warnings",
        minimum="admin",
        commands=(
            PanelCommand("/warn <user> [reason]", "Warn a member.", AdminRight.RESTRICT_MEMBERS),
            PanelCommand("/rmwarn <user>", "Remove the latest warning.", AdminRight.RESTRICT_MEMBERS),
            PanelCommand("/warns <user>", "List a member's warnings."),
            PanelCommand("/setwarnlimit <count>", "Change the warning limit.", AdminRight.CHANGE_INFO),
            PanelCommand("/warnmode <mode>", "Choose the punishment at the limit.", AdminRight.CHANGE_INFO),
        ),
    ),
    PanelCategory(
        key="cont",
        title="Content",
        minimum="admin",
        commands=(
            PanelCommand("/notes", "List saved notes."),
            PanelCommand("/save <name>", "Save a note.", AdminRight.CHANGE_INFO),
            PanelCommand("/clear <name>", "Delete a note.", AdminRight.CHANGE_INFO),
            PanelCommand("/filter <word>", "Add an automatic reply.", AdminRight.CHANGE_INFO),
            PanelCommand("/stop <word>", "Remove a filter.", AdminRight.CHANGE_INFO),
            PanelCommand("/setwelcome <text>", "Change the welcome message.", AdminRight.CHANGE_INFO),
        ),
    ),
    PanelCategory(
        key="prot",
        title="Protection",
        minimum="admin",
        commands=(
            PanelCommand("/setflood <count>", "Set the flood limit.", AdminRight.RESTRICT_MEMBERS),
            PanelCommand("/floodmode <action>", "Choose the flood punishment.", AdminRight.RESTRICT_MEMBERS),
            PanelCommand("/lock <type>", "Lock a message type.", AdminRight.RESTRICT_MEMBERS),
            PanelCommand("/unlock <type>", "Unlock a message type.", AdminRight.RESTRICT_MEMBERS),
            PanelCommand("/captcha <on/off>", "Verify new members.", AdminRight.RESTRICT_MEMBERS),
            PanelCommand("/antiraid <on/off>", "Hold back a join wave.", AdminRight.RESTRICT_MEMBERS),
        ),
    ),
    PanelCategory(
        key="set",
        title="Settings",
        minimum="admin",
        commands=(
            PanelCommand("/setrules <text>", "Set the group rules.", AdminRight.CHANGE_INFO),
            PanelCommand("/setlang", "Change the group language.", AdminRight.CHANGE_INFO),
            PanelCommand("/setlog", "Connect a log channel.", AdminRight.CHANGE_INFO),
            PanelCommand("/logchannel", "Show the current log channel.", AdminRight.CHANGE_INFO),
            PanelCommand("/export", "Export group settings.", AdminRight.CHANGE_INFO),
            PanelCommand("/disable <command>", "Disable a command.", AdminRight.CHANGE_INFO),
        ),
    ),
    PanelCategory(
        key="own",
        title="Owner only",
        minimum="owner",
        commands=(
            PanelCommand("/purgeall", "Delete every recent message.", AdminRight.OWNER),
            PanelCommand("/import", "Restore a settings export.", AdminRight.OWNER),
            PanelCommand("/reset confirm", "Reset ROSE X settings.", AdminRight.OWNER),
            PanelCommand("/memberexport <on/off>", "Allow or block member exports.", AdminRight.OWNER),
            PanelCommand("/logadmins <on/off>", "Let admins configure logging.", AdminRight.OWNER),
            PanelCommand("/bot2bot <mode>", "Control bot-to-bot commands.", AdminRight.OWNER),
        ),
    ),
)

CATEGORIES_BY_KEY: dict[str, PanelCategory] = {
    category.key: category for category in CATEGORIES
}


async def resolve_access(client: Any, chat_id: int, user_id: int) -> Access:
    try:
        member = await client.get_chat_member(chat_id, user_id)
    except Exception:
        return Access("unknown", False, False, {})

    status = getattr(member, "status", None)
    privileges = getattr(member, "privileges", None)

    rights = {
        attribute: bool(getattr(privileges, attribute, False))
        for attribute in RIGHT_ATTRIBUTES.values()
    }

    owner = is_owner(status)

    if owner:
        rights = dict.fromkeys(RIGHT_ATTRIBUTES.values(), True)

    return Access(
        status=str(status).split(".")[-1].replace("_", " ").title(),
        is_owner=owner,
        is_admin=is_administrator(status),
        rights=rights,
    )


def visible_categories(access: Access) -> tuple[PanelCategory, ...]:
    result: list[PanelCategory] = []

    for category in CATEGORIES:
        if category.minimum == "owner" and not access.is_owner:
            continue

        if category.minimum == "admin" and not access.is_admin:
            continue

        result.append(category)

    return tuple(result)


def panel_text(
    *,
    chat_title: str | None,
    chat_id: int,
    access: Access,
    user_name: str,
    user_id: int,
) -> str:
    categories = visible_categories(access)
    names = ", ".join(category.title for category in categories)

    return (
        "**Connected group**\n"
        "\n"
        f"• **Group:** {chat_title or 'Unknown'}\n"
        f"• **Chat ID:** `{chat_id}`\n"
        "\n"
        "**You**\n"
        f"• **Name:** {user_name}\n"
        f"• **User ID:** `{user_id}`\n"
        f"• **Status here:** {access.label}\n"
        "\n"
        "Commands you send in this private chat now apply to that group.\n"
        "\n"
        f"**Sections available to you:** {names or 'Information'}\n"
        "\n"
        "Choose a section below to see the exact commands you may use, "
        "with the ones your rights do not cover clearly marked."
    )


def category_text(
    *,
    category: PanelCategory,
    access: Access,
    chat_title: str | None,
    chat_id: int,
) -> str:
    lines = [
        f"**{category.title}**",
        "",
        f"Group: {chat_title or 'Unknown'}",
        f"Chat ID: `{chat_id}`",
        f"Your status: {access.label}",
        "",
    ]

    allowed = 0

    for command in category.commands:
        if access.allows(command.right):
            allowed += 1
            lines.append(f"• `{command.syntax}`")
            lines.append(f"    {command.description}")
        else:
            lines.append(f"• `{command.syntax}` (not available to you)")
            lines.append(f"    {command.description}")

    lines.extend(
        [
            "",
            f"You can use {allowed} of {len(category.commands)} commands in "
            "this section.",
        ]
    )

    return "\n".join(lines)


def panel_keyboard(settings: Any, chat_id: int, access: Access) -> InlineKeyboardMarkup:
    secret = callback_secret(settings)
    categories = visible_categories(access)

    rows: list[list[Any]] = []
    row: list[Any] = []

    for category in categories:
        row.append(
            danger_button(
                category.title,
                callback_data=encode_callback(
                    secret,
                    "cc",
                    str(chat_id),
                    category.key,
                ),
            )
        )

        if len(row) == 2:
            rows.append(row)
            row = []

    if row:
        rows.append(row)

    rows.append(
        [
            danger_button(
                "Disconnect",
                callback_data=encode_callback(secret, "cdis", str(chat_id)),
            ),
            danger_button("Close", callback_data=encode_callback(secret, "close")),
        ]
    )

    return InlineKeyboardMarkup(rows)


def category_keyboard(settings: Any, chat_id: int) -> InlineKeyboardMarkup:
    secret = callback_secret(settings)

    return InlineKeyboardMarkup(
        [
            [
                danger_button(
                    "Back to panel",
                    callback_data=encode_callback(secret, "cp", str(chat_id)),
                ),
                danger_button("Close", callback_data=encode_callback(secret, "close")),
            ]
        ]
)
