import pytest

from rosex.services.logging import (
    CATEGORY_DESCRIPTIONS,
    VALID_CATEGORIES,
    send_log_entry,
)


class Repository:
    def __init__(self, record):
        self.record = record

    async def get(self, chat_id):
        return self.record


class Record:
    def __init__(self, categories):
        self.channel_id = -1001234567890
        self.categories = categories


class Logger:
    def warning(self, *args, **kwargs):
        return None


class Client:
    def __init__(self):
        self.sent = []

    async def send_message(self, chat_id, text):
        self.sent.append((chat_id, text))


class Context:
    def __init__(self, record):
        self.client = Client()
        self.log_repository = Repository(record)
        self.chat_id = -1009876543210
        self.chat_title = "Test Group"
        self.logger = Logger()


def test_all_categories_documented() -> None:
    assert set(VALID_CATEGORIES) == set(CATEGORY_DESCRIPTIONS)
    assert len(VALID_CATEGORIES) == 6


@pytest.mark.asyncio
async def test_sends_enabled_category() -> None:
    context = Context(Record(["admin"]))
    await send_log_entry(context, "admin", "Test entry")

    assert len(context.client.sent) == 1
    assert "#ADMIN" in context.client.sent[0][1]


@pytest.mark.asyncio
async def test_skips_disabled_category() -> None:
    context = Context(Record(["settings"]))
    await send_log_entry(context, "admin", "Test entry")

    assert context.client.sent == []


@pytest.mark.asyncio
async def test_skips_when_no_channel() -> None:
    context = Context(None)
    await send_log_entry(context, "admin", "Test entry")

    assert context.client.sent == []


@pytest.mark.asyncio
async def test_rejects_unknown_category() -> None:
    context = Context(Record(["admin"]))

    with pytest.raises(ValueError):
        await send_log_entry(context, "invented", "Test entry")
