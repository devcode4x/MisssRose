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
    assert len(LIVE_MODULES) == 26
    assert len(PLANNED_MODULES) == 1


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
