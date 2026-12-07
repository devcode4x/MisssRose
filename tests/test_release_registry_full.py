from rosex.modules import register_all_commands
from rosex.telegram.registry import CommandRegistry

EXPECTED_EXTRA = {"antiflood", "kickme", "runs", "warntime"}


def test_final_aliases_resolve() -> None:
    registry = CommandRegistry()
    register_all_commands(registry)
    missing = sorted(name for name in EXPECTED_EXTRA if registry.resolve(name) is None)
    assert missing == []
