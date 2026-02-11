"""Encrypt legacy plaintext Meta tokens in the database.

This script is safe to run multiple times. It never prints tokens.

Requirements:
- DATABASE_URL configured (or running inside docker compose).
- Credential encryption configured via:
  - CREDENTIALS_ENC_KEY (single key) OR
  - CREDENTIALS_ENC_KEYS + CREDENTIALS_ENC_PRIMARY_KEY_ID (rotation)
"""

from __future__ import annotations

import argparse
import sys

from sqlalchemy import select
from wa_runtime.db.models import MetaCredential
from wa_runtime.db.session import get_session
from wa_runtime.security.encryption import EncryptionError, get_encryptor


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Encrypt legacy plaintext Meta tokens in DB.")
    parser.add_argument(
        "--rekey-all",
        action="store_true",
        help="Re-encrypt all tokens using the primary key (key rotation).",
    )
    return parser


def main() -> None:
    args = _build_parser().parse_args()

    encryptor = get_encryptor()
    if not encryptor:
        raise SystemExit(
            "Encryption is not configured. Set CREDENTIALS_ENC_KEY or CREDENTIALS_ENC_KEYS."
        )

    total = 0
    migrated = 0
    skipped_encrypted = 0
    errors = 0

    with get_session() as session:
        credentials = session.execute(select(MetaCredential)).scalars().all()
        for cred in credentials:
            total += 1
            if not cred.access_token_ciphertext:
                continue

            if cred.encryption_key_id:
                try:
                    plaintext = encryptor.decrypt(
                        cred.access_token_ciphertext, cred.encryption_key_id
                    )
                    if not args.rekey_all:
                        skipped_encrypted += 1
                        continue
                    ciphertext, key_id = encryptor.encrypt(plaintext)
                    cred.access_token_ciphertext = ciphertext
                    cred.encryption_key_id = key_id
                    session.add(cred)
                    migrated += 1
                    continue
                except EncryptionError:
                    # Treat as legacy plaintext (or corrupted). We'll re-encrypt best-effort.
                    pass

            try:
                ciphertext, key_id = encryptor.encrypt(cred.access_token_ciphertext)
            except EncryptionError:
                errors += 1
                continue
            cred.access_token_ciphertext = ciphertext
            cred.encryption_key_id = key_id
            session.add(cred)
            migrated += 1

    print("Encryption migration summary:")
    print(f"  total_rows: {total}")
    print(f"  migrated: {migrated}")
    print(f"  skipped_already_encrypted: {skipped_encrypted}")
    print(f"  errors: {errors}")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

