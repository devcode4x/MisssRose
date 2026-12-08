from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Index,
    Integer,
    JSON,
    String,
    Text,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


DEFAULT_LOG_CATEGORIES = [
    "settings",
    "admin",
    "user",
    "automated",
    "reports",
    "other",
]


class Base(DeclarativeBase):
    pass


class ChatSettings(Base):
    __tablename__ = "chat_settings"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    title: Mapped[str | None] = mapped_column(String(255))
    prefixes: Mapped[list[str]] = mapped_column(
        JSON,
        default=lambda: ["/", "!", "."],
        nullable=False,
    )
    rules_text: Mapped[str | None] = mapped_column(Text)
    private_rules: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    warn_limit: Mapped[int] = mapped_column(
        Integer,
        default=3,
        nullable=False,
    )
    warn_mode: Mapped[str] = mapped_column(
        String(16),
        default="ban",
        nullable=False,
    )
    warn_mode_duration: Mapped[int | None] = mapped_column(Integer)
    warn_expiry_seconds: Mapped[int | None] = mapped_column(Integer)

    reports_enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    admin_error: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    anonymous_admin_trust: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    disable_delete: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    disable_admin: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    anti_channel_pin: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    clean_linked: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    private_notes: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    welcome_enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    welcome_text: Mapped[str | None] = mapped_column(Text)
    welcome_media_type: Mapped[str | None] = mapped_column(String(16))
    welcome_media_id: Mapped[str | None] = mapped_column(String(256))
    goodbye_enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    goodbye_text: Mapped[str | None] = mapped_column(Text)
    goodbye_media_type: Mapped[str | None] = mapped_column(String(16))
    goodbye_media_id: Mapped[str | None] = mapped_column(String(256))
    clean_welcome: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    lock_warns: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    language_code: Mapped[str] = mapped_column(
        String(16),
        default="EN-GB",
        nullable=False,
    )
    bot2bot_mode: Mapped[str] = mapped_column(
        String(16),
        default="off",
        nullable=False,
    )
    bot2bot_skip_review: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    silent_actions: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    allow_member_export: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    admins_can_set_log: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    def as_dict(self) -> dict[str, Any]:
        return {
            "chat_id": self.chat_id,
            "title": self.title,
            "prefixes": list(self.prefixes),
            "rules_text": self.rules_text,
            "private_rules": self.private_rules,
            "warn_limit": self.warn_limit,
            "warn_mode": self.warn_mode,
            "warn_mode_duration": self.warn_mode_duration,
            "warn_expiry_seconds": self.warn_expiry_seconds,
            "reports_enabled": self.reports_enabled,
            "admin_error": self.admin_error,
            "anonymous_admin_trust": self.anonymous_admin_trust,
            "disable_delete": self.disable_delete,
            "disable_admin": self.disable_admin,
            "anti_channel_pin": self.anti_channel_pin,
            "clean_linked": self.clean_linked,
            "private_notes": self.private_notes,
            "welcome_enabled": self.welcome_enabled,
            "goodbye_enabled": self.goodbye_enabled,
            "clean_welcome": self.clean_welcome,
            "lock_warns": self.lock_warns,
            "language_code": self.language_code,
            "bot2bot_mode": self.bot2bot_mode,
            "bot2bot_skip_review": self.bot2bot_skip_review,
            "silent_actions": self.silent_actions,
            "allow_member_export": self.allow_member_export,
            "admins_can_set_log": self.admins_can_set_log,
        }


class ObservedUser(Base):
    __tablename__ = "observed_users"

    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    username: Mapped[str | None] = mapped_column(String(64), index=True)
    first_name: Mapped[str] = mapped_column(String(255))
    last_name: Mapped[str | None] = mapped_column(String(255))
    is_bot: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class ModerationAction(Base):
    __tablename__ = "moderation_actions"
    __table_args__ = (
        Index("ix_moderation_actions_chat_created", "chat_id", "created_at"),
        Index("ix_moderation_actions_target", "target_id"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )
    chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    actor_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    target_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source_message_id: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class Approval(Base):
    __tablename__ = "approvals"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    approved_by: Mapped[int] = mapped_column(BigInteger, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class Warning(Base):
    __tablename__ = "warnings"
    __table_args__ = (
        Index("ix_warnings_chat_user", "chat_id", "user_id"),
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )
    chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    issued_by: Mapped[int] = mapped_column(BigInteger, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class DisabledCommand(Base):
    __tablename__ = "disabled_commands"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    command: Mapped[str] = mapped_column(String(32), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class Connection(Base):
    __tablename__ = "connections"

    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    chat_title: Mapped[str | None] = mapped_column(String(255))
    connected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class LogChannel(Base):
    __tablename__ = "log_channels"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    channel_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    channel_title: Mapped[str | None] = mapped_column(String(255))
    categories: Mapped[list[str]] = mapped_column(
        JSON,
        default=lambda: list(DEFAULT_LOG_CATEGORIES),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class PurgeMarker(Base):
    __tablename__ = "purge_markers"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    from_message_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
