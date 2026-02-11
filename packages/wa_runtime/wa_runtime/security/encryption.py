"""Encryption helpers for credentials-at-rest.

This module provides an optional Fernet-based encryption mechanism for storing
credentials (e.g., Meta access tokens) encrypted in the database.

If encryption env vars are not configured, the framework falls back to storing
plaintext tokens (dev-only). In production, configure encryption keys and run
the migration script to encrypt existing rows.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol


class EncryptionConfigError(RuntimeError):
    """Raised when encryption is configured incorrectly."""


class EncryptionError(RuntimeError):
    """Raised when encryption/decryption fails."""


class Encryptor(Protocol):
    primary_key_id: str

    def encrypt(self, plaintext: str) -> tuple[str, str]: ...
    def decrypt(self, ciphertext: str, key_id: str | None) -> str: ...


@dataclass(frozen=True)
class _Keyring:
    primary_key_id: str
    keys: dict[str, str]


def _parse_keyring_from_env() -> _Keyring | None:
    # Preferred: multi-key keyring for safe rotation.
    keys_raw = (os.getenv("CREDENTIALS_ENC_KEYS") or "").strip()
    if keys_raw:
        keys: dict[str, str] = {}
        for item in keys_raw.split(","):
            item = item.strip()
            if not item:
                continue
            if ":" not in item:
                raise EncryptionConfigError(
                    "Invalid CREDENTIALS_ENC_KEYS entry (expected key_id:key_material)"
                )
            key_id, key_material = item.split(":", 1)
            key_id = key_id.strip()
            key_material = key_material.strip()
            if not key_id or not key_material:
                raise EncryptionConfigError(
                    "Invalid CREDENTIALS_ENC_KEYS entry (blank key_id or key_material)"
                )
            keys[key_id] = key_material

        primary_id = (os.getenv("CREDENTIALS_ENC_PRIMARY_KEY_ID") or "").strip() or next(
            iter(keys)
        )
        if primary_id not in keys:
            raise EncryptionConfigError(
                "CREDENTIALS_ENC_PRIMARY_KEY_ID not found in CREDENTIALS_ENC_KEYS"
            )
        return _Keyring(primary_key_id=primary_id, keys=keys)

    # Simple single-key mode.
    single_key = (os.getenv("CREDENTIALS_ENC_KEY") or "").strip()
    if single_key:
        primary_id = (os.getenv("CREDENTIALS_ENC_PRIMARY_KEY_ID") or "").strip() or "default"
        return _Keyring(primary_key_id=primary_id, keys={primary_id: single_key})

    return None


class FernetEncryptor:
    """Fernet keyring encryptor (supports rotation by key id)."""

    def __init__(self, *, primary_key_id: str, keys: dict[str, str]) -> None:
        try:
            from cryptography.fernet import Fernet  # type: ignore
        except Exception as exc:  # noqa: BLE001
            raise EncryptionConfigError(
                "cryptography is required for credential encryption"
            ) from exc

        if not keys:
            raise EncryptionConfigError("No encryption keys configured")
        if primary_key_id not in keys:
            raise EncryptionConfigError("Primary encryption key id not found in keyring")

        self.primary_key_id = primary_key_id
        self._fernets = {key_id: Fernet(key_material) for key_id, key_material in keys.items()}

    def encrypt(self, plaintext: str) -> tuple[str, str]:
        if not isinstance(plaintext, str) or not plaintext:
            raise EncryptionError("Plaintext must be a non-empty string")
        key_id = self.primary_key_id
        token = self._fernets[key_id].encrypt(plaintext.encode("utf-8"))
        return token.decode("utf-8"), key_id

    def decrypt(self, ciphertext: str, key_id: str | None) -> str:
        if not isinstance(ciphertext, str) or not ciphertext:
            raise EncryptionError("Ciphertext must be a non-empty string")

        # Prefer the stored key id, but allow fallback attempts to support rotation/migrations.
        if key_id and key_id in self._fernets:
            try:
                return self._fernets[key_id].decrypt(ciphertext.encode("utf-8")).decode("utf-8")
            except Exception as exc:  # noqa: BLE001
                raise EncryptionError("Failed to decrypt with configured key_id") from exc

        for f in self._fernets.values():
            try:
                return f.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
            except Exception:  # noqa: BLE001
                continue
        raise EncryptionError("Failed to decrypt with any configured key")


@lru_cache
def get_encryptor() -> Encryptor | None:
    keyring = _parse_keyring_from_env()
    if not keyring:
        return None
    return FernetEncryptor(primary_key_id=keyring.primary_key_id, keys=keyring.keys)


def clear_encryptor_cache() -> None:
    get_encryptor.cache_clear()

