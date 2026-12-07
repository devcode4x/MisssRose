from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Index,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from rosex.models import Base


class CleaningSettings(Base):
    __tablename__ = "cleaning_settings"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    clean_command_types: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    clean_service_types: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    clean_message_types: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)


class TopicSettings(Base):
    __tablename__ = "topic_settings"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    action_topic_id: Mapped[int | None] = mapped_column(BigInteger)


class RegisteredChat(Base):
    __tablename__ = "registered_chats"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    title: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class Federation(Base):
    __tablename__ = "federations"
    __table_args__ = (
        UniqueConstraint("owner_id", name="uq_federations_owner"),
        Index("ix_federations_owner", "owner_id"),
    )

    fed_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    owner_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    reason_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notifications: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    log_chat_id: Mapped[int | None] = mapped_column(BigInteger)
    log_chat_title: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class FederationAdmin(Base):
    __tablename__ = "federation_admins"

    fed_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    promoted_by: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class FederationChat(Base):
    __tablename__ = "federation_chats"
    __table_args__ = (Index("ix_federation_chats_fed", "fed_id"),)

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    fed_id: Mapped[str] = mapped_column(String(36), nullable=False)
    chat_title: Mapped[str | None] = mapped_column(String(255))
    quiet: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class FederationBan(Base):
    __tablename__ = "federation_bans"
    __table_args__ = (Index("ix_federation_bans_user", "user_id"),)

    fed_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    reason: Mapped[str | None] = mapped_column(Text)
    banned_by: Mapped[int] = mapped_column(BigInteger, nullable=False)
    first_name: Mapped[str | None] = mapped_column(String(255))
    last_name: Mapped[str | None] = mapped_column(String(255))
    username: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class FederationSubscription(Base):
    __tablename__ = "federation_subscriptions"

    fed_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    subscribed_fed_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class PrivacyRequest(Base):
    __tablename__ = "privacy_requests"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    request_type: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="open", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class BotCommandReview(Base):
    __tablename__ = "bot_command_reviews"

    token: Mapped[str] = mapped_column(String(64), primary_key=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    bot_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    command_text: Mapped[str] = mapped_column(Text, nullable=False)
    requested_by: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False)
    reviewer_id: Mapped[int | None] = mapped_column(BigInteger)
    source_message_id: Mapped[int | None] = mapped_column(BigInteger)
    reply_to_message_id: Mapped[int | None] = mapped_column(BigInteger)
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class CleanMessageJob(Base):
    __tablename__ = "clean_message_jobs"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    message_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    clean_type: Mapped[str] = mapped_column(String(16), nullable=False)
    due_at: Mapped[int] = mapped_column(BigInteger, nullable=False)
