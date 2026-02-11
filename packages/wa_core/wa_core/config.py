"""Configuration for WhatsApp Cloud API client."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class CoreSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="META_", case_sensitive=False)

    graph_base_url: str = Field(default="https://graph.facebook.com/v19.0")
    access_token: str = Field(default="")
    timeout_seconds: float = Field(default=10.0)
    max_retries: int = Field(default=2)
    backoff_seconds: float = Field(default=0.5)
    user_agent: str = Field(default="wa-core/0.1.0")
