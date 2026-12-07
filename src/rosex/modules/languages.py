from __future__ import annotations

from typing import Any

from rosex.telegram.registry import AdminRight, CommandRegistry
from rosex.ui import keyboards, pages

_SOURCE = "https://missrose.org/docs/basics/languages"

LANGUAGES: dict[str, str] = {
    "EN-GB": "British English",
    "AR": "العربية",
    "AZ": "Azərbaycan",
    "BE": "Беларуская",
    "BG": "Български",
    "CKB": "کوردیی ناوەندی",
    "DE": "Deutsch",
    "EN-PT": "Pirate English",
    "ES": "Español",
    "ES-AR": "Español (Argentina)",
    "FA": "فارسی",
    "FIL": "Filipino",
    "FR": "Français",
    "HE": "עברית",
    "ID": "Indonesia",
    "IT": "Italiano",
    "ML-IN": "മലയാളം",
    "MS": "Melayu",
    "NL": "Nederlands",
    "PL": "Polski",
    "PT": "Português",
    "PT-BR": "Português (Brasil)",
    "RU": "Русский",
    "SH": "Srpskohrvatski",
    "TA": "தமிழ்",
    "TR": "Türkçe",
    "UK": "Українська",
    "UZ": "Oʻzbek",
    "VI": "Tiếng Việt",
    "ZH-CN": "中文 (简体)",
    "ZH-TW": "繁體中文",
}

DEFAULT_LANGUAGE = "EN-GB"


def callback_secret(settings: Any) -> str:
    """The HMAC secret used for every callback in ROSE X."""

    return (
        getattr(settings, "callback_secret", None)
        or settings.telegram_bot_token
    )


def normalise_code(value: str) -> str | None:
    """Accept `en`, `en-gb`, `EN_GB` and similar spellings."""

    candidate = value.strip().replace("_", "-").upper()

    if not candidate:
        return None

    if candidate in LANGUAGES:
        return candidate

    if candidate == "EN":
        return "EN-GB"

    for code in LANGUAGES:
        if code.split("-")[0] == candidate:
            return code

    for code, label in LANGUAGES.items():
        if label.casefold() == value.strip().casefold():
            return code

    return None


def register_language_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "lang",
        aliases=("language", "languages", "setlang"),
        disableable=True,
        supports_connection=True,
        summary="Show or change the language ROSE X uses in this chat.",
        source=_SOURCE,
    )
    async def language_command(context: Any) -> None:
        settings_row = await context.chat_settings()
        current = getattr(settings_row, "language_code", DEFAULT_LANGUAGE)
        current = current or DEFAULT_LANGUAGE
        secret = callback_secret(context.settings)
        argument = context.parsed.arguments.strip()

        chat_type = str(getattr(context.message_chat, "type", "")).lower()
        in_private = "private" in chat_type

        if argument:
            code = normalise_code(argument)

            if code is None:
                supported = ", ".join(f"`{item}`" for item in LANGUAGES)
                await context.reply(
                    "**Unknown language**\n"
                    "\n"
                    f"I do not recognise `{argument}`.\n"
                    "\n"
                    f"Supported codes: {supported}\n"
                    "\n"
                    "Example: `/setlang EN-GB`"
                )
                return

            if not in_private:
                from rosex.telegram.permissions import (
                    member_has_right,
                )

                member = await context.client.get_chat_member(
                    context.chat_id,
                    context.actor.id,
                )

                if not member_has_right(member, AdminRight.CHANGE_INFO):
                    await context.reply(
                        "You need the Telegram **Change Group Info** "
                        "permission to change my language in this chat."
                    )
                    return

            settings_row.language_code = code
            await context.session.commit()

            await context.reply(
                pages.language_updated_text(
                    code,
                    LANGUAGES[code],
                    getattr(context.message_chat, "title", None),
                    getattr(context.actor, "first_name", None),
                )
            )
            return

        can_change = in_private

        if not can_change and context.actor is not None:
            from rosex.telegram.permissions import member_has_right

            member = await context.client.get_chat_member(
                context.chat_id,
                context.actor.id,
            )
            can_change = member_has_right(member, AdminRight.CHANGE_INFO)

        await context.reply(
            pages.language_text(
                current,
                LANGUAGES.get(current, current),
                len(LANGUAGES),
                chat_title=getattr(context.message_chat, "title", None),
                can_change=can_change,
            ),
            reply_markup=keyboards.language_keyboard(
                secret,
                LANGUAGES,
                current,
                show_back=False,
            ),
        )
        
