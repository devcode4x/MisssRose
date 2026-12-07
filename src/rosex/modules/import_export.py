from __future__ import annotations

import json
from typing import Any

from rosex.services.import_export import SUPPORTED_MODULES, export_chat, export_file, import_chat
from rosex.telegram.permissions import is_owner
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/exports"


def _modules(tokens: tuple[str, ...]) -> set[str] | None:
    if not tokens:
        return None
    return {token.casefold() for token in tokens}


async def _is_owner(context: Any) -> bool:
    member = await context.client.get_chat_member(context.chat_id, context.actor.id)
    return is_owner(getattr(member, "status", None))



async def _rate_limit(context: Any, bucket: str, seconds: int, label: str) -> bool:
    from rosex.services.rate_limits import (
        RateLimitExceeded, check_rate_limit, format_retry_after,
    )

    try:
        await check_rate_limit(
            context.session, bucket=bucket, identity=context.chat_id, seconds=seconds
        )
    except RateLimitExceeded as error:
        await context.reply(
            f"{label} are rate-limited. Try again in {format_retry_after(error.retry_after)}."
        )
        return False
    return True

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
            await context.reply("Unsupported module(s): " + ", ".join(sorted(modules - set(SUPPORTED_MODULES))))
            return
        if not await _rate_limit(context, "export", 300, "Exports"):
            return
        data = await export_chat(context.session, context.chat_id, modules)
        await context.client.send_document(
            context.message_chat.id,
            export_file(data),
            caption="ROSE X export file.",
        )

    @registry.command(
        "import",
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        requires_reply=True,
        summary="Import a replied JSON export.",
        source=_SOURCE,
    )
    async def import_command(context: Any) -> None:
        if not await _is_owner(context):
            await context.reply("Only the group creator can import settings.")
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
            imported = await import_chat(context.session, context.chat_id, payload, _modules(context.parsed.tokens))
        except ValueError as error:
            await context.reply(str(error))
            return

        await context.reply("Imported modules: " + (", ".join(imported) or "none"))

    @registry.command(
        "reset",
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        summary="Reset group settings after confirmation.",
        source=_SOURCE,
    )
    async def reset_command(context: Any) -> None:
        if not await _is_owner(context):
            await context.reply("Only the group creator can reset settings.")
            return
        if context.parsed.arguments.strip().casefold() != "confirm":
            await context.reply("This will reset ROSE X settings for this group.\nSend /reset confirm to continue.")
            return
        if not await _rate_limit(context, "reset", 900, "Resets"):
            return
        from rosex.services.import_export import reset_chat_modules
        reset = await reset_chat_modules(context.session, context.chat_id)
        await context.reply("Reset modules: " + ", ".join(reset))
