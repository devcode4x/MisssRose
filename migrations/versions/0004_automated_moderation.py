"""Create automated moderation tables.

Revision ID: 0004_automated_moderation
Revises: 0003_content_modules
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_automated_moderation"
down_revision: str | Sequence[str] | None = "0003_content_modules"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "chat_settings",
        sa.Column(
            "lock_warns",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )

    op.create_table(
        "antiflood_settings",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("consecutive_limit", sa.Integer(), nullable=True),
        sa.Column("timer_limit", sa.Integer(), nullable=True),
        sa.Column("timer_seconds", sa.Integer(), nullable=True),
        sa.Column("mode", sa.String(length=16), nullable=False, server_default="tmute"),
        sa.Column("mode_seconds", sa.Integer(), nullable=True, server_default="600"),
        sa.Column("clear_flood", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id"),
    )

    op.create_table(
        "antiraid_settings",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("raid_duration_seconds", sa.Integer(), nullable=False, server_default="21600"),
        sa.Column("raid_action_seconds", sa.Integer(), nullable=False, server_default="3600"),
        sa.Column("auto_threshold", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id"),
    )

    op.create_table(
        "lock_settings",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("lock_type", sa.String(length=32), nullable=False),
        sa.Column("mode", sa.String(length=16), nullable=False, server_default="nothing"),
        sa.Column("mode_seconds", sa.Integer(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id", "lock_type"),
    )

    op.create_table(
        "lock_allowlist",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("item", sa.String(length=255), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id", "item"),
    )

    op.create_table(
        "blocklist_settings",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("mode", sa.String(length=16), nullable=False, server_default="nothing"),
        sa.Column("mode_seconds", sa.Integer(), nullable=True),
        sa.Column("delete_message", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("default_reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id"),
    )

    op.create_table(
        "blocklist_entries",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("trigger", sa.String(length=255), nullable=False),
        sa.Column("match_mode", sa.String(length=16), nullable=False),
        sa.Column("entry_type", sa.String(length=24), nullable=False, server_default="text"),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("mode", sa.String(length=16), nullable=True),
        sa.Column("mode_seconds", sa.Integer(), nullable=True),
        sa.Column("silent", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "chat_id",
            "trigger",
            "entry_type",
            name="uq_blocklist_chat_trigger_type",
        ),
    )
    op.create_index(
        "ix_blocklist_entries_chat",
        "blocklist_entries",
        ["chat_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_blocklist_entries_chat", table_name="blocklist_entries")
    op.drop_table("blocklist_entries")
    op.drop_table("blocklist_settings")
    op.drop_table("lock_allowlist")
    op.drop_table("lock_settings")
    op.drop_table("antiraid_settings")
    op.drop_table("antiflood_settings")
    op.drop_column("chat_settings", "lock_warns")
