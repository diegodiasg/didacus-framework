"""Re-sync tenant assets from Meta (scaffold)."""

from __future__ import annotations

import asyncio
import sys

from wa_runtime.db.session import get_session
from wa_runtime.repos import wabas as waba_repo
from wa_runtime.services import template_service


def main() -> None:
    if len(sys.argv) < 3:
        raise SystemExit("Usage: resync_assets.py <tenant_id> <meta_waba_id>")
    tenant_id = sys.argv[1]
    meta_waba_id = sys.argv[2]

    with get_session() as session:
        waba = waba_repo.get_by_meta_waba_id(session, meta_waba_id)
        if not waba or str(waba.tenant_id) != str(tenant_id):
            raise SystemExit("Invalid WABA for tenant")

        asyncio.run(
            template_service.list_templates_async(
                session=session,
                tenant_id=tenant_id,
                waba_id=meta_waba_id,
            )
        )

    print("Template sync attempted. Phone number sync is TODO.")


if __name__ == "__main__":
    main()
