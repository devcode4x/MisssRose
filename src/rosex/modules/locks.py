from __future__ import annotations

from typing import Any

from rosex.modules.languages import callback_secret
from rosex.ui.locktypes_panel import locktypes_keyboard, locktypes_text
from rosex.repositories_automod import LockRepository
from rosex.services.action_modes import parse_mode_tokens
from rosex.services.automod_actions import apply_action
from rosex.services.exemptions import is_automod_exempt
from rosex.services.lock_detection import (
    PLANNED_LOCK_TYPES,
    SUPPORTED_LOCK_TYPES,
    allowlist_candidates,
    is_lock_match,
)
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/anti-spam/locks"
_TRUE = {"on", "yes", "true"}
_FALSE = {"off", "no", "false"}


def _repo(context: Any) -> LockRepository:
    return LockRepository(context.session)


def _split_lock_arguments(arguments: str) -> tuple[list[str], str | None, tuple[str, ...]]:
    if "###" not in arguments:
        return arguments.split(), None, ()

    left, right = arguments.split("###", 1)
    reason = right.strip()
    mode_tokens: tuple[str, ...] = ()

    if reason.endswith("}") and "{" in reason:
        start = reason.rfind("{")
        raw = reason[start + 1:-1].strip()
        reason = reason[:start].strip()
        mode_tokens = tuple(raw.split())

    return left.split(), reason or None, mode_tokens


def register_lock_commands(registry: CommandRegistry) -> None:
        @registry.command(
        "locktypes",
        group_only=True,
        disableable=True,
        summary="Show supported lock types with inline ON/OFF switches.",
        source=_SOURCE,
    )
    async def locktypes_command(context: Any) -> None:
        records = await _repo(context).list_locks(context.chat_id)
        active_types = {record.lock_type for record in records}

        await context.reply(
            locktypes_text(
                chat_title=getattr(context.chat, "title", None),
                chat_id=context.chat_id,
                active_types=active_types,
            ),
            reply_markup=locktypes_keyboard(
                callback_secret(context.settings),
                active_types=active_types,
                page=0,
            ),
        )
    async def locks_command(context: Any) -> None:
        records = await _repo(context).list_locks(context.chat_id)
        full = context.parsed.arguments.strip().casefold() == "list"

        if not records and not full:
            await context.reply("No lock types are currently enabled.")
            return

        active = {record.lock_type: record for record in records}

        if full:
            lines = ["Lock status:"]
            for lock_type in SUPPORTED_LOCK_TYPES:
                state = "locked" if lock_type in active else "open"
                lines.append(f"- {lock_type}: {state}")
        else:
            lines = ["Enabled locks:"]
            for record in records:
                mode = record.mode
                if record.mode_seconds:
                    mode += f" {record.mode_seconds}s"
                lines.append(f"- {record.lock_type}: {mode}")

        await context.reply("\n".join(lines))

    @registry.command(
        "locktypes",
        group_only=True,
        disableable=True,
        summary="Show supported lock types.",
        source=_SOURCE,
    )
    async def locktypes_command(context: Any) -> None:
        supported = ", ".join(SUPPORTED_LOCK_TYPES)
        planned = ", ".join(PLANNED_LOCK_TYPES)

        await context.reply(
            "Supported lock types:\n"
            f"{supported}\n\n"
            "Planned reaction-only lock types:\n"
            f"{planned}"
        )

    @registry.command(
        "lock",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        supports_connection=True,
        summary="Enable one or more locks.",
        source=_SOURCE,
    )
    async def lock_command(context: Any) -> None:
        lock_types, reason, mode_tokens = _split_lock_arguments(context.parsed.arguments)

        if not lock_types:
            await context.reply("Provide at least one lock type, for example: /lock sticker")
            return

        if "all" in [item.casefold() for item in lock_types]:
            lock_types = list(SUPPORTED_LOCK_TYPES)

        invalid = [item for item in lock_types if item.casefold() not in SUPPORTED_LOCK_TYPES]

        if invalid:
            await context.reply(f"Unsupported lock type(s): {', '.join(invalid)}")
            return

        try:
            mode = parse_mode_tokens(mode_tokens) if mode_tokens else parse_mode_tokens(())
        except ValueError as error:
            await context.reply(str(error))
            return

        if mode.silent:
            from rosex.services.silent_actions import require_silent_allowed
            if not await require_silent_allowed(context, True):
                return

        for lock_type in lock_types:
            await _repo(context).set_lock(
                chat_id=context.chat_id,
                lock_type=lock_type,
                mode=("s" + mode.mode) if mode.silent else mode.mode,
                mode_seconds=mode.seconds,
                reason=reason,
            )

        await context.reply(f"Locked: {', '.join(sorted(set(lock_types)))}")
        await context.log_event("settings", f"Locked: {', '.join(lock_types)}")

    @registry.command(
        "unlock",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        supports_connection=True,
        summary="Disable one or more locks.",
        source=_SOURCE,
    )
    async def unlock_command(context: Any) -> None:
        lock_types = context.parsed.tokens

        if not lock_types:
            await context.reply("Provide at least one lock type, for example: /unlock sticker")
            return

        if "all" in [item.casefold() for item in lock_types]:
            lock_types = SUPPORTED_LOCK_TYPES

        removed: list[str] = []

        for lock_type in lock_types:
            if await _repo(context).unlock(context.chat_id, lock_type):
                removed.append(lock_type.casefold())

        if not removed:
            await context.reply("No matching locks were enabled.")
            return

        await context.reply(f"Unlocked: {', '.join(removed)}")
        await context.log_event("settings", f"Unlocked: {', '.join(removed)}")

    @registry.command(
        "lockwarns",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Warn users when they trigger locks.",
        source=_SOURCE,
    )
    async def lock_warns_command(context: Any) -> None:
        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = "enabled" if settings.lock_warns else "disabled"
            await context.reply(f"Lock warnings are currently {state}.")
            return

        if value in _TRUE:
            settings.lock_warns = True
            await context.reply("Lock warnings are now enabled.")
        elif value in _FALSE:
            settings.lock_warns = False
            await context.reply("Lock warnings are now disabled.")
        else:
            await context.reply("Use on/off, yes/no or true/false.")

    @registry.command(
        "allowlist",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="View or add lock allowlist items.",
        source=_SOURCE,
    )
    async def allowlist_command(context: Any) -> None:
        tokens = context.parsed.tokens

        if not tokens:
            items = await _repo(context).allowlist_items(context.chat_id)
            if not items:
                await context.reply("The lock allowlist is empty.")
                return
            await context.reply("Allowlisted items:\n" + "\n".join(f"- {item}" for item in sorted(items)))
            return

        from rosex.services.emoji_packs import replied_pack_shortcuts

        expanded_items: list[str] = []
        for item in tokens:
            expanded_items.extend(
                await replied_pack_shortcuts(context.client, context.message, item)
            )

        added = 0
        for item in expanded_items:
            if await _repo(context).allowlist_add(context.chat_id, item):
                added += 1

        if not expanded_items:
            await context.reply("Reply to a sticker or custom emoji from the pack to allowlist it.")
            return
        await context.reply(f"Added {added} allowlist item(s).")

    @registry.command(
        "rmallowlist",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Remove lock allowlist items.",
        source=_SOURCE,
    )
    async def remove_allowlist_command(context: Any) -> None:
        tokens = context.parsed.tokens

        if not tokens:
            await context.reply("Provide at least one allowlist item to remove.")
            return

        removed = 0
        for item in tokens:
            if await _repo(context).allowlist_remove(context.chat_id, item):
                removed += 1

        await context.reply(f"Removed {removed} allowlist item(s).")

    @registry.command(
        "rmallowlistall",
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        summary="Clear the lock allowlist.",
        source=_SOURCE,
    )
    async def remove_allowlist_all_command(context: Any) -> None:
        removed = await _repo(context).allowlist_clear(context.chat_id)
        await context.reply(f"Removed {removed} allowlist item(s).")


