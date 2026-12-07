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
        state=ModuleState.LIVE,
        style=ButtonStyle.SUCCESS,
        summary=(
            "Welcome new members and bid farewell to those who leave, with "
            "formatting, buttons and media."
        ),
        commands=(
            CommandEntry("/welcome <on/off>", "Toggle or preview welcomes.", admin_only=True),
            CommandEntry("/setwelcome <text>", "Set a custom welcome.", admin_only=True),
            CommandEntry("/resetwelcome", "Restore the default welcome.", admin_only=True),
            CommandEntry("/goodbye <on/off>", "Toggle or preview goodbyes.", admin_only=True),
            CommandEntry("/setgoodbye <text>", "Set a custom goodbye.", admin_only=True),
            CommandEntry("/resetgoodbye", "Restore the default goodbye.", admin_only=True),
            CommandEntry("/cleanwelcome <on/off>", "Remove old greetings.", admin_only=True),
        ),
        examples=(
            Example(
                "Greet new members by name",
                "/setwelcome Hey {first}, welcome to {chatname}!",
                "The welcome message has been updated.",
            ),
            Example(
                "Add a rules button to the welcome",
                "/setwelcome Welcome! [Rules](buttonurl://#rules)",
                "New members see the text with a tappable Rules button.",
            ),
            Example(
                "Keep the chat tidy",
                "/cleanwelcome on",
                "Welcome cleaning is now enabled.",
            ),
        ),
        permission_note="Requires the Change Group Info right.",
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
        state=ModuleState.LIVE,
        style=ButtonStyle.DANGER,
        summary="Punish members who send too many messages consecutively or within a time window.",
        commands=(
            CommandEntry("/flood", "Show antiflood settings.", admin_only=True),
            CommandEntry("/setflood <number/off>", "Set consecutive-message antiflood.", admin_only=True),
            CommandEntry("/setfloodtimer <number> <duration>", "Set timed antiflood.", admin_only=True),
            CommandEntry("/setfloodmode <mode>", "Set the punishment.", admin_only=True),
            CommandEntry("/clearflood <on/off>", "Delete the full flood burst.", admin_only=True),
        ),
        examples=(
            Example("Mute after five consecutive messages", "/setflood 5", "The fifth extra flood message triggers punishment."),
            Example("Detect rapid spam", "/setfloodtimer 5 10s", "More than five messages in ten seconds triggers punishment."),
            Example("Mute for ten minutes", "/setfloodmode tmute 10m", "Antiflood mode set to tmute."),
        ),
        permission_note="Admins and approved users are exempt.",
        source="https://missrose.org/docs/anti-spam/antiflood",
    ),
    HelpModule(
        key="antiraid",
        title="AntiRaid",
        state=ModuleState.LIVE,
        style=ButtonStyle.DANGER,
        summary="Temporarily ban new joiners while a raid is active.",
        commands=(
            CommandEntry("/antiraid", "Show AntiRaid status.", admin_only=True),
            CommandEntry("/antiraid on", "Enable AntiRaid using the default duration.", admin_only=True),
            CommandEntry("/antiraid <duration>", "Enable AntiRaid for a custom duration.", admin_only=True),
            CommandEntry("/antiraid off", "Disable AntiRaid.", admin_only=True),
            CommandEntry("/raidtime <duration>", "Set the default active duration.", admin_only=True),
            CommandEntry("/raidactiontime <duration>", "Set the temporary-ban duration.", admin_only=True),
            CommandEntry("/autoantiraid <number/off>", "Enable automatic raid detection.", admin_only=True),
        ),
        examples=(
            Example("Enable for six hours", "/antiraid 6h", "AntiRaid is now active for 6h."),
            Example("Ban raid joiners for three hours", "/raidactiontime 3h", "Raid action duration set to 3h."),
            Example("Auto-enable after ten joins", "/autoantiraid 10", "AntiRaid will activate after 10 joins in one minute."),
        ),
        permission_note="Requires Ban Users. Approved users and admins are exempt.",
        source="https://missrose.org/docs/anti-spam/antiraid",
    ),
    HelpModule(
        key="locks",
        title="Locks",
        state=ModuleState.LIVE,
        style=ButtonStyle.DANGER,
        summary="Delete and act on locked content types before blocklists run.",
        commands=(
            CommandEntry("/locks", "Show enabled locks.", admin_only=True),
            CommandEntry("/locks list", "Show every supported lock type.", admin_only=True),
            CommandEntry("/locktypes", "List supported lock types."),
            CommandEntry("/lock <type>", "Enable a lock.", admin_only=True),
            CommandEntry("/lock <type> ### <reason> {ban}", "Set a custom lock action.", admin_only=True),
            CommandEntry("/unlock <type>", "Disable a lock.", admin_only=True),
            CommandEntry("/lockwarns <on/off>", "Warn users when locks match.", admin_only=True),
            CommandEntry("/allowlist <item>", "Allow a URL, inline bot, pack or forward source.", admin_only=True),
            CommandEntry("/rmallowlist <item>", "Remove an allowlist item.", admin_only=True),
            CommandEntry("/rmallowlistall", "Clear the allowlist.", admin_only=True),
        ),
        examples=(
            Example("Stop invite links", "/lock invitelink ### No invite links. {tmute 10m}", "Invite links are deleted and the sender is muted."),
            Example("Allow one domain", "/allowlist wikipedia.org", "Wikipedia links bypass URL/button/invite-related locks."),
            Example("Warn instead of only deleting", "/lockwarns on", "Lock matches now issue a warning."),
        ),
        permission_note="Requires Delete Messages. Custom punishments require ROSE X to have Ban Users.",
        source="https://missrose.org/docs/anti-spam/locks",
    ),
    HelpModule(
        key="blocklists",
        title="Blocklists",
        state=ModuleState.LIVE,
        style=ButtonStyle.DANGER,
        summary="Delete and punish messages matching blocked words, phrases, packs or sources.",
        commands=(
            CommandEntry("/addblocklist <trigger> [reason]", "Add a blocklist item.", admin_only=True),
            CommandEntry('/addblocklist "<phrase>" [reason]', "Add a phrase trigger.", admin_only=True),
            CommandEntry('/addblocklist (one, two, "three words") <reason>', "Add several triggers.", admin_only=True),
            CommandEntry("/blocklist", "List blocklist items.", admin_only=True),
            CommandEntry("/rmblocklist <trigger>", "Remove an item.", admin_only=True),
            CommandEntry("/rmblocklistall", "Remove all items.", admin_only=True),
            CommandEntry("/blocklistmode <action>", "Set default mode.", admin_only=True),
            CommandEntry("/blocklistdelete <on/off>", "Toggle deleting matches.", admin_only=True),
            CommandEntry("/setblocklistreason <reason>", "Set default reason.", admin_only=True),
            CommandEntry("/resetblocklistreason", "Reset default reason.", admin_only=True),
        ),
        examples=(
            Example("Mute profanity for one minute", '/addblocklist "stupid" Be respectful. {tmute 1m}', "The match is deleted and the user is muted."),
            Example("Block PDF files", "/addblocklist file:*.pdf No PDFs here.", "Matching documents are deleted."),
            Example("Default to warnings", "/blocklistmode warn", "Future blocklist matches issue warnings."),
        ),
        permission_note="Admins and approved users are exempt. Locks run before blocklists.",
        source="https://missrose.org/docs/anti-spam/blocklists",
    ),
    HelpModule(
        key="notes",
        title="Notes",
        state=ModuleState.LIVE,
        style=ButtonStyle.PRIMARY,
        summary=(
            "Save reusable messages, media and button menus that anyone can "
            "recall by name or hashtag."
        ),
        commands=(
            CommandEntry("/save <word> <note>", "Save a note.", admin_only=True),
            CommandEntry("/get <word>", "Retrieve a note."),
            CommandEntry("#<word>", "Retrieve a note by hashtag."),
            CommandEntry("/notes", "List saved notes."),
            CommandEntry("/clear <word>", "Delete a note.", admin_only=True),
            CommandEntry("/clearall", "Delete every note.", admin_only=True),
            CommandEntry("/privatenotes <on/off>", "Send notes privately.", admin_only=True),
        ),
        examples=(
            Example(
                "Save a help note",
                "/save gethelp Visit our website for support.",
                "Saved note 'gethelp'.",
            ),
            Example(
                "Recall it like a hashtag",
                "#gethelp",
                "ROSE X replies with the saved note.",
            ),
            Example(
                "Save an image note",
                "/save logo   (as a reply to an image)",
                "The image is stored and recalled with /get logo.",
            ),
        ),
        permission_note="Saving and clearing need Change Group Info.",
        source="https://missrose.org/docs/notes",
    ),
    HelpModule(
        key="filters",
        title="Filters",
        state=ModuleState.LIVE,
        style=ButtonStyle.PRIMARY,
        summary=(
            "Reply automatically when a trigger word or phrase appears, with "
            "prefix, exact and multi-trigger matching."
        ),
        commands=(
            CommandEntry('/filter <word> <reply>', "Add a filter.", admin_only=True),
            CommandEntry('/filter "<phrase>" <reply>', "Filter a phrase.", admin_only=True),
            CommandEntry("/filters", "List active filters."),
            CommandEntry("/stop <word>", "Remove a filter.", admin_only=True),
            CommandEntry("/stopall", "Remove every filter.", admin_only=True),
        ),
        examples=(
            Example(
                "Answer a common question",
                "/filter rules Please read the pinned rules.",
                "Saved 1 filter: 'rules'.",
            ),
            Example(
                "Match several greetings at once",
                "/filter (hi, hello, hey) Hello! How can we help?",
                "Saved 3 filters: 'hi', 'hello', 'hey'.",
            ),
            Example(
                "Only match an exact message",
                "/filter exact:hi Please ask your question directly.",
                "The filter fires only when the whole message is 'hi'.",
            ),
        ),
        permission_note="Adding and removing filters need Change Group Info.",
        source="https://missrose.org/docs/filters",
    ),
    HelpModule(
        key="federations", title="Federations", state=ModuleState.LIVE,
        style=ButtonStyle.DANGER,
        summary="Share ban lists and federation administration across groups.",
        commands=(
            CommandEntry("/newfed <name>", "Create a federation."),
            CommandEntry("/renamefed <name>", "Rename your federation."),
            CommandEntry("/delfed", "Delete your federation."),
            CommandEntry("/joinfed <id>", "Join a federation.", admin_only=True),
            CommandEntry("/leavefed", "Leave the current federation.", admin_only=True),
            CommandEntry("/quietfed <on/off>", "Toggle federation-ban notices.", admin_only=True),
            CommandEntry("/fban <user> [reason]", "Federation-ban a user."),
            CommandEntry("/unfban <user>", "Remove a federation ban."),
            CommandEntry("/fedinfo", "Show federation details."),
            CommandEntry("/fedadmins", "List federation administrators."),
            CommandEntry("/chatfed", "Show this chat's federation."),
            CommandEntry("/myfeds", "List your federations."),
            CommandEntry("/fedpromote <user>", "Promote a federation admin."),
            CommandEntry("/feddemote <user>", "Demote a federation admin."),
            CommandEntry("/feddemoteme", "Demote yourself."),
            CommandEntry("/fedreason <on/off>", "Require federation-ban reasons."),
            CommandEntry("/fednotif <on/off>", "Toggle owner notifications."),
            CommandEntry("/setfedlog <chat>", "Set a federation log destination."),
            CommandEntry("/unsetfedlog", "Remove federation logging."),
            CommandEntry("/fbanlist", "Export federation bans."),
            CommandEntry("/importfbans <file>", "Import federation bans."),
            CommandEntry("/subfed <id>", "Subscribe to a federation."),
            CommandEntry("/unsubfed <id>", "Unsubscribe from a federation."),
            CommandEntry("/fedsubs", "List federation subscriptions."),
            CommandEntry("/fedstat <user>", "Show federation ban status."),
            CommandEntry("/fbanstat <user>", "Show federation ban details."),
        ),
        examples=(
            Example("Create a federation", "/newfed Community", "A new federation is created."),
            Example("Ban a user across joined chats", "/fban @username spam", "The user is banned in federation chats."),
            Example("Inspect federation details", "/fedinfo", "The federation information is displayed."),
        ),
        permission_note="Federation-owner and federation-admin actions are restricted by the federation service.",
        source="https://missrose.org/docs/federations",
    ),
    HelpModule(
        key="topics", title="Topics", state=ModuleState.LIVE,
        style=ButtonStyle.DEFAULT,
        summary="Manage Telegram forum topics and choose an action topic.",
        commands=(
            CommandEntry("/actiontopic <topic id>", "Show or set the action topic.", admin_only=True),
            CommandEntry("/setactiontopic <topic id>", "Set the action topic.", admin_only=True),
            CommandEntry("/newtopic <name>", "Create a forum topic.", admin_only=True),
            CommandEntry("/renametopic <name>", "Rename the current topic.", admin_only=True),
            CommandEntry("/closetopic", "Close the current topic.", admin_only=True),
            CommandEntry("/reopentopic", "Reopen the current topic.", admin_only=True),
            CommandEntry("/deletetopic", "Delete the current topic.", admin_only=True),
        ),
        examples=(
            Example("Create a topic", "/newtopic Announcements", "The topic is created."),
            Example("Set the current topic as the action topic", "/setactiontopic", "Moderation actions are sent to this topic."),
            Example("Close a discussion", "/closetopic", "The current topic is closed."),
        ),
        permission_note="Requires Manage Topics.",
        source="https://missrose.org/docs/topics",
    ),
    HelpModule(
        key="cleaning", title="Cleaning", state=ModuleState.LIVE,
        style=ButtonStyle.DEFAULT,
        summary="Remove selected command, service and bot messages automatically.",
        commands=(
            CommandEntry("/cleancommand <type>", "Set command messages to clean.", admin_only=True),
            CommandEntry("/keepcommand <type>", "Keep command messages.", admin_only=True),
            CommandEntry("/cleancommandtypes", "List command-cleaning types."),
            CommandEntry("/cleanservice <type>", "Clean selected service messages.", admin_only=True),
            CommandEntry("/nocleanservice <type>", "Stop cleaning service messages.", admin_only=True),
            CommandEntry("/cleanservicetypes", "List service-cleaning types."),
            CommandEntry("/cleanmsg <type>", "Clean selected bot messages.", admin_only=True),
            CommandEntry("/keepmsg <type>", "Keep selected bot messages.", admin_only=True),
            CommandEntry("/cleanmsgtypes", "List bot-message cleaning types."),
        ),
        examples=(
            Example("Clean administrative commands", "/cleancommand admin", "Admin command messages are cleaned."),
            Example("Clean service messages", "/cleanservice join", "Join service messages are cleaned."),
            Example("Clean bot replies", "/cleanmsg command", "Matching bot command replies are scheduled for deletion."),
        ),
        permission_note="Requires Change Group Info and Delete Messages.",
        source="https://missrose.org/docs/cleaning",
    ),

    HelpModule(
        key="importexport", title="Import/Export", state=ModuleState.LIVE,
        style=ButtonStyle.DEFAULT,
        summary="Export and restore supported group configuration data.",
        commands=(
            CommandEntry("/export", "Export the current chat configuration.", admin_only=True),
            CommandEntry("/import", "Import a configuration file.", admin_only=True),
            CommandEntry("/reset", "Reset supported imported settings.", admin_only=True),
        ),
        examples=(
            Example("Export group settings", "/export", "ROSE X prepares a configuration export."),
            Example("Import settings", "/import", "ROSE X validates and imports the supplied configuration."),
            Example("Reset imported data", "/reset", "The supported configuration reset is performed."),
        ),
        permission_note="Requires Change Group Info. Import/export covers the modules supported by the implementation.",
        source="https://missrose.org/docs/exports",
    ),
    HelpModule(
        key="privacy", title="Privacy", state=ModuleState.LIVE,
        style=ButtonStyle.DEFAULT,
        summary="Request information or deletion for data ROSE X stores about you.",
        commands=(CommandEntry("/privacy", "View privacy information and available requests."),),
        examples=(
            Example("Open privacy controls", "/privacy", "ROSE X shows the available privacy options."),
            Example("Request data handling", "/privacy", "A privacy request is recorded for review."),
        ),
        permission_note="Privacy requests are associated with the requesting Telegram user.",
        source="https://missrose.org/docs/privacy",
    ),
    HelpModule(
        key="languages", title="Languages", state=ModuleState.LIVE,
        style=ButtonStyle.DEFAULT,
        summary="Choose the language used by ROSE X in a group.",
        commands=(CommandEntry("/setlang <language>", "Set the group's language.", admin_only=True),),
        examples=(
            Example("Use British English", "/setlang EN-GB", "The group language is updated."),
            Example("Use another documented language code", "/setlang <code>", "ROSE X stores the selected language code."),
        ),
        permission_note="Requires Change Group Info.",
        source="https://missrose.org/docs/basics/languages",
    ),
    HelpModule(
        key="advanced", title="Advanced & Misc", state=ModuleState.LIVE,
        style=ButtonStyle.DEFAULT,
        summary="Control trusted bot-to-bot commands, silent actions and custom speech.",
        commands=(
            CommandEntry("/bot2bot <off/admin/all>", "Set bot-to-bot command policy.", admin_only=True),
            CommandEntry("/bot2botskipreview <on/off>", "Control review bypass for trusted bots.", admin_only=True),
            CommandEntry("/silentactions <on/off>", "Toggle silent automated actions.", admin_only=True),
            CommandEntry("/echo <text>", "Send formatted text.", admin_only=True),
            CommandEntry("/say <text>", "Alias for echo.", admin_only=True),
            CommandEntry("/broadcast <text>", "Send a bot-owner broadcast."),
        ),
        examples=(
            Example("Allow bot commands from admins", "/bot2bot admin", "Only administrator bots may trigger commands."),
            Example("Send a formatted announcement", "/echo Welcome to the group!", "ROSE X sends the formatted text."),
            Example("Broadcast to registered groups", "/broadcast Maintenance begins soon.", "The message is sent to registered chats."),
        ),
        permission_note="Bot-to-bot policy settings require group ownership. Broadcast is restricted to configured bot owners.",
        source="https://missrose.org/docs/advanced",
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
