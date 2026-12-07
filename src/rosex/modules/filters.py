from __future__ import annotations

import re
from typing import Any

from rosex.repositories_content import FilterRepository
from rosex.services.content_delivery import classify_media, deliver
from rosex.services.formatting import render
from rosex.services.matching import (
    matches_exact,
    matches_prefix,
    matches_word,
)
from rosex.telegram.permissions import is_administrator
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/filters"

_MULTI_PATTERN = re.compile(r"^\((?P<body>.+)\)\s*(?P<reply>.*)$", re.DOTALL)


def _repository(context: Any) -> FilterRepository:
    return FilterRepository(context.session)


def _parse_trigger(raw: str) -> tuple[str, str]:
    """Return (match_mode, trigger) from a raw trigger token."""
    lowered = raw.casefold()

    if lowered.startswith("prefix:"):
        return "prefix", raw[len("prefix:"):]
    if lowered.startswith("exact:"):
        return "exact", raw[len("exact:"):]

    return "word", raw


def _split_quoted(argument: str) -> tuple[str, str] | None:
    """Split a `"quoted trigger" reply` form."""
    if not argument.startswith('"'):
        return None

    closing = argument.find('"', 1)
    if closing == -1:
        return None

    trigger = argument[1:closing]
    reply = argument[closing + 1:].strip()
    return trigger, reply


def register_filter_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "filter",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Reply automatically to a trigger word or phrase.",
        source=_SOURCE,
    )
    async def filter_command(context: Any) -> None:
        argument = context.parsed.arguments.strip()
        replied = getattr(context.message, "reply_to_message", None)

        if not argument:
            await context.reply(
                "Provide a trigger and a reply, for example:\n"
                "/filter hello Hi there!"
            )
            return

        triggers: list[str] = []
        reply_text = ""

        multi = _MULTI_PATTERN.match(argument)
        quoted = _split_quoted(argument)

        if multi is not None:
            triggers = [
                item.strip().strip('"')
                for item in multi.group("body").split(",")
                if item.strip()
            ]
            reply_text = multi.group("reply").strip()
        elif quoted is not None:
            triggers = [quoted[0]]
            reply_text = quoted[1]
        else:
            parts = argument.split(maxsplit=1)
            triggers = [parts[0]]
            reply_text = parts[1].strip() if len(parts) > 1 else ""

        media_type: str | None = None
        media_id: str | None = None

        if replied is not None:
            media_type, media_id = classify_media(replied)
            if not reply_text:
                reply_text = (
                    getattr(replied, "text", None)
                    or getattr(replied, "caption", None)
                    or ""
                ).strip()

        if not reply_text and not media_id:
            await context.reply(
                "A filter needs a reply message or a replied attachment."
            )
            return

        saved: list[str] = []

        for raw_trigger in triggers:
            match_mode, trigger = _parse_trigger(raw_trigger)
            trigger = trigger.strip()

            if not trigger or len(trigger) > 255:
                continue

            await _repository(context).save(
                chat_id=context.chat_id,
                trigger=trigger,
                match_mode=match_mode,
                text=reply_text or None,
                media_type=media_type,
                media_id=media_id,
            )
            saved.append(trigger.casefold())

        if not saved:
            await context.reply("No valid triggers were provided.")
            return

        await context.reply(
            f"Saved {len(saved)} filter(s): "
            + ", ".join(f"'{item}'" for item in saved)
        )
        await context.log_event(
            "other",
            f"{len(saved)} filter(s) saved.",
        )

    @registry.command(
        "filters",
        group_only=True,
        disableable=True,
        summary="List active filters.",
        source=_SOURCE,
    )
    async def filters_command(context: Any) -> None:
        records = await _repository(context).list_for_chat(context.chat_id)

        if not records:
            await context.reply("This chat has no filters.")
            return

        lines = [f"Filters in this chat ({len(records)}):"]

        for record in records:
            prefix = (
                ""
                if record.match_mode == "word"
                else f"{record.match_mode}:"
            )
            lines.append(f"- {prefix}{record.trigger}")

        await context.reply("\n".join(lines[:60]))

    @registry.command(
        "stop",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Remove a filter.",
        source=_SOURCE,
    )
    async def stop_command(context: Any) -> None:
        argument = context.parsed.arguments.strip()

        if not argument:
            await context.reply("Provide the filter trigger to remove.")
            return

        quoted = _split_quoted(argument)
        trigger = quoted[0] if quoted is not None else argument.split()[0]
        _, trigger = _parse_trigger(trigger)

        removed = await _repository(context).delete(
            context.chat_id,
            trigger.strip(),
        )

        if not removed:
            await context.reply(f"No filter named '{trigger.strip()}' exists.")
            return

        await context.reply(f"Removed filter '{trigger.strip().casefold()}'.")
        await context.log_event("other", f"Filter '{trigger}' removed.")

    @registry.command(
        "stopall",
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        summary="Remove every filter.",
        source=_SOURCE,
    )
    async def stop_all_command(context: Any) -> None:
        removed = await _repository(context).delete_all(context.chat_id)

        if removed == 0:
            await context.reply("There were no filters to remove.")
            return

        await context.reply(f"Removed {removed} filters.")
        await context.log_event("other", f"All {removed} filters removed.")


async def handle_filters(context: Any) -> bool:
    """Check an incoming message against saved filters."""
    text = getattr(context.message, "text", None) or getattr(
        context.message,
        "caption",
        None,
    )

    if not text:
        return False

    records = await FilterRepository(context.session).list_for_chat(
        context.chat_id
    )

    if not records:
        return False

    actor = context.actor
    is_bot = bool(getattr(actor, "is_bot", False))
    actor_is_admin = False

    if actor is not None and not is_bot:
        try:
            member = await context.client.get_chat_member(
                context.chat_id,
                actor.id,
            )
            actor_is_admin = is_administrator(getattr(member, "status", None))
        except Exception:
            actor_is_admin = False

    for record in records:
        if record.match_mode == "prefix":
            hit = matches_prefix(record.trigger, text)
        elif record.match_mode == "exact":
            hit = matches_exact(record.trigger, text)
        else:
            hit = matches_word(record.trigger, text)

        if not hit:
            continue

        rendered = render(
            record.text or "",
            user=actor,
            chat_title=getattr(context.message_chat, "title", None)
            or "this chat",
        )

        if is_bot and not rendered.flags.allow_bot:
            continue
        if rendered.flags.admin_only and not actor_is_admin:
            continue
        if rendered.flags.user_only and actor_is_admin:
            continue

        reply_to = context.message.id
        if rendered.flags.replytag:
            replied = getattr(context.message, "reply_to_message", None)
            if replied is not None:
                reply_to = replied.id

        await deliver(
            context.client,
            context.chat_id,
            rendered=rendered,
            media_type=record.media_type,
            media_id=record.media_id,
            secret=context.settings.telegram_bot_token,
            reply_to_message_id=reply_to,
            clean_context=context,
            clean_type="filter",
        )
        return True

    return False
