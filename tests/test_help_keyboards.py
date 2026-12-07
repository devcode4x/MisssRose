from rosex.telegram.callbacks import decode_callback
from rosex.ui import keyboards
from rosex.ui.catalog import LIVE_MODULES, MODULES_BY_KEY

SECRET = "1234567890:test-token"


def flatten(markup):
    return [button for row in markup.inline_keyboard for button in row]


def test_grid_uses_three_columns() -> None:
    rows = keyboards.grid(SECRET, LIVE_MODULES[:7])

    assert [len(row) for row in rows] == [3, 3, 1]


def test_every_callback_fits_telegram_limit() -> None:
    markup = keyboards.help_home_keyboard(
        SECRET,
        LIVE_MODULES,
        0,
        1,
    )

    for button in flatten(markup):
        data = getattr(button, "callback_data", None)
        if data:
            assert len(data.encode("utf-8")) <= 64


def test_module_buttons_decode_back_to_their_module() -> None:
    markup = keyboards.help_home_keyboard(SECRET, LIVE_MODULES[:3], 0, 1)

    decoded = [
        decode_callback(SECRET, button.callback_data)
        for button in flatten(markup)
        if getattr(button, "callback_data", None)
        and button.callback_data.startswith("mod:")
    ]

    assert len(decoded) == 3
    for payload in decoded:
        assert payload.action == "mod"
        assert payload.arguments[0] in MODULES_BY_KEY


def test_pagination_hides_previous_on_first_page() -> None:
    row = keyboards.pagination_row(SECRET, "help", (), 0, 3)
    labels = [button.text for button in row]

    assert labels == ["1 / 3", "Next ›"]


def test_pagination_hides_next_on_last_page() -> None:
    row = keyboards.pagination_row(SECRET, "help", (), 2, 3)
    labels = [button.text for button in row]

    assert labels == ["‹ Previous", "3 / 3"]


def test_single_page_has_no_pagination() -> None:
    assert keyboards.pagination_row(SECRET, "help", (), 0, 1) == []


def test_module_page_has_back_and_home() -> None:
    module = MODULES_BY_KEY["warnings"]
    markup = keyboards.module_keyboard(SECRET, module, 0, 2)
    labels = [button.text for button in flatten(markup)]

    assert "‹ Back" in labels
    assert "Home" in labels
    assert "Show examples" in labels


def test_example_page_offers_a_copy_button() -> None:
    module = MODULES_BY_KEY["bans"]
    markup = keyboards.example_keyboard(
        SECRET,
        module,
        0,
        len(module.examples),
        "/dban advertising",
    )
    copy_buttons = [
        button
        for button in flatten(markup)
        if getattr(button, "copy_text", None) is not None
    ]

    assert len(copy_buttons) == 1
    assert copy_buttons[0].copy_text.text == "/dban advertising"


def test_chunking_respects_page_size() -> None:
    chunks = keyboards.chunk_modules(LIVE_MODULES, per_page=12)

    assert len(chunks) == 2
    assert len(chunks[0]) == 12
    assert len(chunks[1]) == 1
