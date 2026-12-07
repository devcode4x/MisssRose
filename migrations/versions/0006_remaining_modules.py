"""Create remaining module tables.

Revision ID: 0006_remaining_modules
Revises: 0005_captcha
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_remaining_modules"
down_revision: str | Sequence[str] | None = "0005_captcha"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "chat_settings",
        sa.Column(
            "language_code",
            sa.String(length=16),
            nullable=False,
            server_default="EN-GB",
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "bot2bot_mode",
            sa.String(length=16),
            nullable=False,
            server_default="off",
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "bot2bot_skip_review",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "silent_actions",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )

    op.add_column(
        "antiflood_settings",
        sa.Column(
            "silent",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "antiflood_settings",
        sa.Column(
            "silent_requested",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )

    op.create_table(
        "cleaning_settings",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("clean_command_types", sa.JSON(), nullable=False),
        sa.Column("clean_service_types", sa.JSON(), nullable=False),
        sa.Column("clean_message_types", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("chat_id"),
    )

    op.create_table(
        "topic_settings",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("action_topic_id", sa.BigInteger(), nullable=True),
        sa.PrimaryKeyConstraint("chat_id"),
    )

    op.create_table(
        "registered_chats",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id"),
    )

    op.create_table(
        "federations",
        sa.Column("fed_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("owner_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "reason_required",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column(
            "notifications",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.Column("log_chat_id", sa.BigInteger(), nullable=True),
        sa.Column("log_chat_title", sa.String(length=255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("fed_id"),
        sa.UniqueConstraint("owner_id", name="uq_federations_owner"),
    )
    op.create_index(
        "ix_federations_owner",
        "federations",
        ["owner_id"],
        unique=False,
    )

    op.create_table(
        "federation_admins",
        sa.Column("fed_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("promoted_by", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("fed_id", "user_id"),
    )

    op.create_table(
        "federation_chats",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("fed_id", sa.String(length=36), nullable=False),
        sa.Column("chat_title", sa.String(length=255), nullable=True),
        sa.Column(
            "quiet",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("chat_id"),
    )
    op.create_index(
        "ix_federation_chats_fed",
        "federation_chats",
        ["fed_id"],
        unique=False,
    )

    op.create_table(
        "federation_bans",
        sa.Column("fed_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("banned_by", sa.BigInteger(), nullable=False),
        sa.Column("first_name", sa.String(length=255), nullable=True),
        sa.Column("last_name", sa.String(length=255), nullable=True),
        sa.Column("username", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("fed_id", "user_id"),
    )
    op.create_index(
        "ix_federation_bans_user",
        "federation_bans",
        ["user_id"],
        unique=False,
    )

    op.create_table(
        "federation_subscriptions",
        sa.Column("fed_id", sa.String(length=36), nullable=False),
        sa.Column("subscribed_fed_id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("fed_id", "subscribed_fed_id"),
    )

    op.create_table(
        "privacy_requests",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("request_type", sa.String(length=16), nullable=False),
        sa.Column(
            "status",
            sa.String(length=16),
            nullable=False,
            server_default="open",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "bot_command_reviews",
        sa.Column("token", sa.String(length=64), nullable=False),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("bot_id", sa.BigInteger(), nullable=False),
        sa.Column("command_text", sa.Text(), nullable=False),
        sa.Column("requested_by", sa.BigInteger(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=16),
            nullable=False,
            server_default="pending",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("token"),
    )

    op.create_table(
        "clean_message_jobs",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("message_id", sa.BigInteger(), nullable=False),
        sa.Column("clean_type", sa.String(length=16), nullable=False),
        sa.Column("due_at", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint("chat_id", "message_id"),
    )


def downgrade() -> None:
    op.drop_table("clean_message_jobs")
    op.drop_table("bot_command_reviews")
    op.drop_table("privacy_requests")
    op.drop_table("federation_subscriptions")
    op.drop_index("ix_federation_bans_user", table_name="federation_bans")
    op.drop_table("federation_bans")
    op.drop_index("ix_federation_chats_fed", table_name="federation_chats")
    op.drop_table("federation_chats")
    op.drop_table("federation_admins")
    op.drop_index("ix_federations_owner", table_name="federations")
    op.drop_table("federations")
    op.drop_table("registered_chats")
    op.drop_table("topic_settings")
    op.drop_table("cleaning_settings")
    op.drop_column("antiflood_settings", "silent_requested")
    op.drop_column("antiflood_settings", "silent")
    op.drop_column("chat_settings", "silent_actions")
    op.drop_column("chat_settings", "bot2bot_skip_review")
    op.drop_column("chat_settings", "bot2bot_mode")
    op.drop_column("chat_settings", "language_code")
