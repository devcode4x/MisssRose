from __future__ import annotations

import re
from datetime import timedelta

_DURATION_PATTERN = re.compile(r"^(?P<amount>[1-9][0-9]*)(?P<unit>[smhdw])$", re.I)
_MULTIPLIERS = {
    "s": timedelta(seconds=1),
    "m": timedelta(minutes=1),
    "h": timedelta(hours=1),
    "d": timedelta(days=1),
    "w": timedelta(weeks=1),
}
_MAXIMUM_DURATION = timedelta(days=365)


class DurationError(ValueError):
    pass


def parse_duration(
    value: str,
    *,
    minimum: timedelta = timedelta(seconds=1),
    maximum: timedelta = _MAXIMUM_DURATION,
) -> timedelta:
    match = _DURATION_PATTERN.fullmatch(value.strip())

    if match is None:
        raise DurationError(
            "Use a duration such as 10s, 30m, 2h, 3d or 1w."
        )

    amount = int(match.group("amount"))
    unit = match.group("unit").lower()
    duration = _MULTIPLIERS[unit] * amount

    if duration < minimum:
        raise DurationError(
            f"The minimum duration is {_format_duration(minimum)}."
        )

    if duration > maximum:
        raise DurationError(
            f"The maximum duration is {_format_duration(maximum)}."
        )

    return duration


def _format_duration(value: timedelta) -> str:
    seconds = int(value.total_seconds())

    if seconds % 604800 == 0:
        return f"{seconds // 604800}w"
    if seconds % 86400 == 0:
        return f"{seconds // 86400}d"
    if seconds % 3600 == 0:
        return f"{seconds // 3600}h"
    if seconds % 60 == 0:
        return f"{seconds // 60}m"
    return f"{seconds}s"
