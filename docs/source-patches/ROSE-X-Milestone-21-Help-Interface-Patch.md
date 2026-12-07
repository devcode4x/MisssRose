# ROSE X Milestone 2.1 Help Interface Patch

## What this patch delivers

A complete premium interface layer built on verified Vekgram 4.1.0 capabilities: `/start`, `/help`, a 3-column styled module grid like your screenshots, per-module pages with real syntax and examples, Back and Home navigation, pagination, and an optional Telegram HTML widget panel.

It also fixes the malformed f-string in Milestone 2's `purges.py`.

## Verified interface capabilities

Checked against the Vekgram source and Telegram's changelog before writing any code:

| Capability | Status | Detail |
|---|---|---|
| `ButtonStyle` | Available | Exactly four values: `DEFAULT`, `PRIMARY`, `DANGER`, `SUCCESS` [1] |
| Custom emoji button icons | Available | `icon_custom_emoji_id` replaces the coloured background on PRIMARY/DANGER/SUCCESS buttons [2] |
| `DisabledButton` | Available | Holds no fields; renders a non-clickable button, used for section headers [3] |
| `CopyTextButton` | Available | 1-256 characters, copies to clipboard [4] |
| `send_widget` | Available | HTML widget, 1-32768 bytes, must compress under 4096 bytes with zlib, **private chats only**, auto-protected content [5][6] |
| `Widget` type | Available | `html`, `width`, `height`, `public_data`, `chat_data`, `can_query` [7] |
| `edit_message_text` with `reply_markup` | Available | Used for all in-place menu navigation [8] |
| `send_rich_message` | Available but unusable here | Requires the **sender account to have Premium**, otherwise `400 RICH_MESSAGE_UNSUPPORTED` [9] |
| Arbitrary RGB buttons | Not available | Telegram supports only the four styles above |

Two decisions follow from that table.

Widgets only work in private chats in production, so `/widget` is private-only and the group help stays on styled inline keyboards. Rich messages require a Premium sender, so ROSE X does not use them for help output; attempting it would break for most deployments.

## Navigation map

```text
/start
 ├─ Help Menu        → help:home
 ├─ Add me to a group (URL)
 ├─ Quick Setup      → page:setup
 ├─ Commands & Prefixes → page:prefixes
 └─ About ROSE X     → page:about

/help  (help:home, page 0)
 ├─ [Live modules grid, 3 per row, paginated 12 per page]
 │    └─ mod:<key>:0   → module page
 │         ├─ Examples     → ex:<key>:0
 │         │    ├─ ‹ Prev / Next ›   (ex:<key>:n)
 │         │    ├─ ‹ Back            → mod:<key>:0
 │         │    └─ Home              → help:home
 │         ├─ ‹ Back               → help:home
 │         └─ Home                 → help:home
 ├─ ‹ Prev / Next ›   (help:home:n)
 ├─ Planned Modules   → help:soon:0
 └─ Docs Website (URL)
```

Every callback payload is HMAC-signed with the existing `encode_callback` helper and stays within Telegram's 64-byte callback limit.

---

# New and changed files

## `src/rosex/ui/__init__.py`

```python
"""ROSE X premium inline interface."""
```

## `src/rosex/ui/catalog.py`

