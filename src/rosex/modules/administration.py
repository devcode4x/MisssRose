from __future__ import annotations

from typing import Any

from vekgram.enums import ChatMembersFilter
from vekgram.types import ChatPrivileges

from rosex.services.moderation import display_name
from rosex.telegram.permissions import (
    RIGHT_TO_ATTRIBUTE,
    is_administrator,
    is_owner,
)
from rosex.telegram.registry import AdminRight, CommandRegistry
from rosex.telegram.targets import TargetError, resolve_target

_SOURCE = "https://missrose.org/docs/moderation/admins"
_TRUE = {"on", "yes", "true"}
_FALSE = {"off", "no", "false"}

_PROMOTABLE_ATTRIBUTES: tuple[str, ...] = (
    "can_manage_chat",
    "can_delete_messages",
    "can_manage_video_chats",
    "can_restrict_members",
    "can_change_info",
    "can_invite_users",
    "can_pin_messages",
)


def _privileges_from_member(member: Any) -> dict[str, bool]:
    if is_owner(getattr(member, "status", None)):
        return dict.fromkeys(_PROMOTABLE_ATTRIBUTES, True)

    privileges = getattr(member, "privileges", None)

    if privileges is None:
        return dict.fromkeys(_PROMOTABLE_ATTRIBUTES, False)

    return {
        attribute: bool(getattr(privileges, attribute, False))
        for attribute in _PROMOTABLE_ATTRIBUTES
    }


