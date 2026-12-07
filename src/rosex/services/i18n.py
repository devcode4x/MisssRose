from __future__ import annotations

import hashlib
from typing import Any

from sqlalchemy import select

from rosex.models_production import TranslationCache

# Screens that are always rendered in their authored language, because their
# buttons, callbacks and command syntax must stay stable.
MENU_COMMANDS = frozenset({"start", "help", "commands", "menu", "widget"})

# Languages that need no translation at all.
NATIVE_LANGUAGES = frozenset({"EN-GB", "EN-PT"})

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


async def resolve_language(context: Any) -> str:
    """The language configured for the chat the command targets."""

    try:
        settings_row = await context.chat_settings()
    except Exception:
        return "EN-GB"

    return getattr(settings_row, "language_code", "EN-GB") or "EN-GB"


def should_translate(context: Any, text: str, language: str) -> bool:
    """Translate normal replies, in groups and in private chats alike."""

    if not text.strip():
        return False

    if language in NATIVE_LANGUAGES:
        return False

    if language not in LANGUAGE_TO_TRANSLATE_CODE:
        return False

    command_name = getattr(getattr(context, "spec", None), "name", "")

    if command_name in MENU_COMMANDS:
        return False

    return True


async def _cached(session: Any, language: str, digest: str) -> str | None:
    result = await session.execute(
        select(TranslationCache.translated_text).where(
            TranslationCache.language_code == language,
            TranslationCache.source_hash == digest,
        )
    )
    return result.scalar_one_or_none()


async def _store(
    session: Any,
    language: str,
    digest: str,
    source: str,
    translated: str,
) -> None:
    session.add(
        TranslationCache(
            language_code=language,
            source_hash=digest,
            source_text=source,
            translated_text=translated,
        )
    )
    await session.commit()


async def _translate(client: Any, text: str, target: str) -> str | None:
    """Use the client's translation method when the build provides one."""

    for name in ("translate_text", "translate_message_text"):
        method = getattr(client, name, None)

        if method is None:
            continue

        try:
            result = await method(text=text, to_language_code=target)
        except TypeError:
            try:
                result = await method(text, target)
            except Exception:
                continue
        except Exception:
            continue

        if isinstance(result, str) and result.strip():
            return result

        candidate = getattr(result, "text", None)

        if isinstance(candidate, str) and candidate.strip():
            return candidate

    return None


async def translate_outgoing_text(context: Any, text: str) -> str:
    """Return `text` in the chat's configured language, or unchanged."""

    language = await resolve_language(context)

    if not should_translate(context, text, language):
        return text

    target = LANGUAGE_TO_TRANSLATE_CODE[language]
    digest = source_hash(text)

    try:
        cached = await _cached(context.session, language, digest)
    except Exception:
        cached = None

    if cached:
        return cached

    translated = await _translate(context.client, text, target)

    if not translated or translated == text:
        return text

    try:
        await _store(context.session, language, digest, text, translated)
    except Exception:
        pass

    return translated
        
