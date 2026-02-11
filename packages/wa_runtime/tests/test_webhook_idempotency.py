from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from wa_runtime.db.base import Base
from wa_runtime.repos.webhook_events import insert_webhook_event


def test_webhook_event_idempotency() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)

    payload: dict[str, list[dict[str, object]]] = {"entry": []}
    with SessionLocal() as session:
        event1, inserted1 = insert_webhook_event(session, "key123", payload, tenant_id=None)
        session.commit()
        event2, inserted2 = insert_webhook_event(session, "key123", payload, tenant_id=None)

    assert inserted1 is True
    assert inserted2 is False
    assert event1.id == event2.id
