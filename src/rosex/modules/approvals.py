from __future__ import annotations

from typing import Any

from rosex.services.moderation import display_name
from rosex.telegram.permissions import is_administrator
from rosex.telegram.registry import AdminRight, CommandRegistry
from rosex.telegram.targets import TargetError, resolve_target

_SOURCE = "https://missrose.org/docs/moderation/approvals"


def register_approval_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "approve",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Exempt a user from automated actions.",
        source=_SOURCE,
    )
    async def approve_command(context: Any) -> None:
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
        member = await context.client.get_chat_member(
            context.chat_id,
            target.user.id,
        )

        if is_administrator(getattr(member, "status", None)):
            await context.reply(
                "Administrators are already exempt from automated actions."
            )
            return

        reason = target.remaining_arguments or None

        await context.approval_repository.approve(
            chat_id=context.chat_id,
            user_id=target.user.id,
            approved_by=context.actor.id,
            reason=reason,
        )

        message = f"{display_name(target.user)} is now approved."
        if reason:
            message += f"\nReason: {reason}"

        await context.reply(message)
        await context.log_event(
            "admin",
            f"{display_name(context.actor)} approved "
            f"{display_name(target.user)} ({target.user.id}).",
        )

    @registry.command(
        "unapprove",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Remove a user's approval.",
        source=_SOURCE,
    )
    async def unapprove_command(context: Any) -> None:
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
        removed = await context.approval_repository.unapprove(
            context.chat_id,
            target.user.id,
        )

        if not removed:
            await context.reply(
                f"{display_name(target.user)} was not approved."
            )
            return

        await context.reply(
            f"{display_name(target.user)} is no longer approved."
        )
        await context.log_event(
            "admin",
            f"{display_name(context.actor)} unapproved "
            f"{display_name(target.user)} ({target.user.id}).",
        )

    @registry.command(
        "approval",
        group_only=True,
        disableable=True,
        supports_connection=True,
        summary="Check a user's approval status.",
        source=_SOURCE,
    )
    async def approval_command(context: Any) -> None:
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
        record = await context.approval_repository.get(
            context.chat_id,
            target.user.id,
        )

        if record is None:
            await context.reply(
                f"{display_name(target.user)} is not approved in this chat."
            )
            return

        message = f"{display_name(target.user)} is approved in this chat."
        if record.reason:
            message += f"\nReason: {record.reason}"

        await context.reply(message)

    @registry.command(
        "approved",
        group_only=True,
        supports_connection=True,
        summary="List approved users.",
        source=_SOURCE,
    )
    async def approved_command(context: Any) -> None:
        records = await context.approval_repository.list_approved(
            context.chat_id
        )

        if not records:
            await context.reply("No users are approved in this chat.")
            return

        lines = [f"Approved users ({len(records)}):"]

        for record in records:
            entry = f"- {record.user_id}"
            if record.reason:
                entry += f": {record.reason}"
            lines.append(entry)

        await context.reply("\n".join(lines[:60]))

    @registry.command(
        "unapproveall",
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        summary="Remove every approval in the chat.",
        source=_SOURCE,
    )
    async def unapprove_all_command(context: Any) -> None:
        removed = await context.approval_repository.clear(context.chat_id)

        if removed == 0:
            await context.reply("There were no approvals to remove.")
            return

        await context.reply(f"Removed {removed} approvals.")
        await context.log_event(
            "admin",
            f"{display_name(context.actor)} removed all approvals.",
        )