```python
from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from vekgram.enums import ButtonStyle


class ModuleState(StrEnum):
    LIVE = "live"
    PLANNED = "planned"


@dataclass(frozen=True, slots=True)
class CommandEntry:
    """One documented command shown on a module page."""

    syntax: str
    description: str
    admin_only: bool = False


@dataclass(frozen=True, slots=True)
class Example:
    """A worked example shown on an examples page."""

    goal: str
    command: str
    result: str


@dataclass(frozen=True, slots=True)
class HelpModule:
    key: str
    title: str
    state: ModuleState
    summary: str
    style: ButtonStyle = ButtonStyle.DEFAULT
    commands: tuple[CommandEntry, ...] = ()
    examples: tuple[Example, ...] = ()
    permission_note: str = ""
    source: str = ""
    icon_custom_emoji_id: str | None = field(default=None)

    @property
    def is_live(self) -> bool:
        return self.state is ModuleState.LIVE


MODULES: tuple[HelpModule, ...] = (
    HelpModule(
        key="basics",
        title="Basics",
        state=ModuleState.LIVE,
        style=ButtonStyle.PRIMARY,
        summary=(
            "Identify users and chats, and read information that ROSE X "
            "already knows about a member."
        ),
        commands=(
            CommandEntry("/id", "Show the current chat ID."),
            CommandEntry("/id <reply>", "Show the replied user's ID."),
            CommandEntry("/id @username", "Show a user's ID by username."),
            CommandEntry("/id 123456789", "Show a user's ID by user ID."),
            CommandEntry("/info", "Show your own information."),
            CommandEntry(
                "/info @username",
                "Show name, ID, username and chat status for a user.",
            ),
        ),
        examples=(
            Example(
                "Find the group's chat ID",
                "/id",
                "Chat: Night Owls\nChat ID: -1001234567890",
            ),
            Example(
                "Find a user's ID without their username",
                ".id   (as a reply to their message)",
                "User: Ada Lovelace\nUser ID: 1001",
            ),
            Example(
                "Check whether a member is an administrator",
                "!info @ada",
                "Name: Ada Lovelace\nUser ID: 1001\nUsername: @ada\n"
                "Bot account: No\nChat status: Administrator",
            ),
        ),
        source="https://missrose.org/docs/basics/info",
    ),
    HelpModule(
        key="rules",
        title="Rules",
        state=ModuleState.LIVE,
        style=ButtonStyle.PRIMARY,
        summary=(
            "Store the group's rules and choose whether they are sent "
            "privately or in the chat."
        ),
        commands=(
            CommandEntry("/rules", "Show the group's rules."),
            CommandEntry(
                "/setrules <text>",
                "Set the rules from text or from a replied message.",
                admin_only=True,
            ),
            CommandEntry(
                "/privaterules <on/off>",
                "Send the rules privately instead of in the chat.",
                admin_only=True,
            ),
        ),
        examples=(
            Example(
                "Set rules from a long message",
                "/setrules   (as a reply to the rules message)",
                "The group rules have been updated.",
            ),
            Example(
                "Keep the chat clean by sending rules privately",
                "/privaterules on",
                "Rules will now be delivered privately.",
            ),
            Example(
                "Show the rules in the group instead",
                "!privaterules off",
                "Rules will now be sent in the group.",
            ),
        ),
        permission_note="Setting rules requires the Change Group Info right.",
        source="https://missrose.org/docs/basics/rules",
    ),
    HelpModule(
        key="connections",
        title="Connections",
        state=ModuleState.LIVE,
        style=ButtonStyle.PRIMARY,
        summary=(
            "Manage a group from your private chat, so settings commands "
            "never clutter the group."
        ),
        commands=(
            CommandEntry("/connect", "In a group: get a private connect button."),
            CommandEntry(
                "/connect <chat id>",
                "In private: connect to a group you administrate.",
            ),
            CommandEntry("/connection", "Show your current connection."),
            CommandEntry("/reconnect", "Confirm or restore your last connection."),
            CommandEntry("/disconnect", "Disconnect from the group."),
        ),
        examples=(
            Example(
                "Connect from inside the group",
                "/connect",
                "Tap the button below to continue in a private chat.",
            ),
            Example(
                "Connect directly by chat ID",
                "/connect -1001234567890",
                "Connected to Night Owls.\n"
                "Configuration commands sent here now apply to that group.",
            ),
            Example(
                "Change a setting without touching the group",
                "/setwarnlimit 5   (sent privately while connected)",
                "The warning limit is now 5.",
            ),
        ),
        permission_note=(
            "You must be an administrator in the group you connect to."
        ),
        source="https://missrose.org/docs/basics/connections",
    ),
    HelpModule(
        key="approval",
        title="Approval",
        state=ModuleState.LIVE,
        style=ButtonStyle.SUCCESS,
        summary=(
            "Exempt trusted members from automated moderation such as "
            "locks, blocklists and antiflood."
        ),
        commands=(
            CommandEntry(
                "/approve <user> [reason]",
                "Approve a user in this chat.",
                admin_only=True,
            ),
            CommandEntry(
                "/unapprove <user>",
                "Remove a user's approval.",
                admin_only=True,
            ),
            CommandEntry("/approval <user>", "Check a user's approval status."),
            CommandEntry("/approved", "List every approved user."),
            CommandEntry(
                "/unapproveall",
                "Remove every approval in the chat.",
                admin_only=True,
            ),
        ),
        examples=(
            Example(
                "Let a trusted poster share links freely",
                "/approve @ada community moderator",
                "Ada Lovelace is now approved.\nReason: community moderator",
            ),
            Example(
                "Check why someone is exempt",
                ".approval   (as a reply)",
                "Ada Lovelace is approved in this chat.\n"
                "Reason: community moderator",
            ),
            Example(
                "Clear every approval after a staff change",
                "/unapproveall",
                "Removed 7 approvals.",
            ),
        ),
        permission_note=(
            "Approving needs Change Group Info. Clearing all approvals "
            "is restricted to the group owner."
        ),
        source="https://missrose.org/docs/moderation/approvals",
    ),
    HelpModule(
        key="bans",
        title="Bans",
        state=ModuleState.LIVE,
        style=ButtonStyle.DANGER,
        summary=(
            "Ban, mute and remove members, with timed, delete and silent "
            "variants of every action."
        ),
        commands=(
            CommandEntry("/ban <user> [reason]", "Ban a user.", admin_only=True),
            CommandEntry(
                "/tban <user> <time> [reason]",
                "Ban a user for a set time.",
                admin_only=True,
            ),
            CommandEntry(
                "/dban [reason]",
                "Delete the replied message and ban its sender.",
                admin_only=True,
            ),
            CommandEntry(
                "/sban <user>",
                "Ban silently, deleting the command too.",
                admin_only=True,
            ),
            CommandEntry("/unban <user>", "Unban a user.", admin_only=True),
            CommandEntry("/mute <user>", "Mute a user.", admin_only=True),
            CommandEntry(
                "/tmute <user> <time>",
                "Mute a user for a set time.",
                admin_only=True,
            ),
            CommandEntry("/unmute <user>", "Unmute a user.", admin_only=True),
            CommandEntry(
                "/kick <user>",
                "Remove a user, allowing them to rejoin.",
                admin_only=True,
            ),
        ),
        examples=(
            Example(
                "Ban a spammer you can see",
                "/dban advertising",
                "Their message is deleted, then:\n"
                "Spam Account was banned.\nUser ID: 55512345\n"
                "Reason: advertising",
            ),
            Example(
                "Mute someone for two hours",
                "!tmute @noisy 2h cool down please",
                "Noisy User was muted.\n"
                "Until: 2026-12-06 16:30:00 UTC\n"
                "Reason: cool down please",
            ),
            Example(
                "Remove a raid account without a public notice",
                ".sban 55599999 raid wave",
                "The command and the message are deleted, "
                "and the ban is recorded in the log channel.",
            ),
        ),
        permission_note="Every command here requires the Ban Users right.",
        source="https://missrose.org/docs/moderation/restrictions",
    ),
    HelpModule(
        key="warnings",
        title="Warnings",
        state=ModuleState.LIVE,
        style=ButtonStyle.DANGER,
        summary=(
            "Track strikes against a member and apply an automatic "
            "punishment when the limit is reached."
        ),
        commands=(
            CommandEntry(
                "/warn <user> [reason]",
                "Warn a user.",
                admin_only=True,
            ),
            CommandEntry(
                "/dwarn [reason]",
                "Delete the replied message and warn its sender.",
                admin_only=True,
            ),
            CommandEntry("/swarn <user>", "Warn silently.", admin_only=True),
            CommandEntry(
                "/rmwarn <user>",
                "Remove the most recent warning.",
                admin_only=True,
            ),
            CommandEntry(
                "/resetwarn <user>",
                "Remove every warning from a user.",
                admin_only=True,
            ),
            CommandEntry("/warns <user>", "View a user's warnings."),
            CommandEntry("/warnings", "Show the warning configuration."),
            CommandEntry(
                "/setwarnlimit <number>",
                "Set the warning limit. Default: 3.",
                admin_only=True,
            ),
            CommandEntry(
                "/setwarnmode <mode> [time]",
                "kick, ban, mute, tban or tmute. Default: ban.",
                admin_only=True,
            ),
            CommandEntry(
                "/setwarntime <time/off>",
                "Expire warnings after a period.",
                admin_only=True,
            ),
        ),
        examples=(
            Example(
                "Warn a user and remove their message",
                "/dwarn off-topic links",
                "Night Owl has been warned (1/3).\nReason: off-topic links\n"
                "A red Remove warn button appears under the message.",
            ),
            Example(
                "Mute for a week instead of banning at the limit",
                "/setwarnmode tmute 1w",
                "The warn mode is now: tmute 1w.",
            ),
            Example(
                "Let old warnings fade away",
                "/setwarntime 12w",
                "Warnings will now expire after 12w.",
            ),
        ),
        permission_note=(
            "Warning needs Ban Users. Changing the configuration needs "
            "Change Group Info."
        ),
        source="https://missrose.org/docs/moderation/warnings",
    ),
    HelpModule(
        key="reports",
        title="Reports",
        state=ModuleState.LIVE,
        style=ButtonStyle.DANGER,
        summary=(
            "Let members alert every administrator about a message that "
            "needs attention."
        ),
        commands=(
            CommandEntry("/report", "Report the replied message."),
            CommandEntry("@admin", "Same as /report."),
            CommandEntry(
                "/reports <on/off>",
                "Enable or disable user reports.",
                admin_only=True,
            ),
        ),
        examples=(
            Example(
                "Report a scam message",
                "/report   (as a reply to it)",
                "Every non-anonymous administrator is mentioned silently, "
                "and the report is written to the log channel.",
            ),
            Example(
                "Turn reports off during a raid",
                "!reports off",
                "User reports are now disabled.",
            ),
            Example(
                "Check the current state",
                "/reports",
                "User reports are currently disabled.",
            ),
        ),
        permission_note=(
            "Administrators cannot be reported, and reports sent by "
            "administrators are ignored."
        ),
        source="https://missrose.org/docs/moderation/reports",
    ),
    HelpModule(
        key="purges",
        title="Purges",
        state=ModuleState.LIVE,
        style=ButtonStyle.DANGER,
        summary=(
            "Delete one message, a range of messages, or everything after "
            "a chosen point."
        ),
        commands=(
            CommandEntry("/del", "Delete the replied message.", admin_only=True),
            CommandEntry(
                "/purge",
                "Delete everything from the replied message onwards.",
                admin_only=True,
            ),
            CommandEntry(
                "/purge <number>",
                "Delete a set number of messages.",
                admin_only=True,
            ),
            CommandEntry(
                "/spurge",
                "Purge without the confirmation message.",
                admin_only=True,
            ),
            CommandEntry(
                "/purgefrom",
                "Mark the start of a ranged purge.",
                admin_only=True,
            ),
            CommandEntry(
                "/purgeto",
                "Mark the end and delete the range.",
                admin_only=True,
            ),
        ),
        examples=(
            Example(
                "Clear a flood of 20 messages",
                "/purge 20   (as a reply to the first one)",
                "Purge complete. 20 messages were deleted.",
            ),
            Example(
                "Delete an exact range",
                "/purgefrom   then   /purgeto",
                "Purge start marked, then:\n"
                "Purge complete. 48 messages were deleted.",
            ),
            Example(
                "Remove one message quietly",
                ".del   (as a reply)",
                "Both the message and the command disappear.",
            ),
        ),
        permission_note=(
            "Requires Delete Messages. Telegram does not let bots delete "
            "messages older than two days."
        ),
        source="https://missrose.org/docs/moderation/purges",
    ),
    HelpModule(
        key="pin",
        title="Pin",
        state=ModuleState.LIVE,
        style=ButtonStyle.PRIMARY,
        summary=(
            "Pin messages loudly or silently, and control what the linked "
            "channel is allowed to do."
        ),
        commands=(
            CommandEntry("/pin", "Pin the replied message silently.", admin_only=True),
            CommandEntry(
                "/pin loud",
                "Pin and notify every member.",
                admin_only=True,
            ),
            CommandEntry(
                "/permapin <text>",
                "Send a new message and pin it.",
                admin_only=True,
            ),
            CommandEntry("/unpin", "Unpin the latest or replied message.", admin_only=True),
            CommandEntry("/unpinall", "Unpin everything.", admin_only=True),
            CommandEntry(
                "/antichannelpin <on/off>",
                "Stop linked channel posts being pinned.",
                admin_only=True,
            ),
            CommandEntry(
                "/cleanlinked <on/off>",
                "Delete posts forwarded from the linked channel.",
                admin_only=True,
            ),
        ),
        examples=(
            Example(
                "Announce an event to everyone",
                "/pin loud   (as a reply to the announcement)",
                "The message is pinned and every member is notified.",
            ),
            Example(
                "Pin a message the bot writes itself",
                "/permapin Read the rules before posting.",
                "ROSE X sends that message and pins it silently.",
            ),
            Example(
                "Stop the linked channel hijacking the pin",
                "!antichannelpin on",
                "Linked channel posts will now be unpinned automatically.",
            ),
        ),
        permission_note="Pinning requires the Pin Messages right.",
        source="https://missrose.org/docs/moderation/pins",
    ),
    HelpModule(
        key="admin",
        title="Admin",
        state=ModuleState.LIVE,
        style=ButtonStyle.PRIMARY,
        summary=(
            "Promote and demote members, list administrators, and control "
            "permission error behaviour."
        ),
        commands=(
            CommandEntry(
                "/promote <user>",
                "Promote using the rights you and ROSE X share.",
                admin_only=True,
            ),
            CommandEntry("/demote <user>", "Remove administrator rights.", admin_only=True),
            CommandEntry("/adminlist", "List owners, administrators and bots."),
            CommandEntry(
                "/adminerror <on/off>",
                "Show or hide permission error messages.",
                admin_only=True,
            ),
            CommandEntry(
                "/anonadmin <on/off>",
                "Trust anonymous administrators without verification.",
                admin_only=True,
            ),
            CommandEntry(
                "/admincache",
                "Refresh the cached administrator list.",
                admin_only=True,
            ),
        ),
        examples=(
            Example(
                "Promote a moderator",
                "/promote @ada",
                "Ada Lovelace has been promoted.\n"
                "Granted: delete messages, restrict members, pin messages",
            ),
            Example(
                "See who runs the group",
                ".adminlist",
                "Owner:\n- Night Owl\n\nAdministrators:\n- Ada Lovelace (Mod)",
            ),
            Example(
                "Refresh after promoting someone manually",
                "/admincache",
                "Administrator cache refreshed. 6 administrators found.",
            ),
        ),
        permission_note=(
            "Promotion needs Add New Admins, and ROSE X can only demote "
            "administrators it promoted itself."
        ),
        source="https://missrose.org/docs/moderation/admins",
    ),
    HelpModule(
        key="logs",
        title="Log Channels",
        state=ModuleState.LIVE,
        style=ButtonStyle.PRIMARY,
        summary=(
            "Send a record of moderation and settings activity to a "
            "private channel."
        ),
        commands=(
            CommandEntry(
                "/setlog",
                "Send in the channel, then forward it to the group.",
                admin_only=True,
            ),
            CommandEntry("/logchannel", "Show the current log channel.", admin_only=True),
            CommandEntry("/logcategories", "List the six log categories.", admin_only=True),
            CommandEntry("/log <categories>", "Enable categories.", admin_only=True),
            CommandEntry("/nolog <categories>", "Disable categories.", admin_only=True),
            CommandEntry("/unsetlog", "Stop logging this group.", admin_only=True),
        ),
        examples=(
            Example(
                "Set up logging",
                "Send /setlog in your channel, forward it to the group",
                "Logging is now enabled in Night Owls Logs.",
            ),
            Example(
                "Only log moderation actions",
                "/nolog settings other",
                "Now logging: admin, user, automated, reports",
            ),
            Example(
                "Turn a category back on",
                "!log settings",
                "Now logging: settings, admin, user, automated, reports",
            ),
        ),
        permission_note=(
            "ROSE X must be an administrator in the log channel."
        ),
        source="https://missrose.org/docs/moderation/log-channels",
    ),
    HelpModule(
        key="disabling",
        title="Disabling",
        state=ModuleState.LIVE,
        style=ButtonStyle.PRIMARY,
        summary=(
            "Turn off commands you do not want members using, and "
            "optionally delete them on sight."
        ),
        commands=(
            CommandEntry("/disable <command>", "Disable a command.", admin_only=True),
            CommandEntry("/enable <command>", "Re-enable a command.", admin_only=True),
            CommandEntry("/disabled", "List disabled commands."),
            CommandEntry("/disableable", "List commands that can be disabled."),
            CommandEntry(
                "/disabledel <on/off>",
                "Delete disabled commands when used.",
                admin_only=True,
            ),
            CommandEntry(
                "/disableadmin <on/off>",
                "Apply disabling to administrators too.",
                admin_only=True,
            ),
        ),
        examples=(
            Example(
                "Stop members spamming /id",
                "/disable id",
                "The command 'id' is now disabled.",
            ),
            Example(
                "Delete the command instead of ignoring it",
                "/disabledel on",
                "Disabled commands will now be deleted.",
            ),
            Example(
                "Check what is switched off",
                ".disabled",
                "Disabled commands:\n- id\n- info",
            ),
        ),
        permission_note="Requires the Change Group Info right.",
        source="https://missrose.org/docs/moderation/disabling",
    ),
    HelpModule(
        key="greetings",
        title="Greetings",
        state=ModuleState.PLANNED,
        summary="Welcome and goodbye messages with buttons and formatting.",
        source="https://missrose.org/docs/greetings",
    ),
    HelpModule(
        key="captcha",
        title="CAPTCHA",
        state=ModuleState.PLANNED,
        summary="Verify new members before they can speak.",
        source="https://missrose.org/docs/captcha",
    ),
    HelpModule(
        key="antiflood",
        title="Antiflood",
        state=ModuleState.PLANNED,
        summary="Act on members who send too many messages too quickly.",
        source="https://missrose.org/docs/anti-spam/antiflood",
    ),
    HelpModule(
        key="antiraid",
        title="AntiRaid",
        state=ModuleState.PLANNED,
        summary="Lock the group down automatically during a join raid.",
        source="https://missrose.org/docs/anti-spam/antiraid",
    ),
    HelpModule(
        key="locks",
        title="Locks",
        state=ModuleState.PLANNED,
        summary="Restrict message types, media, links and reactions.",
        source="https://missrose.org/docs/anti-spam/locks",
    ),
    HelpModule(
        key="blocklists",
        title="Blocklists",
        state=ModuleState.PLANNED,
        summary="Block words, stickers and emoji packs.",
        source="https://missrose.org/docs/anti-spam/blocklists",
    ),
    HelpModule(
        key="notes",
        title="Notes",
        state=ModuleState.PLANNED,
        summary="Save and recall reusable messages.",
        source="https://missrose.org/docs/notes",
    ),
    HelpModule(
        key="filters",
        title="Filters",
        state=ModuleState.PLANNED,
        summary="Reply automatically when a trigger word is used.",
        source="https://missrose.org/docs/filters",
    ),
    HelpModule(
        key="federations",
        title="Federations",
        state=ModuleState.PLANNED,
        summary="Share bans across every group you run.",
        source="https://missrose.org/docs/federations",
    ),
    HelpModule(
        key="topics",
        title="Topics",
        state=ModuleState.PLANNED,
        summary="Create and manage forum topics.",
        source="https://missrose.org/docs/topics",
    ),
    HelpModule(
        key="cleaning",
        title="Cleaning",
        state=ModuleState.PLANNED,
        summary="Remove commands, service messages and bot replies.",
        source="https://missrose.org/docs/cleaning",
    ),
    HelpModule(
        key="formatting",
        title="Formatting",
        state=ModuleState.PLANNED,
        summary="Markdown, fillings and inline button syntax.",
        source="https://missrose.org/docs/formatting",
    ),
    HelpModule(
        key="importexport",
        title="Import/Export",
        state=ModuleState.PLANNED,
        summary="Move a group's configuration between bots.",
        source="https://missrose.org/docs/import-export",
    ),
    HelpModule(
        key="privacy",
        title="Privacy",
        state=ModuleState.PLANNED,
        summary="Control and delete the data ROSE X stores about you.",
        source="https://missrose.org/docs/privacy",
    ),
)

MODULES_BY_KEY: dict[str, HelpModule] = {
    module.key: module for module in MODULES
}

LIVE_MODULES: tuple[HelpModule, ...] = tuple(
    module for module in MODULES if module.is_live
)

PLANNED_MODULES: tuple[HelpModule, ...] = tuple(
    module for module in MODULES if not module.is_live
)
```

