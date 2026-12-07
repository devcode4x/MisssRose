from rosex.services.matching import (
    matches_exact,
    matches_prefix,
    matches_word,
    normalise,
    word_set,
)


def test_normalise_strips_accents_and_case() -> None:
    assert normalise("HÎ Thérè") == "hi there"


def test_word_match_requires_full_word() -> None:
    assert matches_word("hi", "hi, how are you")
    assert not matches_word("hi", "this is a test")


def test_word_match_handles_phrases() -> None:
    assert matches_word("hi there", "well hi   there friend")
    assert not matches_word("hi there", "hi friend there")


def test_accented_message_still_matches() -> None:
    assert matches_word("hi there", "hî thérê everyone")


def test_prefix_match() -> None:
    assert matches_prefix("/command", "/command do something")
    assert not matches_prefix("/command", "please /command")


def test_exact_match() -> None:
    assert matches_exact("hi", "  HI ")
    assert not matches_exact("hi", "hi there")


def test_word_set_splits_on_punctuation() -> None:
    assert word_set("hi, there! friend") == {"hi", "there", "friend"}
