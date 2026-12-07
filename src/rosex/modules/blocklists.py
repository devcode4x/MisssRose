from __future__ import annotations

import re
from typing import Any

from rosex.repositories_automod import BlocklistRepository
from rosex.services.action_modes import ParsedMode, parse_mode_tokens, split_custom_mode
from rosex.services.automod_actions import apply_action
from rosex.services.blocklist_matching import entry_matches
from rosex.services.exemptions import is_automod_exempt
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/anti-spam/blocklists"
_TRUE = {"on", "yes", "true"}
_FALSE = {"off", "no", "false"}

_MULTI_RE = re.compile(r"^\((?P<body>.+)\)\s*(?P<reason>.*)$", re.DOTALL)


def _repo(context: Any) -> BlocklistRepository:
    return BlocklistRepository(context.session)


def _split_quoted(text: str) -> tuple[str, str] | None:
    if not text.startswith('"'):
        return None

    end = text.find('"', 1)
    if end < 0:
        return None

    return text[1:end], text[end + 1:].strip()


def _parse_trigger(raw: str) -> tuple[str, str, str]:
    raw = raw.strip()
    lowered = raw.casefold()

    if lowered.startswith("prefix:"):
        return "text", "prefix", raw[len("prefix:"):]
    if lowered.startswith("exact:"):
        return "text", "exact", raw[len("exact:"):]
    if lowered.startswith("lookalike:"):
        return "text", "lookalike", raw[len("lookalike:"):]
    if lowered.startswith("file:"):
        return "file", "wildcard", raw
    if lowered.startswith("stickerpack:") or lowered.startswith("emojipack:"):
        return "stickerpack", "exact", raw.casefold()
    if lowered.startswith("forward:"):
        return "forward", "exact", raw
    if lowered.startswith("inline:"):
        return "inline", "exact", raw
    if lowered.startswith("name:"):
        return "name", "wildcard", raw
    if lowered.startswith("username:"):
        return "username", "wildcard", raw

    return "text", "word", raw


def _parse_entries(argument: str) -> tuple[list[str], str]:
    multi = _MULTI_RE.match(argument)

    if multi:
        triggers = [
            item.strip().strip('"')
            for item in multi.group("body").split(",")
            if item.strip()
        ]
        return triggers, multi.group("reason").strip()

    quoted = _split_quoted(argument)

    if quoted is not None:
        return [quoted[0]], quoted[1]

    parts = argument.split(maxsplit=1)

    if not parts:
        return [], ""

    return [parts[0]], parts[1].strip() if len(parts) > 1 else ""


async def _add_blocklist(context: Any, argument: str) -> None:
    triggers, reason = _parse_entries(argument)

    if not triggers:
        await context.reply(
            "Provide a trigger, for example: /addblocklist spam No spam."
        )
        return

    from rosex.services.emoji_packs import replied_pack_shortcuts

    expanded_triggers: list[str] = []
    for trigger in triggers:
        expanded_triggers.extend(
            await replied_pack_shortcuts(context.client, context.message, trigger)
        )
    triggers = expanded_triggers
    if not triggers:
        await context.reply("Reply to a sticker or custom emoji from the pack you want to block.")
        return

    reason, custom_mode = split_custom_mode(reason)
    if custom_mode is not None and custom_mode.silent:
        from rosex.services.silent_actions import require_silent_allowed
        if not await require_silent_allowed(context, True):
            return
    saved = 0

    for trigger in triggers:
        entry_type, match_mode, clean_trigger = _parse_trigger(trigger)

        if clean_trigger == "stickerpack:<>":
            replied = getattr(context.message, "reply_to_message", None)
            sticker = getattr(replied, "sticker", None) if replied else None
            set_name = getattr(sticker, "set_name", None)
            if not set_name:
                await context.reply("Reply to a sticker from the pack you want to block.")
                return
            clean_trigger = f"stickerpack:{set_name}"

        if not clean_trigger or len(clean_trigger) > 255:
            continue

        await _repo(context).upsert(
            chat_id=context.chat_id,
            trigger=clean_trigger,
            match_mode=match_mode,
            entry_type=entry_type,
            reason=reason or None,
            mode=custom_mode.mode if custom_mode else None,
            mode_seconds=custom_mode.seconds if custom_mode else None,
            silent=custom_mode.silent if custom_mode else False,
        )
        saved += 1

    await context.reply(f"Added {saved} blocklist item(s).")
    await context.log_event("settings", f"Added {saved} blocklist item(s).")


