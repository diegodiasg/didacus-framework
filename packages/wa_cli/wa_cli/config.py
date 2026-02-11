"""Local profile configuration for didacus CLI."""

from __future__ import annotations

import os
import stat
import tomllib
from pathlib import Path

import tomli_w
from pydantic import BaseModel, Field

CONFIG_PATH_ENV = "DIDACUS_CONFIG_PATH"


class Profile(BaseModel):
    name: str
    base_url: str = "http://localhost:8000"
    tenant_id: str | None = None
    api_key: str | None = None
    actor_id: str | None = None
    internal_token: str | None = None
    timeout_seconds: float = 20.0


class CliConfig(BaseModel):
    active_profile: str | None = None
    profiles: dict[str, Profile] = Field(default_factory=dict)


def default_config_path() -> Path:
    return Path.home() / ".didacus" / "config.toml"


def get_config_path() -> Path:
    custom = os.getenv(CONFIG_PATH_ENV)
    if custom:
        return Path(custom).expanduser()
    return default_config_path()


def _enforce_file_permissions(path: Path) -> None:
    if not path.exists():
        return
    os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)


def load_config(path: Path | None = None) -> CliConfig:
    target = path or get_config_path()
    if not target.exists():
        return CliConfig()
    data = tomllib.loads(target.read_text(encoding="utf-8"))
    config = CliConfig.model_validate(data)
    _enforce_file_permissions(target)
    return config


def save_config(config: CliConfig, path: Path | None = None) -> Path:
    target = path or get_config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = config.model_dump(mode="json", exclude_none=True)
    target.write_text(tomli_w.dumps(payload), encoding="utf-8")
    _enforce_file_permissions(target)
    return target
