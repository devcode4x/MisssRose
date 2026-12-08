from __future__ import annotations

from typing import Any

from vekgram.enums import ButtonStyle
from vekgram.types import DisabledButton, InlineKeyboardButton

from rosex.modules.languages import callback_secret
from rosex.telegram.callbacks import encode_callback


STYLE = ButtonStyle.DANGER


def danger_button(
    text: str,
    *,
    callback_data: str | None = None,
    url: str | None = None,
    copy_text: str | None = None,
    disabled: bool = False,
    icon_custom_emoji_id: str | None = None,
) -> InlineKeyboardButton:
    kwargs: dict[str, Any] = {
        "style": STYLE,
    }

    if callback_data is not None:
        kwargs["callback_data"] = callback_data

    if url is not None:
        kwargs["url"] = url

    if copy_text is not None:
        kwargs["copy_text"] = copy_text

    if disabled:
        kwargs["disabled"] = DisabledButton()

    if icon_custom_emoji_id is not None:
        kwargs["icon_custom_emoji_id"] = icon_custom_emoji_id

    return InlineKeyboardButton(text, **kwargs)


def signed_button(
    settings: Any,
    text: str,
    action: str,
    *arguments: object,
) -> InlineKeyboardButton:
    return danger_button(
        text,
        callback_data=encode_callback(
            callback_secret(settings),
            action,
            *(str(argument) for argument in arguments),
        ),
    )


def header_button(text: str) -> InlineKeyboardButton:
    return danger_button(text, disabled=True)


def close_button(settings: Any) -> InlineKeyboardButton:
    return signed_button(settings, "Close", "close")
