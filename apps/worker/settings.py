"""Worker settings."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class WorkerSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="", case_sensitive=False)

    celery_broker_url: str = Field(
        default="redis://redis:6379/0", alias="CELERY_BROKER_URL"
    )
    celery_result_backend: str = Field(
        default="redis://redis:6379/1", alias="CELERY_RESULT_BACKEND"
    )
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    default_agent: str | None = Field(default=None, alias="DEFAULT_AGENT")
    meta_graph_base_url: str = Field(
        default="https://graph.facebook.com/v19.0", alias="META_GRAPH_BASE_URL"
    )
    meta_app_id: str | None = Field(default=None, alias="META_APP_ID")
    meta_app_secret: str | None = Field(default=None, alias="META_APP_SECRET")
    alert_webhook_url: str | None = Field(default=None, alias="ALERT_WEBHOOK_URL")
    data_retention_days: int = Field(default=90, alias="DATA_RETENTION_DAYS")
    audit_retention_days: int = Field(default=365, alias="AUDIT_RETENTION_DAYS")

    webhook_task_soft_time_limit: int = Field(default=25, alias="WEBHOOK_TASK_SOFT_TIME_LIMIT")
    webhook_task_time_limit: int = Field(default=30, alias="WEBHOOK_TASK_TIME_LIMIT")