def register_administration_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "promote",
        required_right=AdminRight.PROMOTE_MEMBERS,
        group_only=True,
        summary="Promote a user using the shared permissions.",
        source=_SOURCE,
    )
    async def promote_command(context: Any) -> None:
        try:
            target = await resolve_target(
                context.client,
                context.message,
                context.parsed.arguments,
            )
        except TargetError as error:
            await context.reply(str(error))
            return

        assert target is not None

        if target.user.id == context.bot_user.id:
            await context.reply("ROSE X cannot promote itself.")
            return

        target_member = await context.client.get_chat_member(
            context.chat_id,
            target.user.id,
        )

        if is_administrator(getattr(target_member, "status", None)):
            await context.reply(
                f"{display_name(target.user)} is already an administrator."
            )
            return

        actor_member = await context.client.get_chat_member(
            context.chat_id,
            context.actor.id,
        )
        bot_member = await context.client.get_chat_member(
            context.chat_id,
            context.bot_user.id,
        )

        actor_rights = _privileges_from_member(actor_member)
        bot_rights = _privileges_from_member(bot_member)

        granted = {
            attribute: actor_rights[attribute] and bot_rights[attribute]
            for attribute in _PROMOTABLE_ATTRIBUTES
        }
        granted["can_promote_members"] = False
        granted["can_manage_chat"] = True

        try:
            await context.client.promote_chat_member(
                context.chat_id,
                target.user.id,
                privileges=ChatPrivileges(**granted),
            )
        except Exception:
            await context.reply(
                "I could not promote that user. Check that ROSE X has the "
                "Add New Admins permission."
            )
            return

        await context.admin_cache.invalidate(context.chat_id)

        enabled = [
            attribute.removeprefix("can_").replace("_", " ")
            for attribute, value in granted.items()
            if value and attribute != "can_manage_chat"
        ]

        await context.reply(
            f"{display_name(target.user)} has been promoted.\n"
            "Granted: "
            + (", ".join(enabled) if enabled else "basic admin access only")
        )
        await context.log_event(
            "admin",
            f"{display_name(context.actor)} promoted "
            f"{display_name(target.user)} ({target.user.id}).",
        )

    @registry.command(
        "demote",
        required_right=AdminRight.PROMOTE_MEMBERS,
        group_only=True,
        summary="Remove a user's administrator rights.",
        source=_SOURCE,
    )
    async def demote_command(context: Any) -> None:
        try:
            target = await resolve_target(
                context.client,
                context.message,
                context.parsed.arguments,
            )
        except TargetError as error:
            await context.reply(str(error))
            return

        assert target is not None
        target_member = await context.client.get_chat_member(
            context.chat_id,
            target.user.id,
        )

        if is_owner(getattr(target_member, "status", None)):
            await context.reply("The group owner cannot be demoted.")
            return

        if not is_administrator(getattr(target_member, "status", None)):
            await context.reply(
                f"{display_name(target.user)} is not an administrator."
            )
            return

        try:
            await context.client.promote_chat_member(
                context.chat_id,
                target.user.id,
                privileges=ChatPrivileges(
                    can_manage_chat=False,
                ),
            )
        except Exception:
            await context.reply(
                "I could not demote that user. ROSE X can only demote "
                "administrators it promoted itself."
            )
            return

        await context.admin_cache.invalidate(context.chat_id)

        await context.reply(
            f"{display_name(target.user)} has been demoted."
        )
        await context.log_event(
            "admin",
            f"{display_name(context.actor)} demoted "
            f"{display_name(target.user)} ({target.user.id}).",
        )

    @registry.command(
        "adminlist",
        aliases=("admins",),
        group_only=True,
        disableable=True,
        summary="List the group's administrators.",
        source=_SOURCE,
    )
    async def adminlist_command(context: Any) -> None:
        owners: list[str] = []
        administrators: list[str] = []
        bots: list[str] = []

        async for member in context.client.get_chat_members(
            context.chat_id,
            filter=ChatMembersFilter.ADMINISTRATORS,
        ):
            user = getattr(member, "user", None)
            if user is None:
                continue

            privileges = getattr(member, "privileges", None)
            if privileges is not None and getattr(
                privileges, "is_anonymous", False
            ):
                continue

            entry = display_name(user)
            title = getattr(member, "custom_title", None)
            if title:
                entry += f" ({title})"

            if getattr(user, "is_bot", False):
                bots.append(entry)
            elif is_owner(getattr(member, "status", None)):
                owners.append(entry)
            else:
                administrators.append(entry)

        lines = [f"Administrators in {context.chat_title or 'this chat'}:"]

        if owners:
            lines.append("\nOwner:")
            lines.extend(f"- {entry}" for entry in owners)

        if administrators:
            lines.append("\nAdministrators:")
            lines.extend(f"- {entry}" for entry in sorted(administrators))

        if bots:
            lines.append("\nBots:")
            lines.extend(f"- {entry}" for entry in sorted(bots))

        await context.reply("\n".join(lines))

    @registry.command(
        "adminerror",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Show or hide permission error messages.",
        source=_SOURCE,
    )
    async def admin_error_command(context: Any) -> None:
        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = "enabled" if settings.admin_error else "disabled"
            await context.reply(f"Admin error messages are currently {state}.")
            return

        if value in _TRUE:
            settings.admin_error = True
            await context.reply("Admin error messages are now enabled.")
        elif value in _FALSE:
            settings.admin_error = False
            await context.reply("Admin error messages are now disabled.")
        else:
            await context.reply("Use on/off, yes/no or true/false.")
            return

        await context.log_event(
            "settings",
            f"Admin errors set to {settings.admin_error}.",
        )

    @registry.command(
        "anonadmin",
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        summary="Trust anonymous administrators without verification.",
        source=_SOURCE,
    )
    async def anon_admin_command(context: Any) -> None:
        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = (
                "enabled"
                if settings.anonymous_admin_trust
                else "disabled"
            )
            await context.reply(
                f"Anonymous administrator trust is currently {state}."
            )
            return

        if value in _TRUE:
            settings.anonymous_admin_trust = True
            await context.reply(
                "Anonymous administrators will no longer be asked to verify. "
                "This setting is not recommended."
            )
        elif value in _FALSE:
            settings.anonymous_admin_trust = False
            await context.reply(
                "Anonymous administrators will be asked to verify again."
            )
        else:
            await context.reply("Use on/off, yes/no or true/false.")
            return

        await context.log_event(
            "settings",
            f"Anonymous admin trust set to {settings.anonymous_admin_trust}.",
        )

    @registry.command(
        "admincache",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        summary="Refresh the cached administrator list.",
        source=_SOURCE,
    )
    async def admin_cache_command(context: Any) -> None:
        administrators = await context.admin_cache.load(
            context.client,
            context.chat_id,
            force=True,
        )

        await context.reply(
            "Administrator cache refreshed. "
            f"{len(administrators)} administrators found."
        )


REQUIRED_RIGHT_ATTRIBUTES = RIGHT_TO_ATTRIBUTE
