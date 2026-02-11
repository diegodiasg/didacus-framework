from __future__ import annotations

import uuid

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from wa_runtime.db.base import Base
from wa_runtime.db.models import MetaCredential, Tenant, Waba
from wa_runtime.repos import meta_credentials as credential_repo
from wa_runtime.security import encryption


def _make_session():
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    return SessionLocal()


def test_upsert_token_encrypts_when_enabled(monkeypatch) -> None:
    from cryptography.fernet import Fernet

    key = Fernet.generate_key().decode("utf-8")
    monkeypatch.setenv("CREDENTIALS_ENC_KEY", key)
    monkeypatch.setenv("CREDENTIALS_ENC_PRIMARY_KEY_ID", "k1")
    encryption.clear_encryptor_cache()

    session = _make_session()
    tenant = Tenant(id=uuid.uuid4(), name="Tenant")
    waba = Waba(id=uuid.uuid4(), tenant_id=tenant.id, meta_waba_id="waba_1")
    session.add_all([tenant, waba])
    session.commit()

    credential_repo.upsert_token(session, tenant.id, "EAA_TEST_TOKEN_123", waba_id=waba.id)
    session.commit()

    cred = session.query(MetaCredential).one()
    assert cred.encryption_key_id == "k1"
    assert cred.access_token_ciphertext != "EAA_TEST_TOKEN_123"

    token = credential_repo.get_active_token_for_tenant(session, tenant.id)
    assert token == "EAA_TEST_TOKEN_123"

    encryption.clear_encryptor_cache()


def test_legacy_plaintext_row_without_key_id_is_readable(monkeypatch) -> None:
    from cryptography.fernet import Fernet

    key = Fernet.generate_key().decode("utf-8")
    monkeypatch.setenv("CREDENTIALS_ENC_KEY", key)
    monkeypatch.setenv("CREDENTIALS_ENC_PRIMARY_KEY_ID", "k1")
    encryption.clear_encryptor_cache()

    session = _make_session()
    tenant = Tenant(id=uuid.uuid4(), name="Tenant")
    session.add(tenant)
    session.commit()

    # Legacy row (plaintext stored, encryption_key_id missing).
    session.add(
        MetaCredential(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            waba_id=None,
            access_token_ciphertext="PLAINTEXT_TOKEN",
            encryption_key_id=None,
            is_active=True,
            token_status="unknown",
        )
    )
    session.commit()

    token = credential_repo.get_active_token_for_tenant(session, tenant.id)
    assert token == "PLAINTEXT_TOKEN"

    encryption.clear_encryptor_cache()

