from rosex.services.cleaning import (
    CLEAN_MESSAGE_TYPES,
    COMMAND_TYPES,
    SERVICE_TYPES,
    expand_types,
    infer_clean_message_type,
)


def test_official_clean_types() -> None:
    assert COMMAND_TYPES == {"all", "admin", "user", "other"}
    assert SERVICE_TYPES == {"all", "join", "leave", "other", "photo", "pin", "title", "videochat"}
    assert CLEAN_MESSAGE_TYPES == {"all", "action", "filter", "note"}


def test_expand_all_wins() -> None:
    assert expand_types(("admin", "all"), COMMAND_TYPES) == ["all"]


def test_infer_action_message_type() -> None:
    assert infer_clean_message_type("ban") == "action"
    assert infer_clean_message_type("get") == "note"
    assert infer_clean_message_type("id") is None
