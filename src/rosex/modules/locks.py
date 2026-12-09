from __future__ import annotations

from typing import Any

from rosex.modules.languages import callback_secret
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
from rosex.ui.locktypes_panel import locktypes_keyboard, locktypes_text


_SOURCE = "https://missrose.org/docs/anti-spam/locks"
_TRUE = {"on", "yes", "true"}
_FALSE = {"off", "no", "false"}


def _repo(context: Any) -> LockRepository:
    return LockRepository(context.session)


def _split_lock_arguments(
    arguments: str,
) -> tuple[list[str], str | None, tuple[str, ...]]:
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


def _chat_title(context: Any) -> str | None:
    return getattr(context.chat, "title", None) or context.chat_title


def _format_types(items: list[str] | set[str] | tuple[str, ...]) -> str:
    return ", ".join(f"`{item}`" for item in sorted(items)) or "none"


def register_lock_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "lock",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        supports_connection=True,
        summary="Lock one or more message types.",
        source=_SOURCE,
    )
    async def lock_command(context: Any) -> None:
        tokens, reason, mode_tokens = _split_lock_arguments(context.parsed.arguments)
        requested = [token.casefold() for token in tokens]

        if not requested:
            await context.reply(
                "**Lock type missing**\n"
                "\n"
                "Usage: `/lock <type> [type ...]`\n"
                "Optional reason and action: "
                "`/lock url ### No links please {tmute 1h}`\n"
                "\n"
                "Use `/locktypes` to see every lock type with ON/OFF switches."
            )
            return

        unknown = [item for item in requested if item not in SUPPORTED_LOCK_TYPES]
        planned = [item for item in unknown if item in PLANNED_LOCK_TYPES]

        if unknown:
            await context.reply(
                "**Unknown lock type**\n"
                "\n"
                f"• **Not recognised:** {_format_types(unknown)}\n"
                + (
                    f"• **Planned, not yet available:** {_format_types(planned)}\n"
                    if planned
                    else ""
                )
                + "\nUse `/locktypes` to see all supported lock types."
            )
            return

        try:
            parsed_mode = parse_mode_tokens(mode_tokens)
        except ValueError as error:
            await context.reply(f"**Invalid lock action**\n\n{error}")
            return

        repository = _repo(context)

        for lock_type in requested:
            await repository.set_lock(
                chat_id=context.chat_id,
                lock_type=lock_type,
                mode=parsed_mode.mode,
                mode_seconds=parsed_mode.seconds,
                reason=reason,
            )

        await context.reply(
            "**Locks enabled**\n"
            "\n"
            f"• **Locked:** {_format_types(requested)}\n"
            f"• **Action:** `{parsed_mode.mode}`\n"
            f"• **Reason:** {reason or 'not provided'}\n"
            f"• **Chat ID:** `{context.chat_id}`\n"
            f"• **By:** `{context.actor.id}`"
        )

        await context.log_event(
            "settings",
            f"{context.actor.id} locked: {', '.join(requested)}.",
        )

    @registry.command(
        "unlock",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        supports_connection=True,
        summary="Unlock one or more message types.",
        source=_SOURCE,
    )
    async def unlock_command(context: Any) -> None:
        requested = [token.casefold() for token in context.parsed.arguments.split()]

        if not requested:
            await context.reply(
                "**Lock type missing**\n"
                "\n"
                "Usage: `/unlock <type> [type ...]`\n"
                "Use `/locks` to see which types are currently locked."
            )
            return

        repository = _repo(context)
        active = {record.lock_type for record in await repository.list_locks(context.chat_id)}
        removed = [item for item in requested if item in active]
        not_locked = [item for item in requested if item not in active]

        for lock_type in removed:
            await repository.unlock(context.chat_id, lock_type)

        await context.reply(
            "**Locks updated**\n"
            "\n"
            f"• **Unlocked:** {_format_types(removed)}\n"
            f"• **Already unlocked:** {_format_types(not_locked)}\n"
            f"• **Chat ID:** `{context.chat_id}`\n"
            f"• **By:** `{context.actor.id}`"
        )

        if removed:
            await context.log_event(
                "settings",
                f"{context.actor.id} unlocked: {', '.join(removed)}.",
            )

    @registry.command(
        "locks",
        group_only=True,
        disableable=True,
        supports_connection=True,
        summary="Show the current locks in this chat.",
        source=_SOURCE,
    )
    async def locks_command(context: Any) -> None:
        records = await _repo(context).list_locks(context.chat_id)
        settings = await context.chat_settings()

        if not records:
            await context.reply(
                "**Current locks**\n"
                "\n"
                f"• **Group:** {_chat_title(context) or 'this group'}\n"
                f"• **Chat ID:** `{context.chat_id}`\n"
                "\n"
                "Nothing is locked. Use `/locktypes` to switch locks on."
            )
            return

        lines = [
            "**Current locks**",
            "",
            f"• **Group:** {_chat_title(context) or 'this group'}",
            f"• **Chat ID:** `{context.chat_id}`",
            f"• **Lock warnings:** {'on' if settings.lock_warns else 'off'}",
            "",
        ]

        for record in sorted(records, key=lambda item: item.lock_type):
            mode = getattr(record, "mode", None) or "nothing"
            line = f"• `{record.lock_type}`: locked, action `{mode}`"
            reason = getattr(record, "reason", None)

            if reason:
                line += f", reason: {reason}"

            lines.append(line)

        await context.reply("\n".join(lines))

    @registry.command(
        "locktypes",
        group_only=True,
        disableable=True,
        supports_connection=True,
        summary="Show every lock type with inline ON/OFF switches.",
        source=_SOURCE,
    )
    async def locktypes_command(context: Any) -> None:
        records = await _repo(context).list_locks(context.chat_id)
        active_types = {record.lock_type for record in records}

        await context.reply(
            locktypes_text(
                chat_title=_chat_title(context),
                chat_id=context.chat_id,
                active_types=active_types,
            ),
            reply_markup=locktypes_keyboard(
                callback_secret(context.settings),
                chat_id=context.chat_id,
                active_types=active_types,
            ),
        )

    @registry.command(
        "lockwarns",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        supports_connection=True,
        summary="Warn users who send locked content.",
        source=_SOURCE,
    )
    async def lockwarns_command(context: Any) -> None:
        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = "on" if settings.lock_warns else "off"
            await context.reply(
                "**Lock warnings**\n"
                "\n"
                f"• **Current state:** {state}\n"
                "\n"
                "Use `/lockwarns on` to warn users who send locked content, "
                "or `/lockwarns off` to only delete it."
            )
            return

        if value in _TRUE:
            settings.lock_warns = True
        elif value in _FALSE:
            settings.lock_warns = False
        else:
            await context.reply("Use `/lockwarns on` or `/lockwarns off`.")
            return

        state = "on" if settings.lock_warns else "off"

        await context.reply(
            "**Lock warnings updated**\n"
            "\n"
            f"• **New state:** {state}\n"
            f"• **By:** `{context.actor.id}`"
        )

        await context.log_event(
            "settings",
            f"{context.actor.id} set lock warnings to {state}.",
        )

    @registry.command(
        "allowlist",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        supports_connection=True,
        summary="Allow specific URLs, stickers or items despite locks.",
        source=_SOURCE,
    )
    async def allowlist_command(context: Any) -> None:
        repository = _repo(context)
        items = [item.casefold() for item in context.parsed.arguments.split()]

        if not items:
            current = await repository.allowlist_items(context.chat_id)
            await context.reply(
                "**Lock allowlist**\n"
                "\n"
                f"• **Items:** {_format_types(current)}\n"
                "\n"
                "Use `/allowlist <item>` to add an item."
            )
            return

        added = [item for item in items if await repository.allowlist_add(context.chat_id, item)]

        await context.reply(
            "**Allowlist updated**\n"
            "\n"
            f"• **Added:** {_format_types(added)}\n"
            f"• **Already allowed:** {_format_types([i for i in items if i not in added])}"
        )

    @registry.command(
        "rmallowlist",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        supports_connection=True,
        summary="Remove items from the lock allowlist.",
        source=_SOURCE,
    )
    async def remove_allowlist_command(context: Any) -> None:
        repository = _repo(context)
        items = [item.casefold() for item in context.parsed.arguments.split()]

        if not items:
            await context.reply("Usage: `/rmallowlist <item> [item ...]`")
            return

        removed = [
            item for item in items if await repository.allowlist_remove(context.chat_id, item)
        ]

        await context.reply(
            "**Allowlist updated**\n"
            "\n"
            f"• **Removed:** {_format_types(removed)}\n"
            f"• **Not found:** {_format_types([i for i in items if i not in removed])}"
        )

    @registry.command(
        "rmallowlistall",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        supports_connection=True,
        summary="Clear the whole lock allowlist.",
        source=_SOURCE,
    )
    async def remove_allowlist_all_command(context: Any) -> None:
        removed = await _repo(context).allowlist_clear(context.chat_id)
        await context.reply(
            "**Allowlist cleared**\n"
            "\n"
            f"• **Items removed:** `{removed}`\n"
            f"• **Chat ID:** `{context.chat_id}`"
        )


async def handle_locks(context: Any) -> bool:
    actor = context.actor

    if actor is None or await is_automod_exempt(context, actor):
        return False

    repository = _repo(context)
    records = await repository.list_locks(context.chat_id)

    if not records:
        return False

    allowlisted = await repository.allowlist_items(context.chat_id)
    candidates = allowlist_candidates(context.message)

    from rosex.services.emoji_packs import custom_emoji_pack_names

    candidates.update(await custom_emoji_pack_names(context.client, context.message))

    if allowlisted.intersection(candidates):
        return False

    settings = await context.chat_settings()

    for record in records:
        if not is_lock_match(record.lock_type, context.message):
            continue

        mode = getattr(record, "mode", None) or "nothing"

        if mode == "nothing" and settings.lock_warns:
            mode = "warn"

        reason = getattr(record, "reason", None) or (
            f"The {record.lock_type} lock is enabled in this chat."
        )

        await apply_action(
            context,
            user=actor,
            mode=mode,
            mode_seconds=getattr(record, "mode_seconds", None),
            reason=reason,
            source=f"lock:{record.lock_type}",
            delete_message=True,
            silent=bool(getattr(settings, "silent_actions", False)),
        )
        return True

    return False
