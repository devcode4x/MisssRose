from __future__ import annotations

from typing import Any

from rosex.repositories_content import NoteRepository
from rosex.services.content_delivery import classify_media, deliver
from rosex.services.formatting import render
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/notes"
_TRUE = {"on", "yes", "true"}
_FALSE = {"off", "no", "false"}


def _repository(context: Any) -> NoteRepository:
    return NoteRepository(context.session)


async def _send_note(context: Any, name: str, *, from_hashtag: bool) -> None:
    note = await _repository(context).get(context.chat_id, name)

    if note is None:
        if not from_hashtag:
            await context.reply(f"No note named '{name}' exists.")
        return

    replied = getattr(context.message, "reply_to_message", None)
    target_user = (
        getattr(replied, "from_user", None) or context.actor
    )
    reply_to = replied.id if replied is not None else context.message.id

    rendered = render(
        note.text or "",
        user=target_user,
        chat_title=getattr(context.message_chat, "title", None)
        or "this chat",
    )

    settings = await context.chat_settings()

    if (settings.private_notes or rendered.flags.private) and not (
        rendered.flags.noprivate
    ):
        username = getattr(context.bot_user, "username", "")
        from vekgram.enums import ButtonStyle
        from vekgram.types import (
            InlineKeyboardButton,
            InlineKeyboardMarkup,
        )

        keyboard = InlineKeyboardMarkup(
            [[
                InlineKeyboardButton(
                    f"Open note: {name}",
                    url=f"https://t.me/{username}?start=note_{context.chat_id}_{name}",
                    style=ButtonStyle.PRIMARY,
                )
            ]]
        )
        await context.reply(
            "This note is available privately.",
            reply_markup=keyboard,
        )
        return

    await deliver(
        context.client,
        context.chat_id,
        rendered=rendered,
        media_type=note.media_type,
        media_id=note.media_id,
        secret=context.settings.telegram_bot_token,
        reply_to_message_id=reply_to,
        clean_context=context,
        clean_type="note",
    )


def register_note_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "save",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Save a note by trigger word.",
        source=_SOURCE,
    )
    async def save_command(context: Any) -> None:
        tokens = context.parsed.arguments.split(maxsplit=1)

        if not tokens:
            await context.reply(
                "Provide a trigger word, for example: /save rules Be kind."
            )
            return

        name = tokens[0].lstrip("#").casefold()

        if not name or len(name) > 64:
            await context.reply(
                "Note triggers must be a single word of up to 64 characters."
            )
            return

        text = tokens[1].strip() if len(tokens) > 1 else ""
        replied = getattr(context.message, "reply_to_message", None)
        media_type: str | None = None
        media_id: str | None = None

        if replied is not None:
            media_type, media_id = classify_media(replied)
            if not text:
                text = (
                    getattr(replied, "text", None)
                    or getattr(replied, "caption", None)
                    or ""
                ).strip()

        if not text and not media_id:
            await context.reply(
                "A note needs text or a replied attachment."
            )
            return

        await _repository(context).save(
            chat_id=context.chat_id,
            name=name,
            text=text or None,
            media_type=media_type,
            media_id=media_id,
        )

        await context.reply(f"Saved note '{name}'.")
        await context.log_event("other", f"Note '{name}' saved.")

    @registry.command(
        "get",
        group_only=True,
        disableable=True,
        summary="Retrieve a note by trigger word.",
        source=_SOURCE,
    )
    async def get_command(context: Any) -> None:
        name = context.parsed.arguments.strip().split(maxsplit=1)

        if not name:
            await context.reply("Provide a note name, for example: /get rules")
            return

        await _send_note(context, name[0].casefold(), from_hashtag=False)

    @registry.command(
        "notes",
        aliases=("saved",),
        group_only=True,
        disableable=True,
        summary="List saved notes.",
        source=_SOURCE,
    )
    async def notes_command(context: Any) -> None:
        names = await _repository(context).list_names(context.chat_id)

        if not names:
            await context.reply("This chat has no saved notes.")
            return

        listing = "\n".join(f"- `{name}`" for name in names)
        from vekgram.enums import ParseMode

        await context.reply(
            f"Notes in this chat ({len(names)}):\n{listing}",
            parse_mode=ParseMode.MARKDOWN,
        )

    @registry.command(
        "clear",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Delete a saved note.",
        source=_SOURCE,
    )
    async def clear_command(context: Any) -> None:
        name = context.parsed.arguments.strip().split(maxsplit=1)

        if not name:
            await context.reply("Provide the note name to delete.")
            return

        removed = await _repository(context).delete(
            context.chat_id,
            name[0].casefold(),
        )

        if not removed:
            await context.reply(f"No note named '{name[0]}' exists.")
            return

        await context.reply(f"Deleted note '{name[0].casefold()}'.")
        await context.log_event("other", f"Note '{name[0]}' deleted.")

    @registry.command(
        "clearall",
        required_right=AdminRight.OWNER,
        group_only=True,
        supports_connection=True,
        summary="Delete every saved note.",
        source=_SOURCE,
    )
    async def clear_all_command(context: Any) -> None:
        removed = await _repository(context).delete_all(context.chat_id)

        if removed == 0:
            await context.reply("There were no notes to delete.")
            return

        await context.reply(f"Deleted {removed} notes.")
        await context.log_event("other", f"All {removed} notes deleted.")

    @registry.command(
        "privatenotes",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Send notes privately with a button.",
        source=_SOURCE,
    )
    async def private_notes_command(context: Any) -> None:
        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = "enabled" if settings.private_notes else "disabled"
            await context.reply(f"Private notes are currently {state}.")
            return

        if value in _TRUE:
            settings.private_notes = True
            await context.reply("Notes will now be sent privately.")
        elif value in _FALSE:
            settings.private_notes = False
            await context.reply("Notes will now be sent in the chat.")
        else:
            await context.reply("Use on/off, yes/no or true/false.")
            return

        await context.log_event(
            "settings",
            f"Private notes set to {settings.private_notes}.",
        )


async def handle_hashtag_note(context: Any) -> bool:
    """Called by the dispatcher for messages starting with #word."""
    text = getattr(context.message, "text", "") or ""

    if not text.startswith("#"):
        return False

    token = text[1:].split(maxsplit=1)
    if not token:
        return False

    name = token[0].casefold()

    if not name.isidentifier() and not name.isalnum():
        return False

    await _send_note(context, name, from_hashtag=True)
    return True
