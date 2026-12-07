"""Create Milestone 2 tables and settings columns.

Revision ID: 0002_milestone_two
Revises: 0001_initial
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_milestone_two"
down_revision: str | Sequence[str] | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "chat_settings",
        sa.Column(
            "warn_limit",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("3"),
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "warn_mode",
            sa.String(length=16),
            nullable=False,
            server_default="ban",
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column("warn_mode_duration", sa.Integer(), nullable=True),
    )
    op.add_column(
        "chat_settings",
        sa.Column("warn_expiry_seconds", sa.Integer(), nullable=True),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "reports_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "admin_error",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "anonymous_admin_trust",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "disable_delete",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "disable_admin",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "anti_channel_pin",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "clean_linked",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )

    op.create_table(
        "approvals",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("approved_by", sa.BigInteger(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id", "user_id"),
    )

    op.create_table(
        "warnings",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("issued_by", sa.BigInteger(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_warnings_chat_user",
        "warnings",
        ["chat_id", "user_id"],
        unique=False,
    )

    op.create_table(
        "disabled_commands",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("command", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id", "command"),
    )

    op.create_table(
        "connections",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("chat_title", sa.String(length=255), nullable=True),
        sa.Column(
            "connected_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("user_id"),
    )

    op.create_table(
        "log_channels",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("channel_id", sa.BigInteger(), nullable=False),
        sa.Column("channel_title", sa.String(length=255), nullable=True),
        sa.Column(
            "categories",
            sa.JSON(),
            nullable=False,
            server_default=sa.text(
                """'["settings","admin","user","automated","reports","other"]'::json"""
            ),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id"),
    )

    op.create_table(
        "purge_markers",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("from_message_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id", "user_id"),
    )


def downgrade() -> None:
    op.drop_table("purge_markers")
    op.drop_table("log_channels")
    op.drop_table("connections")
    op.drop_table("disabled_commands")
    op.drop_index("ix_warnings_chat_user", table_name="warnings")
    op.drop_table("warnings")
    op.drop_table("approvals")

    for column in (
        "clean_linked",
        "anti_channel_pin",
        "disable_admin",
        "disable_delete",
        "anonymous_admin_trust",
        "admin_error",
        "reports_enabled",
        "warn_expiry_seconds",
        "warn_mode_duration",
        "warn_mode",
        "warn_limit",
    ):
        op.drop_column("chat_settings", column)
