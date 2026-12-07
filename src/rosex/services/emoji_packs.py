from __future__ import annotations

from typing import Any


def custom_emoji_ids(message: Any) -> list[str]:
    entities = list(getattr(message, "entities", None) or [])
    entities.extend(getattr(message, "caption_entities", None) or [])
    return [
        str(custom_id)
        for entity in entities
        if (custom_id := getattr(entity, "custom_emoji_id", None))
    ]


async def custom_emoji_pack_names(client: Any, message: Any) -> set[str]:
    ids = custom_emoji_ids(message)
    if not ids:
        return set()

    stickers = await client.get_custom_emoji_stickers(ids[:200])
    names: set[str] = set()
    for sticker in stickers or []:
        set_name = getattr(sticker, "set_name", None)
        if set_name:
            names.add(f"stickerpack:{set_name}".casefold())
            names.add(f"emojipack:{set_name}".casefold())
    return names


async def replied_pack_shortcuts(client: Any, message: Any, raw_item: str) -> list[str]:
    lowered = raw_item.casefold().strip()
    if lowered not in {"stickerpack:<>", "emojipack:<>"}:
        return [raw_item]

    replied = getattr(message, "reply_to_message", None)
    if replied is None:
        return []

    sticker = getattr(replied, "sticker", None)
    set_name = getattr(sticker, "set_name", None) if sticker is not None else None
    if set_name:
        return [f"stickerpack:{set_name}", f"emojipack:{set_name}"]

    return sorted(await custom_emoji_pack_names(client, replied))
