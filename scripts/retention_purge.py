"""Run data retention purge."""

from __future__ import annotations

import os

from wa_runtime.db.session import get_session
from wa_runtime.services import retention


def _get_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def main() -> None:
    data_days = _get_int("DATA_RETENTION_DAYS", retention.DEFAULT_DATA_RETENTION_DAYS)
    audit_days = _get_int("AUDIT_RETENTION_DAYS", retention.DEFAULT_AUDIT_RETENTION_DAYS)
    with get_session() as session:
        result = retention.purge_retention(
            session=session,
            data_retention_days=data_days,
            audit_retention_days=audit_days,
        )
    print(result)


if __name__ == "__main__":
    main()
