def test_required_vekgram_handlers_import() -> None:
    from vekgram.handlers import ChatJoinRequestHandler, MessageReactionHandler

    assert ChatJoinRequestHandler is not None
    assert MessageReactionHandler is not None


def test_required_vekgram_types_import() -> None:
    from vekgram.types import ReplyParameters

    assert ReplyParameters is not None


def test_required_vekgram_join_query_result_import() -> None:
    from vekgram.enums import ChatJoinRequestQueryResult

    assert ChatJoinRequestQueryResult.APPROVE is not None
    assert ChatJoinRequestQueryResult.DECLINE is not None
    assert ChatJoinRequestQueryResult.QUEUE is not None
