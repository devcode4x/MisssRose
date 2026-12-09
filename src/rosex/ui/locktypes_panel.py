from __future__ import annotations

from collections.abc import Iterable

from vekgram.enums import ButtonStyle
from vekgram.types import InlineKeyboardButton, InlineKeyboardMarkup

from rosex.services.lock_detection import SUPPORTED_LOCK_TYPES
from rosex.telegram.callbacks import encode_callback


LOCKTYPES_PER_PAGE = 40
LOCKTYPE_COLUMNS = 1


def _pages() -> int:
    return max(
        1,
        (len(SUPPORTED_LOCK_TYPES) + LOCKTYPES_PER_PAGE - 1)
        // LOCKTYPES_PER_PAGE,
    )


def locktypes_text(
    *,
    chat_title: str | None,
    chat_id: int,
    active_types: Iterable[str],
) -> str:
    active = sorted(set(active_types))

    if active:
        active_text = ", ".join(f"`{item}`" for item in active)
    else:
        active_text = "none"

    return (
        "**Lock Types**\n"
        "\n"
        f"• **Group:** {chat_title or 'this group'}\n"
        f"• **Chat ID:** `{chat_id}`\n"
        f"• **Enabled locks:** {active_text}\n"
        "\n"
        "Tap a lock type below to switch it **ON** or **OFF**.\n"
        "\n"
        "ON means ROSE X will remove matching content. OFF means the type is "
        "allowed unless another protection module catches it."
    )


def locktypes_keyboard(
    secret: str,
    *,
    active_types: Iterable[str],
    page: int = 0,
) -> InlineKeyboardMarkup:
    active = set(active_types)
    total_pages = _pages()
    page = min(max(page, 0), total_pages - 1)

    start = page * LOCKTYPES_PER_PAGE
    visible = SUPPORTED_LOCK_TYPES[start : start + LOCKTYPES_PER_PAGE]

    rows: list[list[InlineKeyboardButton]] = []

    for index in range(0, len(visible), LOCKTYPE_COLUMNS):
        row: list[InlineKeyboardButton] = []

        for lock_type in visible[index : index + LOCKTYPE_COLUMNS]:
            enabled = lock_type in active
            label = f"{'ON' if enabled else 'OFF'} · {lock_type}"

            row.append(
                InlineKeyboardButton(
                    label,
                    callback_data=encode_callback(
                        secret,
                        "ltog",
                        str(page),
                        lock_type,
                    ),
                    style=ButtonStyle.PRIMARY,
                )
            )

        rows.append(row)

    navigation: list[InlineKeyboardButton] = []

    if total_pages > 1 and page > 0:
        navigation.append(
            InlineKeyboardButton(
                "Previous",
                callback_data=encode_callback(secret, "ltp", str(page - 1)),
                style=ButtonStyle.PRIMARY,
            )
        )

    if total_pages > 1:
        navigation.append(
            InlineKeyboardButton(
                f"Page {page + 1}/{total_pages}",
                callback_data=encode_callback(secret, "ltp", str(page)),
                style=ButtonStyle.PRIMARY,
            )
        )

    if total_pages > 1 and page < total_pages - 1:
        navigation.append(
            InlineKeyboardButton(
                "Next",
                callback_data=encode_callback(secret, "ltp", str(page + 1)),
                style=ButtonStyle.PRIMARY,
            )
        )

    if navigation:
        rows.append(navigation)

    rows.append(
        [
            InlineKeyboardButton(
                "Refresh",
                callback_data=encode_callback(secret, "ltp", str(page)),
                style=ButtonStyle.PRIMARY,
            ),
            InlineKeyboardButton(
                "Close",
                callback_data=encode_callback(secret, "close"),
                style=ButtonStyle.PRIMARY,
            ),
        ]
    )

    return InlineKeyboardMarkup(rows)
