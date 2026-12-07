from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ParsedCommand:
    prefix: str
    name: str
    arguments: str
    addressed_username: str | None

    @property
    def tokens(self) -> tuple[str, ...]:
        if not self.arguments:
            return ()
        return tuple(self.arguments.split())


def parse_command(
    text: str | None,
    prefixes: tuple[str, ...],
    bot_username: str | None,
) -> ParsedCommand | None:
    if not text:
        return None

    prefix = next(
        (
            candidate
            for candidate in sorted(prefixes, key=len, reverse=True)
            if text.startswith(candidate)
        ),
        None,
    )

    if prefix is None:
        return None

    body = text[len(prefix):].lstrip()
    if not body:
        return None

    command_token, separator, arguments = body.partition(" ")
    command_token = command_token.strip()

    if not command_token:
        return None

    raw_name, username_separator, addressed_username = command_token.partition("@")
    name = raw_name.casefold()

    if not name or not all(character.isalnum() or character == "_" for character in name):
        return None

    addressed = addressed_username.casefold() if username_separator else None

    if addressed:
        if not bot_username:
            return None
        if addressed != bot_username.removeprefix("@").casefold():
            return None

    return ParsedCommand(
        prefix=prefix,
        name=name,
        arguments=arguments.strip() if separator else "",
        addressed_username=addressed,
    )
