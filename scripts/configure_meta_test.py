"""Configure tenant with real Meta WABA/phone assets for testing."""

from __future__ import annotations

import argparse
import os
import sys
import traceback
import uuid

from wa_runtime.db.session import get_session
from wa_runtime.repos import meta_credentials as credential_repo
from wa_runtime.repos import phone_numbers as phone_repo
from wa_runtime.repos import wabas as waba_repo


def _parse_uuid(value: str | uuid.UUID, label: str) -> str:
    try:
        if isinstance(value, uuid.UUID):
            return str(value)
        return str(uuid.UUID(str(value)))
    except ValueError as exc:
        raise SystemExit(f"Invalid {label}: {value}") from exc


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Configure Meta WABA and phone number for a tenant."
    )
    parser.add_argument("--tenant-id", required=True, help="Tenant UUID")
    parser.add_argument("--meta-waba-id", required=True, help="Meta WABA ID")
    parser.add_argument("--meta-phone-number-id", required=True, help="Meta phone number ID")
    parser.add_argument(
        "--display-phone-number",
        default=None,
        help="Display phone number (E.164)",
    )
    parser.add_argument(
        "--phone-number-uuid",
        default=None,
        help="Existing phone_numbers.id to update (optional)",
    )
    parser.add_argument(
        "--access-token",
        default=None,
        help="Meta access token (optional, falls back to META_ACCESS_TOKEN env var)",
    )
    return parser


def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()

    tenant_id = _parse_uuid(args.tenant_id, "tenant-id")
    phone_uuid = (
        _parse_uuid(args.phone_number_uuid, "phone-number-uuid")
        if args.phone_number_uuid
        else None
    )

    with get_session() as session:
        existing_waba = waba_repo.get_by_meta_waba_id(session, args.meta_waba_id)
        if existing_waba and str(existing_waba.tenant_id) != str(tenant_id):
            raise SystemExit(
                "Meta WABA already belongs to a different tenant "
                f"(current_tenant_id={existing_waba.tenant_id})"
            )
        waba = existing_waba or waba_repo.get_or_create_waba(session, tenant_id, args.meta_waba_id)

        existing_phone = phone_repo.get_by_meta_phone_number_id(session, args.meta_phone_number_id)
        if existing_phone and str(existing_phone.tenant_id) != str(tenant_id):
            raise SystemExit(
                "Meta phone number already belongs to a different tenant "
                f"(current_tenant_id={existing_phone.tenant_id})"
            )

        if existing_phone:
            phone = existing_phone
            phone.waba_id = waba.id
            if args.display_phone_number:
                phone.display_phone_number = args.display_phone_number
            session.add(phone)
        elif phone_uuid:
            phone = phone_repo.get_by_id(session, phone_uuid)
            if not phone:
                raise SystemExit("phone-number-uuid not found")
            if str(phone.tenant_id) != str(tenant_id):
                raise SystemExit("phone-number-uuid belongs to a different tenant")
            phone.meta_phone_number_id = args.meta_phone_number_id
            phone.waba_id = waba.id
            if args.display_phone_number:
                phone.display_phone_number = args.display_phone_number
            session.add(phone)
        else:
            phone = phone_repo.get_or_create_phone_number(
                session,
                tenant_id=tenant_id,
                waba_id=waba.id,
                meta_phone_number_id=args.meta_phone_number_id,
                display_phone_number=args.display_phone_number,
            )

        token = args.access_token or os.getenv("META_ACCESS_TOKEN")
        token_stored = False
        if token:
            credential_repo.upsert_token(session, tenant_id, token, waba_id=waba.id)
            token_stored = True

        waba_id = str(waba.id)
        phone_id = str(phone.id)
        display_phone = phone.display_phone_number

    print("Configured tenant assets:")
    print(f"  tenant_id: {tenant_id}")
    print(f"  meta_waba_id: {args.meta_waba_id}")
    print(f"  waba_uuid: {waba_id}")
    print(f"  meta_phone_number_id: {args.meta_phone_number_id}")
    print(f"  phone_number_uuid: {phone_id}")
    print(f"  display_phone_number: {display_phone}")
    print(f"  token_stored: {token_stored}")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc()
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
