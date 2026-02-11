from __future__ import annotations

import uuid

import httpx
import pytest
import respx
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from wa_runtime.db.base import Base
from wa_runtime.db.models import MediaObject, MetaCredential, PhoneNumber, Tenant, Waba
from wa_runtime.services import media_service


def _make_session():
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    return SessionLocal()


@pytest.mark.asyncio
@respx.mock
async def test_upload_media_persists_media_object() -> None:
    session = _make_session()
    tenant = Tenant(id=uuid.uuid4(), name="Tenant")
    waba = Waba(id=uuid.uuid4(), tenant_id=tenant.id, meta_waba_id="waba_123")
    phone = PhoneNumber(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        waba_id=waba.id,
        meta_phone_number_id="pn_123",
    )
    cred = MetaCredential(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        waba_id=waba.id,
        access_token_ciphertext="token",
        is_active=True,
        token_status="unknown",
    )
    session.add_all([tenant, waba, phone, cred])
    session.commit()

    route = respx.post("https://graph.example/pn_123/media").mock(
        return_value=httpx.Response(200, json={"id": "media_1"})
    )

    result = await media_service.upload_media_async(
        session,
        tenant_id=tenant.id,
        phone_number_id=phone.id,
        file_bytes=b"hello",
        mime_type="text/plain",
        filename="hello.txt",
        graph_base_url="https://graph.example",
    )
    assert result["media_id"] == "media_1"
    assert route.called

    record = session.query(MediaObject).filter_by(meta_media_id="media_1").one_or_none()
    assert record is not None
    assert record.original_filename == "hello.txt"