def register_blocklist_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "addblocklist",
        aliases=("blocklistadd",),
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Add blocklist triggers.",
        source=_SOURCE,
    )
    async def add_blocklist_command(context: Any) -> None:
        await _add_blocklist(context, context.parsed.arguments.strip())

    @registry.command(
        "blocklist",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="List blocklists, or add one when arguments are provided.",
        source=_SOURCE,
    )
    async def blocklist_command(context: Any) -> None:
        argument = context.parsed.arguments.strip()

        if argument:
            await _add_blocklist(context, argument)
            return

        entries = await _repo(context).list_entries(context.chat_id)

        if not entries:
            await context.reply("This chat has no blocklist items.")
            return

        lines = [f"Blocklist items ({len(entries)}):"]

        for entry in entries:
            mode = entry.mode or "default"
            lines.append(f"- {entry.trigger} [{entry.entry_type}, {entry.match_mode}, {mode}]")

        await context.reply("\n".join(lines[:80]))

    @registry.command(
        "rmblocklist",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Remove blocklist triggers.",
        source=_SOURCE,
    )
    async def remove_blocklist_command(context: Any) -> None:
        triggers, _ = _parse_entries(context.parsed.arguments.strip())

        if not triggers:
            await context.reply("Provide one or more triggers to remove.")
            return

        removed = 0

        for trigger in triggers:
            _, _, clean = _parse_trigger(trigger)
            removed += await _repo(context).delete(context.chat_id, clean)

        await context.reply(f"Removed {removed} blocklist item(s).")

    @registry.command(
        "rmblocklistall",
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        summary="Remove every blocklist item.",
        source=_SOURCE,
    )
    async def remove_all_blocklist_command(context: Any) -> None:
        removed = await _repo(context).delete_all(context.chat_id)
        await context.reply(f"Removed {removed} blocklist item(s).")

    @registry.command(
        "blocklistmode",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set the default blocklist action.",
        source="https://missrose.org/docs/anti-spam/blocklists/modes",
    )
    async def blocklist_mode_command(context: Any) -> None:
        settings = await _repo(context).settings(context.chat_id)
        tokens = context.parsed.tokens

        if not tokens:
            mode = settings.mode
            if settings.mode_seconds:
                mode += f" {settings.mode_seconds}s"
            await context.reply(f"The default blocklist mode is: {mode}.")
            return

        try:
            mode = parse_mode_tokens(tokens)
        except ValueError as error:
            await context.reply(str(error))
            return

        if mode.silent:
            await context.reply("Silent modes can only be used on individual blocklist entries.")
            return

        settings.mode = mode.mode
        settings.mode_seconds = mode.seconds

        await context.reply(f"The default blocklist mode is now: {settings.mode}.")
        await context.log_event("settings", f"Blocklist mode set to {settings.mode}.")

    @registry.command(
        "blocklistdelete",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Enable or disable deleting blocklist matches.",
        source="https://missrose.org/docs/anti-spam/blocklists/modes",
    )
    async def blocklist_delete_command(context: Any) -> None:
        settings = await _repo(context).settings(context.chat_id)
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = "enabled" if settings.delete_message else "disabled"
            await context.reply(f"Blocklist deletion is currently {state}.")
            return

        if value in _TRUE:
            settings.delete_message = True
            await context.reply("Blocklisted messages will now be deleted.")
        elif value in _FALSE:
            settings.delete_message = False
            await context.reply("Blocklisted messages will no longer be deleted.")
        else:
            await context.reply("Use on/off, yes/no or true/false.")

    @registry.command(
        "setblocklistreason",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Set the default blocklist reason.",
        source="https://missrose.org/docs/anti-spam/blocklists/advanced",
    )
    async def set_blocklist_reason_command(context: Any) -> None:
        reason = context.parsed.arguments.strip()

        if not reason:
            await context.reply("Provide a default reason.")
            return

        settings = await _repo(context).settings(context.chat_id)
        settings.default_reason = reason

        await context.reply("The default blocklist reason has been updated.")

    @registry.command(
        "resetblocklistreason",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Reset the default blocklist reason.",
        source="https://missrose.org/docs/anti-spam/blocklists/advanced",
    )
    async def reset_blocklist_reason_command(context: Any) -> None:
        settings = await _repo(context).settings(context.chat_id)
        settings.default_reason = None
        await context.reply("The default blocklist reason has been reset.")


async def handle_blocklists(context: Any) -> bool:
    actor = context.actor

    if actor is None or await is_automod_exempt(context, actor):
        return False

    repo = _repo(context)
    settings = await repo.settings(context.chat_id)
    entries = await repo.list_entries(context.chat_id)

    for entry in entries:
        if not await entry_matches(context.client, entry, context.message):
            continue

        reason = (
            entry.reason
            or settings.default_reason
            or f"Automated blocklist action, due to a match on: {entry.trigger}"
        )
        mode = entry.mode or settings.mode
        seconds = entry.mode_seconds if entry.mode is not None else settings.mode_seconds

        await apply_action(
            context,
            user=actor,
            mode=mode,
            mode_seconds=seconds,
            reason=reason,
            source=f"blocklist:{entry.trigger}",
            delete_message=settings.delete_message,
            silent=entry.silent,
        )
        return True

    return False
