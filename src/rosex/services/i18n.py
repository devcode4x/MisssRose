from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select

from rosex.models_production import TranslationCache


NATIVE_LANGUAGES = frozenset({"EN-GB", "EN-PT"})

LANGUAGE_TO_TRANSLATE_CODE: dict[str, str] = {
    "AR": "ar",
    "AZ": "az",
    "BE": "be",
    "BG": "bg",
    "CKB": "ku",
    "DE": "de",
    "EN-GB": "en",
    "EN-PT": "en",
    "ES": "es",
    "ES-AR": "es",
    "FA": "fa",
    "FIL": "fil",
    "FR": "fr",
    "HE": "he",
    "ID": "id",
    "IT": "it",
    "ML-IN": "ml",
    "MS": "ms",
    "NL": "nl",
    "PL": "pl",
    "PT": "pt",
    "PT-BR": "pt",
    "RU": "ru",
    "SH": "sr",
    "TA": "ta",
    "TR": "tr",
    "UK": "uk",
    "UZ": "uz",
    "VI": "vi",
    "ZH-CN": "zh",
    "ZH-TW": "zh",
}

_PROTECTED_RE = re.compile(
    r"```[\s\S]*?```"
    r"|`[^`\n]+`"
    r"|https?://\S+"
    r"|t\.me/\S+"
    r"|@\w{3,32}"
    r"|(?<!\w)[/!.][A-Za-z][A-Za-z0-9_]*(?:@[A-Za-z0-9_]{5,32})?"
    r"|-100\d{8,20}"
    r"|(?<!\w)\d{5,20}(?!\w)"
)


@dataclass(frozen=True, slots=True)
class ProtectedText:
    text: str
    values: dict[str, str]


def source_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def protect_text(text: str) -> ProtectedText:
    values: dict[str, str] = {}

    def replace(match: re.Match[str]) -> str:
        token = f"__ROSEX_TOKEN_{len(values)}__"
        values[token] = match.group(0)
        return token

    return ProtectedText(_PROTECTED_RE.sub(replace, text), values)


def restore_text(text: str, values: dict[str, str]) -> str:
    restored = text

    for token, value in values.items():
        restored = restored.replace(token, value)

    return restored


async def resolve_language(context: Any) -> str:
    try:
        settings_row = await context.chat_settings()
    except Exception:
        return "EN-GB"

    return getattr(settings_row, "language_code", "EN-GB") or "EN-GB"


def should_translate(text: str, language: str) -> bool:
    if not text.strip():
        return False

    if language in NATIVE_LANGUAGES:
        return False

    return language in LANGUAGE_TO_TRANSLATE_CODE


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
    await session.flush()


async def _translate(client: Any, text: str, target: str) -> str | None:
    method = getattr(client, "translate_text", None)

    if method is None:
        return None

    try:
        result = await method(text=text, to_lang=target)
    except TypeError:
        try:
            result = await method(text, target)
        except Exception:
            return None
    except Exception:
        return None

    if isinstance(result, str):
        candidate = result.strip()
        return candidate or None

    if isinstance(result, (list, tuple)):
        if not result:
            return None

        first = result[0]

        if isinstance(first, str):
            candidate = first.strip()
            return candidate or None

        candidate = getattr(first, "text", None)

        if isinstance(candidate, str):
            candidate = candidate.strip()
            return candidate or None

        return None

    candidate = getattr(result, "text", None)

    if isinstance(candidate, str):
        candidate = candidate.strip()
        return candidate or None

    return None


async def translate_text_for_language(
    *,
    client: Any,
    session: Any,
    language: str,
    text: str,
) -> str:
    if not should_translate(text, language):
        return text

    digest = source_hash(text)

    try:
        cached = await _cached(session, language, digest)
    except Exception:
        cached = None

    if cached:
        return cached

    protected = protect_text(text)
    target = LANGUAGE_TO_TRANSLATE_CODE[language]
    translated = await _translate(client, protected.text, target)

    if not translated:
        return text

    restored = restore_text(translated, protected.values)

    if not restored or restored == text:
        return text

    try:
        await _store(session, language, digest, text, restored)
    except Exception:
        return restored

    return restored


async def translate_outgoing_text(context: Any, text: str) -> str:
    language = await resolve_language(context)

    return await translate_text_for_language(
        client=context.client,
        session=context.session,
        language=language,
        text=text,
)
