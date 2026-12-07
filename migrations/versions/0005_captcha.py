"""Create CAPTCHA settings and completion tables.

Revision ID: 0005_captcha
Revises: 0004_automated_moderation
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_captcha"
down_revision: str | Sequence[str] | None = "0004_automated_moderation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEFAULT_CAPTCHA_TEXT = "Click here to prove you're human"


def upgrade() -> None:
    op.create_table(
        "captcha_settings",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("mode", sa.String(length=16), nullable=False, server_default="button"),
        sa.Column(
            "button_text",
            sa.String(length=64),
            nullable=False,
            server_default=DEFAULT_CAPTCHA_TEXT,
        ),
        sa.Column("kick_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("kick_after_seconds", sa.Integer(), nullable=False, server_default="300"),
        sa.Column("rules_required", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("mute_after_seconds", sa.Integer(), nullable=True),
        sa.Column("wrong_ban_seconds", sa.Integer(), nullable=False, server_default="600"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id"),
    )

    op.create_table(
        "captcha_completions",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id", "user_id"),
    )


def downgrade() -> None:
    op.drop_table("captcha_completions")
    op.drop_table("captcha_settings")
