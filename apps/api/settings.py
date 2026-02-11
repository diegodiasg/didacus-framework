"""API settings."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ApiSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="", case_sensitive=False)

    app_env: str = Field(default="development", alias="APP_ENV")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    api_key_header: str = Field(default="X-API-Key", alias="API_KEY_HEADER")
    meta_app_secret: str | None = Field(default=None, alias="META_APP_SECRET")
    webhook_verify_token: str | None = Field(default=None, alias="WEBHOOK_VERIFY_TOKEN")
    meta_graph_base_url: str = Field(
        default="https://graph.facebook.com/v19.0", alias="META_GRAPH_BASE_URL"
    )
    meta_oauth_token_url: str = Field(
        default="https://graph.facebook.com/v19.0/oauth/access_token",
        alias="META_OAUTH_TOKEN_URL",
    )
    meta_app_id: str | None = Field(default=None, alias="META_APP_ID")
    meta_redirect_uri: str | None = Field(default=None, alias="META_REDIRECT_URI")
    meta_embedded_signup_base_url: str = Field(
        default="https://www.facebook.com/v19.0/dialog/oauth",
        alias="META_EMBEDDED_SIGNUP_BASE_URL",
    )
    meta_embedded_signup_config_id: str | None = Field(
        default=None, alias="META_EMBEDDED_SIGNUP_CONFIG_ID"
    )
    default_agent: str | None = Field(default=None, alias="DEFAULT_AGENT")
    internal_api_token: str | None = Field(default=None, alias="INTERNAL_API_TOKEN")
    alert_webhook_url: str | None = Field(default=None, alias="ALERT_WEBHOOK_URL")

    redis_url: str = Field(default="redis://redis:6379/0", alias="REDIS_URL")

    rate_limit_enabled: bool = Field(default=False, alias="RATE_LIMIT_ENABLED")
    rate_limit_rpm_default: int = Field(default=60, alias="RATE_LIMIT_RPM_DEFAULT")
    rate_limit_rpm_send_any: int = Field(default=30, alias="RATE_LIMIT_RPM_SEND_ANY")
    rate_limit_rpm_media_upload: int = Field(default=10, alias="RATE_LIMIT_RPM_MEDIA_UPLOAD")
    rate_limit_rpm_templates: int = Field(default=20, alias="RATE_LIMIT_RPM_TEMPLATES")
