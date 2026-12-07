from __future__ import annotations

from rosex.ui.catalog import HelpModule

COMMANDS_PER_PAGE = 8

BULLET = "•"
ARROW = "→"


def _prefix_line(prefixes: tuple[str, ...]) -> str:
    rendered = "  ".join(prefixes)
    return f"Prefixes enabled here: {rendered}"


def start_text(
    bot_name: str,
    chat_title: str | None,
    prefixes: tuple[str, ...],
) -> str:
    where = f" in {chat_title}" if chat_title else ""

    return (
        f"**{bot_name}**\n"
        "__Modern group management for Telegram__\n"
        "\n"
        f"Hello, and thank you for using {bot_name}{where}.\n"
        "\n"
        "I handle moderation, warnings, approvals, pins, reports, purges and "
        "administrator logging, with every command available under three "
        "prefixes at the same time.\n"
        "\n"
        f"{_prefix_line(prefixes)}\n"
        "\n"
        "Use the buttons below to open the help menu or set me up."
    )


def help_home_text(
    live_count: int,
    planned_count: int,
    prefixes: tuple[str, ...],
    page: int,
    total_pages: int,
) -> str:
    return (
        "**ROSE X Help Centre**\n"
        "\n"
        f"{live_count} modules are active, and {planned_count} more are "
        "planned for later releases.\n"
        "\n"
        "Choose a module to see its commands, required permissions and "
        "worked examples.\n"
        "\n"
        f"{_prefix_line(prefixes)}\n"
        f"Page {page + 1} of {total_pages}"
    )


def planned_text(page: int, total_pages: int) -> str:
    return (
        "**Planned modules**\n"
        "\n"
        "These modules are documented and scheduled, but they are not "
        "enabled yet. ROSE X does not expose commands that do not work.\n"
        "\n"
        "Tap any module to read what it will cover.\n"
        "\n"
        f"Page {page + 1} of {total_pages}"
    )


def planned_module_text(module: HelpModule) -> str:
    return (
        f"{module.title} is planned for a later release.\n\n"
        f"{module.summary}"
    )


def module_text(
    module: HelpModule,
    prefixes: tuple[str, ...],
    page: int,
    total_pages: int,
) -> str:
    start = page * COMMANDS_PER_PAGE
    entries = module.commands[start:start + COMMANDS_PER_PAGE]

    lines = [
        f"**{module.title}**",
        "",
        module.summary,
        "",
        "**Commands**",
    ]

    for entry in entries:
        marker = " (admin)" if entry.admin_only else ""
        lines.append(f"{BULLET} `{entry.syntax}`{marker}")
        lines.append(f"   {entry.description}")

    if module.permission_note:
        lines.extend(["", f"**Permissions**", module.permission_note])

    lines.extend(["", _prefix_line(prefixes)])

    if total_pages > 1:
        lines.append(f"Page {page + 1} of {total_pages}")

    return "\n".join(lines)


def example_text(
    module: HelpModule,
    index: int,
) -> str:
    example = module.examples[index]

    return (
        f"**{module.title} {ARROW} example {index + 1} of "
        f"{len(module.examples)}**\n"
        "\n"
        f"**Goal**\n{example.goal}\n"
        "\n"
        f"**Command**\n`{example.command}`\n"
        "\n"
        f"**What happens**\n{example.result}\n"
        "\n"
        "The same command works with `/`, `!` and `.`."
    )


SETUP_TEXT = (
    "**Quick setup**\n"
    "\n"
    "1. Add ROSE X to your group.\n"
    "2. Promote it with these rights: Delete Messages, Ban Users, "
    "Invite Users, Pin Messages, Add New Admins and Change Group Info.\n"
    "3. Set your rules: `/setrules Be civil. No spam.`\n"
    "4. Choose a warning punishment: `/setwarnmode tmute 1w`\n"
    "5. Create a private channel, add ROSE X as an administrator, send "
    "`/setlog` there and forward that message into the group.\n"
    "6. Approve your trusted members: `/approve @username`\n"
    "\n"
    "Everything is stored permanently and survives restarts."
)

PREFIXES_TEXT = (
    "**Commands and prefixes**\n"
    "\n"
    "Every ROSE X command works with three prefixes at the same time:\n"
    "\n"
    "`/ban @spammer`\n"
    "`!ban @spammer`\n"
    "`.ban @spammer`\n"
    "\n"
    "**Targeting a user**\n"
    f"{BULLET} Reply to their message\n"
    f"{BULLET} Use their username: `@username`\n"
    f"{BULLET} Use their numeric ID: `123456789`\n"
    "\n"
    "**Durations**\n"
    "`30m`, `2h`, `3d`, `1w`. The maximum is 365 days.\n"
    "\n"
    "**Group chat syntax**\n"
    "`/ban@RoseXBot` also works, and commands addressed to another bot "
    "are ignored."
)

ABOUT_TEXT = (
    "**About ROSE X**\n"
    "\n"
    "ROSE X is an asynchronous Telegram group-management bot written in "
    "Python 3.12 on the Vekgram MTProto framework, tracking Telegram "
    "Bot API 10.5.\n"
    "\n"
    "Data is stored in PostgreSQL, with Redis for counters and short-lived "
    "verification state, so configuration survives restarts.\n"
    "\n"
    "Commands are implemented from the official MissRose documentation. "
    "Modules that are not finished are shown as planned rather than "
    "advertised as working."
)

WIDGET_UNAVAILABLE_TEXT = (
    "Telegram currently delivers HTML widgets to private chats only, so "
    "this panel cannot be shown in a group. Open a private chat with "
    "ROSE X and send /widget there."
)

PAGES: dict[str, str] = {
    "setup": SETUP_TEXT,
    "prefixes": PREFIXES_TEXT,
    "about": ABOUT_TEXT,
}
