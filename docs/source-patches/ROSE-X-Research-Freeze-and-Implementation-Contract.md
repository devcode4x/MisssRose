# ROSE X Research Freeze and Implementation Contract

## Executive summary

ROSE X will use **Python 3.12 and Vekgram 4.1.0**, with PostgreSQL for permanent data and Redis for counters, temporary verification state and distributed locks. Vekgram’s current source identifies version 4.1.0, requires Python 3.10 or newer, and documents Telegram Bot API 10.5 and MTProto TL layer 234 coverage [1][2][3].

The complete MissRose documentation structure has been crawled, including moderation, anti-spam, greetings, federations, formatting, cleaning, connections, topics, privacy and advanced bot-to-bot behaviour. Official announcements were reviewed separately and contain newer features not consistently described on every documentation page [5][6].

This document freezes the architecture, parsing rules, permission model, processing order and implementation gates. It does **not** claim that the complete Python repository or every MissRose-compatible command has been implemented or tested.

## 1. Verified framework decision

### Selected framework

| Item | Decision |
|---|---|
| Framework | Vekgram |
| Version | `4.1.0` |
| Python | `3.12` |
| Import style | `from vekgram import Client, filters` |
| Telegram protocol | MTProto |
| Documented compatibility | Bot API 10.5 concepts, TL layer 234 |
| Alternative framework | None selected because Vekgram currently meets the stated baseline |

Vekgram is an actively maintained Pyrogram-derived MTProto framework. The installed package must be pinned to `vekgram==4.1.0`. Pyrogram must not be installed beside it because both packages provide the same underlying module namespace [3][4].

A bot deployment requires:

- Telegram bot token from BotFather
- Telegram API ID
- Telegram API hash
- A persistent Vekgram session location
- PostgreSQL connection
- Redis connection

### Compatibility rule

ROSE X must not equate Vekgram’s advertised Bot API coverage with automatic implementation of every Telegram feature.

A Telegram capability can be listed as supported by ROSE X only after:

1. The relevant Vekgram type or client method has been located.
2. The method has been exercised using a bot account.
3. Required Telegram permissions have been identified.
4. Success and expected failure responses have tests.
5. The feature is present in the help interface.

Telegram Bot API 10.5 was published on 22 November 2026. It added bot settings, changes to `getMe`, callback-query modes and private-chat topic-sidebar behaviour, among other changes [2].

## 2. MissRose research status

### Documentation covered

The crawl covered the official MissRose pages for:

- Getting started and command usage
- User and chat information
- Group connections
- Languages and rules
- Administration and permission mapping
- Approvals
- Command disabling
- Log channels
- Purges and message deletion
- Pins
- Bans, temporary bans, mutes and kicks
- Reports
- Warnings
- Antiflood
- Antiraid
- CAPTCHA and join requests
- Locks
- Blocklists, blocklist modes and advanced matching
- Welcome and goodbye messages
- Notes
- Filters
- Federations
- Topics
- Command cleaning
- Service-message cleaning
- Bot-message cleaning
- Import and export
- Privacy controls
- Formatting and inline buttons
- Silent actions
- Bot-to-bot command execution
- Custom-clone echo, broadcast and message-cleaning features

MissRose maps commands to individual Telegram administrator rights instead of treating every administrator as equally privileged [7]. ROSE X must follow that model.

### Announcement-only or newer behaviour

Official announcements add the following requirements:

- Custom emoji-pack blocklists through reply-based `/addblocklist`
- Styled URL buttons using `primary`, `success` and `danger`
- Premium/custom emoji in saved messages
- Additional CleanService message types
- Dice triggers in filters
- Bot-authored messages visible to moderation processors
- Bot-to-bot command execution modes
- Administrative review before a bot-originated configuration command is executed
- `/bot2botskipreview` for explicitly trusted workflows
- Reaction locks
- Outside-member reaction locks
- Guest-bot locks
- Responsibility attribution to the user invoking a guest bot
- Muted and CAPTCHA-restricted users being unable to react
- Custom emoji, emoji-only and all-emoji lock types
- Bot-link locks
- Renaming the story lock to `forwardstory`
- CAPTCHA support for Telegram join requests
- Group owner and custom titles in `/adminlist`
- Federation-statistics filtering intended to reduce meaningless or retaliatory federation bans
- Custom-clone echo, broadcast, scheduled-message and bot-message-cleaning features [8][9][10][11][12]

These features must be represented in the coverage manifest even when they require a newer implementation path than the older documentation pages.

## 3. Current verified command inventory

This is the current normalised inventory of command names directly established from official documentation and announcements. It is not yet the final alias-and-argument manifest.

