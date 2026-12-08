from __future__ import annotations

import csv
import io
import json
from typing import Any

from rosex.services.import_export import (
    SUPPORTED_MODULES,
    export_chat,
    export_file,
    import_chat,
)
from rosex.telegram.permissions import is_owner
from rosex.telegram.registry import AdminRight, CommandRegistry


_SOURCE = "https://missrose.org/docs/exports"
_TRUE_VALUES = {"on", "yes", "true", "enable", "enabled"}
_FALSE_VALUES = {"off", "no", "false", "disable", "disabled"}
_MEMBER_LIMIT = 10_000


def _modules(tokens: tuple[str, ...]) -> set[str] | None:
    if not tokens:
        return None

    return {token.casefold() for token in tokens}


async def _is_owner(context: Any) -> bool:
    try:
        member = await context.client.get_chat_member(
            context.chat_id,
            context.actor.id,
        )
    except Exception:
        return False

    return is_owner(getattr(member, "status", None))


async def _rate_limit(context: Any, bucket: str, seconds: int, label: str) -> bool:
    from rosex.services.rate_limits import (
        RateLimitExceeded,
        check_rate_limit,
        format_retry_after,
    )

    try:
        await check_rate_limit(
            context.session,
            bucket=bucket,
            identity=context.chat_id,
            seconds=seconds,
        )
    except RateLimitExceeded as error:
        await context.reply(
            f"{label} are rate-limited. Try again in "
            f"{format_retry_after(error.retry_after)}."
        )
        return False

    return True


async def _iter_chat_members(client: Any, chat_id: int) -> list[Any]:
    method = getattr(client, "get_chat_members", None)

    if method is None:
        method = getattr(client, "iter_chat_members", None)

    if method is None:
        raise RuntimeError("This Vekgram build does not expose a member-list method.")

    result = method(chat_id)

    if hasattr(result, "__aiter__"):
        members: list[Any] = []

        async for member in result:
            members.append(member)

        return members

    result = await result

    if hasattr(result, "__aiter__"):
        members = []

        async for member in result:
            members.append(member)

        return members

    return list(result or [])


