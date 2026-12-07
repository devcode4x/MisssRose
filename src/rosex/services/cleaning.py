from __future__ import annotations

import asyncio
import time
from typing import Any

COMMAND_TYPES = frozenset({"all", "admin", "user", "other"})
SERVICE_TYPES = frozenset({"all", "join", "leave", "other", "photo", "pin", "title", "videochat"})
CLEAN_MESSAGE_TYPES = frozenset({"all", "action", "filter", "note"})

ACTION_REPLY_COMMANDS = {
    "ban", "tban", "dban", "sban", "unban",
    "mute", "tmute", "dmute", "smute", "unmute",
    "kick", "dkick", "skick",
    "warn", "dwarn", "swarn", "rmwarn", "resetwarn",
}

CLEAN_MESSAGE_DELAY_SECONDS = 300


def expand_types(items: list[str] | tuple[str, ...], valid: frozenset[str]) -> list[str]:
    normalised = [item.casefold() for item in items if item.casefold() in valid]
    if "all" in normalised:
        return ["all"]
    return sorted(set(normalised))


def infer_clean_message_type(command_name: str) -> str | None:
    if command_name in ACTION_REPLY_COMMANDS:
        return "action"
    if command_name in {"get", "notes", "saved"}:
        return "note"
    return None


async def schedule_bot_message_cleanup(context: Any, sent: Any, clean_type: str) -> None:
    if sent is None or clean_type not in CLEAN_MESSAGE_TYPES:
        return

    from rosex.repositories_remaining import CleaningRepository, CleanMessageRepository

    settings = await CleaningRepository(context.session).settings(context.chat_id)
    enabled = set(settings.clean_message_types)

    if "all" not in enabled and clean_type not in enabled:
        return

    message_id = getattr(sent, "id", None)
    if message_id is None:
        return

    due_at = int(time.time()) + CLEAN_MESSAGE_DELAY_SECONDS

    await CleanMessageRepository(context.session).add_job(
        chat_id=context.chat_id,
        message_id=message_id,
        clean_type=clean_type,
        due_at=due_at,
    )

    await context.redis.zadd(
        "rosex:cleanmsg:due",
        {f"{context.chat_id}:{message_id}": due_at},
    )


def service_type(message: Any) -> str | None:
    if getattr(message, "new_chat_members", None):
        return "join"
    if getattr(message, "left_chat_member", None):
        return "leave"
    if getattr(message, "new_chat_photo", None) or getattr(message, "delete_chat_photo", None):
        return "photo"
    if getattr(message, "pinned_message", None):
        return "pin"
    if getattr(message, "new_chat_title", None):
        return "title"
    if (
        getattr(message, "video_chat_started", None)
        or getattr(message, "video_chat_ended", None)
        or getattr(message, "video_chat_scheduled", None)
        or getattr(message, "video_chat_members_invited", None)
    ):
        return "videochat"
    if (
        getattr(message, "successful_payment", None)
        or getattr(message, "proximity_alert_triggered", None)
        or getattr(message, "web_app_data", None)
        or getattr(message, "message_auto_delete_timer_changed", None)
    ):
        return "other"
    return None


async def maybe_clean_service(context: Any) -> bool:
    detected = service_type(context.message)

    if detected is None:
        return False

    from rosex.repositories_remaining import CleaningRepository

    settings = await CleaningRepository(context.session).settings(context.chat_id)
    enabled = set(settings.clean_service_types)

    if "all" not in enabled and detected not in enabled:
        return False

    try:
        await context.message.delete()
    except Exception:
        return False

    return True


class CleanMessageWorker:
    def __init__(
        self,
        *,
        client: Any,
        redis: Any,
        session_factory: Any,
        interval_seconds: int = 10,
    ) -> None:
        self.client = client
        self.redis = redis
        self.session_factory = session_factory
        self.interval_seconds = interval_seconds
        self._task: asyncio.Task[None] | None = None
        self._stopping = asyncio.Event()

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        self._stopping.set()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def _run(self) -> None:
        while not self._stopping.is_set():
            await self._scan_once()
            try:
                await asyncio.wait_for(self._stopping.wait(), timeout=self.interval_seconds)
            except asyncio.TimeoutError:
                pass

    async def _scan_once(self) -> None:
        now = int(time.time())
        due = await self.redis.zrangebyscore("rosex:cleanmsg:due", 0, now, start=0, num=100)

        async with self.session_factory() as session:
            from rosex.repositories_remaining import CleanMessageRepository

            repository = CleanMessageRepository(session)

            if not due:
                db_jobs = await repository.due_jobs(now, 100)
                due = [f"{job.chat_id}:{job.message_id}" for job in db_jobs]

            for item in due:
                text = item.decode("utf-8") if isinstance(item, bytes) else str(item)
                chat_raw, message_raw = text.split(":", 1)
                chat_id = int(chat_raw)
                message_id = int(message_raw)

                try:
                    await self.client.delete_messages(chat_id, message_id)
                except Exception:
                    pass

                job = await session.get(
                    __import__("rosex.models_remaining", fromlist=["CleanMessageJob"]).CleanMessageJob,
                    (chat_id, message_id),
                )
                if job is not None:
                    await repository.delete_job(job)

                await self.redis.zrem("rosex:cleanmsg:due", item)

            await session.commit()
