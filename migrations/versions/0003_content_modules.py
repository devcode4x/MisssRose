"""Create notes, filters and greetings tables.

Revision ID: 0003_content_modules
Revises: 0002_milestone_two
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_content_modules"
down_revision: str | Sequence[str] | None = "0002_milestone_two"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "chat_settings",
        sa.Column(
            "private_notes",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "welcome_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column("welcome_text", sa.Text(), nullable=True),
    )
    op.add_column(
        "chat_settings",
        sa.Column("welcome_media_type", sa.String(length=16), nullable=True),
    )
    op.add_column(
        "chat_settings",
        sa.Column("welcome_media_id", sa.String(length=256), nullable=True),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "goodbye_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column("goodbye_text", sa.Text(), nullable=True),
    )
    op.add_column(
        "chat_settings",
        sa.Column("goodbye_media_type", sa.String(length=16), nullable=True),
    )
    op.add_column(
        "chat_settings",
        sa.Column("goodbye_media_id", sa.String(length=256), nullable=True),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "clean_welcome",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )

    op.create_table(
        "notes",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("text", sa.Text(), nullable=True),
        sa.Column("media_type", sa.String(length=16), nullable=True),
        sa.Column("media_id", sa.String(length=256), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("chat_id", "name", name="uq_notes_chat_name"),
    )
    op.create_index("ix_notes_chat", "notes", ["chat_id"], unique=False)

    op.create_table(
        "filters",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("trigger", sa.String(length=255), nullable=False),
        sa.Column("match_mode", sa.String(length=16), nullable=False),
        sa.Column("text", sa.Text(), nullable=True),
        sa.Column("media_type", sa.String(length=16), nullable=True),
        sa.Column("media_id", sa.String(length=256), nullable=True),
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
            name="uq_filters_chat_trigger",
        ),
    )
    op.create_index("ix_filters_chat", "filters", ["chat_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_filters_chat", table_name="filters")
    op.drop_table("filters")
    op.drop_index("ix_notes_chat", table_name="notes")
    op.drop_table("notes")

    for column in (
        "clean_welcome",
        "goodbye_media_id",
        "goodbye_media_type",
        "goodbye_text",
        "goodbye_enabled",
        "welcome_media_id",
        "welcome_media_type",
        "welcome_text",
        "welcome_enabled",
        "private_notes",
    ):
        op.drop_column("chat_settings", column)