| Module | Verified commands or triggers |
|---|---|
| Information | `id`, `info` |
| Language | `setlang` |
| Rules | `rules`, `setrules`, `privaterules` |
| Connections | `connect`, `disconnect`, `connection` |
| Administration | `promote`, `demote`, `adminlist`, `adminerror` |
| Approvals | `approve`, `approval`, `approved`, `unapprove` |
| Command control | `disabled`, `disableable`, `disable`, `enable` |
| Logging | `setlog` |
| Deletion | `del`, `purge` |
| Pins | `pin`, `permapin`, `unpin` |
| Restrictions | `ban`, `tban`, `dban`, `sban`, `unban`, `mute`, `tmute`, `dmute`, `smute`, `unmute`, `kick`, `dkick`, `skick` |
| Reports | `reports`, `report`, `@admin` |
| Warnings | `warnings`, `setwarnlimit`, `setwarnmode`, `warn`, `warns`, `swarn` |
| Antiflood | `flood`, `setflood`, `setfloodtimer` |
| Antiraid | `raidtime` and antiraid activation controls documented on the official antiraid page |
| Locks | `locks`, `locktypes`, `lock`, `unlock` |
| Blocklists | `addblocklist`, `rmblocklist`, `blocklist`, `blocklistmode` |
| Welcomes | `welcome`, `setwelcome`, `cleanwelcome` |
| Goodbyes | `goodbye`, `setgoodbye` |
| Notes | `save`, `saved`, `clear`, note retrieval triggers |
| Filters | `filter`, `filters`, `stop`, `stopall` |
| Federations | `newfed`, `renamefed`, `fban`, `unfban`, `fedinfo`, `fedadmins`, `joinfed`, `leavefed`, `fedpromote`, `feddemote`, `feddemoteme`, `fedstat`, `fbanstat` |
| Topics | `actiontopic`, `setactiontopic`, `newtopic`, `renametopic`, `closetopic`, `reopentopic`, `deletetopic` |
| Command cleaning | `cleancommand`, `keepcommand` |
| Bot-message cleaning | `cleanmsg`, `keepmsg`, `cleanmsgtypes` |
| Service cleaning | `cleanservice` and documented per-service controls |
| Import and export | `export`, `import` |
| Privacy | `privacy` |
| Silent actions | `silentactions` |
| Bot-to-bot | `bot2bot`, `bot2botskipreview` |
| Custom-clone speech | `echo`, `say`, `broadcast` |
| Additional announced command | `limits` |

Before implementation is declared complete, this table must be converted into a machine-readable manifest containing every documented alias, argument pattern, permission and supported chat type. No command may be exposed merely because its name appears here.

## 4. Command parsing contract

### Default prefixes

Every registered command must work with all three prefixes by default:

- `/`
- `!`
- `.`

Examples:

- `/ban 123456 spam`
- `!ban @username spam`
- `.ban` as a reply to a user

### Telegram username suffix

Slash commands must support Telegram’s group syntax:

- `/ban@RoseXBot`
- `/rules@RoseXBot`

A command addressed to another bot username must be ignored.

### Group-specific prefixes

Each group stores a non-empty set of enabled prefixes. The default is:

```json
["/", "!", "."]
```

Validation rules:

1. At least one prefix must remain enabled.
2. Prefixes must be one to three visible characters.
3. Whitespace, letters and digits cannot be prefixes.
4. Duplicate prefixes are removed.
5. Changes require the Telegram `can_change_info` permission.
6. Restoring defaults re-enables all three standard prefixes.

### Target resolution

User-targeting commands resolve their target in this order:

1. User in the replied-to message
2. Numeric Telegram user ID
3. `@username`
4. Command sender only when self-targeting is documented

Remaining text becomes the duration, reason, title or command-specific argument.

The resolver must reject:

- The bot itself
- The group owner where Telegram forbids the action
- Administrators when the caller cannot act on them
- Anonymous administrator identities that cannot be safely resolved
- Missing users without enough Telegram peer data to perform the action

### Time parsing

Documented duration forms include:

- `s`: seconds
- `m`: minutes
- `h`: hours
- `d`: days
- `w`: weeks

The parser must use UTC internally, reject negative values and apply command-specific minimum and maximum values.

## 5. Permission model

| Internal permission | Telegram administrator right |
|---|---|
| `CHANGE_INFO` | `can_change_info` |
| `DELETE_MESSAGES` | `can_delete_messages` |
| `RESTRICT_MEMBERS` | `can_restrict_members` |
| `INVITE_USERS` | `can_invite_users` |
| `PIN_MESSAGES` | `can_pin_messages` |
| `PROMOTE_MEMBERS` | `can_promote_members` |
| `MANAGE_TOPICS` | `can_manage_topics` |
| `OWNER` | Chat creator only |
| `FED_ADMIN` | Federation owner or assigned federation administrator |
| `FED_OWNER` | Federation owner only |
| `BOT_OWNER` | ROSE X deployment owner |

