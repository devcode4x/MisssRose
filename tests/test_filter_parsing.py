from rosex.modules.filters import _parse_trigger, _split_quoted


def test_plain_trigger_is_word_mode() -> None:
    assert _parse_trigger("hello") == ("word", "hello")


def test_prefix_trigger() -> None:
    assert _parse_trigger("prefix:/cmd") == ("prefix", "/cmd")


def test_exact_trigger() -> None:
    assert _parse_trigger("exact:hi") == ("exact", "hi")


def test_split_quoted_trigger() -> None:
    assert _split_quoted('"hi there" Hello back') == (
        "hi there",
        "Hello back",
    )


def test_split_quoted_returns_none_without_quote() -> None:
    assert _split_quoted("hello reply") is None
