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


COLUMNS = 3
MODULES_PER_PAGE = 512
COMMANDS_PER_PAGE = 512
STYLE = ButtonStyle.DANGER


def separator(text: str) -> list[InlineKeyboardButton]:
    return [
        InlineKeyboardButton(
            text,
            disabled=DisabledButton(),
            style=STYLE,
        )
    ]


def header(text: str) -> list[InlineKeyboardButton]:
    return separator(text)


def module_button(
    secret: str,
    module: HelpModule,
) -> InlineKeyboardButton:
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
    rows: list[list[InlineKeyboardButton]] = []

    for index in range(0, len(modules), columns):
        rows.append(
            [
                module_button(secret, module)
                for module in modules[index : index + columns]
            ]
        )

    return rows


def navigation_row(
    secret: str,
    *,
    back_action: str | None = None,
    back_arguments: Sequence[str] = (),
    include_home: bool = True,
) -> list[InlineKeyboardButton]:
    row: list[InlineKeyboardButton] = []

    if back_action is not None:
        row.append(
            InlineKeyboardButton(
                "Back",
                callback_data=encode_callback(secret, back_action, *back_arguments),
                style=STYLE,
            )
        )

    if include_home:
        row.append(
            InlineKeyboardButton(
                "Home",
                callback_data=encode_callback(secret, "help", "0"),
                style=STYLE,
            )
        )

    row.append(
        InlineKeyboardButton(
            "Close",
            callback_data=encode_callback(secret, "close"),
            style=STYLE,
        )
    )

    return row


def home_row(secret: str) -> list[InlineKeyboardButton]:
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
    del page, total_pages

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
    del page, total_pages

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

    if module.source:
        rows.append(
            [
                InlineKeyboardButton(
                    "Official documentation",
                    url=module.source,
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


def example_keyboard(
    secret: str,
    module: HelpModule,
    index: int = 0,
    total: int = 1,
    command_text: str = "",
) -> InlineKeyboardMarkup:
    del index, total, command_text
    return examples_keyboard(secret, module)


def planned_keyboard(
    secret: str,
    modules: Sequence[HelpModule] = (),
    page: int = 0,
    total_pages: int = 1,
) -> InlineKeyboardMarkup:
    del page, total_pages

    rows: list[list[InlineKeyboardButton]] = [separator("Coming soon")]

    if modules:
        rows.extend(grid(secret, modules))

    rows.append(home_row(secret))

    return InlineKeyboardMarkup(rows)


def start_keyboard(
    secret: str,
    bot_username: str | None,
    *,
    in_group: bool = False,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []

    if bot_username:
        rows.append(
            [
                InlineKeyboardButton(
                    "˹𝐀ᴅᴅ 𝐌ᴇ 𝐓ᴏ 𝐀 𝐆ʀᴏᴜᴘ˼",
                    url=(
                        f"https://t.me/{bot_username}"
                        "?startgroup=true&admin=change_info+delete_messages"
                        "+restrict_members+invite_users+pin_messages"
                        "+manage_topics"
                    ),
                    style=ButtonStyle.SUCCESS,
                )
            ]
        )

    if in_group and bot_username:
        rows.append(
            [
                InlineKeyboardButton(
                    "˹𝐎ᴘᴇɴ 𝐇ᴇʟᴘ 𝐌ᴇɴᴜ˼",
                    url=f"https://t.me/{bot_username}?start=help",
                    style=ButtonStyle.PRIMARY,
                )
            ]
        )
    else:
        rows.append(
            [
                InlineKeyboardButton(
                    "˹𝐎ᴘᴇɴ 𝐇ᴇʟᴘ 𝐌ᴇɴᴜ˼",
                    callback_data=encode_callback(secret, "help", "0"),
                    style=ButtonStyle.PRIMARY,
                )
            ]
        )

    rows.append(
        [
            InlineKeyboardButton(
                "˹𝐋ᴀɴɢᴜᴀɢᴇ˼",
                callback_data=encode_callback(secret, "lang"),
                style=ButtonStyle.DANGER,
            ),
            InlineKeyboardButton(
                "˹𝐂ʟᴏsᴇ˼",
                callback_data=encode_callback(secret, "close"),
                style=ButtonStyle.DANGER,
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
    rows: list[list[InlineKeyboardButton]] = [separator("Select a language")]

    items = list(languages.items())

    for index in range(0, len(items), columns):
        row: list[InlineKeyboardButton] = []

        for code, label in items[index : index + columns]:
            marker = "• " if code == current else ""

            row.append(
                InlineKeyboardButton(
                    f"{marker}{label}",
                    callback_data=encode_callback(secret, "lset", code),
                    style=STYLE,
                )
            )

        rows.append(row)

    if show_back:
        rows.append(home_row(secret))
    else:
        rows.append(
            [
                InlineKeyboardButton(
                    "˹𝐂ʟᴏsᴇ˼",
                    callback_data=encode_callback(secret, "close"),
                    style=STYLE,
                )
            ]
        )

    return InlineKeyboardMarkup(rows)


def copy_row(secret: str, label: str, value: str) -> list[InlineKeyboardButton]:
    del secret

    copy_value: Any = value

    try:
        from vekgram.types import CopyTextButton

        copy_value = CopyTextButton(text=value)
    except Exception:
        copy_value = value

    return [
        InlineKeyboardButton(
            label,
            copy_text=copy_value,
            style=STYLE,
        )
    ]


def info_keyboard(
    secret: str,
    *,
    user_id: int,
    chat_id: int | None = None,
) -> InlineKeyboardMarkup:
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
                "˹𝐂ʟᴏsᴇ˼",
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


def page_keyboard(secret: str, page_key: str) -> InlineKeyboardMarkup:
    del page_key

    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    "˹𝐇ᴇʟᴘ 𝐌ᴇɴᴜ˼",
                    callback_data=encode_callback(secret, "help", "0"),
                    style=STYLE,
                ),
                InlineKeyboardButton(
                    "˹𝐂ʟᴏsᴇ˼",
                    callback_data=encode_callback(secret, "close"),
                    style=STYLE,
                ),
            ]
        ]
    )


def chunk_modules(
    modules: Sequence[HelpModule],
    per_page: int = MODULES_PER_PAGE,
) -> tuple[tuple[HelpModule, ...], ...]:
    del per_page
    return (tuple(modules),)


def rows_from_buttons(
    buttons: Sequence[InlineKeyboardButton],
    *,
    columns: int = COLUMNS,
) -> list[list[InlineKeyboardButton]]:
    return [
        list(buttons[index : index + columns])
        for index in range(0, len(buttons), columns)
    ]


def as_markup(rows: Sequence[Sequence[InlineKeyboardButton]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([list(row) for row in rows])


def is_markup_equal(first: Any, second: Any) -> bool:
    def shape(markup: Any) -> list[list[tuple[Any, ...]]]:
        if markup is None:
            return []

        return [
            [
                (
                    button.text,
                    getattr(button, "callback_data", None),
                    getattr(button, "url", None),
                    getattr(button, "copy_text", None),
                    getattr(button, "style", None),
                )
                for button in row
            ]
            for row in markup.inline_keyboard
        ]

    return shape(first) == shape(second)
