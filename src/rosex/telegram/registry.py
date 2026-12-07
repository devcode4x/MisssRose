from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from rosex.telegram.context import CommandContext

CommandHandler = Callable[["CommandContext"], Awaitable[None]]


class AdminRight(StrEnum):
    NONE = "none"
    CHANGE_INFO = "change_info"
    DELETE_MESSAGES = "delete_messages"
    RESTRICT_MEMBERS = "restrict_members"
    PROMOTE_MEMBERS = "promote_members"
    PIN_MESSAGES = "pin_messages"
    INVITE_USERS = "invite_users"
    MANAGE_TOPICS = "manage_topics"
    OWNER = "owner"


@dataclass(frozen=True, slots=True)
class CommandSpec:
    name: str
    handler: CommandHandler
    aliases: tuple[str, ...] = ()
    required_right: AdminRight = AdminRight.NONE
    group_only: bool = False
    private_only: bool = False
    disableable: bool = False
    supports_connection: bool = False
    requires_reply: bool = False
    summary: str = ""
    source: str = ""


class CommandRegistry:
    def __init__(self) -> None:
        self._commands: dict[str, CommandSpec] = {}

    def register(self, spec: CommandSpec) -> None:
        keys = (spec.name, *spec.aliases)

        for key in keys:
            normalised = key.casefold()
            if normalised in self._commands:
                raise ValueError(f"Command or alias already registered: {key}")

        for key in keys:
            self._commands[key.casefold()] = spec

    def resolve(self, name: str) -> CommandSpec | None:
        return self._commands.get(name.casefold())

    def canonical_commands(self) -> tuple[CommandSpec, ...]:
        unique = {spec.name: spec for spec in self._commands.values()}
        return tuple(unique[name] for name in sorted(unique))

    def disableable_commands(self) -> tuple[str, ...]:
        return tuple(
            spec.name
            for spec in self.canonical_commands()
            if spec.disableable
        )

    def command(
        self,
        name: str,
        *,
        aliases: tuple[str, ...] = (),
        required_right: AdminRight = AdminRight.NONE,
        group_only: bool = False,
        private_only: bool = False,
        disableable: bool = False,
        supports_connection: bool = False,
        requires_reply: bool = False,
        summary: str = "",
        source: str = "",
    ) -> Callable[[CommandHandler], CommandHandler]:
        def decorator(handler: CommandHandler) -> CommandHandler:
            self.register(
                CommandSpec(
                    name=name,
                    aliases=aliases,
                    handler=handler,
                    required_right=required_right,
                    group_only=group_only,
                    private_only=private_only,
                    disableable=disableable,
                    supports_connection=supports_connection,
                    requires_reply=requires_reply,
                    summary=summary,
                    source=source,
                )
            )
            return handler

        return decorator
