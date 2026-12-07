from datetime import timedelta

import pytest

from rosex.telegram.durations import DurationError, parse_duration


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("30m", timedelta(minutes=30)),
        ("2h", timedelta(hours=2)),
        ("3d", timedelta(days=3)),
        ("1w", timedelta(weeks=1)),
        ("2H", timedelta(hours=2)),
    ],
)
def test_parses_supported_durations(
    value: str,
    expected: timedelta,
) -> None:
    assert parse_duration(value) == expected


@pytest.mark.parametrize(
    "value",
    ["", "0m", "-1h", "2y", "hour", "1.5h", "366d"],
)
def test_rejects_invalid_durations(value: str) -> None:
    with pytest.raises(DurationError):
        parse_duration(value)
