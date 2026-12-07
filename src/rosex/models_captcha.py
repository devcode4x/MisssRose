from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from rosex.models import Base

DEFAULT_CAPTCHA_TEXT = "Click here to prove you're human"


class CaptchaSettings(Base):
    __tablename__ = "captcha_settings"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    mode: Mapped[str] = mapped_column(String(16), default="button", nullable=False)
    button_text: Mapped[str] = mapped_column(
        String(64),
        default=DEFAULT_CAPTCHA_TEXT,
        nullable=False,
    )
    kick_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    kick_after_seconds: Mapped[int] = mapped_column(Integer, default=300, nullable=False)
    rules_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    mute_after_seconds: Mapped[int | None] = mapped_column(Integer)
    wrong_ban_seconds: Mapped[int] = mapped_column(Integer, default=600, nullable=False)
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


class CaptchaCompletion(Base):
    __tablename__ = "captcha_completions"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    completed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
