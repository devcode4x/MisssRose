from __future__ import annotations

import time
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from rosex.models_production import RateLimitEvent


class RateLimitExceeded(Exception):
    def __init__(self, retry_after: int) -> None:
        super().__init__(f"Rate limited. Try again in {retry_after}s.")
        self.retry_after = max(1, int(retry_after))


async def check_rate_limit(
    session: Any,
    *,
    bucket: str,
    identity: str | int,
    seconds: int,
) -> None:
    """Atomically reserve a rate-limit window in PostgreSQL."""
    if seconds <= 0:
        raise ValueError("Rate-limit duration must be positive.")
    bucket = str(bucket)[:128]
    identity_text = str(identity)[:128]
    now = int(time.time())
    expires = now + seconds

    # Insert-if-absent closes the race between two concurrent first requests.
    statement = (
        pg_insert(RateLimitEvent)
        .values(bucket=bucket, identity=identity_text, expires_at=expires)
        .on_conflict_do_nothing(index_elements=["bucket", "identity"])
        .returning(RateLimitEvent.bucket)
    )
    inserted = (await session.execute(statement)).scalar_one_or_none() is not None
    if inserted:
        await session.flush()
        return

    result = await session.execute(
        select(RateLimitEvent)
        .where(
            RateLimitEvent.bucket == bucket,
            RateLimitEvent.identity == identity_text,
        )
        .with_for_update()
    )
    record = result.scalar_one()
    if record.expires_at > now:
        raise RateLimitExceeded(record.expires_at - now)

    record.expires_at = expires
    await session.flush()


def format_retry_after(seconds: int) -> str:
    seconds = max(0, int(seconds))
    if seconds >= 3600:
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        return f"{hours}h {minutes}m"
    if seconds >= 60:
        return f"{seconds // 60}m {seconds % 60}s"
    return f"{seconds}s"
