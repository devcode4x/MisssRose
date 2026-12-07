from rosex.modules import register_all_commands
from rosex.telegram.registry import CommandRegistry


def test_antiflood_alias_resolves_to_flood() -> None:
    registry = CommandRegistry()
    register_all_commands(registry)
    flood = registry.resolve("flood")
    antiflood = registry.resolve("antiflood")
    assert flood is not None
    assert antiflood is not None
    assert antiflood.handler is flood.handler
