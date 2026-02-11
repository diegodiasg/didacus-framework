from __future__ import annotations

import uuid

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from wa_runtime.db.base import Base
from wa_runtime.db.models import Conversation, FlowDefinition, FlowRun, Tenant
from wa_runtime.services.flow_engine import advance_flow


def test_flow_engine_wait_for_reply_advances() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)

    with SessionLocal() as session:
        tenant = Tenant(id=uuid.uuid4(), name="Tenant")
        flow = FlowDefinition(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            name="Test",
            definition_json={
                "version": 1,
                "start": "node1",
                "nodes": {
                    "node1": {"type": "wait_for_reply"},
                    "node2": {"type": "set_attribute", "key": "done", "value": True},
                },
                "edges": [
                    {"from": "node1", "to": "node2"},
                ],
            },
            is_active=True,
        )
        conversation = Conversation(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            contact_id=uuid.uuid4(),
            phone_number_id=uuid.uuid4(),
        )
        run = FlowRun(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            flow_id=flow.id,
            conversation_id=conversation.id,
            state_json={"current_node_id": "node1"},
            status="running",
        )
        conversation.current_flow_run_id = run.id
        session.add_all([tenant, flow, conversation, run])
        session.commit()

        advance_flow(session, conversation, {"from": "5511999999"})
        session.commit()

        refreshed = session.get(FlowRun, run.id)
        assert refreshed is not None
        assert refreshed.state_json["current_node_id"] == "node2"
