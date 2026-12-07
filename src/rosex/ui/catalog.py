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
            CommandEntry("/id", 'Displays the unique Telegram identifier of the current chat.'),
            CommandEntry("/id <reply>", 'Displays the Telegram user ID of the person whose message you replied to.'),
            CommandEntry("/id @username", "Looks up and displays a user's Telegram ID by username."),
            CommandEntry("/id 123456789", 'Displays the profile information associated with the specified Telegram user ID.'),
            CommandEntry("/info", 'Displays your Telegram profile and membership information.'),
            CommandEntry(
                "/info @username",
                'Displays the specified user’s name, Telegram ID, username, and status in this chat.',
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
            CommandEntry("/rules", 'Displays the rules currently configured for this group.'),
            CommandEntry(
                "/setrules <text>",
                'Updates the group rules using the supplied text or a replied-to message.',
                admin_only=True,
            ),
            CommandEntry(
                "/privaterules <on/off>",
                'Configures whether group rules are delivered privately rather than posted in the chat.',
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
            CommandEntry("/connect", 'Generates a button that lets you manage this group from the bot’s private chat.'),
            CommandEntry(
                "/connect <chat id>",
                'Connects your private conversation with the group you administer, using its chat ID.',
            ),
            CommandEntry("/connection", 'Displays the group currently connected to your private chat.'),
            CommandEntry("/reconnect", 'Verifies or restores your most recent group connection.'),
            CommandEntry("/disconnect", 'Ends the active connection between your private chat and the group.'),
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
                'Adds the specified user to this chat’s approved-member list, optionally recording a reason.',
                admin_only=True,
            ),
            CommandEntry(
                "/unapprove <user>",
                'Revokes the specified user’s approved status in this chat.',
                admin_only=True,
            ),
            CommandEntry("/approval <user>", 'Displays whether the specified user is approved in this chat.'),
            CommandEntry("/approved", 'Displays the list of members currently approved in this chat.'),
            CommandEntry(
                "/unapproveall",
                'Revokes approved status from every user in this chat.',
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
            CommandEntry("/ban <user> [reason]", 'Permanently bans the specified user from this chat.', admin_only=True),
            CommandEntry(
                "/tban <user> <time> [reason]",
                'Temporarily bans the specified user for the configured duration.',
                admin_only=True,
            ),
            CommandEntry(
                "/dban [reason]",
                'Deletes the replied-to message and bans the user who sent it.',
                admin_only=True,
            ),
            CommandEntry(
                "/sban <user>",
                'Bans the specified user without a public action notice and deletes the command message.',
                admin_only=True,
            ),
            CommandEntry("/unban <user>", 'Lifts the ban on the specified user, allowing them to rejoin if they choose.', admin_only=True),
            CommandEntry("/mute <user>", 'Restricts the specified user from sending messages in this chat.', admin_only=True),
            CommandEntry(
                "/tmute <user> <time>",
                'Temporarily restricts the specified user from sending messages for the given duration.',
                admin_only=True,
            ),
            CommandEntry("/unmute <user>", 'Restores the specified user’s permission to send messages in this chat.', admin_only=True),
            CommandEntry(
                "/kick <user>",
                'Removes the specified user from the group without permanently banning them.',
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
                'Issues a warning to the specified user and optionally records the reason.',
                admin_only=True,
            ),
            CommandEntry(
                "/dwarn [reason]",
                'Deletes the replied-to message and issues a warning to its sender.',
                admin_only=True,
            ),
            CommandEntry("/swarn <user>", 'Issues a warning without displaying the usual public action notice.', admin_only=True),
            CommandEntry(
                "/rmwarn <user>",
                'Removes the specified user’s most recently recorded warning.',
                admin_only=True,
            ),
            CommandEntry(
                "/resetwarn <user>",
                'Clears all recorded warnings for the specified user.',
                admin_only=True,
            ),
            CommandEntry("/warns <user>", 'Displays the warning history for the specified user.'),
            CommandEntry("/warnings", 'Displays the current warning settings for this group.'),
            CommandEntry(
                "/setwarnlimit <number>",
                'Configures the number of warnings a user may receive before automatic action is taken. The default limit is 3.',
                admin_only=True,
            ),
            CommandEntry(
                "/setwarnmode <mode> [time]",
                'Selects the action taken when the warning limit is reached: kick, ban, mute, temporary ban (tban), or temporary mute (tmute). The default is ban.',
                admin_only=True,
            ),
            CommandEntry(
                "/setwarntime <time/off>",
                'Configures how long warnings remain active before they expire; use off to disable expiration.',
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
            CommandEntry("/report", 'Submits the replied-to message for administrator review.'),
            CommandEntry("@admin", 'Functions as an alias for /report and submits the replied-to message for administrator review.'),
            CommandEntry(
                "/reports <on/off>",
                'Enables or disables member-submitted reports in this group.',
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
            CommandEntry("/del", 'Deletes the message you replied to.', admin_only=True),
            CommandEntry(
                "/purge",
                'Deletes the replied-to message and subsequent messages within the supported purge range.',
                admin_only=True,
            ),
            CommandEntry(
                "/purge <number>",
                'Deletes the specified number of messages, starting from the replied-to message.',
                admin_only=True,
            ),
            CommandEntry(
                "/spurge",
                'Performs the purge without sending a completion notice.',
                admin_only=True,
            ),
            CommandEntry(
                "/purgefrom",
                'Marks the starting message for a range-based purge operation.',
                admin_only=True,
            ),
            CommandEntry(
                "/purgeto",
                'Marks the ending message and deletes the selected message range.',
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
            CommandEntry("/pin", 'Pins the replied-to message without notifying group members.', admin_only=True),
            CommandEntry(
                "/pin loud",
                'Pins the replied-to message and notifies group members about the pin.',
                admin_only=True,
            ),
            CommandEntry(
                "/permapin <text>",
                'Publishes the supplied text as a new message and pins it to the group.',
                admin_only=True,
            ),
            CommandEntry("/unpin", 'Unpins the most recently pinned message or the message you replied to.', admin_only=True),
            CommandEntry("/unpinall", 'Removes all currently pinned messages from the group.', admin_only=True),
            CommandEntry(
                "/antichannelpin <on/off>",
                'Prevents posts from the linked channel from being automatically pinned.',
                admin_only=True,
            ),
            CommandEntry(
                "/cleanlinked <on/off>",
                'Automatically deletes posts forwarded from the linked channel.',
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
                'Promotes the specified member using only the administrator privileges available to you and ROSE X.',
                admin_only=True,
            ),
            CommandEntry("/demote <user>", 'Revokes the specified member’s administrator privileges.', admin_only=True),
            CommandEntry("/adminlist", 'Displays the group owner, administrators, and administrator bots.'),
            CommandEntry(
                "/adminerror <on/off>",
                'Controls whether permission-related errors are displayed to users.',
                admin_only=True,
            ),
            CommandEntry(
                "/anonadmin <on/off>",
                'Configures whether anonymous administrator actions are accepted without additional verification.',
                admin_only=True,
            ),
            CommandEntry(
                "/admincache",
                'Refreshes ROSE X’s cached administrator list using the current Telegram group permissions.',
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
                'Starts log-channel setup; send this command in the target channel and then forward its message to the group.',
                admin_only=True,
            ),
            CommandEntry("/logchannel", 'Displays the log channel currently configured for this group.', admin_only=True),
            CommandEntry("/logcategories", 'Displays the available logging categories.', admin_only=True),
            CommandEntry("/log <categories>", 'Enables logging for the specified categories.', admin_only=True),
            CommandEntry("/nolog <categories>", 'Disables logging for the specified categories.', admin_only=True),
            CommandEntry("/unsetlog", 'Disables log-channel reporting for this group and removes its current log configuration.', admin_only=True),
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
            CommandEntry("/disable <command>", 'Disables the specified command for this group.', admin_only=True),
            CommandEntry("/enable <command>", 'Re-enables the specified command in this group.', admin_only=True),
            CommandEntry("/disabled", 'Displays all commands currently disabled in this group.'),
            CommandEntry("/disableable", 'Displays the commands supported by the command-disabling feature.'),
            CommandEntry(
                "/disabledel <on/off>",
                'Controls whether disabled command messages are automatically deleted when members use them.',
                admin_only=True,
            ),
            CommandEntry(
                "/disableadmin <on/off>",
                'Controls whether command restrictions also apply to administrators.',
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
            CommandEntry("/welcome <on/off>", 'Enables or disables welcome messages, or previews the current welcome configuration.', admin_only=True),
            CommandEntry("/setwelcome <text>", 'Sets the custom message sent when a new member joins the group.', admin_only=True),
            CommandEntry("/resetwelcome", 'Restores the default welcome message.', admin_only=True),
            CommandEntry("/goodbye <on/off>", 'Enables or disables goodbye messages, or previews the current goodbye configuration.', admin_only=True),
            CommandEntry("/setgoodbye <text>", 'Sets the custom message sent when a member leaves the group.', admin_only=True),
            CommandEntry("/resetgoodbye", 'Restores the default goodbye message.', admin_only=True),
            CommandEntry("/cleanwelcome <on/off>", 'Controls whether previous welcome messages are automatically removed.', admin_only=True),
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
            CommandEntry("/flood", 'Displays the current antiflood configuration for this group.', admin_only=True),
            CommandEntry("/setflood <number/off>", 'Configures the consecutive-message threshold that triggers antiflood protection; use off to disable it.', admin_only=True),
            CommandEntry("/setfloodtimer <number> <duration>", 'Configures the message-count threshold and time window used by timed antiflood protection.', admin_only=True),
            CommandEntry("/setfloodmode <mode>", 'Selects the moderation action applied when antiflood protection is triggered.', admin_only=True),
            CommandEntry("/clearflood <on/off>", 'Controls whether all messages in a detected flood burst are deleted.', admin_only=True),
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
            CommandEntry("/antiraid", 'Displays the current AntiRaid status and configuration.', admin_only=True),
            CommandEntry("/antiraid on", 'Activates AntiRaid using the configured default duration.', admin_only=True),
            CommandEntry("/antiraid <duration>", 'Activates AntiRaid for the specified duration.', admin_only=True),
            CommandEntry("/antiraid off", 'Deactivates AntiRaid protection.', admin_only=True),
            CommandEntry("/raidtime <duration>", 'Configures the default duration for which AntiRaid remains active.', admin_only=True),
            CommandEntry("/raidactiontime <duration>", 'Configures how long raid-related temporary bans remain in effect.', admin_only=True),
            CommandEntry("/autoantiraid <number/off>", 'Configures automatic raid detection using the specified join threshold; use off to disable it.', admin_only=True),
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
            CommandEntry("/locks", 'Displays the content restrictions currently enabled in this group.', admin_only=True),
            CommandEntry("/locks list", 'Displays all supported content-lock types.', admin_only=True),
            CommandEntry("/locktypes", 'Lists the content types supported by the lock system.'),
            CommandEntry("/lock <type>", 'Enables the specified content restriction.', admin_only=True),
            CommandEntry("/lock <type> ### <reason> {ban}", 'Configures a custom response, reason, or moderation action for the specified lock type.', admin_only=True),
            CommandEntry("/unlock <type>", 'Disables the specified content restriction.', admin_only=True),
            CommandEntry("/lockwarns <on/off>", 'Controls whether users receive a warning when their content triggers a lock.', admin_only=True),
            CommandEntry("/allowlist <item>", 'Adds the specified URL, inline bot, sticker pack, or forwarding source to the allowlist.', admin_only=True),
            CommandEntry("/rmallowlist <item>", 'Removes the specified entry from the allowlist.', admin_only=True),
            CommandEntry("/rmallowlistall", 'Removes every entry from the allowlist.', admin_only=True),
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
            CommandEntry("/addblocklist <trigger> [reason]", 'Adds the specified word, phrase, or trigger to the group blocklist, optionally with a reason.', admin_only=True),
            CommandEntry('/addblocklist "<phrase>" [reason]', 'Adds the specified phrase as a blocklist trigger.', admin_only=True),
            CommandEntry('/addblocklist (one, two, "three words") <reason>', 'Adds multiple blocklist triggers in a single command, supporting quoted multi-word phrases.', admin_only=True),
            CommandEntry("/blocklist", 'Displays all triggers currently stored in the blocklist.', admin_only=True),
            CommandEntry("/rmblocklist <trigger>", 'Removes the specified trigger from the blocklist.', admin_only=True),
            CommandEntry("/rmblocklistall", 'Clears every trigger from the blocklist.', admin_only=True),
            CommandEntry("/blocklistmode <action>", 'Configures the default moderation action for blocklist matches.', admin_only=True),
            CommandEntry("/blocklistdelete <on/off>", 'Enables or disables automatic deletion of messages that match the blocklist.', admin_only=True),
            CommandEntry("/setblocklistreason <reason>", 'Sets the default moderation reason for blocklist actions.', admin_only=True),
            CommandEntry("/resetblocklistreason", 'Restores the default blocklist moderation reason.', admin_only=True),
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
            CommandEntry("/save <word> <note>", 'Stores the specified note under the supplied keyword for later retrieval.', admin_only=True),
            CommandEntry("/get <word>", 'Displays the note saved under the specified keyword.'),
            CommandEntry("#<word>", 'Retrieves the saved note associated with the specified hashtag.'),
            CommandEntry("/notes", 'Displays the keywords of notes currently saved in this chat.'),
            CommandEntry("/clear <word>", 'Deletes the note stored under the specified keyword.', admin_only=True),
            CommandEntry("/clearall", 'Deletes all notes stored for this chat.', admin_only=True),
            CommandEntry("/privatenotes <on/off>", 'Controls whether requested notes are delivered in a private conversation.', admin_only=True),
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
            CommandEntry('/filter <word> <reply>', 'Creates an automatic reply filter for the specified trigger and response.', admin_only=True),
            CommandEntry('/filter "<phrase>" <reply>', 'Creates a filter that matches the specified phrase and sends the configured response.', admin_only=True),
            CommandEntry("/filters", 'Displays all filters currently configured in this chat.'),
            CommandEntry("/stop <word>", 'Deletes the filter associated with the specified trigger.', admin_only=True),
            CommandEntry("/stopall", 'Deletes all filters configured for this chat.', admin_only=True),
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
            CommandEntry("/newfed <name>", 'Creates a federation for sharing moderation actions across participating groups.'),
            CommandEntry("/renamefed <name>", 'Changes the name of the federation you own.'),
            CommandEntry("/delfed", 'Permanently deletes the federation you own, subject to federation-service permissions.'),
            CommandEntry("/joinfed <id>", 'Adds this group to the specified federation, subject to administrator permissions.', admin_only=True),
            CommandEntry("/leavefed", 'Removes this group from its currently joined federation.', admin_only=True),
            CommandEntry("/quietfed <on/off>", 'Enables or disables notifications about federation bans.', admin_only=True),
            CommandEntry("/fban <user> [reason]", 'Bans the specified user across groups participating in the federation, optionally recording a reason.'),
            CommandEntry("/unfban <user>", 'Lifts the specified user’s federation-wide ban.'),
            CommandEntry("/fedinfo", 'Displays the details of the federation associated with your request.'),
            CommandEntry("/fedadmins", 'Displays the administrators assigned to the current federation.'),
            CommandEntry("/chatfed", 'Displays the federation currently associated with this chat.'),
            CommandEntry("/myfeds", 'Displays the federations you own or participate in.'),
            CommandEntry("/fedpromote <user>", 'Promotes the specified user to federation administrator, if permitted.'),
            CommandEntry("/feddemote <user>", 'Revokes federation administrator privileges from the specified user.'),
            CommandEntry("/feddemoteme", 'Removes your own federation administrator privileges.'),
            CommandEntry("/fedreason <on/off>", 'Enables or disables the requirement to provide a reason for federation bans.'),
            CommandEntry("/fednotif <on/off>", 'Enables or disables federation-owner notifications.'),
            CommandEntry("/setfedlog <chat>", 'Configures the specified chat as the federation log destination.'),
            CommandEntry("/unsetfedlog", 'Disables logging for the current federation.'),
            CommandEntry("/fbanlist", 'Exports the federation’s current ban list.'),
            CommandEntry("/importfbans <file>", 'Imports federation bans from the specified file, subject to validation.'),
            CommandEntry("/subfed <id>", 'Subscribes to updates from the specified federation.'),
            CommandEntry("/unsubfed <id>", 'Cancels your subscription to the specified federation.'),
            CommandEntry("/fedsubs", 'Displays the federations you are currently subscribed to.'),
            CommandEntry("/fedstat <user>", 'Displays whether the specified user is banned within the federation.'),
            CommandEntry("/fbanstat <user>", 'Displays detailed federation-ban information for the specified user.'),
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
            CommandEntry("/actiontopic <topic id>", 'Displays the current action topic or sets it to the specified topic ID.', admin_only=True),
            CommandEntry("/setactiontopic <topic id>", 'Sets the specified forum topic as the destination for moderation and bot actions.', admin_only=True),
            CommandEntry("/newtopic <name>", 'Creates a new forum topic with the specified name.', admin_only=True),
            CommandEntry("/renametopic <name>", 'Renames the currently active forum topic.', admin_only=True),
            CommandEntry("/closetopic", 'Closes the current forum topic to prevent further discussion.', admin_only=True),
            CommandEntry("/reopentopic", 'Reopens the current forum topic for discussion.', admin_only=True),
            CommandEntry("/deletetopic", 'Deletes the current forum topic.', admin_only=True),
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
            CommandEntry("/cleancommand <type>", 'Configures which command messages should be automatically deleted.', admin_only=True),
            CommandEntry("/keepcommand <type>", 'Exempts the specified command messages from automatic cleanup.', admin_only=True),
            CommandEntry("/cleancommandtypes", 'Displays the available command-message cleanup categories.'),
            CommandEntry("/cleanservice <type>", 'Enables automatic deletion of the specified Telegram service messages.', admin_only=True),
            CommandEntry("/nocleanservice <type>", 'Disables automatic deletion for the specified service-message type.', admin_only=True),
            CommandEntry("/cleanservicetypes", 'Displays the available Telegram service-message cleanup categories.'),
            CommandEntry("/cleanmsg <type>", 'Enables automatic deletion of the specified bot messages.', admin_only=True),
            CommandEntry("/keepmsg <type>", 'Exempts the specified bot messages from automatic cleanup.', admin_only=True),
            CommandEntry("/cleanmsgtypes", 'Displays the available bot-message cleanup categories.'),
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
            CommandEntry("/export", 'Generates an export of the supported configuration settings for this chat.', admin_only=True),
            CommandEntry("/import", 'Imports supported settings from the supplied configuration file.', admin_only=True),
            CommandEntry("/reset", 'Resets the supported settings previously imported into this chat.', admin_only=True),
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
        commands=(CommandEntry("/privacy", 'Displays the privacy information and data-management options available to you.'),),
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
        commands=(CommandEntry("/setlang <language>", 'Sets the language ROSE X uses for responses and supported messages in this group.', admin_only=True),),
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
            CommandEntry("/bot2bot <off/admin/all>", 'Configures which bot accounts are permitted to trigger bot-to-bot commands.', admin_only=True),
            CommandEntry("/bot2botskipreview <on/off>", 'Enables or disables review bypass for trusted bot accounts.', admin_only=True),
            CommandEntry("/silentactions <on/off>", 'Enables or disables silent execution of supported automated actions.', admin_only=True),
            CommandEntry("/echo <text>", 'Sends the supplied text using ROSE X’s supported formatting.', admin_only=True),
            CommandEntry("/say <text>", 'Provides an alternative command name for /echo.', admin_only=True),
            CommandEntry("/broadcast <text>", 'Broadcasts the supplied message to chats registered for bot-owner announcements.'),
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
