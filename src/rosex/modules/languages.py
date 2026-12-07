from __future__ import annotations

from typing import Any

from vekgram.enums import ButtonStyle
from vekgram.types import InlineKeyboardButton, InlineKeyboardMarkup

from rosex.telegram.callbacks import encode_callback
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/basics/languages"

LANGUAGES: dict[str, str] = {
    "AR": "العربية",
    "AZ": "azərbaycan",
    "BE": "беларуская",
    "BG": "български",
    "CKB": "کوردیی ناوەندی",
    "DE": "Deutsch",
    "EN-GB": "British English",
    "EN-PT": "Pirate",
    "ES": "español",
    "ES-AR": "español",
    "FA": "فارسی",
    "FIL": "Filipino",
    "FR": "français",
    "HE": "עברית",
    "ID": "Indonesia",
    "IT": "italiano",
    "ML-IN": "മലയാളം",
    "MS": "Melayu",
    "NL": "Nederlands",
    "PL": "polski",
    "PT": "português",
    "PT-BR": "português",
    "RU": "русский",
    "SH": "srpskohrvatski",
    "TA": "தமிழ்",
    "TR": "Türkçe",
    "UK": "українська",
    "UZ": "o‘zbek",
    "VI": "Tiếng Việt",
    "ZH-CN": "中文",
    "ZH-TW": "繁體中文",
}


def language_keyboard(secret: str) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    items = list(LANGUAGES.items())

    for index in range(0, len(items), 3):
        rows.append(
            [
                InlineKeyboardButton(
                    code,
                    callback_data=encode_callback(secret, "lang", code),
                    style=ButtonStyle.PRIMARY if code == "EN-GB" else ButtonStyle.DEFAULT,
                )
                for code, _ in items[index:index + 3]
            ]
        )

    return InlineKeyboardMarkup(rows)


def register_language_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "setlang",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Open language selector or set a language code.",
        source=_SOURCE,
    )
    async def set_language(context: Any) -> None:
        code = context.parsed.arguments.strip().upper()

        settings = await context.chat_settings()

        if not code:
            await context.reply(
                "Choose the group language.\n"
                "The /start and /help menus remain in English for accuracy.",
                reply_markup=language_keyboard(context.settings.telegram_bot_token),
            )
            return

        if code not in LANGUAGES:
            await context.reply(
                "Unknown language code. Use /setlang to open the selector."
            )
            return

        settings.language_code = code
        await context.reply(f"Language set to {code} ({LANGUAGES[code]}).")
