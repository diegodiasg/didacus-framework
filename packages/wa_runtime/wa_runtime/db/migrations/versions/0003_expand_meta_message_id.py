"""Expand meta_message_id length."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0003_expand_meta_message_id"
down_revision = "0002_audit_log_context"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "messages",
        "meta_message_id",
        existing_type=sa.String(length=64),
        type_=sa.String(length=255),
        existing_nullable=True,
    )


def downgrade() -> None:
    op.alter_column(
        "messages",
        "meta_message_id",
        existing_type=sa.String(length=255),
        type_=sa.String(length=64),
        existing_nullable=True,
    )
