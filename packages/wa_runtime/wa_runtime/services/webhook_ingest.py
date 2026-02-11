"""Webhook ingestion: verification, idempotency, enqueue."""

from __future__ import annotations

from typing import Any

from wa_core.apis.webhooks import WebhookVerifier

from wa_runtime.idempotency import derive_idempotency_key
from wa_runtime.repos import phone_numbers as phone_repo
from wa_runtime.repos import wabas as waba_repo
from wa_runtime.repos import webhook_events as webhook_repo
from wa_runtime.services import metrics


class WebhookVerificationError(Exception):
    """Raised when webhook signature validation fails."""


def resolve_tenant_id(session, payload: dict[str, Any]):
    metadata = None
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            metadata = change.get("value", {}).get("metadata")
            if metadata:
                break
        if metadata:
            break

    if metadata and metadata.get("phone_number_id"):
        phone = phone_repo.get_by_meta_phone_number_id(session, metadata["phone_number_id"])
        if phone:
            return phone.tenant_id

    # fallback to WABA id from entry id
    for entry in payload.get("entry", []):
        waba_id = entry.get("id")
        if waba_id:
            waba = waba_repo.get_by_meta_waba_id(session, waba_id)
            if waba:
                return waba.tenant_id
    return None


def ingest_webhook(
    session,
    payload: dict[str, Any],
    raw_body: bytes,
    signature: str | None,
    app_secret: str | None,
) -> tuple[Any, bool]:
    if app_secret:
        verifier = WebhookVerifier(app_secret)
        if not verifier.verify(raw_body, signature):
            raise WebhookVerificationError("Invalid webhook signature")

    idempotency_key = derive_idempotency_key(payload)
    tenant_id = resolve_tenant_id(session, payload)
    event, inserted = webhook_repo.insert_webhook_event(
        session, idempotency_key=idempotency_key, payload=payload, tenant_id=tenant_id
    )
    metrics.inc_webhook_received(inserted)
    return event, inserted
