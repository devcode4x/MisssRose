from __future__ import annotations

from dataclasses import dataclass

from rosex.telegram.durations import DurationError, parse_duration

VALID_ACTIONS = {
    "nothing",
    "warn",
    "kick",
    "ban",
    "tban",
    "mute",
    "tmute",
}

SILENT_ACTIONS = {
    "swarn": "warn",
    "skick": "kick",
    "sban": "ban",
    "stban": "tban",
    "smute": "mute",
    "stmute": "tmute",
}


@dataclass(frozen=True, slots=True)
class ParsedMode:
    mode: str
    seconds: int | None = None
    silent: bool = False


def parse_mode_tokens(tokens: tuple[str, ...]) -> ParsedMode:
    if not tokens:
        return ParsedMode("nothing")

    raw = tokens[0].casefold()
    silent = False

    if raw in SILENT_ACTIONS:
        raw = SILENT_ACTIONS[raw]
        silent = True

    if raw not in VALID_ACTIONS:
        raise ValueError(
            "Use one of: nothing, warn, kick, ban, tban TIME, mute, tmute TIME."
        )

    seconds: int | None = None

    if raw in {"tban", "tmute"}:
        if len(tokens) < 2:
            raise ValueError(f"Provide a duration for {raw}, for example: {raw} 10m.")
        try:
            seconds = int(parse_duration(tokens[1]).total_seconds())
        except DurationError as error:
            raise ValueError(str(error)) from error

    return ParsedMode(raw, seconds, silent)


def split_custom_mode(text: str) -> tuple[str, ParsedMode | None]:
    """Extract a trailing {mode} block from saved moderation text."""
    stripped = text.strip()

    if not stripped.endswith("}") or "{" not in stripped:
        return stripped, None

    start = stripped.rfind("{")
    raw_mode = stripped[start + 1:-1].strip()

    if not raw_mode:
        return stripped, None

    try:
        mode = parse_mode_tokens(tuple(raw_mode.split()))
    except ValueError:
        return stripped, None

    return stripped[:start].strip(), mode