Permission checks must validate both the caller and ROSE X. For example, `/ban` must fail safely if the caller lacks restriction rights or if ROSE X cannot restrict members.

Administrator state should be cached briefly in Redis but invalidated when Telegram reports administrator changes.

## 6. Processing order

Incoming group messages must pass through processors in this order:

1. Persist or refresh observed user and chat identity data.
2. Detect service messages and apply CleanService.
3. Attribute guest-bot or bot-authored content to the responsible actor when Telegram supplies that relationship.
4. Apply bot-to-bot policy.
5. Parse commands using the group’s prefix configuration.
6. Resolve connected-chat context for commands sent in private chat.
7. Check disabled commands.
8. Check command permissions.
9. Require bot-originated administrative commands to pass review unless explicitly exempted.
10. Execute the command handler.
11. Apply command-message cleaning.
12. Exempt administrators and approved users from automated moderation where documented.
13. Evaluate locks.
14. Evaluate blocklists only if no lock already handled the message.
15. Evaluate antiflood.
16. Evaluate filters.
17. Write moderation and administrative events to the configured log channel.

Locks must take precedence over blocklists [13]. Approved users must be exempt from automated moderation actions but not from direct administrator actions [14].

## 7. Persistent data model

### PostgreSQL tables

| Table | Purpose |
|---|---|
| `users` | Observed Telegram users and usernames |
| `chats` | Group identity and metadata |
| `chat_settings` | Prefixes, language and general settings |
| `chat_admin_snapshots` | Cached permission observations |
| `connections` | One active connected group per user |
| `approvals` | Approved users and reasons |
| `moderation_actions` | Ban, mute, kick, warning and deletion audit records |
| `warnings` | Active warning records |
| `warning_settings` | Limit and punishment mode |
| `welcome_settings` | Welcome message and cleanup settings |
| `goodbye_settings` | Goodbye message settings |
| `captcha_settings` | CAPTCHA type, timeout and failure behaviour |
| `captcha_completions` | Users who completed verification per group |
| `antiflood_settings` | Consecutive and timed limits |
| `antiraid_settings` | Raid duration and temporary-ban duration |
| `locks` | Enabled lock types and actions |
| `lock_allowlists` | Lock-specific exceptions |
| `blocklist_entries` | Text, sticker-pack and emoji-pack triggers |
| `blocklist_settings` | Blocklist action mode |
| `notes` | Saved notes and media references |
| `filters` | Filter triggers and replies |
| `rules` | Formatted group rules |
| `disabled_commands` | Commands disabled for non-admins |
| `log_channels` | Group-to-channel logging configuration |
| `federations` | Federation identity and ownership |
| `federation_admins` | Federation administrators |
| `federation_chats` | Joined groups |
| `federation_bans` | Federation bans and reasons |
| `federation_subscriptions` | Federation subscription graph |
| `topics` | Action-topic configuration |
| `cleaning_settings` | Command, bot-message and service-message cleanup |
| `bot_command_reviews` | Pending and resolved bot-to-bot reviews |
| `privacy_requests` | Data export and deletion requests |
| `audit_events` | Security-sensitive settings changes |

### Redis data

Redis is reserved for temporary or high-frequency data:

- Antiflood counters
- Antiraid join counters
- CAPTCHA challenges and expiration
- Short-lived administrator cache
- Callback-query tokens
- Command review expiration
- Rate limits
- Distributed locks
- Delayed deletion jobs

Permanent configuration must not exist only in Redis.

## 8. Source architecture

```text
rose-x/
├── pyproject.toml
├── alembic.ini
├── Dockerfile
├── compose.yaml
├── .env.example
├── migrations/
├── src/rosex/
│   ├── __main__.py
│   ├── app.py
│   ├── config.py
│   ├── logging.py
│   ├── telegram/
│   │   ├── client.py
│   │   ├── parser.py
│   │   ├── registry.py
│   │   ├── context.py
│   │   ├── permissions.py
│   │   ├── targets.py
│   │   ├── callbacks.py
│   │   └── errors.py
│   ├── database/
│   │   ├── base.py
│   │   ├── session.py
│   │   ├── models/
│   │   └── repositories/
│   ├── services/
│   │   ├── moderation.py
│   │   ├── formatting.py
│   │   ├── scheduler.py
│   │   ├── logging.py
│   │   └── privacy.py
│   ├── modules/
│   │   ├── basics/
│   │   ├── administration/
│   │   ├── restrictions/
│   │   ├── warnings/
│   │   ├── greetings/
│   │   ├── captcha/
│   │   ├── antiflood/
│   │   ├── antiraid/
│   │   ├── locks/
│   │   ├── blocklists/
│   │   ├── notes/
│   │   ├── filters/
│   │   ├── federations/
│   │   ├── topics/
│   │   ├── cleaning/
│   │   ├── exports/
│   │   ├── privacy/
│   │   └── advanced/
│   └── ui/
│       ├── keyboards.py
│       ├── help.py
│       └── pagination.py
└── tests/
    ├── unit/
    ├── integration/
    ├── permission/
    ├── parser/
    └── coverage/
```

