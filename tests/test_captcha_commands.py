from datetime import timedelta

import pytest

from rosex.telegram.durations import parse_duration


def test_duration_parser_supports_seconds() -> None:
    assert parse_duration("10s") == timedelta(seconds=10)


def test_captcha_kick_minimum_validation() -> None:
    with pytest.raises(ValueError):
        parse_duration(
            "4m",
            minimum=timedelta(minutes=5),
            maximum=timedelta(days=1),
        )


def test_captcha_kick_maximum_validation() -> None:
    with pytest.raises(ValueError):
        parse_duration(
            "2d",
            minimum=timedelta(minutes=5),
            maximum=timedelta(days=1),
        )
