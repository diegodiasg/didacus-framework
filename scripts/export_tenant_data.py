"""Export tenant data (audit logs + messages) with masking.

This script is designed for incident response / compliance export.
It intentionally avoids exporting raw webhook payloads or credentials, and masks
end-user identifiers.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from wa_runtime.db.models import AuditLog, Contact, Conversation, Message
from wa_runtime.db.session import get_session
from wa_runtime.services import audit


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Export tenant data (masked).")
    parser.add_argument("--tenant-id", required=True, help="Tenant UUID")
    parser.add_argument(
        "--out-dir",
        default=None,
        help="Output directory (default: ./exports/<tenant_id>_<utc_timestamp>)",
    )
    parser.add_argument(
        "--since-days",
        type=int,
        default=None,
        help="Only export records newer than N days (optional).",
    )
    return parser


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _mask_last4(value: str | None) -> str | None:
    if not value:
        return None
    digits = "".join(ch for ch in value if ch.isdigit())
    return digits[-4:] if digits else None


def _message_summary(payload: dict) -> dict:
    msg_type = payload.get("type")
    summary: dict[str, object] = {"type": msg_type}

    if msg_type == "text":
        text_obj = payload.get("text")
        if isinstance(text_obj, dict):
            body = text_obj.get("body")
            if isinstance(body, str):
                summary["text_len"] = len(body)
        elif isinstance(text_obj, str):
            summary["text_len"] = len(text_obj)
        return summary

    if msg_type in {"image", "video", "document"}:
        obj = payload.get(msg_type)
        if isinstance(obj, dict):
            summary["has_id"] = bool(obj.get("id"))
            summary["has_link"] = bool(obj.get("link"))
            summary["has_caption"] = bool(obj.get("caption"))
        return summary

    if msg_type == "audio":
        obj = payload.get("audio")
        if isinstance(obj, dict):
            summary["has_id"] = bool(obj.get("id"))
            summary["has_link"] = bool(obj.get("link"))
            summary["voice"] = bool(obj.get("voice") is True)
        return summary

    if msg_type == "interactive":
        obj = payload.get("interactive")
        if isinstance(obj, dict):
            summary["interactive_type"] = obj.get("type")
        return summary

    return summary


def main() -> None:
    args = _build_parser().parse_args()
    tenant_id = args.tenant_id

    ts = _utc_now().strftime("%Y%m%dT%H%M%SZ")
    out_dir = args.out_dir or os.path.join("exports", f"{tenant_id}_{ts}")
    os.makedirs(out_dir, exist_ok=True)

    cutoff: datetime | None = None
    if args.since_days is not None:
        cutoff = _utc_now() - timedelta(days=int(args.since_days))

    audit_path = os.path.join(out_dir, "audit_logs.jsonl")
    messages_path = os.path.join(out_dir, "messages.jsonl")

    audit_count = 0
    message_count = 0

    with get_session() as session:
        audit_stmt = select(AuditLog).where(AuditLog.tenant_id == tenant_id)
        if cutoff is not None:
            audit_stmt = audit_stmt.where(AuditLog.created_at >= cutoff)
        audit_rows = (
            session.execute(audit_stmt.order_by(AuditLog.created_at.asc())).scalars().all()
        )

        with open(audit_path, "w", encoding="utf-8") as f:
            for row in audit_rows:
                obj = {
                    "id": str(row.id),
                    "tenant_id": str(row.tenant_id),
                    "actor_type": row.actor_type,
                    "actor_id": row.actor_id,
                    "action": row.action,
                    "resource_type": row.resource_type,
                    "resource_id": row.resource_id,
                    "phone_number_id": str(row.phone_number_id) if row.phone_number_id else None,
                    "template_id": str(row.template_id) if row.template_id else None,
                    "payload_hash": row.payload_hash,
                    "correlation_id": row.correlation_id,
                    "metadata": row.metadata_json,
                    "created_at": row.created_at.isoformat() if row.created_at else None,
                }
                f.write(json.dumps(obj, separators=(",", ":"), sort_keys=True) + "\n")
                audit_count += 1

        msg_stmt = (
            select(Message, Contact.wa_id)
            .join(Conversation, Conversation.id == Message.conversation_id)
            .join(Contact, Contact.id == Conversation.contact_id)
            .where(Message.tenant_id == tenant_id)
        )
        if cutoff is not None:
            msg_stmt = msg_stmt.where(Message.created_at >= cutoff)
        msg_rows = session.execute(msg_stmt.order_by(Message.created_at.asc())).all()

        with open(messages_path, "w", encoding="utf-8") as f:
            for message, wa_id in msg_rows:
                wa_id_str = str(wa_id) if wa_id else None
                obj = {
                    "id": str(message.id),
                    "tenant_id": str(message.tenant_id),
                    "conversation_id": str(message.conversation_id),
                    "direction": str(message.direction),
                    "type": message.type,
                    "meta_message_id": message.meta_message_id,
                    "contact_wa_id_hash": audit.fingerprint(wa_id_str, salt=tenant_id)
                    if wa_id_str
                    else None,
                    "contact_wa_id_last4": _mask_last4(wa_id_str),
                    "payload_hash": audit.hash_payload(message.payload_json),
                    "payload_summary": _message_summary(message.payload_json or {}),
                    "created_at": message.created_at.isoformat() if message.created_at else None,
                }
                f.write(json.dumps(obj, separators=(",", ":"), sort_keys=True) + "\n")
                message_count += 1

    print("Export completed:")
    print(f"  out_dir: {out_dir}")
    print(f"  audit_logs: {audit_count} rows -> {audit_path}")
    print(f"  messages: {message_count} rows -> {messages_path}")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