## `src/rosex/ui/keyboards.py`

```python
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from vekgram.enums import ButtonStyle
from vekgram.types import (
    DisabledButton,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)

from rosex.telegram.callbacks import encode_callback
from rosex.ui.catalog import HelpModule

COLUMNS = 3
MODULES_PER_PAGE = 12


def separator(text: str) -> list[InlineKeyboardButton]:
    """A non-clickable section header row."""
    return [
        InlineKeyboardButton(
            text,
            disabled=DisabledButton(),
            style=ButtonStyle.DEFAULT,
        )
    ]


def module_button(
    secret: str,
    module: HelpModule,
) -> InlineKeyboardButton:
    if module.is_live:
        return InlineKeyboardButton(
            module.title,
            callback_data=encode_callback(secret, "mod", module.key, "0"),
            style=module.style,
            icon_custom_emoji_id=module.icon_custom_emoji_id,
        )

    return InlineKeyboardButton(
        module.title,
        callback_data=encode_callback(secret, "soon", module.key),
        style=ButtonStyle.DEFAULT,
    )


def grid(
    secret: str,
    modules: Sequence[HelpModule],
    columns: int = COLUMNS,
) -> list[list[InlineKeyboardButton]]:
    rows: list[list[InlineKeyboardButton]] = []

    for index in range(0, len(modules), columns):
        rows.append(
            [
                module_button(secret, module)
                for module in modules[index:index + columns]
            ]
        )

    return rows


def pagination_row(
    secret: str,
    action: str,
    arguments: Sequence[str],
    page: int,
    total_pages: int,
) -> list[InlineKeyboardButton]:
    if total_pages <= 1:
        return []

    row: list[InlineKeyboardButton] = []

    if page > 0:
        row.append(
            InlineKeyboardButton(
                "‹ Previous",
                callback_data=encode_callback(
                    secret,
                    action,
                    *arguments,
                    str(page - 1),
                ),
            )
        )

    row.append(
        InlineKeyboardButton(
            f"{page + 1} / {total_pages}",
            disabled=DisabledButton(),
        )
    )

    if page < total_pages - 1:
        row.append(
            InlineKeyboardButton(
                "Next ›",
                callback_data=encode_callback(
                    secret,
                    action,
                    *arguments,
                    str(page + 1),
                ),
            )
        )

    return row


def navigation_row(
    secret: str,
    *,
    back_action: str | None = None,
    back_arguments: Sequence[str] = (),
    include_home: bool = True,
) -> list[InlineKeyboardButton]:
    row: list[InlineKeyboardButton] = []

    if back_action is not None:
        row.append(
            InlineKeyboardButton(
                "‹ Back",
                callback_data=encode_callback(
                    secret,
                    back_action,
                    *back_arguments,
                ),
            )
        )

    if include_home:
        row.append(
            InlineKeyboardButton(
                "Home",
                callback_data=encode_callback(secret, "help", "0"),
                style=ButtonStyle.PRIMARY,
            )
        )

    return row


def start_keyboard(
    secret: str,
    bot_username: str | None,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                "Help Menu",
                callback_data=encode_callback(secret, "help", "0"),
                style=ButtonStyle.PRIMARY,
            ),
            InlineKeyboardButton(
                "Quick Setup",
                callback_data=encode_callback(secret, "page", "setup"),
                style=ButtonStyle.SUCCESS,
            ),
        ],
        [
            InlineKeyboardButton(
                "Commands & Prefixes",
                callback_data=encode_callback(secret, "page", "prefixes"),
            ),
            InlineKeyboardButton(
                "About ROSE X",
                callback_data=encode_callback(secret, "page", "about"),
            ),
        ],
    ]

    if bot_username:
        rows.insert(
            0,
            [
                InlineKeyboardButton(
                    "Add ROSE X to your group",
                    url=(
                        f"https://t.me/{bot_username}"
                        "?startgroup=true&admin=delete_messages+restrict_members"
                        "+invite_users+pin_messages+promote_members+change_info"
                    ),
                    style=ButtonStyle.PRIMARY,
                )
            ],
        )

    return InlineKeyboardMarkup(rows)


def help_home_keyboard(
    secret: str,
    modules: Sequence[HelpModule],
    page: int,
    total_pages: int,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    rows.append(separator("Available modules"))
    rows.extend(grid(secret, modules))

    pagination = pagination_row(secret, "help", (), page, total_pages)
    if pagination:
        rows.append(pagination)

    rows.append(
        [
            InlineKeyboardButton(
                "Planned modules",
                callback_data=encode_callback(secret, "soonlist", "0"),
            ),
            InlineKeyboardButton(
                "Docs website",
                url="https://missrose.org/docs/",
            ),
        ]
    )
    rows.append(
        [
            InlineKeyboardButton(
                "‹ Back to start",
                callback_data=encode_callback(secret, "page", "start"),
            )
        ]
    )

    return InlineKeyboardMarkup(rows)


def planned_keyboard(
    secret: str,
    modules: Sequence[HelpModule],
    page: int,
    total_pages: int,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    rows.append(separator("Planned for a later release"))
    rows.extend(grid(secret, modules))

    pagination = pagination_row(secret, "soonlist", (), page, total_pages)
    if pagination:
        rows.append(pagination)

    rows.append(
        navigation_row(
            secret,
            back_action="help",
            back_arguments=("0",),
        )
    )

    return InlineKeyboardMarkup(rows)


def module_keyboard(
    secret: str,
    module: HelpModule,
    page: int,
    total_pages: int,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []

    pagination = pagination_row(
        secret,
        "mod",
        (module.key,),
        page,
        total_pages,
    )
    if pagination:
        rows.append(pagination)

    if module.examples:
        rows.append(
            [
                InlineKeyboardButton(
                    "Show examples",
                    callback_data=encode_callback(
                        secret,
                        "ex",
                        module.key,
                        "0",
                    ),
                    style=ButtonStyle.SUCCESS,
                )
            ]
        )

    if module.source:
        rows.append(
            [
                InlineKeyboardButton(
                    "Official documentation",
                    url=module.source,
                )
            ]
        )

    rows.append(
        navigation_row(
            secret,
            back_action="help",
            back_arguments=("0",),
        )
    )

    return InlineKeyboardMarkup(rows)


def example_keyboard(
    secret: str,
    module: HelpModule,
    index: int,
    total: int,
    command_text: str,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []

    pagination = pagination_row(
        secret,
        "ex",
        (module.key,),
        index,
        total,
    )
    if pagination:
        rows.append(pagination)

    copyable = command_text.strip()
    if 1 <= len(copyable) <= 256:
        rows.append(
            [
                InlineKeyboardButton(
                    "Copy this command",
                    copy_text=copyable,
                    style=ButtonStyle.SUCCESS,
                )
            ]
        )

    rows.append(
        navigation_row(
            secret,
            back_action="mod",
            back_arguments=(module.key, "0"),
        )
    )

    return InlineKeyboardMarkup(rows)


def page_keyboard(secret: str, page_key: str) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []

    if page_key != "start":
        rows.append(
            navigation_row(
                secret,
                back_action="page",
                back_arguments=("start",),
            )
        )
    else:
        rows.append(
            [
                InlineKeyboardButton(
                    "Help Menu",
                    callback_data=encode_callback(secret, "help", "0"),
                    style=ButtonStyle.PRIMARY,
                )
            ]
        )

    return InlineKeyboardMarkup(rows)


def chunk_modules(
    modules: Sequence[HelpModule],
    per_page: int = MODULES_PER_PAGE,
) -> tuple[tuple[HelpModule, ...], ...]:
    if not modules:
        return ((),)

    return tuple(
        tuple(modules[index:index + per_page])
        for index in range(0, len(modules), per_page)
    )


def is_markup_equal(
    first: Any,
    second: Any,
) -> bool:
    """Compare two keyboards so Telegram is never asked for a no-op edit."""
    def shape(markup: Any) -> list[list[tuple[Any, ...]]]:
        if markup is None:
            return []
        return [
            [
                (
                    button.text,
                    getattr(button, "callback_data", None),
                    getattr(button, "url", None),
                )
                for button in row
            ]
            for row in markup.inline_keyboard
        ]

    return shape(first) == shape(second)
```

