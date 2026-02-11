"""Add agent_policies table."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0006_add_agent_policies"
down_revision = "0005_add_webhook_dlq_state"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "agent_policies",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id")),
        sa.Column(
            "phone_number_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("phone_numbers.id"),
            nullable=True,
        ),
        sa.Column("agent_name", sa.String(length=100), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("settings_json", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("tenant_id", "phone_number_id", name="uq_agent_policy_scope"),
    )
    op.create_index("ix_agent_policy_tenant", "agent_policies", ["tenant_id"])
    # One default policy per tenant (phone_number_id is NULL).
    op.create_index(
        "ux_agent_policy_tenant_default",
        "agent_policies",
        ["tenant_id"],
        unique=True,
        postgresql_where=sa.text("phone_number_id IS NULL"),
    )
    op.alter_column("agent_policies", "enabled", server_default=None)


def downgrade() -> None:
    op.drop_index("ux_agent_policy_tenant_default", table_name="agent_policies")
    op.drop_index("ix_agent_policy_tenant", table_name="agent_policies")
    op.drop_table("agent_policies")

