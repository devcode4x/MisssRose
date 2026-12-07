from __future__ import annotations

from rosex.ui.catalog import HelpModule

# Retained so existing imports keep working; module pages are no longer split.
COMMANDS_PER_PAGE = 512

BULLET = "•"
ARROW = "→"

SUPPORT_HANDLE = "@RoseXSupport"
DOCS_URL = "https://missrose.org/docs/"


def _prefix_line(prefixes: tuple[str, ...]) -> str:
    rendered = "  ".join(prefixes)
    return f"All commands work with: {rendered}"


def start_text(
    bot_name: str,
    chat_title: str | None,
    prefixes: tuple[str, ...],
) -> str:
    where = f" in **{chat_title}**" if chat_title else ""

    return (
        f"**{bot_name}**\n"
        "__Professional group management for Telegram__\n"
        "\n"
        f"Hello, and thank you for adding me{where}.\n"
        "\n"
        "I keep groups calm and organised. I handle bans, mutes, kicks and "
        "warnings; I run flood control, anti-raid and CAPTCHA screening; I "
        "store notes, filters, greetings and rules; and I write every "
        "administrator action to your log channel so nothing is lost.\n"
        "\n"
        "**Useful commands**\n"
        f"{BULLET} `/start` {ARROW} show this panel.\n"
        f"{BULLET} `/help` {ARROW} open the full command catalogue.\n"
        f"{BULLET} `/settings` {ARROW} review this chat's configuration.\n"
        f"{BULLET} `/lang` {ARROW} change my language for this chat.\n"
        f"{BULLET} `/id` {ARROW} show copyable user and chat identifiers.\n"
        "\n"
        f"{_prefix_line(prefixes)}\n"
        "\n"
        f"Documentation: {DOCS_URL}\n"
        f"Support: {SUPPORT_HANDLE}"
    )


def help_home_text(
    live_count: int,
    planned_count: int,
    prefixes: tuple[str, ...],
    page: int = 0,
    total_pages: int = 1,
) -> str:
    """Home screen copy. `page` and `total_pages` are accepted but ignored."""

    return (
        "**ROSE X Help Centre**\n"
        "\n"
        "Hello. I am ROSE X, a group management bot built to keep large "
        "Telegram communities safe, tidy and easy to run.\n"
        "\n"
        "Every module below is live and documented. Tap a module to see its "
        "commands, the exact syntax, the Telegram permission each one needs, "
        "and worked examples you can copy straight into your group.\n"
        "\n"
        f"**Modules available:** {live_count}\n"
        f"**In development:** {planned_count}\n"
        "\n"
        "**Start here**\n"
        f"{BULLET} `/help` {ARROW} this catalogue.\n"
        f"{BULLET} `/settings` {ARROW} everything currently configured here.\n"
        f"{BULLET} `/connect <id>` {ARROW} manage a group from private chat.\n"
        f"{BULLET} `/lang` {ARROW} change my language for this chat.\n"
        "\n"
        f"{_prefix_line(prefixes)}\n"
        "\n"
        f"Full documentation: {DOCS_URL}\n"
        f"Questions or bug reports: {SUPPORT_HANDLE}"
    )


def module_text(
    module: HelpModule,
    prefixes: tuple[str, ...],
    page: int = 0,
    total_pages: int = 1,
) -> str:
    """One module, with every command listed on a single screen."""

    lines: list[str] = [
        f"**{module.title}**",
        "",
        module.summary,
        "",
        "**Commands**",
    ]

    for command in module.commands:
        tag = "  __(admin)__" if command.admin_only else ""
        lines.append(f"{BULLET} `{command.syntax}`{tag}")
        lines.append(f"    {command.description}")

    if module.permission_note:
        lines.extend(["", "**Permissions**", module.permission_note])

    lines.extend(
        [
            "",
            _prefix_line(prefixes),
        ]
    )

    if module.source:
        lines.extend(["", f"Reference: {module.source}"])

    return "\n".join(lines)


def examples_text(
    module: HelpModule,
    prefixes: tuple[str, ...],
) -> str:
    lines: list[str] = [
        f"**{module.title}: worked examples**",
        "",
        "Copy any line below and adjust it for your group.",
        "",
    ]

    for example in module.examples:
        lines.append(f"**{example.goal}**")
        lines.append(f"`{example.command}`")
        lines.append(f"{ARROW} {example.result}")
        lines.append("")

    lines.append(_prefix_line(prefixes))

    return "\n".join(lines).strip()


