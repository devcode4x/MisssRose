from __future__ import annotations


def test_passive_moderation_handlers_import() -> None:
    from rosex.modules.antiflood import handle_antiflood
    from rosex.modules.antiraid import handle_antiraid_join

    assert callable(handle_antiflood)
    assert callable(handle_antiraid_join)


def test_dispatcher_imports() -> None:
    from rosex.dispatcher import Dispatcher

    assert Dispatcher is not None


def test_application_imports() -> None:
    from rosex.app import main

    assert callable(main)
