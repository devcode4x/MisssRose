from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from rosex.models import Base


class AntifloodSettings(Base):
    __tablename__ = "antiflood_settings"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    consecutive_limit: Mapped[int | None] = mapped_column(Integer)
    timer_limit: Mapped[int | None] = mapped_column(Integer)
    timer_seconds: Mapped[int | None] = mapped_column(Integer)
    mode: Mapped[str] = mapped_column(String(16), default="tmute", nullable=False)
    mode_seconds: Mapped[int | None] = mapped_column(Integer, default=600)
    clear_flood: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    silent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    silent_requested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class AntiRaidSettings(Base):
    __tablename__ = "antiraid_settings"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    raid_duration_seconds: Mapped[int] = mapped_column(Integer, default=21600, nullable=False)
    raid_action_seconds: Mapped[int] = mapped_column(Integer, default=3600, nullable=False)
    auto_threshold: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class LockSetting(Base):
    __tablename__ = "lock_settings"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    lock_type: Mapped[str] = mapped_column(String(32), primary_key=True)
    mode: Mapped[str] = mapped_column(String(16), default="nothing", nullable=False)
    mode_seconds: Mapped[int | None] = mapped_column(Integer)
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class LockAllowlist(Base):
    __tablename__ = "lock_allowlist"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    item: Mapped[str] = mapped_column(String(255), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class BlocklistSettings(Base):
    __tablename__ = "blocklist_settings"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    mode: Mapped[str] = mapped_column(String(16), default="nothing", nullable=False)
    mode_seconds: Mapped[int | None] = mapped_column(Integer)
    delete_message: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    default_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class BlocklistEntry(Base):
    __tablename__ = "blocklist_entries"
    __table_args__ = (
        UniqueConstraint(
            "chat_id",
            "trigger",
            "entry_type",
            name="uq_blocklist_chat_trigger_type",
        ),
        Index("ix_blocklist_entries_chat", "chat_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    trigger: Mapped[str] = mapped_column(String(255), nullable=False)
    match_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    entry_type: Mapped[str] = mapped_column(String(24), default="text", nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    mode: Mapped[str | None] = mapped_column(String(16))
    mode_seconds: Mapped[int | None] = mapped_column(Integer)
    silent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