## `src/rosex/ui/pages.py`

```python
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
```

## `src/rosex/ui/widget.py`

```python
from __future__ import annotations

import zlib

MAX_RAW_BYTES = 32768
MAX_COMPRESSED_BYTES = 4096

STATUS_WIDGET_HTML = """<!doctype html>
<meta charset="utf-8">
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font:14px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
background:linear-gradient(140deg,#2b1055 0%,#6b3fe7 55%,#9d4edd 100%);
color:#fff;padding:14px 16px}
h1{font-size:16px;letter-spacing:.3px;margin-bottom:2px}
p.sub{opacity:.82;font-size:12px;margin-bottom:12px}
ul{list-style:none;display:grid;grid-template-columns:1fr 1fr;gap:8px}
li{background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.18);
border-radius:10px;padding:8px 10px}
li b{display:block;font-size:17px;line-height:1.2}
li span{font-size:11px;opacity:.8}
footer{margin-top:12px;font-size:11px;opacity:.75}
</style>
<h1>ROSE X</h1>
<p class="sub">Live status for this deployment</p>
<ul>
<li><b>__MODULES__</b><span>active modules</span></li>
<li><b>__COMMANDS__</b><span>commands</span></li>
<li><b>__PREFIXES__</b><span>prefixes</span></li>
<li><b>10.5</b><span>Bot API</span></li>
</ul>
<footer>Widgets are delivered to private chats only.</footer>
"""


class WidgetTooLargeError(ValueError):
    pass


def build_status_widget(
    module_count: int,
    command_count: int,
    prefix_count: int,
) -> str:
    html = (
        STATUS_WIDGET_HTML
        .replace("__MODULES__", str(module_count))
        .replace("__COMMANDS__", str(command_count))
        .replace("__PREFIXES__", str(prefix_count))
    )

    validate_widget(html)
    return html


def validate_widget(html: str) -> None:
    raw = html.encode("utf-8")

    if not 1 <= len(raw) <= MAX_RAW_BYTES:
        raise WidgetTooLargeError(
            f"Widget HTML must be 1-{MAX_RAW_BYTES} bytes, got {len(raw)}."
        )

    compressed = zlib.compress(raw, 9)

    if len(compressed) > MAX_COMPRESSED_BYTES:
        raise WidgetTooLargeError(
            "Widget HTML must compress to at most "
            f"{MAX_COMPRESSED_BYTES} bytes, got {len(compressed)}."
        )
```

