from rosex.modules.antiflood import (
    _count_key,
    _last_key,
    _list_key,
    _punish_key,
    _timer_key,
)


def test_antiflood_keys_include_chat_and_user() -> None:
    assert _last_key(-100).endswith(":-100")
    assert "42" in _count_key(-100, 42)
    assert "42" in _list_key(-100, 42)
    assert "42" in _timer_key(-100, 42)
    assert "42" in _punish_key(-100, 42)
