from __future__ import annotations

from collections.abc import Iterable

from vekgram.enums import ButtonStyle
from vekgram.types import InlineKeyboardButton, InlineKeyboardMarkup

from rosex.services.lock_detection import SUPPORTED_LOCK_TYPES
from rosex.telegram.callbacks import encode_callback


LOCKTYPE_COLUMNS = 1
STYLE = ButtonStyle.PRIMARY


def locktypes_text(
    *,
    chat_title: str | None,
    chat_id: int,
    active_types: Iterable[str],
) -> str:
    active = sorted(set(active_types))
    active_text = ", ".join(f"`{item}`" for item in active) if active else "none"

    return (
        "**Lock Types**\n"
        "\n"
        f"• **Group:** {chat_title or 'this group'}\n"
        f"• **Chat ID:** `{chat_id}`\n"
        f"• **Enabled locks ({len(active)}/{len(SUPPORTED_LOCK_TYPES)}):** "
        f"{active_text}\n"
        "\n"
        "Tap any lock type below to switch it **ON** or **OFF**.\n"
        "\n"
        "**ON** means ROSE X removes matching content. **OFF** means the "
        "content type is allowed unless another protection catches it.\n"
        "\n"
        "Changing locks requires the **Delete Messages** permission."
    )


def locktypes_keyboard(
    secret: str,
    *,
    chat_id: int,
    active_types: Iterable[str],
) -> InlineKeyboardMarkup:
    active = set(active_types)
    rows: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []

    for lock_type in SUPPORTED_LOCK_TYPES:
        state = "ON" if lock_type in active else "OFF"

        row.append(
            InlineKeyboardButton(
                f"{state} · {lock_type}",
                callback_data=encode_callback(secret, "ltog", str(chat_id), lock_type),
                style=STYLE,
            )
        )

        if len(row) == LOCKTYPE_COLUMNS:
            rows.append(row)
            row = []

    if row:
        rows.append(row)

    rows.append(
        [
            InlineKeyboardButton(
                "Refresh",
                callback_data=encode_callback(secret, "ltp", str(chat_id)),
                style=STYLE,
            ),
            InlineKeyboardButton(
                "Close",
                callback_data=encode_callback(secret, "close"),
                style=STYLE,
            ),
        ]
    )

    return InlineKeyboardMarkup(rows)
