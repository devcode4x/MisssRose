from dataclasses import dataclass

from rosex.services.blocklist_matching import entry_matches, text_matches


@dataclass
class Entry:
    trigger: str
    match_mode: str = "word"
    entry_type: str = "text"


@dataclass
class Message:
    text: str | None = None
    caption: str | None = None
    document: object | None = None
    sticker: object | None = None
    forward_origin: object | None = None
    via_bot: object | None = None
    from_user: object | None = None


@dataclass
class Document:
    file_name: str


def test_full_word_match() -> None:
    assert text_matches("hi", "word", "hi there")
    assert not text_matches("hi", "word", "this is not matched")


def test_accent_normalisation() -> None:
    assert text_matches("hi there", "word", "hî   thérê")


def test_prefix_match() -> None:
    assert text_matches("earn", "prefix", "earn money now")
    assert not text_matches("earn", "prefix", "please earn money")


def test_exact_match() -> None:
    assert text_matches("hi", "exact", " HI ")
    assert not text_matches("hi", "exact", "hi there")


async def test_wildcard_file_match() -> None:
    assert await entry_matches(
        None,
        Entry("file:*.pdf", "wildcard", "file"),
        Message(document=Document("rules.pdf")),
    )
