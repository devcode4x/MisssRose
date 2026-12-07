from __future__ import annotations

import csv
import io
import json
from typing import Any

from rosex.repositories_remaining import FederationRepository
from rosex.services.moderation import display_name


async def notify_fed_action(
    context: Any,
    fed: Any,
    text: str,
) -> None:
    if fed.log_chat_id:
        try:
            await context.client.send_message(fed.log_chat_id, text)
        except Exception:
            pass

    if fed.notifications:
        try:
            await context.client.send_message(fed.owner_id, text)
        except Exception:
            pass


async def enforce_fedban_for_user(context: Any, user: Any) -> bool:
    repo = FederationRepository(context.session)
    chat_fed = await repo.chat_fed(context.chat_id)

    if chat_fed is None:
        return False

    fed_ids = [chat_fed.fed_id]
    fed_ids.extend(item.subscribed_fed_id for item in await repo.subscriptions(chat_fed.fed_id))

    for fed_id in fed_ids:
        ban = await repo.ban_for_user(fed_id, user.id)
        if ban is None:
            continue

        try:
            await context.client.ban_chat_member(context.chat_id, user.id)
        except Exception:
            return False

        if not chat_fed.quiet:
            fed = await repo.get(fed_id)
            reason = ban.reason or "No reason given"
            await context.client.send_message(
                context.chat_id,
                f"{display_name(user)} is banned in federation {fed.name if fed else fed_id}, so they were banned here.\nReason: {reason}",
            )

        await context.log_event(
            "automated",
            f"Federation ban enforced for {user.id} from federation {fed_id}.",
        )
        return True

    return False


def export_fed_bans_csv(bans: list[Any], mini: bool = False) -> io.BytesIO:
    output = io.StringIO()
    writer = csv.writer(output)

    if mini:
        writer.writerow(["id", "reason"])
        for ban in bans:
            writer.writerow([ban.user_id, ban.reason or ""])
    else:
        writer.writerow(["id", "firstname", "lastname", "username", "reason"])
        for ban in bans:
            writer.writerow([
                ban.user_id,
                ban.first_name or "",
                ban.last_name or "",
                ban.username or "",
                ban.reason or "",
            ])

    buffer = io.BytesIO(output.getvalue().encode("utf-8"))
    buffer.name = "fbanlist.csv"
    return buffer


def export_fed_bans_jsonl(bans: list[Any]) -> io.BytesIO:
    lines = [
        json.dumps(
            {
                "user_id": ban.user_id,
                "first_name": ban.first_name or "",
                "last_name": ban.last_name or "",
                "user_name": ban.username or "",
                "reason": ban.reason or "",
            },
            ensure_ascii=False,
        )
        for ban in bans
    ]
    buffer = io.BytesIO(("\n".join(lines) + "\n").encode("utf-8"))
    buffer.name = "fbanlist.jsonl"
    return buffer


def parse_fban_import(data: bytes, filename: str) -> list[dict[str, Any]]:
    name = filename.casefold()

    if name.endswith(".csv"):
        text = data.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        rows = []
        for row in reader:
            if not row.get("id"):
                continue
            rows.append(
                {
                    "user_id": int(row["id"]),
                    "first_name": row.get("firstname") or "",
                    "last_name": row.get("lastname") or "",
                    "user_name": row.get("username") or "",
                    "reason": row.get("reason") or "",
                }
            )
        return rows

    text = data.decode("utf-8-sig")
    rows = []
    for line in text.splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        rows.append(
            {
                "user_id": int(item["user_id"]),
                "first_name": item.get("first_name") or "",
                "last_name": item.get("last_name") or "",
                "user_name": item.get("user_name") or item.get("username") or "",
                "reason": item.get("reason") or "",
            }
        )
    return rows


async def observe_federation_member(context: Any) -> None:
    if context.actor is None:
        return
    repo = FederationRepository(context.session)
    chat_fed = await repo.chat_fed(context.chat_id)
    if chat_fed is None:
        return
    await repo.observe_seen_member(
        fed_id=chat_fed.fed_id, chat_id=context.chat_id, user_id=context.actor.id
    )


async def active_fban_seen_chats(
    context: Any, fed_id: str, user_id: int
) -> list[int]:
    return await FederationRepository(context.session).seen_chats_for_user(
        fed_id, user_id
    )
