from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from vekgram.enums import ButtonStyle
from vekgram.types import (
    DisabledButton,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)

from rosex.telegram.callbacks import encode_callback
from rosex.ui.catalog import HelpModule

# Three columns keeps every label readable on a 360px phone.
COLUMNS = 1

# Kept for backwards compatibility with older imports and tests.
# The help home screen no longer paginates; every module is shown at once.
MODULES_PER_PAGE = 512

# Every inline button in ROSE X uses one consistent, high-contrast style.
STYLE = ButtonStyle.DANGER


def separator(text: str) -> list[InlineKeyboardButton]:
    """A non-clickable section header row."""

    return [
        InlineKeyboardButton(
            text,
            disabled=DisabledButton(),
            style=STYLE,
        )
    ]


def module_button(
    secret: str,
    module: HelpModule,
) -> InlineKeyboardButton:
    """One module entry on the help home screen."""

    if module.is_live:
        return InlineKeyboardButton(
            module.title,
            callback_data=encode_callback(secret, "mod", module.key, "0"),
            style=STYLE,
            icon_custom_emoji_id=module.icon_custom_emoji_id,
        )

    return InlineKeyboardButton(
        f"{module.title} (soon)",
        callback_data=encode_callback(secret, "soon", module.key),
        style=STYLE,
    )


def grid(
    secret: str,
    modules: Sequence[HelpModule],
    columns: int = COLUMNS,
) -> list[list[InlineKeyboardButton]]:
    """Lay modules out in fixed-width rows."""

    rows: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []

    for module in modules:
        row.append(module_button(secret, module))

        if len(row) == columns:
            rows.append(row)
            row = []

    if row:
        rows.append(row)

    return rows


def home_row(secret: str) -> list[InlineKeyboardButton]:
    """Back-to-home navigation used by every sub-screen."""

    return [
        InlineKeyboardButton(
            "Back to Help",
            callback_data=encode_callback(secret, "help", "0"),
            style=STYLE,
        ),
        InlineKeyboardButton(
            "Close",
            callback_data=encode_callback(secret, "close"),
            style=STYLE,
        ),
    ]


