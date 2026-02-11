"""Add webhook_events DLQ state columns."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0005_add_webhook_dlq_state"
down_revision = "0004_add_media_objects"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("webhook_events", sa.Column("dlq_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "webhook_events",
        sa.Column(
            "retry_count",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )
    op.alter_column("webhook_events", "retry_count", server_default=None)


def downgrade() -> None:
    op.drop_column("webhook_events", "retry_count")
    op.drop_column("webhook_events", "dlq_at")