## 9. Interface rules

The inline interface may use Telegram-supported button styles:

- Primary
- Success
- Danger
- Default

Arbitrary RGB button colours are not supported. The interface must not promise unrestricted colour control.

Every settings menu must provide:

- Current value
- Available choices
- Back button
- Home button
- Pagination where required
- Confirmation for destructive actions
- Signed or server-stored callback data
- Expired-button response
- Permission recheck when a callback is pressed

Callback payloads must remain within Telegram’s callback-data limit. Sensitive actions should use short random tokens rather than serialising unrestricted values into callback data.

## 10. Release gates

A command is complete only when all of the following exist:

1. Registry entry
2. Official documentation source
3. Argument parser
4. Permission declaration
5. Handler
6. Database operation where required
7. Professional success response
8. Professional error responses
9. Audit or log event where required
10. Unit tests
11. Permission tests
12. Telegram integration test
13. Help-menu entry
14. `/`, `!` and `.` prefix tests
15. Reply, user ID and username targeting tests where applicable

The build must fail if:

- A registered command has no handler.
- An alias points to an unknown command.
- A help entry points to an unregistered command.
- A documented command in the coverage manifest has no implementation.
- A command claims a Telegram capability without a compatibility test.
- An administrator command lacks an explicit permission declaration.

## 11. Work still not finished

The following items remain incomplete and must not be represented as delivered:

1. The installable Python repository
2. The final machine-readable command and alias manifest
3. PostgreSQL models and Alembic migrations
4. Redis services and delayed-job processing
5. All command handlers
6. CAPTCHA challenge generation and join-request verification
7. Federation subscription and enforcement logic
8. MissRose-compatible formatting parser
9. Inline-button and note-button parser
10. Import validation and transactional rollback
11. Privacy export and deletion workflow
12. Bot-to-bot administrative review workflow
13. Rich-message and ephemeral-message capability tests
14. Unit and integration test suite
15. Docker deployment files
16. A live Vekgram bot startup test
17. A command-by-command coverage report proving that no documented feature was omitted

No partial handler should be exposed under a real command name. Modules should remain disabled until their release gates pass.

## 12. Next implementation actions

| Order | Action | Acceptance condition |
|---:|---|---|
| 1 | Create repository, configuration and dependency files | Clean installation on Python 3.12 |
| 2 | Implement parser, registry and command context | Prefix and targeting tests pass |
| 3 | Add PostgreSQL models and initial migration | Upgrade and downgrade succeed |
| 4 | Implement permissions and administrator cache | Permission matrix tests pass |
| 5 | Implement basics, connections and rules | All documented flows pass |
| 6 | Implement direct moderation and warnings | Telegram integration tests pass |
| 7 | Implement automated moderation | Lock precedence and exemptions pass |
| 8 | Implement notes, filters and formatting | Text, media and button tests pass |
| 9 | Implement greetings and CAPTCHA | Join and join-request tests pass |
| 10 | Implement federations | Propagation and subscription tests pass |
| 11 | Implement cleaning, topics, export and privacy | Security and rollback tests pass |
| 12 | Produce final coverage report | Every manifest entry maps to tested code |

## Sources

[1] https://github.com/yuIlariy/vekgram/releases  
[2] https://core.telegram.org/bots/api-changelog  
[3] https://vekgram.com/  
[4] https://vekgram.com/topics/migration  
[5] https://missrose.org/docs/  
[6] https://t.me/s/missrose  
[7] https://missrose.org/docs/moderation/admins/  
[8] https://t.me/MarieNews/417  
[9] https://t.me/MarieNews/421  
[10] https://t.me/MarieNews/422  
[11] https://t.me/s/missrose?before=417  
[12] https://t.me/s/missrose?before=400  
[13] https://missrose.org/docs/anti-spam/locks/  
[14] https://missrose.org/docs/moderation/approvals/