def help_home_keyboard(
    secret: str,
    modules: Sequence[HelpModule],
    page: int = 0,
    total_pages: int = 1,
    *,
    planned: Sequence[HelpModule] = (),
) -> InlineKeyboardMarkup:
    """Every help module on a single screen.

    `page` and `total_pages` are accepted so existing call sites and tests
    keep working, but they are ignored: there is no pagination any more.
    """

    rows: list[list[InlineKeyboardButton]] = []
    rows.append(separator("ROSE X Help Centre"))
    rows.extend(grid(secret, modules))

    if planned:
        rows.append(separator("Coming soon"))
        rows.extend(grid(secret, planned))

    rows.append(
        [
            InlineKeyboardButton(
                "Language",
                callback_data=encode_callback(secret, "lang"),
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


def module_keyboard(
    secret: str,
    module: HelpModule,
    page: int = 0,
    total_pages: int = 1,
) -> InlineKeyboardMarkup:
    """A module detail screen: examples plus navigation."""

    rows: list[list[InlineKeyboardButton]] = [separator(module.title)]

    if module.examples:
        rows.append(
            [
                InlineKeyboardButton(
                    "Worked examples",
                    callback_data=encode_callback(secret, "ex", module.key),
                    style=STYLE,
                )
            ]
        )

    rows.append(home_row(secret))

    return InlineKeyboardMarkup(rows)


def examples_keyboard(
    secret: str,
    module: HelpModule,
) -> InlineKeyboardMarkup:
    """Examples screen for one module."""

    return InlineKeyboardMarkup(
        [
            separator(f"{module.title}: examples"),
            [
                InlineKeyboardButton(
                    "Back to module",
                    callback_data=encode_callback(
                        secret,
                        "mod",
                        module.key,
                        "0",
                    ),
                    style=STYLE,
                )
            ],
            home_row(secret),
        ]
    )


def planned_keyboard(secret: str) -> InlineKeyboardMarkup:
    """Screen listing modules that are not released yet."""

    return InlineKeyboardMarkup([separator("Coming soon"), home_row(secret)])


def start_keyboard(
    secret: str,
    bot_username: str | None,
    *,
    in_group: bool,
) -> InlineKeyboardMarkup:
    """Welcome panel buttons."""

    rows: list[list[InlineKeyboardButton]] = []

    if bot_username:
        rows.append(
            [
                InlineKeyboardButton(
                    "Add me to a group",
                    url=(
                        f"https://t.me/{bot_username}"
                        "?startgroup=true&admin=change_info+delete_messages"
                        "+restrict_members+invite_users+pin_messages"
                        "+manage_topics"
                    ),
                    style=STYLE,
                )
            ]
        )

    if in_group and bot_username:
        rows.append(
            [
                InlineKeyboardButton(
                    "Open the help menu",
                    url=f"https://t.me/{bot_username}?start=help",
                    style=STYLE,
                )
            ]
        )
    else:
        rows.append(
            [
                InlineKeyboardButton(
                    "Open the help menu",
                    callback_data=encode_callback(secret, "help", "0"),
                    style=STYLE,
                )
            ]
        )

    rows.append(
        [
            InlineKeyboardButton(
                "Language",
                callback_data=encode_callback(secret, "lang"),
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


def language_keyboard(
    secret: str,
    languages: dict[str, str],
    current: str,
    *,
    columns: int = 2,
    show_back: bool = True,
) -> InlineKeyboardMarkup:
    """Every supported language on a single screen."""

    rows: list[list[InlineKeyboardButton]] = [separator("Select a language")]
    row: list[InlineKeyboardButton] = []

    for code, label in languages.items():
        marker = "• " if code == current else ""

        row.append(
            InlineKeyboardButton(
                f"{marker}{label}",
                callback_data=encode_callback(secret, "lset", code),
                style=STYLE,
            )
        )

        if len(row) == columns:
            rows.append(row)
            row = []

    if row:
        rows.append(row)

    if show_back:
        rows.append(home_row(secret))
    else:
        rows.append(
            [
                InlineKeyboardButton(
                    "Close",
                    callback_data=encode_callback(secret, "close"),
                    style=STYLE,
                )
            ]
        )

    return InlineKeyboardMarkup(rows)


def copy_row(secret: str, label: str, value: str) -> list[InlineKeyboardButton]:
    """A tap-to-copy button, with a safe fallback on older clients."""

    try:
        from vekgram.types import CopyTextButton

        return [
            InlineKeyboardButton(
                label,
                copy_text=CopyTextButton(text=value),
                style=STYLE,
            )
        ]
    except Exception:
        return [
            InlineKeyboardButton(
                label,
                callback_data=encode_callback(secret, "nop"),
                style=STYLE,
            )
        ]


def info_keyboard(
    secret: str,
    *,
    user_id: int,
    chat_id: int | None = None,
) -> InlineKeyboardMarkup:
    """Keyboard attached to /info and /id style responses."""

    rows: list[list[InlineKeyboardButton]] = [
        copy_row(secret, f"Copy user ID: {user_id}", str(user_id))
    ]

    if chat_id is not None:
        rows.append(
            copy_row(secret, f"Copy chat ID: {chat_id}", str(chat_id))
        )

    rows.append(
        [
            InlineKeyboardButton(
                "Close",
                callback_data=encode_callback(secret, "close"),
                style=STYLE,
            )
        ]
    )

    return InlineKeyboardMarkup(rows)


def confirm_keyboard(
    secret: str,
    action: str,
    *arguments: str,
) -> InlineKeyboardMarkup:
    """A two-button confirmation prompt."""

    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    "Confirm",
                    callback_data=encode_callback(secret, action, *arguments),
                    style=STYLE,
                ),
                InlineKeyboardButton(
                    "Cancel",
                    callback_data=encode_callback(secret, "close"),
                    style=STYLE,
                ),
            ]
        ]
    )
    
