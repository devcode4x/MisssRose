"""Create Milestone 1 tables.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "chat_settings",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=True),
        sa.Column(
            "prefixes",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("""'["/", "!", "."]'::json"""),
        ),
        sa.Column("rules_text", sa.Text(), nullable=True),
        sa.Column(
            "private_rules",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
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
        "observed_users",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("username", sa.String(length=64), nullable=True),
        sa.Column("first_name", sa.String(length=255), nullable=False),
        sa.Column("last_name", sa.String(length=255), nullable=True),
        sa.Column("is_bot", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("user_id"),
    )
    op.create_index(
        "ix_observed_users_username",
        "observed_users",
        ["username"],
        unique=False,
    )

    op.create_table(
        "moderation_actions",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("actor_id", sa.BigInteger(), nullable=False),
        sa.Column("target_id", sa.BigInteger(), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source_message_id", sa.BigInteger(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_moderation_actions_chat_created",
        "moderation_actions",
        ["chat_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_moderation_actions_target",
        "moderation_actions",
        ["target_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_moderation_actions_target",
        table_name="moderation_actions",
    )
    op.drop_index(
        "ix_moderation_actions_chat_created",
        table_name="moderation_actions",
    )
    op.drop_table("moderation_actions")

    op.drop_index(
        "ix_observed_users_username",
        table_name="observed_users",
    )
    op.drop_table("observed_users")
    op.drop_table("chat_settings")