def planned_module_text(module: HelpModule) -> str:
    return (
        f"{module.title} is not released yet.\n\n"
        f"{module.summary}\n\n"
        "It will appear in this menu automatically once it ships."
    )


def planned_list_text(modules: tuple[HelpModule, ...]) -> str:
    lines = ["**In development**", ""]

    for module in modules:
        lines.append(f"{BULLET} **{module.title}** {ARROW} {module.summary}")

    lines.extend(
        [
            "",
            "These modules are not available yet. Nothing you configure now "
            "will be lost when they are released.",
        ]
    )

    return "\n".join(lines)


def language_text(
    current_code: str,
    current_label: str,
    total: int,
    *,
    chat_title: str | None,
    can_change: bool,
) -> str:
    where = f"**{chat_title}**" if chat_title else "this chat"

    note = (
        "Tap any language below to apply it immediately."
        if can_change
        else "Only administrators with the Change Group Info permission can "
        "change the language here."
    )

    return (
        "**Language settings**\n"
        "\n"
        f"Current language for {where}:\n"
        f"{BULLET} **{current_label}** (`{current_code}`)\n"
        "\n"
        f"{total} languages are available. The language applies to my "
        "replies in this chat, and it is stored per chat, so every group you "
        "run can use a different one.\n"
        "\n"
        f"{note}"
    )


def language_updated_text(
    code: str,
    label: str,
    chat_title: str | None,
    actor_name: str | None,
) -> str:
    where = f"**{chat_title}**" if chat_title else "this chat"
    who = f"\n\nChanged by: {actor_name}" if actor_name else ""

    return (
        "**Language updated**\n"
        "\n"
        f"My language for {where} is now **{label}** (`{code}`).\n"
        "\n"
        "This setting is saved and survives restarts. Use `/lang` at any "
        "time to change it again, or `/setlang EN-GB` to set it directly."
        f"{who}"
    )


def user_info_text(
    *,
    user_id: int,
    full_name: str,
    username: str | None,
    is_bot: bool,
    chat_id: int | None,
    chat_title: str | None,
    status: str | None,
    warning_count: int | None = None,
    warning_limit: int | None = None,
) -> str:
    """A detailed, copy-friendly identity card."""

    lines = [
        "**User information**",
        "",
        f"{BULLET} **Name:** {full_name}",
        f"{BULLET} **User ID:** `{user_id}`",
    ]

    lines.append(
        f"{BULLET} **Username:** @{username}"
        if username
        else f"{BULLET} **Username:** not set"
    )

    lines.append(f"{BULLET} **Account type:** {'bot' if is_bot else 'user'}")
    lines.append(f"{BULLET} **Permalink:** [open profile](tg://user?id={user_id})")

    if chat_id is not None:
        lines.extend(
            [
                "",
                "**Chat**",
                f"{BULLET} **Title:** {chat_title or 'this chat'}",
                f"{BULLET} **Chat ID:** `{chat_id}`",
            ]
        )

    if status:
        lines.append(f"{BULLET} **Status here:** {status}")

    if warning_count is not None and warning_limit is not None:
        lines.extend(
            [
                "",
                "**Moderation**",
                f"{BULLET} **Warnings:** {warning_count} of {warning_limit}",
            ]
        )

    lines.extend(
        [
            "",
            "Tap any value in monospace to copy it.",
        ]
    )

    return "\n".join(lines)


def action_text(
    *,
    action: str,
    target_name: str,
    target_id: int,
    actor_name: str | None,
    reason: str | None,
    duration: str | None = None,
    expires_at: str | None = None,
    extra: str | None = None,
) -> str:
    """One consistent format for every moderation confirmation."""

    lines = [
        f"**{action}**",
        "",
        f"{BULLET} **User:** {target_name}",
        f"{BULLET} **User ID:** `{target_id}`",
    ]

    if actor_name:
        lines.append(f"{BULLET} **Action by:** {actor_name}")

    if duration:
        lines.append(f"{BULLET} **Duration:** {duration}")

    if expires_at:
        lines.append(f"{BULLET} **Expires:** {expires_at} UTC")

    lines.append(
        f"{BULLET} **Reason:** {reason}"
        if reason
        else f"{BULLET} **Reason:** not provided"
    )

    if extra:
        lines.extend(["", extra])

    return "\n".join(lines)
    
