from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from typing import Any

from vekgram.enums import ButtonStyle
from vekgram.types import InlineKeyboardButton, InlineKeyboardMarkup

RANDOM_SEPARATOR = "%%%"

# [label](buttonurl://target) optionally followed by :same
_BUTTON_PATTERN = re.compile(
    r"\[([^\]]+)\]\(buttonurl://([^)]+?)(:same)?\)",
    re.IGNORECASE,
)

_FLAG_FILLINGS = {
    "preview",
    "nonotif",
    "protect",
    "mediaspoiler",
    "admin",
    "user",
    "allow_bot",
    "replytag",
    "private",
    "noprivate",
}


@dataclass(slots=True)
class RenderFlags:
    preview: bool = False
    nonotif: bool = False
    protect: bool = False
    mediaspoiler: bool = False
    admin_only: bool = False
    user_only: bool = False
    allow_bot: bool = False
    replytag: bool = False
    private: bool = False
    noprivate: bool = False


@dataclass(slots=True)
class ParsedButton:
    label: str
    target: str
    same_row: bool

    @property
    def is_note_link(self) -> bool:
        return self.target.startswith("#")

    @property
    def note_name(self) -> str:
        return self.target.removeprefix("#").strip().casefold()


@dataclass(slots=True)
class RenderedContent:
    text: str
    buttons: list[ParsedButton] = field(default_factory=list)
    flags: RenderFlags = field(default_factory=RenderFlags)


def _escape_target(target: str) -> str:
    target = target.strip()
    if target.startswith("#"):
        return target
    if re.match(r"^https?://", target, re.IGNORECASE):
        return target
    if target.startswith("tg://"):
        return target
    return f"https://{target}"


def extract_flags(text: str) -> tuple[str, RenderFlags]:
    flags = RenderFlags()

    def replace(match: re.Match[str]) -> str:
        name = match.group(1).strip().casefold()
        if name == "preview":
            flags.preview = True
        elif name == "nonotif":
            flags.nonotif = True
        elif name == "protect":
            flags.protect = True
        elif name == "mediaspoiler":
            flags.mediaspoiler = True
        elif name == "admin":
            flags.admin_only = True
        elif name == "user":
            flags.user_only = True
        elif name == "allow_bot":
            flags.allow_bot = True
        elif name == "replytag":
            flags.replytag = True
        elif name == "private":
            flags.private = True
        elif name == "noprivate":
            flags.noprivate = True
        return ""

    pattern = re.compile(
        r"\{(" + "|".join(sorted(_FLAG_FILLINGS)) + r")\}",
        re.IGNORECASE,
    )
    cleaned = pattern.sub(replace, text)
    return cleaned, flags


def apply_user_fillings(
    text: str,
    *,
    user: Any,
    chat_title: str,
) -> str:
    first = getattr(user, "first_name", "") or ""
    last = getattr(user, "last_name", "") or ""
    username = getattr(user, "username", None)
    user_id = getattr(user, "id", "")

    mention = f"[{first or 'user'}](tg://user?id={user_id})"
    username_value = f"@{username}" if username else mention

    replacements = {
        "{first}": first or "user",
        "{last}": last,
        "{fullname}": f"{first} {last}".strip() or "user",
        "{username}": username_value,
        "{mention}": mention,
        "{id}": str(user_id),
        "{chatname}": chat_title,
    }

    for token, value in replacements.items():
        text = text.replace(token, value)

    return text


def choose_random_variant(text: str) -> str:
    if RANDOM_SEPARATOR not in text:
        return text

    variants = [
        variant.strip()
        for variant in text.split(RANDOM_SEPARATOR)
        if variant.strip()
    ]

    if not variants:
        return ""

    return random.choice(variants)


def parse_buttons(text: str) -> tuple[str, list[ParsedButton]]:
    buttons: list[ParsedButton] = []

    def replace(match: re.Match[str]) -> str:
        label = match.group(1).strip()
        target = _escape_target(match.group(2))
        same_row = bool(match.group(3))
        buttons.append(ParsedButton(label, target, same_row))
        return ""

    cleaned = _BUTTON_PATTERN.sub(replace, text).strip()
    return cleaned, buttons


def build_keyboard(
    buttons: list[ParsedButton],
    secret: str,
    *,
    note_callback: str = "note",
) -> InlineKeyboardMarkup | None:
    if not buttons:
        return None

    from rosex.telegram.callbacks import encode_callback

    rows: list[list[InlineKeyboardButton]] = []

    for button in buttons:
        if button.is_note_link:
            keyboard_button = InlineKeyboardButton(
                button.label,
                callback_data=encode_callback(
                    secret,
                    note_callback,
                    button.note_name[:40],
                ),
                style=ButtonStyle.PRIMARY,
            )
        else:
            keyboard_button = InlineKeyboardButton(
                button.label,
                url=button.target,
            )

        if button.same_row and rows:
            rows[-1].append(keyboard_button)
        else:
            rows.append([keyboard_button])

    return InlineKeyboardMarkup(rows)


def render(
    raw_text: str,
    *,
    user: Any,
    chat_title: str,
) -> RenderedContent:
    """Render saved content into final text, buttons and flags."""
    variant = choose_random_variant(raw_text)
    with_user = apply_user_fillings(
        variant,
        user=user,
        chat_title=chat_title,
    )
    without_flags, flags = extract_flags(with_user)
    text, buttons = parse_buttons(without_flags)

    return RenderedContent(text=text, buttons=buttons, flags=flags)
