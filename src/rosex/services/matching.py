from __future__ import annotations

import re
import unicodedata

_WORD_SPLIT = re.compile(r"[^0-9a-z\u00c0-\uffff]+", re.IGNORECASE)


def normalise(text: str) -> str:
    """Lower-case, strip accents and collapse whitespace."""
    decomposed = unicodedata.normalize("NFKD", text)
    without_accents = "".join(
        character
        for character in decomposed
        if not unicodedata.combining(character)
    )
    collapsed = " ".join(without_accents.split())
    return collapsed.casefold()


def word_set(text: str) -> set[str]:
    return {
        token
        for token in _WORD_SPLIT.split(normalise(text))
        if token
    }


def matches_word(trigger: str, message: str) -> bool:
    """Full-word match, as MissRose defines blocklists and filters."""
    normalised_message = normalise(message)
    normalised_trigger = normalise(trigger)

    if " " in normalised_trigger:
        pattern = re.compile(
            r"(?<!\w)" + re.escape(normalised_trigger) + r"(?!\w)"
        )
        return pattern.search(normalised_message) is not None

    return normalised_trigger in word_set(message)


def matches_prefix(trigger: str, message: str) -> bool:
    return normalise(message).startswith(normalise(trigger))


def matches_exact(trigger: str, message: str) -> bool:
    return normalise(message) == normalise(trigger)
