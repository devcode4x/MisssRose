from __future__ import annotations

import uuid
import secrets
import time

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from rosex.models_remaining import (
    BotCommandReview,
    CleanMessageJob,
    CleaningSettings,
    Federation,
    FederationAdmin,
    FederationBan,
    FederationChat,
    FederationSubscription,
    PrivacyRequest,
    RegisteredChat,
    TopicSettings,
)


class CleaningRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def settings(self, chat_id: int) -> CleaningSettings:
        record = await self.session.get(CleaningSettings, chat_id)
        if record is None:
            record = CleaningSettings(chat_id=chat_id)
            self.session.add(record)
            await self.session.flush()
        return record


class TopicRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def settings(self, chat_id: int) -> TopicSettings:
        record = await self.session.get(TopicSettings, chat_id)
        if record is None:
            record = TopicSettings(chat_id=chat_id)
            self.session.add(record)
            await self.session.flush()
        return record


class RegisteredChatRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def observe(self, chat_id: int, title: str | None) -> None:
        record = await self.session.get(RegisteredChat, chat_id)
        if record is None:
            self.session.add(RegisteredChat(chat_id=chat_id, title=title))
        elif title:
            record.title = title

    async def list_chat_ids(self) -> list[int]:
        result = await self.session.execute(select(RegisteredChat.chat_id))
        return list(result.scalars().all())


class FederationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, owner_id: int, name: str) -> Federation:
        existing = await self.get_owned(owner_id)
        if existing is not None:
            raise ValueError("You already own a federation.")

        fed = Federation(
            fed_id=str(uuid.uuid4()),
            owner_id=owner_id,
            name=name[:64],
        )
        self.session.add(fed)
        await self.session.flush()
        return fed

    async def get(self, fed_id: str) -> Federation | None:
        return await self.session.get(Federation, fed_id)

    async def get_owned(self, owner_id: int) -> Federation | None:
        result = await self.session.execute(
            select(Federation).where(Federation.owner_id == owner_id)
        )
        return result.scalar_one_or_none()

    async def admin_feds_for_user(self, user_id: int) -> list[Federation]:
        result = await self.session.execute(select(Federation).join(FederationAdmin, FederationAdmin.fed_id == Federation.fed_id).where(FederationAdmin.user_id == user_id).order_by(Federation.name))
        return list(result.scalars().all())

    async def all_feds_for_user(self, user_id: int) -> list[Federation]:
        owned = await self.get_owned(user_id)
        administered = await self.admin_feds_for_user(user_id)
        output = {fed.fed_id: fed for fed in administered}
        if owned is not None:
            output[owned.fed_id] = owned
        return list(output.values())

    async def feds_banning_user_with_names(self, user_id: int) -> list[tuple[FederationBan, Federation | None]]:
        result = await self.session.execute(select(FederationBan).where(FederationBan.user_id == user_id).order_by(FederationBan.created_at))
        bans = list(result.scalars().all())
        return [(ban, await self.get(ban.fed_id)) for ban in bans]

    async def delete_owned(self, owner_id: int) -> bool:
        fed = await self.get_owned(owner_id)
        if fed is None:
            return False

        await self.session.execute(delete(FederationAdmin).where(FederationAdmin.fed_id == fed.fed_id))
        await self.session.execute(delete(FederationChat).where(FederationChat.fed_id == fed.fed_id))
        await self.session.execute(delete(FederationBan).where(FederationBan.fed_id == fed.fed_id))
        await self.session.execute(delete(FederationSubscription).where(FederationSubscription.fed_id == fed.fed_id))
        await self.session.delete(fed)
        await self.session.flush()
        return True

    async def is_admin(self, fed_id: str, user_id: int) -> bool:
        fed = await self.get(fed_id)
        if fed and fed.owner_id == user_id:
            return True
        return await self.session.get(FederationAdmin, (fed_id, user_id)) is not None

    async def promote_admin(self, fed_id: str, user_id: int, promoted_by: int) -> bool:
        if await self.session.get(FederationAdmin, (fed_id, user_id)) is not None:
            return False
        self.session.add(FederationAdmin(fed_id=fed_id, user_id=user_id, promoted_by=promoted_by))
        await self.session.flush()
        return True

    async def demote_admin(self, fed_id: str, user_id: int) -> bool:
        record = await self.session.get(FederationAdmin, (fed_id, user_id))
        if record is None:
            return False
        await self.session.delete(record)
        await self.session.flush()
        return True

    async def admins(self, fed_id: str) -> list[FederationAdmin]:
        result = await self.session.execute(
            select(FederationAdmin).where(FederationAdmin.fed_id == fed_id).order_by(FederationAdmin.created_at)
        )
        return list(result.scalars().all())

    async def join_chat(self, fed_id: str, chat_id: int, title: str | None) -> FederationChat:
        if await self.get(fed_id) is None:
            raise ValueError("Federation not found.")

        record = await self.session.get(FederationChat, chat_id)
        if record is None:
            record = FederationChat(chat_id=chat_id, fed_id=fed_id, chat_title=title)
            self.session.add(record)
        else:
            record.fed_id = fed_id
            record.chat_title = title
        await self.session.flush()
        return record

    async def leave_chat(self, chat_id: int) -> bool:
        record = await self.session.get(FederationChat, chat_id)
        if record is None:
            return False
        await self.session.delete(record)
        await self.session.flush()
        return True

    async def chat_fed(self, chat_id: int) -> FederationChat | None:
        return await self.session.get(FederationChat, chat_id)

    async def fed_chats(self, fed_id: str) -> list[FederationChat]:
        result = await self.session.execute(
            select(FederationChat).where(FederationChat.fed_id == fed_id)
        )
        return list(result.scalars().all())

    async def observe_seen_member(
        self, *, fed_id: str, chat_id: int, user_id: int
    ) -> None:
        from rosex.models_production import FederationSeenMember

        record = await self.session.get(
            FederationSeenMember, (fed_id, chat_id, user_id)
        )
        if record is None:
            self.session.add(
                FederationSeenMember(fed_id=fed_id, chat_id=chat_id, user_id=user_id)
            )
        else:
            record.last_seen_at = func.now()
        await self.session.flush()

    async def seen_chats_for_user(self, fed_id: str, user_id: int) -> list[int]:
        from rosex.models_production import FederationSeenMember

        result = await self.session.execute(
            select(FederationSeenMember.chat_id).where(
                FederationSeenMember.fed_id == fed_id,
                FederationSeenMember.user_id == user_id,
            )
        )
        return list(result.scalars().all())

    async def ban(
        self,
        *,
        fed_id: str,
        user_id: int,
        banned_by: int,
        reason: str | None,
        first_name: str | None,
        last_name: str | None,
        username: str | None,
    ) -> FederationBan:
        record = await self.session.get(FederationBan, (fed_id, user_id))
        if record is None:
            record = FederationBan(
                fed_id=fed_id,
                user_id=user_id,
                banned_by=banned_by,
                reason=reason,
                first_name=first_name,
                last_name=last_name,
                username=username,
            )
            self.session.add(record)
        else:
            record.banned_by = banned_by
            record.reason = reason
            record.first_name = first_name
            record.last_name = last_name
            record.username = username
        await self.session.flush()
        return record

    async def unban(self, fed_id: str, user_id: int) -> bool:
        record = await self.session.get(FederationBan, (fed_id, user_id))
        if record is None:
            return False
        await self.session.delete(record)
        await self.session.flush()
        return True

    async def ban_for_user(self, fed_id: str, user_id: int) -> FederationBan | None:
        return await self.session.get(FederationBan, (fed_id, user_id))

    async def bans_for_user(self, user_id: int) -> list[FederationBan]:
        result = await self.session.execute(
            select(FederationBan).where(FederationBan.user_id == user_id)
        )
        return list(result.scalars().all())

    async def bans_for_fed(self, fed_id: str) -> list[FederationBan]:
        result = await self.session.execute(
            select(FederationBan).where(FederationBan.fed_id == fed_id).order_by(FederationBan.created_at)
        )
        return list(result.scalars().all())

    async def subscribe(self, fed_id: str, subscribed_fed_id: str) -> bool:
        if fed_id == subscribed_fed_id:
            raise ValueError("A federation cannot subscribe to itself.")

        result = await self.session.execute(
            select(FederationSubscription).where(FederationSubscription.fed_id == fed_id)
        )
        if len(result.scalars().all()) >= 5:
            raise ValueError("A federation can subscribe to at most 5 federations.")

        if await self.session.get(FederationSubscription, (fed_id, subscribed_fed_id)) is not None:
            return False

        self.session.add(FederationSubscription(fed_id=fed_id, subscribed_fed_id=subscribed_fed_id))
        await self.session.flush()
        return True

    async def unsubscribe(self, fed_id: str, subscribed_fed_id: str) -> bool:
        record = await self.session.get(FederationSubscription, (fed_id, subscribed_fed_id))
        if record is None:
            return False
        await self.session.delete(record)
        await self.session.flush()
        return True

    async def subscriptions(self, fed_id: str) -> list[FederationSubscription]:
        result = await self.session.execute(
            select(FederationSubscription).where(FederationSubscription.fed_id == fed_id)
        )
        return list(result.scalars().all())


class PrivacyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def request(self, user_id: int, request_type: str) -> PrivacyRequest:
        record = PrivacyRequest(user_id=user_id, request_type=request_type)
        self.session.add(record)
        await self.session.flush()
        return record


class CleanMessageRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add_job(self, *, chat_id: int, message_id: int, clean_type: str, due_at: int) -> None:
        record = await self.session.get(CleanMessageJob, (chat_id, message_id))
        if record is None:
            self.session.add(CleanMessageJob(chat_id=chat_id, message_id=message_id, clean_type=clean_type, due_at=due_at))
        else:
            record.clean_type = clean_type
            record.due_at = due_at
        await self.session.flush()

    async def due_jobs(self, now: int, limit: int = 100) -> list[CleanMessageJob]:
        result = await self.session.execute(select(CleanMessageJob).where(CleanMessageJob.due_at <= now).order_by(CleanMessageJob.due_at).limit(limit))
        return list(result.scalars().all())

    async def delete_job(self, job: CleanMessageJob) -> None:
        await self.session.delete(job)
        await self.session.flush()


class BotReviewRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        *,
        chat_id: int,
        bot_id: int,
        command_text: str,
        requested_by: int,
        source_message_id: int | None = None,
        reply_to_message_id: int | None = None,
    ) -> BotCommandReview:
        review = BotCommandReview(
            token=secrets.token_urlsafe(16),
            chat_id=chat_id,
            bot_id=bot_id,
            command_text=command_text,
            requested_by=requested_by,
            source_message_id=source_message_id,
            reply_to_message_id=reply_to_message_id,
        )
        self.session.add(review)
        await self.session.flush()
        return review

    async def get_pending(self, token: str) -> BotCommandReview | None:
        from sqlalchemy import select

        result = await self.session.execute(
            select(BotCommandReview)
            .where(BotCommandReview.token == token, BotCommandReview.status == "pending")
            .with_for_update()
        )
        return result.scalar_one_or_none()

    async def set_status(
        self, token: str, status: str, *, reviewer_id: int | None = None
    ) -> None:
        from datetime import datetime, timezone

        review = await self.session.get(BotCommandReview, token)
        if review is not None:
            review.status = status
            review.reviewer_id = reviewer_id
            if status == "approved":
                review.executed_at = datetime.now(timezone.utc)
            await self.session.flush()