def register_import_export_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "export",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Export group settings as JSON.",
        source=_SOURCE,
    )
    async def export_command(context: Any) -> None:
        modules = _modules(context.parsed.tokens)

        if modules and not modules <= set(SUPPORTED_MODULES):
            unknown = ", ".join(sorted(modules - set(SUPPORTED_MODULES)))
            await context.reply(f"Unsupported module(s): {unknown}")
            return

        if not await _rate_limit(context, "export", 300, "Exports"):
            return

        data = await export_chat(context.session, context.chat_id, modules)

        await context.client.send_document(
            context.message_chat.id,
            export_file(data),
            caption="ROSE X settings export.",
        )

        await context.log_event(
            "settings",
            f"{context.actor.id} exported settings from {context.chat_id}.",
        )

    @registry.command(
        "memberexport",
        aliases=("allowmemberexport", "exportmembersetting"),
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        summary="Allow or block member exports in this group.",
        source=_SOURCE,
    )
    async def member_export_setting(context: Any) -> None:
        if not await _is_owner(context):
            await context.reply(
                "**Member export setting denied**\n"
                "\n"
                "Only the group owner can change member export settings.\n"
                "\n"
                f"• **Your user ID:** `{context.actor.id}`\n"
                f"• **Chat ID:** `{context.chat_id}`"
            )
            return

        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = "enabled" if settings.allow_member_export else "disabled"
            await context.reply(
                "**Member Export Settings**\n"
                "\n"
                f"• **Current state:** {state}\n"
                f"• **Chat ID:** `{context.chat_id}`\n"
                "\n"
                "Member exports are disabled by default because they contain "
                "personal data.\n"
                "\n"
                "Use `/memberexport on` to allow member exports, or "
                "`/memberexport off` to disable them again."
            )
            return

        if value in _TRUE_VALUES:
            settings.allow_member_export = True
        elif value in _FALSE_VALUES:
            settings.allow_member_export = False
        else:
            await context.reply("Use `/memberexport on` or `/memberexport off`.")
            return

        state = "enabled" if settings.allow_member_export else "disabled"

        await context.reply(
            "**Member Export Updated**\n"
            "\n"
            f"• **New state:** {state}\n"
            f"• **Changed by:** `{context.actor.id}`\n"
            f"• **Chat ID:** `{context.chat_id}`"
        )

        await context.log_event(
            "settings",
            f"{context.actor.id} set member export to {state}.",
        )

    @registry.command(
        "exportmembers",
        aliases=("memberlist",),
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Export the group member list when the owner allows it.",
        source=_SOURCE,
    )
    async def export_members_command(context: Any) -> None:
        settings = await context.chat_settings()

        if not settings.allow_member_export:
            await context.reply(
                "**Member export is disabled**\n"
                "\n"
                "This group does not allow member exports. Member export is "
                "disabled by default because it contains personal data.\n"
                "\n"
                "The group owner can enable it with `/memberexport on`."
            )
            return

        if not await _rate_limit(context, "memberexport", 900, "Member exports"):
            return

        try:
            members = await _iter_chat_members(context.client, context.chat_id)
        except Exception:
            await context.reply(
                "**Member export failed**\n"
                "\n"
                "Telegram did not let me read the full member list for this "
                "chat. Make sure ROSE X has the required administrator rights."
            )
            return

        rows: list[tuple[str, str, str, str, str]] = []

        for member in members:
            user = getattr(member, "user", None)

            if user is None:
                continue

            first = getattr(user, "first_name", "") or ""
            last = getattr(user, "last_name", "") or ""
            name = f"{first} {last}".strip()
            username = getattr(user, "username", "") or ""
            status = str(getattr(member, "status", "")).split(".")[-1]
            is_bot = "yes" if getattr(user, "is_bot", False) else "no"

            rows.append((str(user.id), name, username, status, is_bot))

            if len(rows) >= _MEMBER_LIMIT:
                break

        if not rows:
            await context.reply("No members could be exported from this chat.")
            return

        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(("user_id", "name", "username", "status", "is_bot"))
        writer.writerows(rows)

        document = io.BytesIO(buffer.getvalue().encode("utf-8"))
        document.name = f"rosex_members_{context.chat_id}.csv"

        await context.client.send_document(
            context.message_chat.id,
            document,
            caption=(
                "**ROSE X member export**\n"
                f"Chat ID: `{context.chat_id}`\n"
                f"Rows: `{len(rows)}`"
            ),
        )

        await context.log_event(
            "admin",
            f"{context.actor.id} exported {len(rows)} members.",
        )

    @registry.command(
        "import",
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        requires_reply=True,
        summary="Import a replied JSON export. Group owner only.",
        source=_SOURCE,
    )
    async def import_command(context: Any) -> None:
        if not await _is_owner(context):
            await context.reply(
                "**Import declined**\n"
                "\n"
                "Only the group owner can import settings.\n"
                "\n"
                f"• **Your user ID:** `{context.actor.id}`\n"
                f"• **Chat ID:** `{context.chat_id}`"
            )
            return

        if not await _rate_limit(context, "import", 900, "Imports"):
            return

        replied = getattr(context.message, "reply_to_message", None)
        document = getattr(replied, "document", None) if replied else None

        if document is None:
            await context.reply("Reply to a ROSE X export JSON file.")
            return

        downloaded = await context.client.download_media(replied, in_memory=True)
        raw = bytes(downloaded.getbuffer())

        if len(raw) > 2_000_000:
            await context.reply("The import file is too large.")
            return

        try:
            payload = json.loads(raw.decode("utf-8-sig"))
        except ValueError:
            await context.reply("Invalid JSON export file.")
            return

        try:
            imported = await import_chat(
                context.session,
                context.chat_id,
                payload,
                _modules(context.parsed.tokens),
            )
        except ValueError as error:
            await context.reply(str(error))
            return

        await context.reply(
            "**Import complete**\n"
            "\n"
            f"• **Modules:** {', '.join(imported) or 'none'}\n"
            f"• **Imported by:** `{context.actor.id}`\n"
            f"• **Chat ID:** `{context.chat_id}`"
        )

        await context.log_event(
            "settings",
            f"{context.actor.id} imported settings: {', '.join(imported) or 'none'}.",
        )

    @registry.command(
        "reset",
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        summary="Reset group settings after confirmation. Group owner only.",
        source=_SOURCE,
    )
    async def reset_command(context: Any) -> None:
        if not await _is_owner(context):
            await context.reply(
                "**Reset declined**\n"
                "\n"
                "Only the group owner can reset ROSE X settings."
            )
            return

        if context.parsed.arguments.strip().casefold() != "confirm":
            await context.reply(
                "**Reset confirmation required**\n"
                "\n"
                "This will reset ROSE X settings for this group.\n"
                "\n"
                "Send `/reset confirm` to continue."
            )
            return

        if not await _rate_limit(context, "reset", 900, "Resets"):
            return

        from rosex.services.import_export import reset_chat_modules

        reset = await reset_chat_modules(context.session, context.chat_id)

        await context.reply(
            "**Reset complete**\n"
            "\n"
            f"• **Modules reset:** {', '.join(reset) or 'none'}\n"
            f"• **Reset by:** `{context.actor.id}`\n"
            f"• **Chat ID:** `{context.chat_id}`"
        )

        await context.log_event(
            "settings",
            f"{context.actor.id} reset modules: {', '.join(reset) or 'none'}.",
    )
