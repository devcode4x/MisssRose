import pytest

from rosex.services.action_modes import parse_mode_tokens, split_custom_mode


def test_default_mode_is_nothing() -> None:
    mode = parse_mode_tokens(())
    assert mode.mode == "nothing"
    assert mode.seconds is None
    assert mode.silent is False


def test_tmute_mode() -> None:
    mode = parse_mode_tokens(("tmute", "10m"))
    assert mode.mode == "tmute"
    assert mode.seconds == 600


def test_silent_kick_mode() -> None:
    mode = parse_mode_tokens(("skick",))
    assert mode.mode == "kick"
    assert mode.silent is True


def test_rejects_unknown_mode() -> None:
    with pytest.raises(ValueError):
        parse_mode_tokens(("explode",))


def test_split_custom_mode() -> None:
    reason, mode = split_custom_mode("No spam here {tban 1w}")

    assert reason == "No spam here"
    assert mode is not None
    assert mode.mode == "tban"
    assert mode.seconds == 604800
