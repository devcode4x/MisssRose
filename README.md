# ROSE X

A MissRose-style Telegram group-management bot built with Python 3.12+, Vekgram 4.1.0, PostgreSQL and Redis.

## Quick start

1. Copy `.env.example` to `.env`.
2. Set `ROSEX_TELEGRAM_API_ID`, `ROSEX_TELEGRAM_API_HASH` and `ROSEX_TELEGRAM_BOT_TOKEN` to your Telegram credentials.
3. Start the services with Docker Compose:

   ```bash
   docker compose up --build -d
   ```

   The container runs `alembic upgrade head` before starting the bot.
4. Follow the logs with `docker compose logs -f bot`.

For a local development install, use Python 3.12 or 3.13, install the project with `pip install -e ".[dev]"`, run `alembic upgrade head`, then start it with `rose-x`. PostgreSQL and Redis must be reachable using the URLs in `.env`.

The source tree, migrations, tests and source-patch documents are included in this archive. See `docs/BUILD-NOTES.md` for integration decisions and verification limits.

---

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


---

## Milestone 3: Notes, Filters and Greetings

Run the migration after upgrading:

`alembic upgrade head`

### Formatting

All three modules share MissRose-compatible formatting:

- Markdown: *bold*, _italics_, `code`, ~strike~, __underline__, ||spoiler||
- Fillings: {first} {last} {fullname} {username} {mention} {id} {chatname}
- Buttons: [label](buttonurl://example.com), add :same to join the previous row
- Note buttons: [label](buttonurl://#notename)
- Flags: {preview} {nonotif} {protect} {mediaspoiler} {admin} {user} {replytag}
- Random variants separated by %%%

### Notes

- `/save gethelp Visit our website.`
- `/save logo` as a reply to an image
- `/get gethelp` or `#gethelp`
- `/notes`, `/clear gethelp`, `/clearall`
- `/privatenotes on`

### Filters

- `/filter puppies I love puppies!`
- `/filter "I love dogs" I love dogs too!`
- `/filter (hi, hello, hey) Hello!`
- `/filter prefix:/cmd You ran a command.`
- `/filter exact:hi Please ask directly.`
- `/filters`, `/stop puppies`, `/stopall`

### Greetings

- `/welcome on`, `/setwelcome Hey {first}!`, `/resetwelcome`
- `/goodbye on`, `/setgoodbye Bye {fullname}`, `/resetgoodbye`
- `/cleanwelcome on` removes old greetings after 5 minutes
- `/welcome noformat` shows the raw message for editing

ROSE X must be able to see join and leave events. Keep its "Delete Messages"
right for clean welcomes to work.


---

## Milestone 4: Locks, Blocklists, Antiflood and AntiRaid

Run the migration:

`alembic upgrade head`

### Locks

- `/locktypes`
- `/locks`
- `/locks list`
- `/lock sticker`
- `/lock invitelink ### No invite links. {tmute 10m}`
- `/unlock sticker`
- `/lockwarns on`
- `/allowlist wikipedia.org`
- `/rmallowlist wikipedia.org`
- `/rmallowlistall`

Locks run before blocklists. Admins and approved users are exempt.

Reaction-only locks are not enabled yet because the verified Vekgram documentation
does not currently expose a stable reaction-update handler.

### Blocklists

- `/addblocklist spam No spam.`
- `/addblocklist "bad phrase" Stop that. {warn}`
- `/addblocklist (hi, hey, "hello there") Please ask your question directly.`
- `/addblocklist file:*.pdf No PDFs.`
- `/addblocklist forward:@channelname No forwarded ads.`
- `/blocklist`
- `/rmblocklist spam`
- `/rmblocklistall`
- `/blocklistmode tmute 10m`
- `/blocklistdelete on`
- `/setblocklistreason Automated moderation.`
- `/resetblocklistreason`

Supported blocklist entry types: text, prefix, exact, lookalike, file, stickerpack,
forward, inline, name and username.

### Antiflood

- `/flood`
- `/setflood 5`
- `/setflood off`
- `/setfloodtimer 5 10s`
- `/setfloodtimer off`
- `/setfloodmode tmute 10m`
- `/clearflood on`

Consecutive and timed antiflood both use Redis. Clearflood deletes the whole
burst instead of only the messages after the limit.

### AntiRaid

- `/antiraid`
- `/antiraid on`
- `/antiraid 6h`
- `/antiraid off`
- `/raidtime 6h`
- `/raidactiontime 1h`
- `/autoantiraid 10`
- `/autoantiraid off`

AntiRaid temporarily bans new joiners while active. AutoAntiRaid activates when
the configured number of users joins within one minute.

### Required bot rights

For Milestone 4, ROSE X needs:

- Delete Messages
- Ban Users
- Invite Users, later needed by CAPTCHA/join-request features


---

## Final command coverage

Run migrations:

`alembic upgrade head`

### Cleaning

- `/cleancommand all`
- `/cleancommand admin user other`
- `/keepcommand all`
- `/keepcommand admin`
- `/cleancommandtypes`
- `/cleanservice on`
- `/cleanservice off`
- `/cleanservice join leave pin`
- `/nocleanservice pin`
- `/cleanservicetypes`
- `/cleanmsg all`
- `/cleanmsg action`
- `/cleanmsg filter`
- `/cleanmsg note`
- `/keepmsg all`
- `/cleanmsgtypes`

### Topics

- `/actiontopic`
- `/setactiontopic`
- `/newtopic games`
- `/renametopic general`
- `/closetopic`
- `/reopentopic`
- `/deletetopic`

### Languages

- `/setlang`
- `/setlang es`

`/start` and `/help` remain English.

### Federations

- `/newfed My Community`
- `/renamefed New Name`
- `/delfed`
- `/joinfed <FedID>`
- `/leavefed`
- `/quietfed on`
- `/quietfed off`
- `/fban @user reason`
- `/unfban @user`
- `/fedinfo`
- `/fedinfo <FedID>`
- `/fedadmins`
- `/fedadmins <FedID>`
- `/chatfed`
- `/myfeds`
- `/fedpromote @user`
- `/feddemote @user`
- `/feddemoteme <FedID>`
- `/fedreason on`
- `/fednotif off`
- `/setfedlog`
- `/setfedlog <FedID>`
- `/unsetfedlog`
- `/fbanlist`
- `/fbanlist csv`
- `/fbanlist minicsv`
- `/fbanlist json`
- `/importfbans`
- `/subfed <FedID>`
- `/unsubfed <FedID>`
- `/fedsubs`
- `/fedstat`
- `/fedstat @user`
- `/fbanstat <FedID>`

### Import/export

- `/export`
- `/export notes filters`
- `/import`
- `/import rules blocklists`
- `/reset`
- `/reset confirm`

### Privacy

- `/privacy`
- `/privacy export`
- `/privacy delete`
- `/privacy delete confirm`

### Advanced/Misc

- `/bot2bot off`
- `/bot2bot admin`
- `/bot2bot all`
- `/bot2botskipreview on`
- `/bot2botskipreview off`
- `/silentactions on`
- `/silentactions off`
- `/echo <text>`
- `/say <text>`
- `/broadcast <text>`

`/broadcast` requires `ROSEX_BOT_OWNER_IDS`.


## Integration and verification notes

This ZIP contains the merged Milestones 1–5 source tree plus the Production Hardening Patch. It includes the CAPTCHA modules and migration, final command coverage, production hardening changes, release-gate tests, source patch documents, Docker setup, and environment template.

Python syntax compilation (`python -m compileall -q src migrations tests`) passed during packaging. Full pytest execution and live Telegram/PostgreSQL/Redis integration tests were not completed in the build environment: the required Vekgram/Redis dependencies were not installed and package installation could not reach the package index. Run the release checklist above in a configured development or staging environment before production deployment.

## Production completion checklist

Before deploying the production-complete build:

1. Run database migrations: `alembic upgrade head`.
2. Run the test suite: `pytest`.
3. Configure the public CAPTCHA Mini App origin with `ROSEX_PUBLIC_BASE_URL=https://your-bot-domain.example`.
4. Expose the web process through HTTPS and proxy requests to port `8080`.
5. For join-request CAPTCHA, give ROSE X Invite Users permission and use invite links with join requests enabled. Without `ROSEX_PUBLIC_BASE_URL`, query-based join requests are queued rather than verified through the Mini App.
6. Configure bot owners as a comma-separated list: `ROSEX_BOT_OWNER_IDS=123456789,987654321`.
7. Silent actions require a configured log channel. Run `/silentactions on` only after setting the log channel; removing the log channel disables silent behavior.
8. Rate limits: `/export` 5 minutes per chat; `/import` and `/reset` 15 minutes per chat; `/fbanlist` and `/importfbans` 30 minutes per federation owner.
9. `/setlang` translates group responses using Telegram/Vekgram translation and a PostgreSQL cache. `/start` and `/help` remain English.

The production web app is optional and starts only when `ROSEX_PUBLIC_BASE_URL` is set. The Mini App must be served behind HTTPS.
