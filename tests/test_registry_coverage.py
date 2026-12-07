from rosex.modules import register_all_commands
from rosex.telegram.registry import CommandRegistry

EXPECTED_COMMANDS = {
    "id", "info",
    "rules", "setrules", "privaterules",
    "ban", "tban", "dban", "sban", "unban",
    "mute", "tmute", "dmute", "smute", "unmute",
    "kick", "dkick", "skick",
    "connect", "disconnect", "connection", "reconnect",
    "approve", "unapprove", "approval", "approved", "unapproveall",
    "warn", "dwarn", "swarn", "rmwarn", "resetwarn", "warns",
    "warnings", "setwarnlimit", "setwarnmode", "setwarntime",
    "report", "admin", "reports",
    "del", "purge", "spurge", "purgefrom", "purgeto",
    "pin", "permapin", "unpin", "unpinall",
    "antichannelpin", "cleanlinked",
    "promote", "demote", "adminlist", "adminerror",
    "anonadmin", "admincache",
    "setlog", "unsetlog", "logchannel", "logcategories", "log", "nolog",
    "disable", "enable", "disabled", "disableable",
    "disabledel", "disableadmin",
}


def build_registry() -> CommandRegistry:
    registry = CommandRegistry()
    register_all_commands(registry)
    return registry


def test_every_expected_command_is_registered() -> None:
    registry = build_registry()
    registered = {spec.name for spec in registry.canonical_commands()}

    assert EXPECTED_COMMANDS <= registered


def test_every_command_has_a_handler_and_source() -> None:
    for spec in build_registry().canonical_commands():
        assert callable(spec.handler), spec.name
        assert spec.source.startswith("https://"), spec.name
        assert spec.summary, spec.name


def test_disableable_commands_are_documented() -> None:
    documented = {
        "adminlist", "approval", "connect", "id", "info",
        "rules", "warnings", "warns",
    }
    registry = build_registry()

    assert documented <= set(registry.disableable_commands())


def test_aliases_resolve_to_canonical_commands() -> None:
    registry = build_registry()

    assert registry.resolve("admins").name == "adminlist"
    assert registry.resolve("resetwarns").name == "resetwarn"
    assert registry.resolve("warntime").name == "setwarntime"


def test_restriction_commands_require_ban_permission() -> None:
    registry = build_registry()

    for name in ("ban", "tban", "mute", "kick", "warn"):
        assert registry.resolve(name).required_right.value in {
            "restrict_members"
        }
