from __future__ import annotations

from wa_runtime.logging import redact_secrets


def test_redact_secrets_removes_meta_access_tokens_and_auth_headers() -> None:
    raw = (
        "Authorization: Bearer EAAABCDEFGHIJKLMNOPQRSTUVWXYZ123456 "
        "url=https://graph.facebook.com/v19.0/me?access_token=EAAZZZ111222333"
    )
    redacted = redact_secrets(raw)
    assert "EAAABCDEFGHIJKLMNOPQRSTUVWXYZ123456" not in redacted
    assert "access_token=EAAZZZ111222333" not in redacted
    assert "[REDACTED]" in redacted

