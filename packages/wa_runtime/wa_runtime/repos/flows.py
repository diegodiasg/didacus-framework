"""Flow repository."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from wa_runtime.db.models import FlowDefinition, FlowRun


def get_flow_definition(session: Session, flow_id) -> FlowDefinition | None:
    return session.execute(
        select(FlowDefinition).where(FlowDefinition.id == flow_id)
    ).scalar_one_or_none()


def create_flow_run(
    session: Session, tenant_id, flow_id, conversation_id, state: dict
) -> FlowRun:
    run = FlowRun(
        tenant_id=tenant_id,
        flow_id=flow_id,
        conversation_id=conversation_id,
        state_json=state,
        status="running",
    )
    session.add(run)
    session.flush()
    return run


def list_flows(session: Session, tenant_id: str) -> list[FlowDefinition]:
    return list(
        session.execute(
            select(FlowDefinition)
            .where(FlowDefinition.tenant_id == tenant_id)
            .order_by(FlowDefinition.created_at.desc())
        )
        .scalars()
        .all()
    )