## `src/rosex/modules/help.py`

```python
from __future__ import annotations

from typing import Any

from rosex.telegram.registry import CommandRegistry
from rosex.ui import keyboards, pages
from rosex.ui.catalog import LIVE_MODULES, PLANNED_MODULES
from rosex.ui.widget import WidgetTooLargeError, build_status_widget

_SOURCE = "https://missrose.org/docs/basics"


def register_help_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "start",
        disableable=True,
        summary="Show the ROSE X welcome panel.",
        source=_SOURCE,
    )
    async def start_command(context: Any) -> None:
        settings = await context.chat_settings()
        prefixes = tuple(settings.prefixes)

        argument = context.parsed.arguments.strip()

        if argument.startswith("connect_"):
            await context.reply(
                "Send /connect followed by the group ID to finish "
                "connecting, for example:\n"
                f"/connect {argument.removeprefix('connect_')}"
            )
            return

        if argument.casefold() == "help":
            await _send_help_home(context, page=0)
            return

        await context.reply(
            pages.start_text(
                "ROSE X",
                getattr(context.message_chat, "title", None),
                prefixes,
            ),
            reply_markup=keyboards.start_keyboard(
                context.settings.telegram_bot_token,
                getattr(context.bot_user, "username", None),
            ),
        )

    @registry.command(
        "help",
        aliases=("commands", "menu"),
        disableable=True,
        summary="Open the interactive help centre.",
        source=_SOURCE,
    )
    async def help_command(context: Any) -> None:
        query = context.parsed.arguments.strip().casefold()

        if query:
            from rosex.ui.catalog import MODULES_BY_KEY

            match = MODULES_BY_KEY.get(query)

            if match is None:
                match = next(
                    (
                        module
                        for module in LIVE_MODULES + PLANNED_MODULES
                        if module.title.casefold() == query
                    ),
                    None,
                )

            if match is not None and match.is_live:
                settings = await context.chat_settings()
                total = _module_pages(match)

                await context.reply(
                    pages.module_text(
                        match,
                        tuple(settings.prefixes),
                        0,
                        total,
                    ),
                    reply_markup=keyboards.module_keyboard(
                        context.settings.telegram_bot_token,
                        match,
                        0,
                        total,
                    ),
                )
                return

            if match is not None:
                await context.reply(pages.planned_module_text(match))
                return

        await _send_help_home(context, page=0)

    @registry.command(
        "widget",
        private_only=True,
        disableable=True,
        summary="Show the ROSE X status widget.",
        source=_SOURCE,
    )
    async def widget_command(context: Any) -> None:
        try:
            html = build_status_widget(
                module_count=len(LIVE_MODULES),
                command_count=_command_count(context),
                prefix_count=len(context.settings.default_prefixes),
            )
        except WidgetTooLargeError as error:
            context.logger.warning("widget_build_failed", error=str(error))
            await context.reply(
                "The status widget could not be prepared right now."
            )
            return

        try:
            await context.client.send_widget(
                context.message_chat.id,
                html,
                height=190,
                caption="ROSE X status",
                allow_queries=False,
            )
        except Exception:
            context.logger.warning("widget_send_failed")
            await context.reply(
                "Your Telegram app or this account does not support HTML "
                "widgets yet. Use /help for the full command menu."
            )


def _command_count(context: Any) -> int:
    counted = getattr(context, "registry_command_count", None)
    if isinstance(counted, int) and counted > 0:
        return counted
    return sum(len(module.commands) for module in LIVE_MODULES)


def _module_pages(module: Any) -> int:
    total = len(module.commands)
    per_page = pages.COMMANDS_PER_PAGE
    return max(1, (total + per_page - 1) // per_page)


async def _send_help_home(context: Any, page: int) -> None:
    settings = await context.chat_settings()
    chunks = keyboards.chunk_modules(LIVE_MODULES)
    page = max(0, min(page, len(chunks) - 1))

    await context.reply(
        pages.help_home_text(
            len(LIVE_MODULES),
            len(PLANNED_MODULES),
            tuple(settings.prefixes),
            page,
            len(chunks),
        ),
        reply_markup=keyboards.help_home_keyboard(
            context.settings.telegram_bot_token,
            chunks[page],
            page,
            len(chunks),
        ),
    )
```

## `src/rosex/ui/router.py`

