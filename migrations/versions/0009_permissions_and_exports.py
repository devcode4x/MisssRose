"""Add export and logging permission settings.

Revision ID: 0009_permissions_and_exports
Revises: 0008_audit_events
Create Date: 2026-12-08
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "0009_permissions_and_exports"
down_revision: str | Sequence[str] | None = "0008_audit_events"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "chat_settings",
        sa.Column(
            "allow_member_export",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "chat_settings",
        sa.Column(
            "admins_can_set_log",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )


def downgrade() -> None:
    op.drop_column("chat_settings", "admins_can_set_log")
    op.drop_column("chat_settings", "allow_member_export")
