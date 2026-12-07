from rosex.telegram.parser import parse_command

PREFIXES = ("/", "!", ".")


def test_parses_slash_command() -> None:
    result = parse_command(
        "/ban @spammer repeated spam",
        PREFIXES,
        "RoseXBot",
    )

    assert result is not None
    assert result.prefix == "/"
    assert result.name == "ban"
    assert result.arguments == "@spammer repeated spam"


def test_parses_exclamation_command() -> None:
    result = parse_command(
        "!rules",
        PREFIXES,
        "RoseXBot",
    )

    assert result is not None
    assert result.prefix == "!"
    assert result.name == "rules"


def test_parses_dot_command() -> None:
    result = parse_command(
        ".tmute 123456 2h flooding",
        PREFIXES,
        "RoseXBot",
    )

    assert result is not None
    assert result.prefix == "."
    assert result.name == "tmute"
    assert result.tokens == ("123456", "2h", "flooding")


def test_accepts_matching_bot_username() -> None:
    result = parse_command(
        "/rules@RoseXBot",
        PREFIXES,
        "rosexbot",
    )

    assert result is not None
    assert result.name == "rules"
    assert result.addressed_username == "rosexbot"


def test_rejects_other_bot_username() -> None:
    result = parse_command(
        "/rules@AnotherBot",
        PREFIXES,
        "RoseXBot",
    )

    assert result is None


def test_uses_longest_prefix_first() -> None:
    result = parse_command(
        "!!rules",
        ("!", "!!"),
        "RoseXBot",
    )

    assert result is not None
    assert result.prefix == "!!"


def test_rejects_plain_text() -> None:
    assert parse_command(
        "ban @user",
        PREFIXES,
        "RoseXBot",
    ) is None