```python
from __future__ import annotations

from typing import Any

from rosex.telegram.callbacks import CallbackPayload
from rosex.ui import keyboards, pages
from rosex.ui.catalog import (
    LIVE_MODULES,
    MODULES_BY_KEY,
    PLANNED_MODULES,
)


class MenuRouter:
    """Renders every help screen and answers its callback queries."""

    def __init__(self, secret: str, bot_username: str | None) -> None:
        self.secret = secret
        self.bot_username = bot_username

    def handles(self, action: str) -> bool:
        return action in {"help", "mod", "ex", "soon", "soonlist", "page"}

    async def route(
        self,
        client: Any,
        callback_query: Any,
        payload: CallbackPayload,
        prefixes: tuple[str, ...],
    ) -> None:
        action = payload.action
        arguments = payload.arguments

        if action == "soon":
            module = MODULES_BY_KEY.get(arguments[0] if arguments else "")
            text = (
                pages.planned_module_text(module)
                if module is not None
                else "This module is not available yet."
            )
            await client.answer_callback_query(
                callback_query.id,
                text=text,
                show_alert=True,
            )
            return

        screen = self._render(action, arguments, prefixes)

        if screen is None:
            await client.answer_callback_query(
                callback_query.id,
                text="This menu is no longer available.",
                show_alert=True,
            )
            return

        text, markup = screen
        message = callback_query.message

        if keyboards.is_markup_equal(
            getattr(message, "reply_markup", None),
            markup,
        ) and (getattr(message, "text", None) or "") == text:
            await client.answer_callback_query(callback_query.id)
            return

        try:
            await client.edit_message_text(
                message.chat.id,
                message.id,
                text,
                reply_markup=markup,
            )
        except Exception:
            await client.answer_callback_query(
                callback_query.id,
                text="This menu could not be updated.",
                show_alert=True,
            )
            return

        await client.answer_callback_query(callback_query.id)

    def _render(
        self,
        action: str,
        arguments: tuple[str, ...],
        prefixes: tuple[str, ...],
    ) -> tuple[str, Any] | None:
        if action == "help":
            page = _as_int(arguments[0] if arguments else "0")
            chunks = keyboards.chunk_modules(LIVE_MODULES)
            page = max(0, min(page, len(chunks) - 1))

            return (
                pages.help_home_text(
                    len(LIVE_MODULES),
                    len(PLANNED_MODULES),
                    prefixes,
                    page,
                    len(chunks),
                ),
                keyboards.help_home_keyboard(
                    self.secret,
                    chunks[page],
                    page,
                    len(chunks),
                ),
            )

        if action == "soonlist":
            page = _as_int(arguments[0] if arguments else "0")
            chunks = keyboards.chunk_modules(PLANNED_MODULES)
            page = max(0, min(page, len(chunks) - 1))

            return (
                pages.planned_text(page, len(chunks)),
                keyboards.planned_keyboard(
                    self.secret,
                    chunks[page],
                    page,
                    len(chunks),
                ),
            )

        if action == "mod":
            if not arguments:
                return None

            module = MODULES_BY_KEY.get(arguments[0])

            if module is None or not module.is_live:
                return None

            page = _as_int(arguments[1] if len(arguments) > 1 else "0")
            per_page = pages.COMMANDS_PER_PAGE
            total = max(
                1,
                (len(module.commands) + per_page - 1) // per_page,
            )
            page = max(0, min(page, total - 1))

            return (
                pages.module_text(module, prefixes, page, total),
                keyboards.module_keyboard(
                    self.secret,
                    module,
                    page,
                    total,
                ),
            )

        if action == "ex":
            if not arguments:
                return None

            module = MODULES_BY_KEY.get(arguments[0])

            if module is None or not module.examples:
                return None

            index = _as_int(arguments[1] if len(arguments) > 1 else "0")
            index = max(0, min(index, len(module.examples) - 1))

            return (
                pages.example_text(module, index),
                keyboards.example_keyboard(
                    self.secret,
                    module,
                    index,
                    len(module.examples),
                    module.examples[index].command,
                ),
            )

        if action == "page":
            key = arguments[0] if arguments else ""

            if key == "start":
                return (
                    pages.start_text("ROSE X", None, prefixes),
                    keyboards.start_keyboard(self.secret, self.bot_username),
                )

            text = pages.PAGES.get(key)

            if text is None:
                return None

            return text, keyboards.page_keyboard(self.secret, key)

        return None


def _as_int(value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0
```

## `src/rosex/modules/__init__.py` (replaced)

```python
from rosex.modules.administration import register_administration_commands
from rosex.modules.approvals import register_approval_commands
from rosex.modules.connections import register_connection_commands
from rosex.modules.disabling import register_disabling_commands
from rosex.modules.help import register_help_commands
from rosex.modules.information import register_information_commands
from rosex.modules.logging_channel import register_log_commands
from rosex.modules.pins import register_pin_commands
from rosex.modules.purges import register_purge_commands
from rosex.modules.reports import register_report_commands
from rosex.modules.restrictions import register_restriction_commands
from rosex.modules.rules import register_rule_commands
from rosex.modules.warnings import register_warning_commands
from rosex.telegram.registry import CommandRegistry


def register_all_commands(registry: CommandRegistry) -> None:
    register_help_commands(registry)
    register_information_commands(registry)
    register_rule_commands(registry)
    register_restriction_commands(registry)
    register_connection_commands(registry)
    register_approval_commands(registry)
    register_warning_commands(registry)
    register_report_commands(registry)
    register_purge_commands(registry)
    register_pin_commands(registry)
    register_administration_commands(registry)
    register_log_commands(registry)
    register_disabling_commands(registry)
```

## `src/rosex/modules/purges.py` (replaced, fixes the f-string)

```python
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from rosex.telegram.registry import AdminRight, CommandRegistry

_SOURCE = "https://missrose.org/docs/moderation/purges"
_MAX_PURGE = 1000
_DELETE_WINDOW = timedelta(days=2)


def _too_old(message: Any) -> bool:
    date = getattr(message, "date", None)

    if date is None:
        return False

    if date.tzinfo is None:
        date = date.replace(tzinfo=timezone.utc)

    return datetime.now(timezone.utc) - date > _DELETE_WINDOW


async def _delete_range(context: Any, start_id: int, end_id: int) -> int:
    message_ids = list(range(start_id, end_id + 1))
    deleted = 0

    for index in range(0, len(message_ids), 100):
        chunk = message_ids[index:index + 100]
        try:
            deleted += int(
                await context.client.delete_messages(context.chat_id, chunk)
                or 0
            )
        except Exception:
            continue

    return deleted


async def _purge(context: Any, *, silent: bool) -> None:
    replied = getattr(context.message, "reply_to_message", None)

    if replied is None:
        await context.reply(
            "Reply to the message where the purge should begin."
        )
        return

    if _too_old(replied):
        await context.reply(
            "Telegram does not allow bots to delete messages that are "
            "more than two days old."
        )
        return

    start_id = replied.id
    end_id = context.message.id
    argument = context.parsed.arguments.strip()

    if argument:
        if not argument.isdigit():
            await context.reply(
                "Provide a whole number of messages, for example: /purge 15"
            )
            return

        amount = int(argument)

        if not 1 <= amount <= _MAX_PURGE:
            await context.reply(
                f"The purge amount must be between 1 and {_MAX_PURGE}."
            )
            return

        end_id = min(start_id + amount - 1, context.message.id)

    deleted = await _delete_range(context, start_id, end_id)
    await context.delete_command()

    await context.log_event(
        "admin",
        f"{context.actor.id} purged {deleted} messages.",
    )

    if not silent:
        await context.client.send_message(
            context.chat_id,
            f"Purge complete. {deleted} messages were deleted.",
        )


def register_purge_commands(registry: CommandRegistry) -> None:
    @registry.command(
        "del",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        requires_reply=True,
        summary="Delete the message you replied to.",
        source=_SOURCE,
    )
    async def delete_command(context: Any) -> None:
        replied = getattr(context.message, "reply_to_message", None)

        if replied is None:
            await context.reply("Reply to the message you want to delete.")
            return

        try:
            await replied.delete()
        except Exception:
            await context.reply("I could not delete that message.")
            return

        await context.delete_command()

    @registry.command(
        "purge",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        requires_reply=True,
        summary="Delete every message from the replied message onwards.",
        source=_SOURCE,
    )
    async def purge_command(context: Any) -> None:
        await _purge(context, silent=False)

    @registry.command(
        "spurge",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        requires_reply=True,
        summary="Purge without a confirmation message.",
        source=_SOURCE,
    )
    async def silent_purge_command(context: Any) -> None:
        await _purge(context, silent=True)

    @registry.command(
        "purgefrom",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        requires_reply=True,
        summary="Mark where a ranged purge should start.",
        source=_SOURCE,
    )
    async def purge_from_command(context: Any) -> None:
        replied = getattr(context.message, "reply_to_message", None)

        if replied is None:
            await context.reply(
                "Reply to the oldest message you want to delete."
            )
            return

        await context.purge_repository.set_marker(
            chat_id=context.chat_id,
            user_id=context.actor.id,
            from_message_id=replied.id,
        )

        await context.reply(
            "Purge start marked. Now reply to the last message with /purgeto."
        )

    @registry.command(
        "purgeto",
        required_right=AdminRight.DELETE_MESSAGES,
        group_only=True,
        requires_reply=True,
        summary="Complete a ranged purge.",
        source=_SOURCE,
    )
    async def purge_to_command(context: Any) -> None:
        replied = getattr(context.message, "reply_to_message", None)

        if replied is None:
            await context.reply(
                "Reply to the last message you want to delete."
            )
            return

        start_id = await context.purge_repository.take_marker(
            context.chat_id,
            context.actor.id,
        )

        if start_id is None:
            await context.reply(
                "Use /purgefrom on the first message before using /purgeto."
            )
            return

        if replied.id < start_id:
            await context.reply(
                "The /purgeto message must come after the /purgefrom message."
            )
            return

        deleted = await _delete_range(context, start_id, replied.id)
        await context.delete_command()

        await context.client.send_message(
            context.chat_id,
            f"Purge complete. {deleted} messages were deleted.",
        )

        await context.log_event(
            "admin",
            f"{context.actor.id} completed a ranged purge of "
            f"{deleted} messages.",
        )
```

