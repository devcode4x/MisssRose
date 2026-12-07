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
MODULES_PER_PAGE = 12


def separator(text: str) -> list[InlineKeyboardButton]:
    """A non-clickable section header row."""
    return [
        InlineKeyboardButton(
            text,
            disabled=DisabledButton(),
            style=ButtonStyle.DEFAULT,
        )
    ]


def module_button(
    secret: str,
    module: HelpModule,
) -> InlineKeyboardButton:
    if module.is_live:
        return InlineKeyboardButton(
            module.title,
            callback_data=encode_callback(secret, "mod", module.key, "0"),
            style=module.style,
            icon_custom_emoji_id=module.icon_custom_emoji_id,
        )

    return InlineKeyboardButton(
        module.title,
        callback_data=encode_callback(secret, "soon", module.key),
        style=ButtonStyle.DEFAULT,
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
                for module in modules[index:index + columns]
            ]
        )

    return rows


def pagination_row(
    secret: str,
    action: str,
    arguments: Sequence[str],
    page: int,
    total_pages: int,
) -> list[InlineKeyboardButton]:
    if total_pages <= 1:
        return []

    row: list[InlineKeyboardButton] = []

    if page > 0:
        row.append(
            InlineKeyboardButton(
                "‹ Previous",
                callback_data=encode_callback(
                    secret,
                    action,
                    *arguments,
                    str(page - 1),
                ),
            )
        )

    row.append(
        InlineKeyboardButton(
            f"{page + 1} / {total_pages}",
            disabled=DisabledButton(),
        )
    )

    if page < total_pages - 1:
        row.append(
            InlineKeyboardButton(
                "Next ›",
                callback_data=encode_callback(
                    secret,
                    action,
                    *arguments,
                    str(page + 1),
                ),
            )
        )

    return row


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
                "‹ Back",
                callback_data=encode_callback(
                    secret,
                    back_action,
                    *back_arguments,
                ),
            )
        )

    if include_home:
        row.append(
            InlineKeyboardButton(
                "Home",
                callback_data=encode_callback(secret, "help", "0"),
                style=ButtonStyle.PRIMARY,
            )
        )

    return row


def start_keyboard(
    secret: str,
    bot_username: str | None,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                "Help Menu",
                callback_data=encode_callback(secret, "help", "0"),
                style=ButtonStyle.PRIMARY,
            ),
            InlineKeyboardButton(
                "Quick Setup",
                callback_data=encode_callback(secret, "page", "setup"),
                style=ButtonStyle.SUCCESS,
            ),
        ],
        [
            InlineKeyboardButton(
                "Commands & Prefixes",
                callback_data=encode_callback(secret, "page", "prefixes"),
            ),
            InlineKeyboardButton(
                "About ROSE X",
                callback_data=encode_callback(secret, "page", "about"),
            ),
        ],
    ]

    if bot_username:
        rows.insert(
            0,
            [
                InlineKeyboardButton(
                    "Add ROSE X to your group",
                    url=(
                        f"https://t.me/{bot_username}"
                        "?startgroup=true&admin=delete_messages+restrict_members"
                        "+invite_users+pin_messages+promote_members+change_info"
                    ),
                    style=ButtonStyle.PRIMARY,
                )
            ],
        )

    return InlineKeyboardMarkup(rows)


def help_home_keyboard(
    secret: str,
    modules: Sequence[HelpModule],
    page: int,
    total_pages: int,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    rows.append(separator("Available modules"))
    rows.extend(grid(secret, modules))

    pagination = pagination_row(secret, "help", (), page, total_pages)
    if pagination:
        rows.append(pagination)

    rows.append(
        [
            InlineKeyboardButton(
                "Planned modules",
                callback_data=encode_callback(secret, "soonlist", "0"),
            ),
            InlineKeyboardButton(
                "Docs website",
                url="https://missrose.org/docs/",
            ),
        ]
    )
    rows.append(
        [
            InlineKeyboardButton(
                "‹ Back to start",
                callback_data=encode_callback(secret, "page", "start"),
            )
        ]
    )

    return InlineKeyboardMarkup(rows)


def planned_keyboard(
    secret: str,
    modules: Sequence[HelpModule],
    page: int,
    total_pages: int,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    rows.append(separator("Planned for a later release"))
    rows.extend(grid(secret, modules))

    pagination = pagination_row(secret, "soonlist", (), page, total_pages)
    if pagination:
        rows.append(pagination)

    rows.append(
        navigation_row(
            secret,
            back_action="help",
            back_arguments=("0",),
        )
    )

    return InlineKeyboardMarkup(rows)


def module_keyboard(
    secret: str,
    module: HelpModule,
    page: int,
    total_pages: int,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []

    pagination = pagination_row(
        secret,
        "mod",
        (module.key,),
        page,
        total_pages,
    )
    if pagination:
        rows.append(pagination)

    if module.examples:
        rows.append(
            [
                InlineKeyboardButton(
                    "Show examples",
                    callback_data=encode_callback(
                        secret,
                        "ex",
                        module.key,
                        "0",
                    ),
                    style=ButtonStyle.SUCCESS,
                )
            ]
        )

    if module.source:
        rows.append(
            [
                InlineKeyboardButton(
                    "Official documentation",
                    url=module.source,
                )
            ]
        )

    rows.append(
        navigation_row(
            secret,
            back_action="help",
            back_arguments=("0",),
        )
    )

    return InlineKeyboardMarkup(rows)


def example_keyboard(
    secret: str,
    module: HelpModule,
    index: int,
    total: int,
    command_text: str,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []

    pagination = pagination_row(
        secret,
        "ex",
        (module.key,),
        index,
        total,
    )
    if pagination:
        rows.append(pagination)

    copyable = command_text.strip()
    if 1 <= len(copyable) <= 256:
        rows.append(
            [
                InlineKeyboardButton(
                    "Copy this command",
                    copy_text=copyable,
                    style=ButtonStyle.SUCCESS,
                )
            ]
        )

    rows.append(
        navigation_row(
            secret,
            back_action="mod",
            back_arguments=(module.key, "0"),
        )
    )

    return InlineKeyboardMarkup(rows)


def page_keyboard(secret: str, page_key: str) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []

    if page_key != "start":
        rows.append(
            navigation_row(
                secret,
                back_action="page",
                back_arguments=("start",),
            )
        )
    else:
        rows.append(
            [
                InlineKeyboardButton(
                    "Help Menu",
                    callback_data=encode_callback(secret, "help", "0"),
                    style=ButtonStyle.PRIMARY,
                )
            ]
        )

    return InlineKeyboardMarkup(rows)


def chunk_modules(
    modules: Sequence[HelpModule],
    per_page: int = MODULES_PER_PAGE,
) -> tuple[tuple[HelpModule, ...], ...]:
    if not modules:
        return ((),)

    return tuple(
        tuple(modules[index:index + per_page])
        for index in range(0, len(modules), per_page)
    )


def is_markup_equal(
    first: Any,
    second: Any,
) -> bool:
    """Compare two keyboards so Telegram is never asked for a no-op edit."""
    def shape(markup: Any) -> list[list[tuple[Any, ...]]]:
        if markup is None:
            return []
        return [
            [
                (
                    button.text,
                    getattr(button, "callback_data", None),
                    getattr(button, "url", None),
                )
                for button in row
            ]
            for row in markup.inline_keyboard
        ]

    return shape(first) == shape(second)
