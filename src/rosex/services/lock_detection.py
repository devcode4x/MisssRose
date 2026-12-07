from __future__ import annotations

import re
import unicodedata
from typing import Any

from rosex.services.emoji_packs import custom_emoji_ids

SUPPORTED_LOCK_TYPES: tuple[str, ...] = (
    "all",
    "album",
    "anonchannel",
    "audio",
    "bot",
    "button",
    "cashtag",
    "checklist",
    "cjk",
    "command",
    "contact",
    "cyrillic",
    "document",
    "email",
    "emoji",
    "emojicustom",
    "emojigame",
    "emojionly",
    "externalreply",
    "forward",
    "forwarduser",
    "forwardbot",
    "forwardchannel",
    "forwardstory",
    "game",
    "gif",
    "guestbot",
    "inline",
    "invitelink",
    "botlink",
    "location",
    "phone",
    "photo",
    "poll",
    "reaction",
    "outsidereaction",
    "comment",
    "rtl",
    "spoiler",
    "sticker",
    "stickeranimated",
    "stickerpremium",
    "text",
    "url",
    "video",
    "videonote",
    "voice",
    "zalgo",
)

PLANNED_LOCK_TYPES: tuple[str, ...] = ()

_URL_RE = re.compile(r"(https?://|t\.me/|telegram\.me/|www\.)", re.I)
_INVITE_RE = re.compile(r"(t\.me/\+|t\.me/joinchat/|telegram\.me/joinchat/)", re.I)
_BOT_LINK_RE = re.compile(r"(t\.me/[A-Za-z0-9_]*bot\b)", re.I)
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w.-]+\.[a-z]{2,}", re.I)
_PHONE_RE = re.compile(r"(?<!\w)(\+?\d[\d\s().-]{7,}\d)(?!\w)")
_CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]")
_CYRILLIC_RE = re.compile(r"[\u0400-\u04ff]")
_RTL_RE = re.compile(r"[\u0590-\u08ff]")
_EMOJI_RE = re.compile(r"[\U0001F1E6-\U0001FAFF]")
_COMMAND_RE = re.compile(r"^/[A-Za-z0-9_]+(?:@\w+)?")


def entity_types(message: Any) -> set[str]:
    entities = list(getattr(message, "entities", None) or [])
    entities += list(getattr(message, "caption_entities", None) or [])

    return {
        str(getattr(entity, "type", "")).lower().split(".")[-1]
        for entity in entities
    }


def has_custom_emoji(message: Any) -> bool:
    entities = list(getattr(message, "entities", None) or [])
    entities += list(getattr(message, "caption_entities", None) or [])

    return any(getattr(entity, "custom_emoji_id", None) for entity in entities)


def message_text(message: Any) -> str:
    return getattr(message, "text", None) or getattr(message, "caption", None) or ""


def is_emoji_only(text: str) -> bool:
    stripped = "".join(ch for ch in text.strip() if not ch.isspace())
    return bool(stripped) and all(_EMOJI_RE.match(ch) for ch in stripped)


def has_zalgo(text: str) -> bool:
    if not text:
        return False

    combining = sum(1 for ch in text if unicodedata.combining(ch))
    return combining >= 6 or combining / max(len(text), 1) > 0.25


def forward_origin_type(message: Any) -> str:
    origin = getattr(message, "forward_origin", None)

    if origin is None:
        return ""

    user = getattr(origin, "sender_user", None)
    chat = getattr(origin, "chat", None) or getattr(origin, "sender_chat", None)

    if user is not None:
        return "bot" if getattr(user, "is_bot", False) else "user"

    if chat is not None:
        return "channel" if "channel" in str(getattr(chat, "type", "")).lower() else "chat"

    return "hidden"