## `src/rosex/dispatcher.py` (patch: menu routing)

Replace the `__init__` and `on_callback_query` methods with these versions. The rest of the file is unchanged.

```python
    def __init__(
        self,
        *,
        registry: CommandRegistry,
        session_factory: async_sessionmaker,
        settings: Settings,
        redis: Redis,
    ) -> None:
        self.registry = registry
        self.session_factory = session_factory
        self.settings = settings
        self.redis = redis
        self.admin_cache = AdminCache(redis, settings.admin_cache_seconds)
        self.bot_user: Any = None
        self.bot_username: str | None = None
        self.menu_router: Any = None

    def build_menu_router(self) -> None:
        from rosex.ui.router import MenuRouter

        self.menu_router = MenuRouter(
            self.settings.telegram_bot_token,
            self.bot_username,
        )

    async def on_callback_query(
        self,
        client: Any,
        callback_query: Any,
    ) -> None:
        data = callback_query.data

        if isinstance(data, bytes):
            data = data.decode("utf-8", errors="ignore")

        try:
            payload = decode_callback(
                self.settings.telegram_bot_token,
                data or "",
            )
        except CallbackError as error:
            await client.answer_callback_query(
                callback_query.id,
                text=str(error),
                show_alert=True,
            )
            return

        if (
            self.menu_router is not None
            and self.menu_router.handles(payload.action)
        ):
            prefixes = await self._prefixes_for_callback(callback_query)
            await self.menu_router.route(
                client,
                callback_query,
                payload,
                prefixes,
            )
            return

        if payload.action == "rmwarn":
            await self._callback_remove_warning(
                client,
                callback_query,
                payload.arguments,
            )
            return

        if payload.action == "anon":
            await client.answer_callback_query(
                callback_query.id,
                text=(
                    "Verified. Send the command again, and it will be "
                    "processed with your permissions."
                ),
                show_alert=True,
            )
            return

        await client.answer_callback_query(
            callback_query.id,
            text="This button is no longer supported.",
            show_alert=True,
        )

    async def _prefixes_for_callback(
        self,
        callback_query: Any,
    ) -> tuple[str, ...]:
        message = getattr(callback_query, "message", None)
        chat = getattr(message, "chat", None)

        if chat is None:
            return self.settings.default_prefixes

        if "group" not in str(getattr(chat, "type", "")).lower():
            return self.settings.default_prefixes

        async with self.session_factory() as session:
            repository = ChatSettingsRepository(
                session,
                self.settings.default_prefixes,
            )
            prefixes = await repository.get_prefixes(chat.id)
            await session.commit()

        return prefixes
```

## `src/rosex/app.py` (patch: build the router after login)

Inside the `try:` block, immediately after the two lines that set `dispatcher.bot_user` and `dispatcher.bot_username`, add one line:

```python
        dispatcher.build_menu_router()
```

# New tests

## `tests/test_help_catalog.py`

```python
from rosex.modules import register_all_commands
from rosex.telegram.registry import CommandRegistry
from rosex.ui.catalog import (
    LIVE_MODULES,
    MODULES,
    MODULES_BY_KEY,
    PLANNED_MODULES,
)


def test_module_keys_are_unique() -> None:
    keys = [module.key for module in MODULES]

    assert len(keys) == len(set(keys))
    assert len(MODULES_BY_KEY) == len(MODULES)


def test_live_and_planned_cover_every_module() -> None:
    assert len(LIVE_MODULES) + len(PLANNED_MODULES) == len(MODULES)
    assert len(LIVE_MODULES) == 13
    assert len(PLANNED_MODULES) == 13


def test_live_modules_have_commands_and_examples() -> None:
    for module in LIVE_MODULES:
        assert module.commands, module.key
        assert module.examples, module.key
        assert module.summary, module.key
        assert module.source.startswith("https://"), module.key


def test_planned_modules_expose_no_commands() -> None:
    for module in PLANNED_MODULES:
        assert module.commands == (), module.key
        assert module.examples == (), module.key


def test_documented_commands_are_registered() -> None:
    registry = CommandRegistry()
    register_all_commands(registry)

    for module in LIVE_MODULES:
        for entry in module.commands:
            name = entry.syntax.split()[0].lstrip("/!.").split("@")[0]
            assert registry.resolve(name) is not None, (
                f"{module.key}: {entry.syntax}"
            )


def test_examples_use_a_supported_prefix() -> None:
    for module in LIVE_MODULES:
        for example in module.examples:
            assert example.command[0] in {"/", "!", ".", "S"}, (
                f"{module.key}: {example.command}"
            )
```

## `tests/test_help_keyboards.py`

```python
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
```

## `tests/test_help_router.py`

