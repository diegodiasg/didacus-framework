"""Runtime context resolution (flags > env > profile)."""

from __future__ import annotations

import os
from dataclasses import dataclass

from wa_cli.config import CliConfig, Profile

ENV_PROFILE = "DIDACUS_PROFILE"
ENV_BASE_URL = "DIDACUS_BASE_URL"
ENV_TENANT_ID = "DIDACUS_TENANT_ID"
ENV_API_KEY = "DIDACUS_API_KEY"
ENV_ACTOR_ID = "DIDACUS_ACTOR_ID"
ENV_INTERNAL_TOKEN = "DIDACUS_INTERNAL_TOKEN"


class ContextError(Exception):
    """Raised when required runtime context fields are missing."""


@dataclass
class RuntimeContext:
    profile_name: str | None
    base_url: str
    tenant_id: str | None
    api_key: str | None
    actor_id: str | None
    internal_token: str | None
    timeout_seconds: float


def _select_profile(config: CliConfig, requested: str | None) -> tuple[str | None, Profile | None]:
    profile_name = requested or os.getenv(ENV_PROFILE) or config.active_profile
    if not profile_name:
        return None, None
    return profile_name, config.profiles.get(profile_name)


def _pick(flag_value: str | None, env_name: str, profile_value: str | None) -> str | None:
    if flag_value:
        return flag_value
    env_value = os.getenv(env_name)
    if env_value:
        return env_value
    return profile_value


def resolve_runtime_context(
    config: CliConfig,
    *,
    profile_name: str | None = None,
    base_url: str | None = None,
    tenant_id: str | None = None,
    api_key: str | None = None,
    actor_id: str | None = None,
    internal_token: str | None = None,
    require_tenant: bool = False,
    require_api_key: bool = False,
    require_actor_id: bool = False,
    require_internal_token: bool = False,
) -> RuntimeContext:
    selected_name, profile = _select_profile(config, profile_name)
    profile = profile or Profile(name="__ad_hoc__")

    resolved = RuntimeContext(
        profile_name=selected_name,
        base_url=_pick(base_url, ENV_BASE_URL, profile.base_url) or "http://localhost:8000",
        tenant_id=_pick(tenant_id, ENV_TENANT_ID, profile.tenant_id),
        api_key=_pick(api_key, ENV_API_KEY, profile.api_key),
        actor_id=_pick(actor_id, ENV_ACTOR_ID, profile.actor_id),
        internal_token=_pick(internal_token, ENV_INTERNAL_TOKEN, profile.internal_token),
        timeout_seconds=profile.timeout_seconds or 20.0,
    )

    missing: list[str] = []
    if require_tenant and not resolved.tenant_id:
        missing.append("tenant_id")
    if require_api_key and not resolved.api_key:
        missing.append("api_key")
    if require_actor_id and not resolved.actor_id:
        missing.append("actor_id")
    if require_internal_token and not resolved.internal_token:
        missing.append("internal_token")
    if missing:
        joined = ", ".join(missing)
        raise ContextError(
            f"Campos obrigatorios ausentes: {joined}. "
            "Defina via flag, variavel DIDACUS_* ou perfil ativo."
        )
    return resolved

