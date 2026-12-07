from __future__ import annotations

from typing import Any

from rosex.repositories_remaining import CleaningRepository
from rosex.services.cleaning import CLEAN_MESSAGE_TYPES, COMMAND_TYPES, SERVICE_TYPES, expand_types
from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE_COMMAND = "https://missrose.org/docs/cleaning/clean-command"
_SOURCE_SERVICE = "https://missrose.org/docs/cleaning/clean-service"
_SOURCE_MESSAGE = "https://missrose.org/docs/cleaning/clean-message"


def _repo(context: Any) -> CleaningRepository:
    return CleaningRepository(context.session)


def _add(existing: list[str], requested: list[str], valid: frozenset[str]) -> list[str]:
    additions = expand_types(requested, valid)
    if "all" in additions:
        return ["all"]
    return sorted((set(existing) - {"all"}) | set(additions))


def _remove(existing: list[str], requested: list[str], valid: frozenset[str]) -> list[str]:
    removals = expand_types(requested, valid)
    if "all" in removals:
        return []
    return sorted(set(existing) - set(removals))


def register_cleaning_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "cleancommand",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Delete handled command messages.",
        source=_SOURCE_COMMAND,
    )
    async def clean_command(context: Any) -> None:
        tokens = context.parsed.tokens
        if not tokens:
            await context.reply("Use /cleancommand all, admin, user or other.")
            return

        settings = await _repo(context).settings(context.chat_id)
        settings.clean_command_types = _add(settings.clean_command_types, tokens, COMMAND_TYPES)
        await context.reply("Clean command enabled for: " + ", ".join(settings.clean_command_types))

    @registry.command(
        "keepcommand",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Stop deleting selected command messages.",
        source=_SOURCE_COMMAND,
    )
    async def keep_command(context: Any) -> None:
        tokens = context.parsed.tokens
        if not tokens:
            await context.reply("Use /keepcommand all, admin, user or other.")
            return

        settings = await _repo(context).settings(context.chat_id)
        settings.clean_command_types = _remove(settings.clean_command_types, tokens, COMMAND_TYPES)
        await context.reply(
            "Clean command now applies to: "
            + (", ".join(settings.clean_command_types) or "nothing")
        )

    @registry.command(
        "cleancommandtypes",
        group_only=True,
        disableable=True,
        summary="List clean-command types.",
        source=_SOURCE_COMMAND,
    )
    async def clean_command_types(context: Any) -> None:
        await context.reply(
            "Clean command types:\n"
            "- all: all command messages\n"
            "- admin: admin commands\n"
            "- user: user commands\n"
            "- other: unrecognised commands and other bot commands"
        )

    @registry.command(
        "cleanservice",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        supports_connection=True,
        summary="Delete Telegram service messages.",
        source=_SOURCE_SERVICE,
    )
    async def clean_service(context: Any) -> None:
        tokens = context.parsed.tokens
        if not tokens:
            await context.reply("Use /cleanservice on, off, all, join, leave, photo, pin, title, videochat or other.")
            return

        settings = await _repo(context).settings(context.chat_id)

        if tokens[0].casefold() == "on":
            settings.clean_service_types = ["all"]
        elif tokens[0].casefold() == "off":
            settings.clean_service_types = []
        else:
            settings.clean_service_types = _add(settings.clean_service_types, tokens, SERVICE_TYPES)

        await context.reply(
            "Clean service now applies to: "
            + (", ".join(settings.clean_service_types) or "nothing")
        )

    @registry.command(
        "nocleanservice",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        supports_connection=True,
        summary="Keep selected service messages.",
        source=_SOURCE_SERVICE,
    )
    async def no_clean_service(context: Any) -> None:
        tokens = context.parsed.tokens
        if not tokens:
            await context.reply("Provide service types to keep.")
            return

        settings = await _repo(context).settings(context.chat_id)
        settings.clean_service_types = _remove(settings.clean_service_types, tokens, SERVICE_TYPES)
        await context.reply(
            "Clean service now applies to: "
            + (", ".join(settings.clean_service_types) or "nothing")
        )

    @registry.command(
        "cleanservicetypes",
        group_only=True,
        disableable=True,
        summary="List clean-service types.",
        source=_SOURCE_SERVICE,
    )
    async def clean_service_types(context: Any) -> None:
        await context.reply(
            "Clean service types:\n"
            "- all\n- join\n- leave\n- other\n- photo\n- pin\n- title\n- videochat"
        )

    @registry.command(
        "cleanmsg",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Delete selected ROSE X bot messages after five minutes.",
        source=_SOURCE_MESSAGE,
    )
    async def clean_msg(context: Any) -> None:
        tokens = context.parsed.tokens
        if not tokens:
            await context.reply("Use /cleanmsg all, action, filter or note.")
            return

        settings = await _repo(context).settings(context.chat_id)
        settings.clean_message_types = _add(settings.clean_message_types, tokens, CLEAN_MESSAGE_TYPES)
        await context.reply("Clean messages enabled for: " + ", ".join(settings.clean_message_types))

    @registry.command(
        "keepmsg",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Disable clean-message deletion.",
        source=_SOURCE_MESSAGE,
    )
    async def keep_msg(context: Any) -> None:
        tokens = context.parsed.tokens
        if tokens != ("all",):
            await context.reply("Official syntax is /keepmsg all.")
            return

        settings = await _repo(context).settings(context.chat_id)
        settings.clean_message_types = []
        await context.reply("Clean messages are now disabled.")

    @registry.command(
        "cleanmsgtypes",
        group_only=True,
        disableable=True,
        summary="List clean-message types.",
        source=_SOURCE_MESSAGE,
    )
    async def clean_msg_types(context: Any) -> None:
        await context.reply(
            "Clean message types:\n"
            "- all\n- action\n- filter\n- note"
        )
