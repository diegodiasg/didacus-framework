"""Add audit log context fields."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002_audit_log_context"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("audit_logs", sa.Column("ip_address", sa.String(length=64), nullable=True))
    op.add_column("audit_logs", sa.Column("user_agent", sa.String(length=255), nullable=True))
    op.add_column("audit_logs", sa.Column("payload_hash", sa.String(length=64), nullable=True))
    op.add_column("audit_logs", sa.Column("correlation_id", sa.String(length=64), nullable=True))


def downgrade() -> None:
    op.drop_column("audit_logs", "correlation_id")
    op.drop_column("audit_logs", "payload_hash")
    op.drop_column("audit_logs", "user_agent")
    op.drop_column("audit_logs", "ip_address")
