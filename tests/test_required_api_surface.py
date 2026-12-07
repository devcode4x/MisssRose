def test_required_vekgram_methods_exist_on_client_type() -> None:
    from vekgram import Client

    for name in (
        "send_chat_join_request_web_app",
        "answer_chat_join_request_query",
        "delete_participant_reaction",
        "delete_participant_reactions",
        "get_custom_emoji_stickers",
        "translate_text",
    ):
        assert hasattr(Client, name)


def test_required_vekgram_handlers_import() -> None:
    from vekgram.handlers import ChatJoinRequestHandler, MessageReactionHandler
    assert ChatJoinRequestHandler is not None
    assert MessageReactionHandler is not None
