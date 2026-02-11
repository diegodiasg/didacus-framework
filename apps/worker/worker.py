"""Celery app."""

from celery import Celery
from wa_runtime.logging import configure_logging

from apps.worker.settings import WorkerSettings

settings = WorkerSettings()
configure_logging(settings.log_level)

celery_app = Celery(
    "wa_worker",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

celery_app.autodiscover_tasks(["apps.worker.tasks"])

celery_app.conf.beat_schedule = {
    "meta-health-check": {
        "task": "meta_health_check",
        "schedule": 900.0,
        "options": {"queue": "maintenance"},
    },
    "retention-purge": {
        "task": "retention_purge",
        "schedule": 86400.0,
        "options": {"queue": "maintenance"},
    },
}

# Minimize queue build-up and reduce duplicate side effects when under load.
celery_app.conf.worker_prefetch_multiplier = 1

# IMPORTANT: API processes publish tasks using Celery's default queue name ("celery")
# via the default Celery app (driven by env vars). If the worker doesn't consume that
# queue, webhook processing gets stuck and conversation windows never open.
celery_app.conf.task_default_queue = "celery"
celery_app.conf.task_queues = {
    "celery": {
        "exchange": "celery",
        "routing_key": "celery",
    },
    "webhooks": {
        "exchange": "webhooks",
        "routing_key": "webhooks",
    },
    "maintenance": {
        "exchange": "maintenance",
        "routing_key": "maintenance",
    },
    "default": {
        "exchange": "default",
        "routing_key": "default",
    },
    "dlq": {
        "exchange": "dlq",
        "routing_key": "dlq",
    },
}

celery_app.conf.task_routes = {
    "process_webhook_event": {"queue": "webhooks"},
    "process_webhook_event_dlq": {"queue": "webhooks"},
    "meta_health_check": {"queue": "maintenance"},
    "retention_purge": {"queue": "maintenance"},
}
