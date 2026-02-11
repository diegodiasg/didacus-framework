"""Meta credentials repository."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from wa_runtime.db.models import MetaCredential
from wa_runtime.security.encryption import EncryptionError, get_encryptor


def get_active_token_for_tenant(session: Session, tenant_id) -> str | None:
    credential = session.execute(
        select(MetaCredential).where(
            MetaCredential.tenant_id == tenant_id, MetaCredential.is_active.is_(True)
        )
    ).scalar_one_or_none()
    if not credential:
        return None
    return decrypt_access_token(credential)


def decrypt_access_token(credential: MetaCredential) -> str:
    encryptor = get_encryptor()
    if not encryptor:
        return credential.access_token_ciphertext

    # Backwards compatibility: allow reading legacy plaintext rows until migration runs.
    if not credential.encryption_key_id:
        return credential.access_token_ciphertext

    try:
        return encryptor.decrypt(credential.access_token_ciphertext, credential.encryption_key_id)
    except EncryptionError:
        # If decryption fails, do not leak ciphertext in logs. Raise a generic error.
        raise


def _encrypt_for_storage(plaintext: str) -> tuple[str, str | None]:
    encryptor = get_encryptor()
    if not encryptor:
        return plaintext, None
    ciphertext, key_id = encryptor.encrypt(plaintext)
    return ciphertext, key_id


def upsert_token(
    session: Session,
    tenant_id,
    access_token: str,
    waba_id=None,
) -> MetaCredential:
    credential = session.execute(
        select(MetaCredential).where(
            MetaCredential.tenant_id == tenant_id, MetaCredential.is_active.is_(True)
        )
    ).scalar_one_or_none()
    if credential:
        existing_plain = decrypt_access_token(credential)
        if existing_plain == access_token:
            credential.token_status = "unknown"
            if waba_id:
                credential.waba_id = waba_id
            ciphertext, key_id = _encrypt_for_storage(access_token)
            # If encryption is enabled, ensure the active row is encrypted.
            if key_id and (
                credential.encryption_key_id != key_id
                or credential.access_token_ciphertext != ciphertext
            ):
                credential.access_token_ciphertext = ciphertext
                credential.encryption_key_id = key_id
            session.add(credential)
            return credential
        credential.is_active = False
        session.add(credential)

    ciphertext, key_id = _encrypt_for_storage(access_token)
    credential = MetaCredential(
        tenant_id=tenant_id,
        waba_id=waba_id,
        access_token_ciphertext=ciphertext,
        encryption_key_id=key_id,
        is_active=True,
        token_status="unknown",
    )
    session.add(credential)
    session.flush()
    return credential