def is_lock_match(lock_type: str, message: Any) -> bool:
    if lock_type == "comment":
        return (
            getattr(message, "is_topic_message", False)
            or getattr(message, "discussion_origin", None) is not None
            or getattr(message, "external_reply", None) is not None
        )

    lock_type = lock_type.casefold()
    text = message_text(message)
    entities = entity_types(message)

    if lock_type == "all":
        return True
    if lock_type == "album":
        return getattr(message, "media_group_id", None) is not None
    if lock_type == "anonchannel":
        return getattr(message, "sender_chat", None) is not None
    if lock_type == "audio":
        return getattr(message, "audio", None) is not None
    if lock_type == "bot":
        return any(getattr(user, "is_bot", False) for user in getattr(message, "new_chat_members", []) or [])
    if lock_type == "button":
        return getattr(message, "reply_markup", None) is not None
    if lock_type == "cashtag":
        return "cashtag" in entities
    if lock_type == "checklist":
        return getattr(message, "checklist", None) is not None
    if lock_type == "cjk":
        return _CJK_RE.search(text) is not None
    if lock_type == "command":
        return _COMMAND_RE.match(text.strip()) is not None or "bot_command" in entities
    if lock_type == "contact":
        return getattr(message, "contact", None) is not None
    if lock_type == "cyrillic":
        return _CYRILLIC_RE.search(text) is not None
    if lock_type == "document":
        return getattr(message, "document", None) is not None
    if lock_type == "email":
        return _EMAIL_RE.search(text) is not None or "email" in entities
    if lock_type == "emoji":
        return _EMOJI_RE.search(text) is not None
    if lock_type == "emojicustom":
        return has_custom_emoji(message)
    if lock_type == "emojigame":
        return getattr(message, "dice", None) is not None
    if lock_type == "emojionly":
        return is_emoji_only(text)
    if lock_type == "externalreply":
        return getattr(message, "external_reply", None) is not None
    if lock_type == "forward":
        return getattr(message, "forward_origin", None) is not None
    if lock_type == "forwarduser":
        return forward_origin_type(message) == "user"
    if lock_type == "forwardbot":
        return forward_origin_type(message) == "bot"
    if lock_type == "forwardchannel":
        return forward_origin_type(message) == "channel"
    if lock_type == "forwardstory":
        return getattr(message, "reply_to_story", None) is not None or getattr(message, "story", None) is not None
    if lock_type == "game":
        return getattr(message, "game", None) is not None
    if lock_type == "gif":
        return getattr(message, "animation", None) is not None
    if lock_type == "guestbot":
        return bool(getattr(message, "guest_query_id", None))
    if lock_type == "inline":
        return getattr(message, "via_bot", None) is not None
    if lock_type == "invitelink":
        return _INVITE_RE.search(text) is not None
    if lock_type == "botlink":
        return _BOT_LINK_RE.search(text) is not None
    if lock_type == "location":
        return getattr(message, "location", None) is not None or getattr(message, "venue", None) is not None
    if lock_type == "phone":
        return getattr(message, "contact", None) is not None or _PHONE_RE.search(text) is not None or "phone_number" in entities
    if lock_type == "photo":
        return getattr(message, "photo", None) is not None
    if lock_type == "poll":
        return getattr(message, "poll", None) is not None
    if lock_type == "rtl":
        return _RTL_RE.search(text) is not None
    if lock_type == "spoiler":
        return "spoiler" in entities
    if lock_type == "sticker":
        return getattr(message, "sticker", None) is not None
    if lock_type == "stickeranimated":
        sticker = getattr(message, "sticker", None)
        return bool(sticker and getattr(sticker, "is_animated", False))
    if lock_type == "stickerpremium":
        sticker = getattr(message, "sticker", None)
        return bool(sticker and getattr(sticker, "premium_animation", None))
    if lock_type == "text":
        return bool(getattr(message, "text", None))
    if lock_type == "url":
        return _URL_RE.search(text) is not None or "url" in entities or "text_link" in entities
    if lock_type == "video":
        return getattr(message, "video", None) is not None
    if lock_type == "videonote":
        return getattr(message, "video_note", None) is not None
    if lock_type == "voice":
        return getattr(message, "voice", None) is not None
    if lock_type == "zalgo":
        return has_zalgo(text)

    return False


def allowlist_candidates(message: Any) -> set[str]:
    text = message_text(message).casefold()
    candidates = set(re.findall(r"(?:https?://)?(?:t\.me/)?[a-z0-9.-]+\.[a-z]{2,}(?:/\S*)?", text, re.I))

    via_bot = getattr(message, "via_bot", None)
    if via_bot is not None:
        candidates.add(str(via_bot.id))
        username = getattr(via_bot, "username", None)
        if username:
            candidates.add(f"@{username}".casefold())

    sticker = getattr(message, "sticker", None)
    if sticker is not None:
        set_name = getattr(sticker, "set_name", None)
        if set_name:
            candidates.add(f"stickerpack:{set_name}".casefold())

    origin = getattr(message, "forward_origin", None)
    if origin is not None:
        for obj in (
            getattr(origin, "sender_user", None),
            getattr(origin, "chat", None),
            getattr(origin, "sender_chat", None),
        ):
            if obj is None:
                continue
            candidates.add(str(getattr(obj, "id", "")))
            username = getattr(obj, "username", None)
            if username:
                candidates.add(f"@{username}".casefold())

    for custom_id in custom_emoji_ids(message):
        candidates.add(f"customemoji:{custom_id}".casefold())

    return {candidate for candidate in candidates if candidate}
