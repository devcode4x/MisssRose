from dataclasses import dataclass

from rosex.services.formatting import (
    apply_user_fillings,
    choose_random_variant,
    extract_flags,
    parse_buttons,
    render,
)


@dataclass
class User:
    id: int = 1234
    first_name: str = "John"
    last_name: str = "Smith"
    username: str | None = "john"


def test_user_fillings_replace_tokens() -> None:
    result = apply_user_fillings(
        "Hi {first} {last}, id {id} in {chatname}",
        user=User(),
        chat_title="Night Owls",
    )

    assert "John Smith" in result
    assert "1234" in result
    assert "Night Owls" in result


def test_username_filling_falls_back_to_mention() -> None:
    result = apply_user_fillings(
        "{username}",
        user=User(username=None),
        chat_title="X",
    )

    assert "tg://user?id=1234" in result


def test_flags_are_extracted_and_removed() -> None:
    cleaned, flags = extract_flags("Hello {preview}{protect} world")

    assert flags.preview is True
    assert flags.protect is True
    assert "{preview}" not in cleaned
    assert "Hello" in cleaned


def test_url_button_is_parsed() -> None:
    cleaned, buttons = parse_buttons(
        "See [site](buttonurl://example.com)"
    )

    assert cleaned == "See"
    assert len(buttons) == 1
    assert buttons[0].target == "https://example.com"
    assert buttons[0].same_row is False


def test_same_row_button_flag() -> None:
    _, buttons = parse_buttons(
        "[a](buttonurl://a.com) [b](buttonurl://b.com:same)"
    )

    assert buttons[0].same_row is False
    assert buttons[1].same_row is True


def test_note_link_button_detected() -> None:
    _, buttons = parse_buttons("[open](buttonurl://#rules)")

    assert buttons[0].is_note_link is True
    assert buttons[0].note_name == "rules"


def test_random_variant_is_one_of_the_options() -> None:
    text = "one\n%%%\ntwo\n%%%\nthree"

    for _ in range(20):
        assert choose_random_variant(text) in {"one", "two", "three"}


def test_render_combines_everything() -> None:
    rendered = render(
        "Hi {first}! {nonotif}[docs](buttonurl://missrose.org)",
        user=User(),
        chat_title="Owls",
    )

    assert "Hi John!" in rendered.text
    assert rendered.flags.nonotif is True
    assert len(rendered.buttons) == 1
