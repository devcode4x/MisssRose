"""Production completion tables and fields.

Revision ID: 0007_production_completion
Revises: 0006_remaining_modules
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_production_completion"
down_revision: str | Sequence[str] | None = "0006_remaining_modules"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "translation_cache",
        sa.Column("language_code", sa.String(length=16), nullable=False),
        sa.Column("source_hash", sa.String(length=64), nullable=False),
        sa.Column("source_text", sa.Text(), nullable=False),
        sa.Column("translated_text", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("language_code", "source_hash"),
    )
    op.create_table(
        "federation_seen_members",
        sa.Column("fed_id", sa.String(length=36), nullable=False),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("fed_id", "chat_id", "user_id"),
    )
    op.create_index(
        "ix_federation_seen_members_user",
        "federation_seen_members",
        ["user_id"],
        unique=False,
    )
    op.add_column("bot_command_reviews", sa.Column("reviewer_id", sa.BigInteger(), nullable=True))
    op.add_column("bot_command_reviews", sa.Column("source_message_id", sa.BigInteger(), nullable=True))
    op.add_column("bot_command_reviews", sa.Column("reply_to_message_id", sa.BigInteger(), nullable=True))
    op.add_column("bot_command_reviews", sa.Column("executed_at", sa.DateTime(timezone=True), nullable=True))
    op.create_table(
        "rate_limit_events",
        sa.Column("bucket", sa.String(length=128), nullable=False),
        sa.Column("identity", sa.String(length=128), nullable=False),
        sa.Column("expires_at", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint("bucket", "identity"),
    )


def downgrade() -> None:
    op.drop_table("rate_limit_events")
    op.drop_column("bot_command_reviews", "executed_at")
    op.drop_column("bot_command_reviews", "reply_to_message_id")
    op.drop_column("bot_command_reviews", "source_message_id")
    op.drop_column("bot_command_reviews", "reviewer_id")
    op.drop_index("ix_federation_seen_members_user", table_name="federation_seen_members")
    op.drop_table("federation_seen_members")
    op.drop_table("translation_cache")
