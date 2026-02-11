"""Token health check runner."""

from __future__ import annotations

import asyncio
import os

from wa_runtime.db.session import get_session
from wa_runtime.services import meta_health


def main() -> None:
    graph_base_url = os.getenv("META_GRAPH_BASE_URL", "https://graph.facebook.com/v19.0")
    app_id = os.getenv("META_APP_ID")
    app_secret = os.getenv("META_APP_SECRET")
    alert_webhook_url = os.getenv("ALERT_WEBHOOK_URL")

    with get_session() as session:
        result = asyncio.run(
            meta_health.check_tokens_async(
                session=session,
                graph_base_url=graph_base_url,
                app_id=app_id,
                app_secret=app_secret,
                alert_webhook_url=alert_webhook_url,
            )
        )

    print(result)


if __name__ == "__main__":
    main()