async def handle_locks(context: Any) -> bool:
    actor = context.actor

    if actor is None or await is_automod_exempt(context, actor):
        return False

    records = await _repo(context).list_locks(context.chat_id)

    if not records:
        return False

    allowlisted = await _repo(context).allowlist_items(context.chat_id)
    candidates = allowlist_candidates(context.message)
    from rosex.services.emoji_packs import custom_emoji_pack_names
    candidates.update(await custom_emoji_pack_names(context.client, context.message))

    if allowlisted.intersection(candidates):
        return False

    settings = await context.chat_settings()

    for record in records:
        if not is_lock_match(record.lock_type, context.message):
            continue

        reason = record.reason or f"Locked content: {record.lock_type}"
        silent = record.mode.startswith("s")
        stored_mode = record.mode[1:] if silent else record.mode
        mode = "warn" if settings.lock_warns and stored_mode == "nothing" else stored_mode

        await apply_action(
            context,
            user=actor,
            mode=mode,
            mode_seconds=record.mode_seconds,
            reason=reason,
            source=f"lock:{record.lock_type}",
            delete_message=True,
            silent=silent,
        )
        return True

    return False


async def handle_reaction_lock(context: Any, reaction_update: Any) -> bool:
    repo = _repo(context)
    records = await repo.list_locks(context.chat_id)
    active = {record.lock_type: record for record in records}
    if "reaction" not in active and "outsidereaction" not in active:
        return False

    user = getattr(reaction_update, "user", None)
    actor_chat = getattr(reaction_update, "actor_chat", None)
    participant = user or actor_chat
    if participant is None:
        await context.log_event(
            "automated",
            "Anonymous reaction update matched a reaction lock, but no removable participant was provided.",
        )
        return True

    if user is not None and await is_automod_exempt(context, user):
        return False

    lock_name = "reaction"
    if "outsidereaction" in active:
        lock_name = "outsidereaction"
        if user is not None:
            try:
                member = await context.client.get_chat_member(context.chat_id, user.id)
                status = str(getattr(member, "status", "")).casefold()
                if not status.endswith(("left", "banned")):
                    return False
            except Exception:
                # If membership cannot be checked, the normal reaction lock may still apply.
                lock_name = "reaction"

    record = active.get(lock_name)
    if record is None:
        return False

    participant_id = getattr(participant, "id", None)
    message_id = getattr(reaction_update, "message_id", None)
    removed = False
    if participant_id is not None and message_id is not None:
        try:
            await context.client.delete_participant_reaction(
                context.chat_id, message_id, participant_id
            )
            removed = True
        except Exception as error:
            await context.log_event(
                "automated",
                f"Could not remove locked reaction from participant {participant_id}: {error}",
            )

    reason = record.reason or f"Locked content: {record.lock_type}"
    if user is not None:
        silent = str(record.mode).startswith("s")
        mode = str(record.mode)[1:] if silent else str(record.mode)
        await apply_action(
            context,
            user=user,
            mode=mode,
            mode_seconds=record.mode_seconds,
            reason=reason,
            source=f"lock:{record.lock_type}",
            delete_message=False,
            silent=silent,
        )
    else:
        await context.log_event(
            "automated",
            f"Reaction from actor chat {participant_id} {'removed' if removed else 'matched'} by {record.lock_type} lock.",
        )
    return True

