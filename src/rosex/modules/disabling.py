from __future__ import annotations

from typing import Any

from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/moderation/disabling"
_TRUE = {"on", "yes", "true"}
_FALSE = {"off", "no", "false"}


def register_disabling_commands(
    registry: CommandRegistry,
) -> None:
    @registry.command(
        "disable",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Disable a command for non-administrators.",
        source=_SOURCE,
    )
    async def disable_command(context: Any) -> None:
        name = context.parsed.arguments.strip().lstrip("/!.").casefold()

        if not name:
            await context.reply("Provide a command name, for example: /disable id")
            return

        if name not in registry.disableable_commands():
            await context.reply(
                f"The command '{name}' cannot be disabled. "
                "Use /disableable to see the list."
            )
            return

        changed = await context.disabled_repository.disable(
            context.chat_id,
            name,
        )

        if not changed:
            await context.reply(f"The command '{name}' is already disabled.")
            return

        await context.reply(f"The command '{name}' is now disabled.")
        await context.log_event("settings", f"Command '{name}' was disabled.")

    @registry.command(
        "enable",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Re-enable a disabled command.",
        source=_SOURCE,
    )
    async def enable_command(context: Any) -> None:
        name = context.parsed.arguments.strip().lstrip("/!.").casefold()

        if not name:
            await context.reply("Provide a command name, for example: /enable id")
            return

        changed = await context.disabled_repository.enable(
            context.chat_id,
            name,
        )

        if not changed:
            await context.reply(f"The command '{name}' was not disabled.")
            return

        await context.reply(f"The command '{name}' is enabled again.")
        await context.log_event("settings", f"Command '{name}' was enabled.")

    @registry.command(
        "disabled",
        group_only=True,
        supports_connection=True,
        summary="List disabled commands.",
        source=_SOURCE,
    )
    async def disabled_command(context: Any) -> None:
        names = await context.disabled_repository.list_disabled(
            context.chat_id
        )

        if not names:
            await context.reply("No commands are disabled in this chat.")
            return

        listing = "\n".join(f"- {name}" for name in names)
        await context.reply(f"Disabled commands:\n{listing}")

    @registry.command(
        "disableable",
        group_only=True,
        summary="List commands that can be disabled.",
        source=_SOURCE,
    )
    async def disableable_command(context: Any) -> None:
        names = registry.disableable_commands()
        listing = "\n".join(f"- {name}" for name in names)
        await context.reply(f"Disableable commands:\n{listing}")

    @registry.command(
        "disabledel",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Delete disabled commands when they are used.",
        source=_SOURCE,
    )
    async def disable_delete_command(context: Any) -> None:
        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = "enabled" if settings.disable_delete else "disabled"
            await context.reply(
                f"Deletion of disabled commands is currently {state}."
            )
            return

        if value in _TRUE:
            settings.disable_delete = True
            await context.reply(
                "Disabled commands will now be deleted."
            )
        elif value in _FALSE:
            settings.disable_delete = False
            await context.reply(
                "Disabled commands will no longer be deleted."
            )
        else:
            await context.reply("Use on/off, yes/no or true/false.")
            return

        await context.log_event(
            "settings",
            f"Disabled-command deletion set to {settings.disable_delete}.",
        )

    @registry.command(
        "disableadmin",
        required_right=AdminRight.CHANGE_INFO,
        group_only=True,
        supports_connection=True,
        summary="Apply disabled commands to administrators too.",
        source=_SOURCE,
    )
    async def disable_admin_command(context: Any) -> None:
        settings = await context.chat_settings()
        value = context.parsed.arguments.strip().casefold()

        if not value:
            state = "enabled" if settings.disable_admin else "disabled"
            await context.reply(
                f"Disabling commands for administrators is currently {state}."
            )
            return

        if value in _TRUE:
            settings.disable_admin = True
            await context.reply(
                "Disabled commands now also apply to administrators."
            )
        elif value in _FALSE:
            settings.disable_admin = False
            await context.reply(
                "Disabled commands no longer apply to administrators."
            )
        else:
            await context.reply("Use on/off, yes/no or true/false.")
            return

        await context.log_event(
            "settings",
            f"Disable-for-admins set to {settings.disable_admin}.",
        )
