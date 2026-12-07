from __future__ import annotations

import re
from typing import Any

from rosex.services.matching import matches_exact, matches_prefix, matches_word, normalise

_CONFUSABLES = str.maketrans(
    {
        "а": "a",
        "е": "e",
        "о": "o",
        "р": "p",
        "с": "c",
        "х": "x",
        "у": "y",
        "і": "i",
        "0": "o",
        "1": "i",
        "3": "e",
        "5": "s",
        "7": "t",
    }
)


def lookalike_normalise(text: str) -> str:
    return normalise(text).translate(_CONFUSABLES)


def wildcard_regex(pattern: str) -> re.Pattern[str]:
    result = []
    index = 0
    pattern = normalise(pattern)

    while index < len(pattern):
        character = pattern[index]

        if character == "\\" and index + 1 < len(pattern):
            result.append(re.escape(pattern[index + 1]))
            index += 2
            continue

        if pattern.startswith("**", index):
            result.append(".*")
            index += 2
            continue

        if character == "*":
            result.append(r"\S*")
        elif character == "?":
            result.append(r"\S")
        else:
            result.append(re.escape(character))

        index += 1

    return re.compile(r"(?<!\w)" + "".join(result) + r"(?!\w)", re.IGNORECASE)


def text_matches(trigger: str, mode: str, message_text: str) -> bool:
    if mode == "prefix":
        return matches_prefix(trigger, message_text)

    if mode == "exact":
        return matches_exact(trigger, message_text)

    if mode == "lookalike":
        return lookalike_normalise(trigger) in lookalike_normalise(message_text)

    if "*" in trigger or "?" in trigger:
        return wildcard_regex(trigger).search(normalise(message_text)) is not None

    return matches_word(trigger, message_text)


async def entry_matches(client: Any, entry: Any, message: Any) -> bool:
    text = getattr(message, "text", None) or getattr(message, "caption", None) or ""
    trigger = entry.trigger

    if entry.entry_type == "text":
        return text_matches(trigger, entry.match_mode, text)

    if entry.entry_type == "file":
        document = getattr(message, "document", None)
        file_name = getattr(document, "file_name", "") or ""
        return wildcard_regex(trigger.removeprefix("file:")).search(normalise(file_name)) is not None

    if entry.entry_type == "stickerpack":
        sticker = getattr(message, "sticker", None)
        set_name = getattr(sticker, "set_name", None) if sticker else None
        trigger_clean = normalise(
            trigger.removeprefix("stickerpack:").removeprefix("emojipack:")
        )
        if set_name and normalise(set_name) == trigger_clean:
            return True
        from rosex.services.emoji_packs import custom_emoji_pack_names

        packs = await custom_emoji_pack_names(client, message)
        return trigger.casefold() in packs

    if entry.entry_type == "forward":
        origin = getattr(message, "forward_origin", None)
        if origin is None:
            return False

        candidates: list[str] = []

        user = getattr(origin, "sender_user", None)
        chat = getattr(origin, "chat", None) or getattr(origin, "sender_chat", None)

        if user is not None:
            candidates.extend([str(user.id), f"@{getattr(user, 'username', '')}".casefold()])
        if chat is not None:
            candidates.extend([str(chat.id), f"@{getattr(chat, 'username', '')}".casefold()])

        needle = trigger.removeprefix("forward:").casefold()
        return needle in candidates

    if entry.entry_type == "inline":
        via_bot = getattr(message, "via_bot", None)
        if via_bot is None:
            return False
        needle = trigger.removeprefix("inline:").casefold()
        return needle in {str(via_bot.id), f"@{getattr(via_bot, 'username', '')}".casefold()}

    if entry.entry_type == "name":
        user = getattr(message, "from_user", None)
        if user is None:
            return False
        full_name = f"{getattr(user, 'first_name', '')} {getattr(user, 'last_name', '')}"
        return wildcard_regex(trigger.removeprefix("name:")).search(normalise(full_name)) is not None

    if entry.entry_type == "username":
        user = getattr(message, "from_user", None)
        username = getattr(user, "username", "") if user else ""
        return wildcard_regex(trigger.removeprefix("username:")).search(normalise(username)) is not None

    return False
