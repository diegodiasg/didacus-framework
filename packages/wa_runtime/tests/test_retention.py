from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from wa_runtime.db.base import Base
from wa_runtime.db.models import AuditLog, WebhookEvent
from wa_runtime.services import retention


def test_retention_purges_old_records() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)

    now = datetime.now(UTC)
    old = now - timedelta(days=120)

    with SessionLocal() as session:
        session.add(
            WebhookEvent(
                idempotency_key="old",
                raw_payload={},
                received_at=old,
            )
        )
        session.add(
            WebhookEvent(
                idempotency_key="new",
                raw_payload={},
                received_at=now,
            )
        )
        session.add(
            AuditLog(
                tenant_id="00000000-0000-0000-0000-000000000000",
                actor_type="api",
                actor_id=None,
                action="test",
                metadata_json={},
                created_at=old,
            )
        )
        session.add(
            AuditLog(
                tenant_id="00000000-0000-0000-0000-000000000000",
                actor_type="api",
                actor_id=None,
                action="test",
                metadata_json={},
                created_at=now,
            )
        )
        session.commit()

        result = retention.purge_retention(
            session=session,
            data_retention_days=90,
            audit_retention_days=90,
        )

        session.commit()

        remaining_webhooks = session.query(WebhookEvent).count()
        remaining_audits = session.query(AuditLog).count()

    assert result["webhook_events"] == 1
    assert result["audit_logs"] == 1
    assert remaining_webhooks == 1
    assert remaining_audits == 1
