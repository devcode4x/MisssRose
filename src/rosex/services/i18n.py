from __future__ import annotations

import hashlib
from typing import Any

from rosex.models_production import TranslationCache

HELP_COMMANDS = frozenset({"start", "help", "commands", "menu", "widget"})

LANGUAGE_TO_TRANSLATE_CODE: dict[str, str] = {
    "AR": "ar", "AZ": "az", "BE": "be", "BG": "bg", "CKB": "ku",
    "DE": "de", "EN-GB": "en", "EN-PT": "en", "ES": "es", "ES-AR": "es",
    "FA": "fa", "FIL": "fil", "FR": "fr", "HE": "he", "ID": "id",
    "IT": "it", "ML-IN": "ml", "MS": "ms", "NL": "nl", "PL": "pl",
    "PT": "pt", "PT-BR": "pt", "RU": "ru", "SH": "sr", "TA": "ta",
    "TR": "tr", "UK": "uk", "UZ": "uz", "VI": "vi", "ZH-CN": "zh",
    "ZH-TW": "zh",
}


def source_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def should_translate(context: Any, text: str) -> bool:
    if not text.strip():
        return False
    if getattr(getattr(context, "spec", None), "name", "") in HELP_COMMANDS:
        return False
    if getattr(context, "is_private_message", False) and getattr(
        getattr(context, "spec", None), "name", ""
    ) not in {"connection", "connect", "reconnect"}:
        return False
    return True


async def translate_outgoing_text(context: Any, text: str) -> str:
    if not should_translate(context, text):
        return text

    try:
        settings = await context.chat_settings()
        language_code = getattr(settings, "language_code", "EN-GB") or "EN-GB"
        language_code = str(language_code).upper()
        target = LANGUAGE_TO_TRANSLATE_CODE.get(language_code)
        if not target or target == "en":
            return text

        digest = source_hash(text)
        cached = await context.session.get(TranslationCache, (language_code, digest))
        if cached is not None:
            return cached.translated_text

        translated = await context.client.translate_text(text=text, to_lang=target)
        translated_text = _extract_translation_text(translated) or text
        context.session.add(
            TranslationCache(
                language_code=language_code,
                source_hash=digest,
                source_text=text,
                translated_text=translated_text,
            )
        )
        await context.session.flush()
        return translated_text
    except Exception:
        # Translation is best-effort; it must never block the original response.
        return text


def _extract_translation_text(result: Any) -> str | None:
    if isinstance(result, str):
        return result
    if isinstance(result, list) and result:
        first = result[0]
        return getattr(first, "text", None) or (str(first) if first is not None else None)
    return getattr(result, "text", None)
