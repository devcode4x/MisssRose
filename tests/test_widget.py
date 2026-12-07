import zlib

import pytest

from rosex.ui.widget import (
    MAX_COMPRESSED_BYTES,
    MAX_RAW_BYTES,
    WidgetTooLargeError,
    build_status_widget,
    validate_widget,
)


def test_status_widget_fits_telegram_limits() -> None:
    html = build_status_widget(13, 68, 3)
    raw = html.encode("utf-8")

    assert 1 <= len(raw) <= MAX_RAW_BYTES
    assert len(zlib.compress(raw, 9)) <= MAX_COMPRESSED_BYTES


def test_status_widget_substitutes_values() -> None:
    html = build_status_widget(13, 68, 3)

    assert "__MODULES__" not in html
    assert ">13<" in html
    assert ">68<" in html


def test_empty_widget_is_rejected() -> None:
    with pytest.raises(WidgetTooLargeError):
        validate_widget("")


def test_oversized_widget_is_rejected() -> None:
    with pytest.raises(WidgetTooLargeError):
        validate_widget("<p>" + ("a" * (MAX_RAW_BYTES + 1)) + "</p>")
