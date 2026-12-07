from rosex.modules import register_all_commands
from rosex.telegram.registry import CommandRegistry

EXPECTED = {
    "start", "help", "commands", "menu", "widget",
    "id", "info", "rules", "setrules", "privaterules",
    "ban", "tban", "dban", "sban", "unban",
    "mute", "tmute", "dmute", "smute", "unmute",
    "kick", "dkick", "skick", "kickme", "runs",
    "warn", "dwarn", "swarn", "rmwarn", "resetwarn",
    "warns", "warnings", "setwarnlimit", "setwarnmode",
    "setwarntime", "warntime",
    "connect", "connection", "reconnect", "disconnect",
    "approve", "unapprove", "approval", "approved", "unapproveall",
    "report", "reports",
    "del", "purge", "spurge", "purgefrom", "purgeto",
    "pin", "permapin", "unpin", "unpinall",
    "adminlist", "promote", "demote", "adminerror", "anonadmin", "admincache",
    "setlog", "logchannel", "logcategories", "log", "nolog", "unsetlog",
    "disable", "enable", "disabled", "disableable", "disabledel", "disableadmin",
    "save", "get", "notes", "saved", "clear", "clearall", "privatenotes",
    "filter", "filters", "stop", "stopall",
    "welcome", "setwelcome", "resetwelcome", "goodbye", "setgoodbye", "resetgoodbye", "cleanwelcome",
    "locks", "locktypes", "lock", "unlock", "lockwarns", "allowlist", "rmallowlist", "rmallowlistall",
    "addblocklist", "blocklistadd", "blocklist", "rmblocklist", "rmblocklistall", "blocklistmode", "blocklistdelete", "setblocklistreason", "resetblocklistreason",
    "flood", "setflood", "setfloodtimer", "setfloodmode", "clearflood",
    "antiraid", "raidtime", "raidactiontime", "autoantiraid",
    "captcha", "captchamode", "setcaptchatext", "resetcaptchatext", "captchakick", "captchakicktime", "captcharules", "captchamutetime",
    "cleancommand", "keepcommand", "cleancommandtypes", "cleanservice", "nocleanservice", "cleanservicetypes", "cleanmsg", "keepmsg", "cleanmsgtypes",
    "actiontopic", "setactiontopic", "newtopic", "renametopic", "closetopic", "reopentopic", "deletetopic",
    "setlang",
    "newfed", "renamefed", "delfed", "joinfed", "leavefed", "quietfed",
    "fban", "unfban", "fedinfo", "fedadmins", "chatfed", "myfeds",
    "fedpromote", "feddemote", "feddemoteme", "fedreason", "fednotif",
    "setfedlog", "unsetfedlog", "fbanlist", "importfbans",
    "subfed", "unsubfed", "fedsubs", "fedstat", "fbanstat",
    "export", "import", "reset", "privacy",
    "bot2bot", "bot2botskipreview", "silentactions", "echo", "say", "broadcast",
}


def test_every_expected_command_resolves() -> None:
    registry = CommandRegistry()
    register_all_commands(registry)

    missing = sorted(name for name in EXPECTED if registry.resolve(name) is None)

    assert missing == []


def test_no_registry_duplicate_primary_names() -> None:
    registry = CommandRegistry()
    register_all_commands(registry)

    names = [spec.name for spec in registry.canonical_commands()]
    assert len(names) == len(set(names))