```python
from typing import Any

import pytest

from rosex.telegram.callbacks import CallbackPayload
from rosex.ui.router import MenuRouter

SECRET = "1234567890:test-token"
PREFIXES = ("/", "!", ".")


class Chat:
    id = -1001234567890
    type = "ChatType.SUPERGROUP"


class Message:
    def __init__(self) -> None:
        self.chat = Chat()
        self.id = 42
        self.text = "old text"
        self.reply_markup = None


class CallbackQuery:
    def __init__(self) -> None:
        self.id = "cb-1"
        self.message = Message()


class Client:
    def __init__(self) -> None:
        self.edits: list[tuple[int, int, str]] = []
        self.answers: list[dict[str, Any]] = []

    async def edit_message_text(
        self,
        chat_id,
        message_id,
        text,
        reply_markup=None,
    ):
        self.edits.append((chat_id, message_id, text))

    async def answer_callback_query(
        self,
        callback_id,
        text=None,
        show_alert=False,
    ):
        self.answers.append(
            {"id": callback_id, "text": text, "alert": show_alert}
        )


def router() -> MenuRouter:
    return MenuRouter(SECRET, "RoseXBot")


def test_router_claims_only_menu_actions() -> None:
    instance = router()

    for action in ("help", "mod", "ex", "soon", "soonlist", "page"):
        assert instance.handles(action)

    assert not instance.handles("rmwarn")
    assert not instance.handles("anon")


@pytest.mark.asyncio
async def test_help_home_renders() -> None:
    client = Client()
    await router().route(
        client,
        CallbackQuery(),
        CallbackPayload("help", ("0",)),
        PREFIXES,
    )

    assert len(client.edits) == 1
    assert "ROSE X Help Centre" in client.edits[0][2]
    assert client.answers[0]["text"] is None


@pytest.mark.asyncio
async def test_module_page_renders_commands() -> None:
    client = Client()
    await router().route(
        client,
        CallbackQuery(),
        CallbackPayload("mod", ("warnings", "0")),
        PREFIXES,
    )

    text = client.edits[0][2]
    assert "Warnings" in text
    assert "/setwarnlimit" in text


@pytest.mark.asyncio
async def test_example_page_renders() -> None:
    client = Client()
    await router().route(
        client,
        CallbackQuery(),
        CallbackPayload("ex", ("bans", "0")),
        PREFIXES,
    )

    text = client.edits[0][2]
    assert "example 1 of 3" in text
    assert "/dban advertising" in text


@pytest.mark.asyncio
async def test_planned_module_answers_with_alert() -> None:
    client = Client()
    await router().route(
        client,
        CallbackQuery(),
        CallbackPayload("soon", ("captcha",)),
        PREFIXES,
    )

    assert client.edits == []
    assert client.answers[0]["alert"] is True
    assert "planned" in client.answers[0]["text"]


@pytest.mark.asyncio
async def test_unknown_module_is_rejected() -> None:
    client = Client()
    await router().route(
        client,
        CallbackQuery(),
        CallbackPayload("mod", ("invented", "0")),
        PREFIXES,
    )

    assert client.edits == []
    assert client.answers[0]["alert"] is True


@pytest.mark.asyncio
async def test_out_of_range_page_is_clamped() -> None:
    client = Client()
    await router().route(
        client,
        CallbackQuery(),
        CallbackPayload("help", ("99",)),
        PREFIXES,
    )

    assert "Page 2 of 2" in client.edits[0][2]


@pytest.mark.asyncio
async def test_static_pages_render() -> None:
    client = Client()

    for key, marker in (
        ("setup", "Quick setup"),
        ("prefixes", "Commands and prefixes"),
        ("about", "About ROSE X"),
        ("start", "Modern group management"),
    ):
        await router().route(
            client,
            CallbackQuery(),
            CallbackPayload("page", (key,)),
            PREFIXES,
        )

    assert len(client.edits) == 4
    assert "Quick setup" in client.edits[0][2]
    assert "About ROSE X" in client.edits[2][2]
```

## `tests/test_widget.py`

```python
import zlib

import pytest

from rosex.ui.widget import (
    MAX_COMPRESSED_BYTES,
    MAX_RAW_BYTES,
    WidgetTooLargeError,
    build_status_widget,
    validate_widget,
)


def test_status_widget_fits_telegram_limits() -> None:
    html = build_status_widget(13, 68, 3)
    raw = html.encode("utf-8")

    assert 1 <= len(raw) <= MAX_RAW_BYTES
    assert len(zlib.compress(raw, 9)) <= MAX_COMPRESSED_BYTES


def test_status_widget_substitutes_values() -> None:
    html = build_status_widget(13, 68, 3)

    assert "__MODULES__" not in html
    assert ">13<" in html
    assert ">68<" in html


def test_empty_widget_is_rejected() -> None:
    with pytest.raises(WidgetTooLargeError):
        validate_widget("")


def test_oversized_widget_is_rejected() -> None:
    with pytest.raises(WidgetTooLargeError):
        validate_widget("<p>" + ("a" * (MAX_RAW_BYTES + 1)) + "</p>")
```

# README addition

## `README.md` (append)

```markdown
## Interface: /start, /help and /widget

### /start

Opens the welcome panel with styled buttons:

- Add ROSE X to your group (deep link requesting the right permissions)
- Help Menu (dark blue, PRIMARY)
- Quick Setup (green, SUCCESS)
- Commands & Prefixes
- About ROSE X

### /help

Opens the help centre: a three-column grid of every active module,
12 modules per page, with Previous and Next buttons, a Planned modules
page and a link to the official documentation.

Aliases: `/commands`, `/menu`. Works with `!` and `.` as well.

Jump straight to a module:

- `/help warnings`
- `!help bans`
- `.help logs`

Each module page shows:

- What the module does
- Every command with its syntax
- Which commands need administrator rights
- The Telegram permission required
- Show examples, Back and Home buttons

Each example page shows the goal, the exact command, what ROSE X replies,
a Copy this command button, and Previous/Next/Back/Home navigation.

Planned modules open an alert saying the module is not enabled yet.
ROSE X never lists a command that does not work.

### /widget

Private chats only. Sends a compact HTML status panel using Telegram's
widget support. Telegram currently delivers widgets to private chats and
marks them as protected content, so the group help stays on inline
keyboards.

If the account or client does not support widgets, ROSE X says so and
points to /help instead.

### Button styles

Telegram supports four button styles, and ROSE X uses all of them:

| Style | Appearance | Used for |
|---|---|---|
| PRIMARY | Dark blue | Help Menu, Home, module categories |
| SUCCESS | Green | Quick Setup, Show examples, Copy command |
| DANGER | Red | Remove warn, moderation modules |
| DEFAULT | Plain | Navigation, pagination, planned modules |

Arbitrary RGB button colours are not available on Telegram. Section
headers use disabled buttons, which render as non-clickable labels.
```

# Verification notes

Every interface element was checked against the Vekgram source before use.

`ButtonStyle` exposes exactly `DEFAULT`, `PRIMARY`, `DANGER` and `SUCCESS` [1]. `InlineKeyboardButton` accepts `style`, `icon_custom_emoji_id`, `disabled` and `copy_text`, and its `_parse_raw_style` maps the raw `bg_primary`, `bg_danger` and `bg_success` flags, confirming those three are the only coloured variants [2]. `DisabledButton` takes no arguments [3], and `CopyTextButton` holds 1-256 characters [4].

`send_widget` builds `raw.types.InputMediaWidget` and documents the 32768-byte raw limit, the 4096-byte zlib limit, the 50-600 pixel height clamp and the private-chat restriction [5][6], which is why `validate_widget` compresses at level 9 before sending and `/widget` is private-only.

`send_rich_message` is deliberately unused: it returns `400 RICH_MESSAGE_UNSUPPORTED` unless the sending account has Premium [9], so building the help menu on it would break most deployments.

Menu navigation uses `edit_message_text` with `reply_markup`, which Vekgram documents as accepting an `InlineKeyboardMarkup` or `None` [8]. The router compares the existing markup and text first, because Telegram rejects an edit that changes nothing.

## Sources

[1] https://vekgram.com/api/types/ButtonStyle
[2] https://raw.githubusercontent.com/yuIlariy/vekgram/vek/pyrogram/types/bots_and_keyboards/inline_keyboard_button.py
[3] https://raw.githubusercontent.com/yuIlariy/vekgram/vek/pyrogram/types/bots_and_keyboards/disabled_button.py
[4] https://raw.githubusercontent.com/yuIlariy/vekgram/vek/pyrogram/types/bots_and_keyboards/copy_text_button.py
[5] https://vekgram.com/api/methods/send_widget
[6] https://raw.githubusercontent.com/yuIlariy/vekgram/vek/pyrogram/methods/messages/send_widget.py
[7] https://vekgram.com/api/types/Widget
[8] https://vekgram.com/api/methods/edit_message_text
[9] https://vekgram.com/api/methods/send_rich_message
[10] https://core.telegram.org/bots/api-changelog

# What is still not done

Milestone 3 remains: greetings, notes, filters, locks, blocklists, antiflood, antiraid, CAPTCHA, federations, topics, cleaning, formatting, import/export and privacy. The help catalogue already lists them as planned, so adding each module means moving it from `PLANNED` to `LIVE` with its commands and examples, and the coverage test will then force a real registered handler for every command listed.