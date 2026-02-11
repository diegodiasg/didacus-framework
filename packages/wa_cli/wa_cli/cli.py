"""didacus CLI entrypoint."""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from typing import Any, NoReturn

import typer
from rich.prompt import Confirm, Prompt

from wa_cli.client import ApiClient, ApiError
from wa_cli.config import Profile, get_config_path, load_config, save_config
from wa_cli.context import ContextError, resolve_runtime_context
from wa_cli.render import echo_error, echo_json, echo_success, echo_table, format_event_line

app = typer.Typer(help="CLI do framework Didacus (WhatsApp Provider).")
profile_app = typer.Typer(help="Gerenciamento de perfis.")
waba_app = typer.Typer(help="Gerenciamento de WABAs.")
onboarding_app = typer.Typer(help="Fluxos de onboarding.")
assets_app = typer.Typer(help="Status de assets.")
agent_app = typer.Typer(help="Configuracao de agents.")
msg_app = typer.Typer(help="Mensageria e escuta de eventos.")
media_app = typer.Typer(help="Operacoes de media.")
flow_app = typer.Typer(help="Operacoes de fluxo.")
conv_app = typer.Typer(help="Operacoes de conversas.")
template_app = typer.Typer(help="Operacoes de templates.")
dlq_app = typer.Typer(help="Operacoes internas de DLQ.")
audit_app = typer.Typer(help="Consulta de auditoria interna.")
local_app = typer.Typer(help="Atalhos locais para Docker/scripts.")

app.add_typer(profile_app, name="profile")
app.add_typer(waba_app, name="waba")
app.add_typer(onboarding_app, name="onboarding")
app.add_typer(assets_app, name="assets")
app.add_typer(agent_app, name="agent")
app.add_typer(msg_app, name="msg")
app.add_typer(media_app, name="media")
app.add_typer(flow_app, name="flow")
app.add_typer(conv_app, name="conv")
app.add_typer(template_app, name="template")
app.add_typer(dlq_app, name="dlq")
app.add_typer(audit_app, name="audit")
app.add_typer(local_app, name="local")


def _abort(message: str, code: int = 2) -> NoReturn:
    echo_error(message)
    raise typer.Exit(code)


def _client_from_context(
    *,
    profile: str | None,
    base_url: str | None,
    tenant_id: str | None,
    api_key: str | None,
    actor_id: str | None,
    internal_token: str | None,
    require_tenant: bool = False,
    require_api_key: bool = False,
    require_actor_id: bool = False,
    require_internal_token: bool = False,
) -> tuple[ApiClient, Any]:
    config = load_config()
    try:
        ctx = resolve_runtime_context(
            config,
            profile_name=profile,
            base_url=base_url,
            tenant_id=tenant_id,
            api_key=api_key,
            actor_id=actor_id,
            internal_token=internal_token,
            require_tenant=require_tenant,
            require_api_key=require_api_key,
            require_actor_id=require_actor_id,
            require_internal_token=require_internal_token,
        )
    except ContextError as exc:
        _abort(str(exc))
    return ApiClient(ctx), ctx


def _handle_api_error(exc: ApiError) -> None:
    _abort(f"Erro API ({exc.status_code}): {exc.detail}", code=1)


def _load_json_file(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        _abort(f"Falha ao ler JSON '{path}': {exc}")
    return None


def _run_local(command: list[str]) -> None:
    result = subprocess.run(command, check=False)
    if result.returncode != 0:
        raise typer.Exit(result.returncode)


@app.command("init")
def init_profile() -> None:
    """Wizard de inicializacao de perfil."""
    config = load_config()

    profile_name = Prompt.ask("Nome do perfil", default=config.active_profile or "default")
    existing = config.profiles.get(profile_name)
    if existing and not Confirm.ask(
        f"Perfil '{profile_name}' ja existe. Sobrescrever?",
        default=False,
    ):
        _abort("Operacao cancelada.", code=1)

    base_default = existing.base_url if existing else "http://localhost:8000"
    tenant_default = existing.tenant_id if existing else ""
    api_key_default = existing.api_key if existing else ""
    actor_default = existing.actor_id if existing else ""
    internal_default = existing.internal_token if existing else ""

    profile = Profile(
        name=profile_name,
        base_url=Prompt.ask("Base URL da API", default=base_default),
        tenant_id=Prompt.ask("Tenant ID (opcional)", default=tenant_default) or None,
        api_key=Prompt.ask("API Key (opcional)", default=api_key_default) or None,
        actor_id=Prompt.ask("Actor ID (opcional)", default=actor_default) or None,
        internal_token=Prompt.ask("Internal Token (opcional)", default=internal_default) or None,
    )
    config.profiles[profile_name] = profile
    config.active_profile = profile_name
    target = save_config(config)
    echo_success(f"Perfil '{profile_name}' salvo em {target}.")


@profile_app.command("list")
def profile_list() -> None:
    config = load_config()
    rows: list[list[str]] = []
    for name, profile in sorted(config.profiles.items()):
        rows.append(
            [
                name,
                profile.base_url,
                profile.tenant_id or "-",
                "sim" if config.active_profile == name else "nao",
            ]
        )
    if not rows:
        echo_success("Nenhum perfil configurado.")
        return
    echo_table("Perfis", ["nome", "base_url", "tenant_id", "ativo"], rows)


@profile_app.command("show")
def profile_show(name: str | None = typer.Argument(default=None)) -> None:
    config = load_config()
    selected = name or config.active_profile
    if not selected:
        _abort("Nenhum perfil ativo. Use 'didacus init' ou 'didacus profile use'.")
    profile = config.profiles.get(selected)
    if not profile:
        _abort(f"Perfil '{selected}' nao encontrado.")
    echo_json(
        {
            "active_profile": config.active_profile,
            "profile": profile.model_dump(),
            "config_path": str(get_config_path()),
        }
    )


@profile_app.command("use")
def profile_use(name: str) -> None:
    config = load_config()
    if name not in config.profiles:
        _abort(f"Perfil '{name}' nao encontrado.")
    config.active_profile = name
    save_config(config)
    echo_success(f"Perfil ativo: {name}")


@profile_app.command("set")
def profile_set(
    name: str = typer.Argument(...),
    base_url: str | None = typer.Option(default=None),
    tenant_id: str | None = typer.Option(default=None),
    api_key: str | None = typer.Option(default=None),
    actor_id: str | None = typer.Option(default=None),
    internal_token: str | None = typer.Option(default=None),
    timeout_seconds: float | None = typer.Option(default=None),
    make_active: bool = typer.Option(default=False, help="Define perfil como ativo."),
) -> None:
    config = load_config()
    profile = config.profiles.get(name) or Profile(name=name)
    if base_url is not None:
        profile.base_url = base_url
    if tenant_id is not None:
        profile.tenant_id = tenant_id or None
    if api_key is not None:
        profile.api_key = api_key or None
    if actor_id is not None:
        profile.actor_id = actor_id or None
    if internal_token is not None:
        profile.internal_token = internal_token or None
    if timeout_seconds is not None:
        profile.timeout_seconds = timeout_seconds
    config.profiles[name] = profile
    if make_active or config.active_profile is None:
        config.active_profile = name
    save_config(config)
    echo_success(f"Perfil '{name}' atualizado.")


@profile_app.command("delete")
def profile_delete(name: str) -> None:
    config = load_config()
    if name not in config.profiles:
        _abort(f"Perfil '{name}' nao encontrado.")
    del config.profiles[name]
    if config.active_profile == name:
        config.active_profile = next(iter(config.profiles.keys()), None)
    save_config(config)
    echo_success(f"Perfil '{name}' removido.")


@app.command("health")
def health(
    profile: str | None = typer.Option(default=None),
    base_url: str | None = typer.Option(default=None),
) -> None:
    client, _ = _client_from_context(
        profile=profile,
        base_url=base_url,
        tenant_id=None,
        api_key=None,
        actor_id=None,
        internal_token=None,
    )
    try:
        payload = client.request_json("GET", "/healthz", include_auth=False)
    except ApiError as exc:
        _handle_api_error(exc)
    finally:
        client.close()
    echo_json(payload)


@waba_app.command("list")
def waba_list(
    profile: str | None = typer.Option(default=None),
    base_url: str | None = typer.Option(default=None),
    tenant_id: str | None = typer.Option(default=None),
    api_key: str | None = typer.Option(default=None),
    actor_id: str | None = typer.Option(default=None),
) -> None:
    client, ctx = _client_from_context(
        profile=profile,
        base_url=base_url,
        tenant_id=tenant_id,
        api_key=api_key,
        actor_id=actor_id,
        internal_token=None,
        require_tenant=True,
        require_api_key=True,
        require_actor_id=True,
    )
    try:
        payload = client.request_json("GET", "/v1/wabas", params={"tenant_id": ctx.tenant_id})
    except ApiError as exc:
        _handle_api_error(exc)
    finally:
        client.close()
    echo_json(payload)


@waba_app.command("bind")
def waba_bind(
    meta_waba_id: str = typer.Option(...),
    meta_phone_number_id: str = typer.Option(...),
    display_phone_number: str | None = typer.Option(default=None),
    access_token: str | None = typer.Option(default=None, help="Token Meta opcional."),
    profile: str | None = typer.Option(default=None),
    base_url: str | None = typer.Option(default=None),
    tenant_id: str | None = typer.Option(default=None),
    api_key: str | None = typer.Option(default=None),
    actor_id: str | None = typer.Option(default=None),
) -> None:
    client, ctx = _client_from_context(
        profile=profile,
        base_url=base_url,
        tenant_id=tenant_id,
        api_key=api_key,
        actor_id=actor_id,
        internal_token=None,
        require_tenant=True,
        require_api_key=True,
        require_actor_id=True,
    )
    body = {
        "tenant_id": ctx.tenant_id,
        "meta_waba_id": meta_waba_id,
        "meta_phone_number_id": meta_phone_number_id,
        "display_phone_number": display_phone_number,
        "access_token": access_token,
    }
    try:
        payload = client.request_json("POST", "/v1/wabas/bind", json_body=body)
    except ApiError as exc:
        _handle_api_error(exc)
    finally:
        client.close()
    echo_json(payload)


@onboarding_app.command("start")
def onboarding_start(
    redirect_uri: str | None = typer.Option(default=None),
    config_id: str | None = typer.Option(default=None),
    scope: list[str] = typer.Option(default=[]),
    profile: str | None = typer.Option(default=None),
    base_url: str | None = typer.Option(default=None),
    tenant_id: str | None = typer.Option(default=None),
    api_key: str | None = typer.Option(default=None),
    actor_id: str | None = typer.Option(default=None),
) -> None:
    client, ctx = _client_from_context(
        profile=profile,
        base_url=base_url,
        tenant_id=tenant_id,
        api_key=api_key,
        actor_id=actor_id,
        internal_token=None,
        require_tenant=True,
        require_api_key=True,
        require_actor_id=True,
    )
    body: dict[str, Any] = {"tenant_id": ctx.tenant_id}
    if redirect_uri:
        body["redirect_uri"] = redirect_uri
    if config_id:
        body["config_id"] = config_id
    if scope:
        body["scopes"] = scope
    try:
        payload = client.request_json(
            "POST",
            "/v1/onboarding/embedded-signup/start",
            json_body=body,
        )
    except ApiError as exc:
        _handle_api_error(exc)
    finally:
        client.close()
    echo_json(payload)


@onboarding_app.command("callback")
def onboarding_callback(
    state: str = typer.Option(...),
    code: str | None = typer.Option(default=None),
    error: str | None = typer.Option(default=None),
    waba_id: str | None = typer.Option(default=None),
    phone: list[str] = typer.Option(default=[], help="Formato: <id>:<display_number>"),
    raw_payload_file: Path | None = typer.Option(default=None),
    profile: str | None = typer.Option(default=None),
    base_url: str | None = typer.Option(default=None),
    tenant_id: str | None = typer.Option(default=None),
    api_key: str | None = typer.Option(default=None),
    actor_id: str | None = typer.Option(default=None),
) -> None:
    phone_numbers: list[dict[str, str]] = []
    for item in phone:
        if ":" in item:
            pid, display = item.split(":", 1)
        else:
            pid, display = item, ""
        phone_numbers.append({"id": pid, "display_phone_number": display})
    raw_payload = _load_json_file(raw_payload_file) if raw_payload_file else {}

    client, ctx = _client_from_context(
        profile=profile,
        base_url=base_url,
        tenant_id=tenant_id,
        api_key=api_key,
        actor_id=actor_id,
        internal_token=None,
        require_tenant=True,
        require_api_key=True,
        require_actor_id=True,
    )
    body = {
        "tenant_id": ctx.tenant_id,
        "state": state,
        "code": code,
        "error": error,
        "waba_id": waba_id,
        "phone_numbers": phone_numbers or None,
        "raw_payload": raw_payload,
    }
    try:
        payload = client.request_json(
            "POST",
            "/v1/onboarding/embedded-signup/callback",
            json_body=body,
        )
    except ApiError as exc:
        _handle_api_error(exc)
    finally:
        client.close()
    echo_json(payload)


@onboarding_app.command("sync")
def onboarding_sync(
    meta_waba_id: str = typer.Option(...),
    sync_templates: bool = typer.Option(default=False),
    profile: str | None = typer.Option(default=None),
    base_url: str | None = typer.Option(default=None),
    tenant_id: str | None = typer.Option(default=None),
    api_key: str | None = typer.Option(default=None),
    actor_id: str | None = typer.Option(default=None),
) -> None:
    client, ctx = _client_from_context(
        profile=profile,
        base_url=base_url,
        tenant_id=tenant_id,
        api_key=api_key,
        actor_id=actor_id,
        internal_token=None,
        require_tenant=True,
        require_api_key=True,
        require_actor_id=True,
    )
    body = {
        "tenant_id": ctx.tenant_id,
        "meta_waba_id": meta_waba_id,
        "sync_templates": sync_templates,
    }
    try:
        payload = client.request_json(
            "POST",
            "/v1/onboarding/embedded-signup/sync-assets",
            json_body=body,
        )
    except ApiError as exc:
        _handle_api_error(exc)
    finally:
        client.close()
    echo_json(payload)


@assets_app.command("status")
def assets_status(
    meta_waba_id: str = typer.Option(...),
    profile: str | None = typer.Option(default=None),
    base_url: str | None = typer.Option(default=None),
    tenant_id: str | None = typer.Option(default=None),
    api_key: str | None = typer.Option(default=None),
    actor_id: str | None = typer.Option(default=None),
) -> None:
    client, ctx = _client_from_context(
        profile=profile,
        base_url=base_url,
        tenant_id=tenant_id,
        api_key=api_key,
        actor_id=actor_id,
        internal_token=None,
        require_tenant=True,
        require_api_key=True,
        require_actor_id=True,
    )
    try:
        payload = client.request_json(
            "GET",
            "/v1/assets/status",
            params={"tenant_id": ctx.tenant_id, "meta_waba_id": meta_waba_id},
        )
    except ApiError as exc:
        _handle_api_error(exc)
    finally:
        client.close()
    echo_json(payload)


@agent_app.command("available")
def agent_available(
    profile: str | None = typer.Option(default=None),
    base_url: str | None = typer.Option(default=None),
    tenant_id: str | None = typer.Option(default=None),
    api_key: str | None = typer.Option(default=None),
    actor_id: str | None = typer.Option(default=None),
) -> None:
    client, ctx = _client_from_context(
        profile=profile,
        base_url=base_url,
        tenant_id=tenant_id,
        api_key=api_key,
        actor_id=actor_id,
        internal_token=None,
        require_tenant=True,
        require_api_key=True,
        require_actor_id=True,
    )
    try:
        payload = client.request_json(
            "GET",
            "/v1/agents/available",
            params={"tenant_id": ctx.tenant_id},
        )
    except ApiError as exc:
        _handle_api_error(exc)
    finally:
        client.close()
    echo_json(payload)


@agent_app.command("show")
def agent_show(
    phone_number_id: str | None = typer.Option(default=None),
    profile: str | None = typer.Option(default=None),
    base_url: str | None = typer.Option(default=None),
    tenant_id: str | None = typer.Option(default=None),
    api_key: str | None = typer.Option(default=None),
    actor_id: str | None = typer.Option(default=None),
) -> None:
    client, ctx = _client_from_context(
        profile=profile,
        base_url=base_url,
        tenant_id=tenant_id,
        api_key=api_key,
        actor_id=actor_id,
        internal_token=None,
        require_tenant=True,
        require_api_key=True,
        require_actor_id=True,
    )
    params = {"tenant_id": ctx.tenant_id}
    if phone_number_id:
        params["phone_number_id"] = phone_number_id
    try:
        payload = client.request_json("GET", "/v1/agents/config", params=params)
    except ApiError as exc:
        _handle_api_error(exc)
    finally:
        client.close()
    echo_json(payload)


@agent_app.command("set")
def agent_set(
    scope: str = typer.Option(..., help="tenant|phone"),
    agent_name: str = typer.Option(..., help="echo|openai_stub"),
    phone_number_id: str | None = typer.Option(default=None),
    settings_file: Path | None = typer.Option(default=None),
    profile: str | None = typer.Option(default=None),
    base_url: str | None = typer.Option(default=None),
    tenant_id: str | None = typer.Option(default=None),
    api_key: str | None = typer.Option(default=None),
    actor_id: str | None = typer.Option(default=None),
) -> None:
    if scope not in {"tenant", "phone"}:
        _abort("scope deve ser 'tenant' ou 'phone'.")
    settings = _load_json_file(settings_file) if settings_file else {}

    client, ctx = _client_from_context(
        profile=profile,
        base_url=base_url,
        tenant_id=tenant_id,
        api_key=api_key,
        actor_id=actor_id,
        internal_token=None,
        require_tenant=True,
        require_api_key=True,
        require_actor_id=True,
    )
    body = {
        "tenant_id": ctx.tenant_id,
        "scope": scope,
        "phone_number_id": phone_number_id,
        "agent_name": agent_name,
        "enabled": True,
        "settings": settings,
    }
    try:
        payload = client.request_json("PUT", "/v1/agents/config", json_body=body)
    except ApiError as exc:
        _handle_api_error(exc)
    finally:
        client.close()
    echo_json(payload)


@agent_app.command("disable")
def agent_disable(
    scope: str = typer.Option(..., help="tenant|phone"),
    phone_number_id: str | None = typer.Option(default=None),
    agent_name: str | None = typer.Option(default=None),
    profile: str | None = typer.Option(default=None),
    base_url: str | None = typer.Option(default=None),
    tenant_id: str | None = typer.Option(default=None),
    api_key: str | None = typer.Option(default=None),
    actor_id: str | None = typer.Option(default=None),
) -> None:
    if scope not in {"tenant", "phone"}:
        _abort("scope deve ser 'tenant' ou 'phone'.")
    client, ctx = _client_from_context(
        profile=profile,
        base_url=base_url,
        tenant_id=tenant_id,
        api_key=api_key,
        actor_id=actor_id,
        internal_token=None,
        require_tenant=True,
        require_api_key=True,
        require_actor_id=True,
    )
    body = {
        "tenant_id": ctx.tenant_id,
        "scope": scope,
        "phone_number_id": phone_number_id,
        "agent_name": agent_name,
        "enabled": False,
        "settings": {},
    }
    try:
        payload = client.request_json("PUT", "/v1/agents/config", json_body=body)
    except ApiError as exc:
        _handle_api_error(exc)
    finally:
        client.close()
    echo_json(payload)


@msg_app.command("send-text")
def msg_send_text(
    phone_number_id: str = typer.Option(...),
    to_wa_id: str = typer.Option(...),
    text: str = typer.Option(...),
    profile: str | None = typer.Option(default=None),
    base_url: str | None = typer.Option(default=None),
    tenant_id: str | None = typer.Option(default=None),
    api_key: str | None = typer.Option(default=None),
    actor_id: str | None = typer.Option(default=None),
) -> None:
    client, ctx = _client_from_context(
        profile=profile,
        base_url=base_url,
        tenant_id=tenant_id,
        api_key=api_key,
        actor_id=actor_id,
        internal_token=None,
        require_tenant=True,
        require_api_key=True,
        require_actor_id=True,
    )
    body = {
        "tenant_id": ctx.tenant_id,
        "phone_number_id": phone_number_id,
        "to_wa_id": to_wa_id,
        "text": text,
    }
    try:
        payload = client.request_json("POST", "/v1/messages/send", json_body=body)
    except ApiError as exc:
        _handle_api_error(exc)
    finally:
        client.close()
    echo_json(payload)


@msg_app.command("send-template")
def msg_send_template(
    phone_number_id: str = typer.Option(...),
    to_wa_id: str = typer.Option(...),
    template_name: str = typer.Option(...),
    language_code: str = typer.Option(default="en_US"),
    components_file: Path | None = typer.Option(default=None),
    profile: str | None = typer.Option(default=None),
    base_url: str | None = typer.Option(default=None),
    tenant_id: str | None = typer.Option(default=None),
    api_key: str | None = typer.Option(default=None),
    actor_id: str | None = typer.Option(default=None),
) -> None:
    components = _load_json_file(components_file) if components_file else None
    client, ctx = _client_from_context(
        profile=profile,
        base_url=base_url,
        tenant_id=tenant_id,
        api_key=api_key,
        actor_id=actor_id,
        internal_token=None,
        require_tenant=True,
        require_api_key=True,
        require_actor_id=True,
    )
    body = {
        "tenant_id": ctx.tenant_id,
        "phone_number_id": phone_number_id,
        "to_wa_id": to_wa_id,
        "template_name": template_name,
        "language_code": language_code,
        "components": components,
    }
    try:
        payload = client.request_json("POST", "/v1/messages/send_template", json_body=body)
    except ApiError as exc:
        _handle_api_error(exc)
    finally:
        client.close()
    echo_json(payload)


@msg_app.command("send-any")
def msg_send_any(
    phone_number_id: str = typer.Option(...),
    to_wa_id: str = typer.Option(...),
    payload_file: Path = typer.Option(...),
    reply_to_message_id: str | None = typer.Option(default=None),
    profile: str | None = typer.Option(default=None),
    base_url: str | None = typer.Option(default=None),
    tenant_id: str | None = typer.Option(default=None),
    api_key: str | None = typer.Option(default=None),
    actor_id: str | None = typer.Option(default=None),
) -> None:
    payload = _load_json_file(payload_file)
    if not isinstance(payload, dict):
        _abort("payload-file deve conter um objeto JSON.")
    body = {
        "tenant_id": tenant_id,
        "phone_number_id": phone_number_id,
        "to_wa_id": to_wa_id,
        **payload,
    }
    if reply_to_message_id:
        body["reply_to_message_id"] = reply_to_message_id

    client, ctx = _client_from_context(
        profile=profile,
        base_url=base_url,
        tenant_id=tenant_id,
        api_key=api_key,
        actor_id=actor_id,
        internal_token=None,
        require_tenant=True,
        require_api_key=True,
        require_actor_id=True,
    )
    body["tenant_id"] = ctx.tenant_id
    try:
        response = client.request_json("POST", "/v1/messages/send_any", json_body=body)
    except ApiError as exc:
        _handle_api_error(exc)
    finally:
        client.close()
    echo_json(response)


@msg_app.command("listen")
def msg_listen(
    phone_number_id: str | None = typer.Option(default=None),
    wa_id: str | None = typer.Option(default=None),
    direction: str | None = typer.Option(default=None),
    msg_type: str | None = typer.Option(None, "--type"),
    since: str | None = typer.Option(default=None),
    limit: int = typer.Option(default=50, min=1, max=200),
    follow: bool = typer.Option(default=False),
    interval: float = typer.Option(default=2.0),
    raw: bool = typer.Option(False, "--raw"),
    profile: str | None = typer.Option(default=None),
    base_url: str | None = typer.Option(default=None),
    tenant_id: str | None = typer.Option(default=None),
    api_key: str | None = typer.Option(default=None),
    actor_id: str | None = typer.Option(default=None),
) -> None:
    if direction and direction not in {"inbound", "outbound", "agent"}:
        _abort("direction invalido. Use inbound|outbound|agent.")
    client, ctx = _client_from_context(
        profile=profile,
        base_url=base_url,
        tenant_id=tenant_id,
        api_key=api_key,
        actor_id=actor_id,
        internal_token=None,
        require_tenant=True,
        require_api_key=True,
        require_actor_id=True,
    )
    seen_ids: set[str] = set()
    next_since = since

    try:
        while True:
            params: dict[str, Any] = {
                "tenant_id": ctx.tenant_id,
                "limit": limit,
                "include_payload": raw,
            }
            if phone_number_id:
                params["phone_number_id"] = phone_number_id
            if wa_id:
                params["wa_id"] = wa_id
            if direction:
                params["direction"] = direction
            if msg_type:
                params["type"] = msg_type
            if next_since:
                params["since"] = next_since

            try:
                payload = client.request_json("GET", "/v1/messages/events", params=params)
            except ApiError as exc:
                _handle_api_error(exc)

            for item in payload.get("items", []):
                item_id = item.get("id")
                if item_id in seen_ids:
                    continue
                if item_id:
                    seen_ids.add(item_id)
                if raw:
                    echo_json(item)
                else:
                    typer.echo(format_event_line(item))

            next_since = payload.get("next_since") or next_since
            if not follow:
                break
            time.sleep(interval)
    finally:
        client.close()


@media_app.command("upload")
def media_upload(
    phone_number_id: str = typer.Option(...),
    file: Path = typer.Option(...),
    mime_type: str | None = typer.Option(default=None),
    profile: str | None = typer.Option(default=None),
    base_url: str | None = typer.Option(default=None),
    tenant_id: str | None = typer.Option(default=None),
    api_key: str | None = typer.Option(default=None),
    actor_id: str | None = typer.Option(default=None),
) -> None:
    if not file.exists():
        _abort(f"Arquivo nao encontrado: {file}")
    client, ctx = _client_from_context(
        profile=profile,
        base_url=base_url,
        tenant_id=tenant_id,
        api_key=api_key,
        actor_id=actor_id,
        internal_token=None,
        require_tenant=True,
        require_api_key=True,
        require_actor_id=True,
    )
    file_mime = mime_type or "application/octet-stream"
    with file.open("rb") as fp:
        files = {"file": (file.name, fp.read(), file_mime)}
    data = {
        "tenant_id": ctx.tenant_id,
        "phone_number_id": phone_number_id,
        "mime_type": file_mime,
    }
    try:
        payload = client.request_json("POST", "/v1/media/upload", data=data, files=files)
    except ApiError as exc:
        _handle_api_error(exc)
    finally:
        client.close()
    echo_json(payload)


@flow_app.command("list")
def flow_list(
    profile: str | None = typer.Option(default=None),
    base_url: str | None = typer.Option(default=None),
    tenant_id: str | None = typer.Option(default=None),
    api_key: str | None = typer.Option(default=None),
    actor_id: str | None = typer.Option(default=None),
) -> None:
    client, ctx = _client_from_context(
        profile=profile,
        base_url=base_url,
        tenant_id=tenant_id,
        api_key=api_key,
        actor_id=actor_id,
        internal_token=None,
        require_tenant=True,
        require_api_key=True,
        require_actor_id=True,
    )
    try:
        payload = client.request_json("GET", "/v1/flows", params={"tenant_id": ctx.tenant_id})
    except ApiError as exc:
        _handle_api_error(exc)
    finally:
        client.close()
    echo_json(payload)


@flow_app.command("start")
def flow_start(
    flow_id: str = typer.Option(...),
    conversation_id: str = typer.Option(...),
    profile: str | None = typer.Option(default=None),
    base_url: str | None = typer.Option(default=None),
    tenant_id: str | None = typer.Option(default=None),
    api_key: str | None = typer.Option(default=None),
    actor_id: str | None = typer.Option(default=None),
) -> None:
    client, ctx = _client_from_context(
        profile=profile,
        base_url=base_url,
        tenant_id=tenant_id,
        api_key=api_key,
        actor_id=actor_id,
        internal_token=None,
        require_tenant=True,
        require_api_key=True,
        require_actor_id=True,
    )
    try:
        payload = client.request_json(
            "POST",
            f"/v1/flows/{flow_id}/start",
            json_body={"tenant_id": ctx.tenant_id, "conversation_id": conversation_id},
        )
    except ApiError as exc:
        _handle_api_error(exc)
    finally:
        client.close()
    echo_json(payload)


@conv_app.command("get")
def conv_get(
    conversation_id: str = typer.Option(...),
    profile: str | None = typer.Option(default=None),
    base_url: str | None = typer.Option(default=None),
    tenant_id: str | None = typer.Option(default=None),
    api_key: str | None = typer.Option(default=None),
    actor_id: str | None = typer.Option(default=None),
) -> None:
    client, ctx = _client_from_context(
        profile=profile,
        base_url=base_url,
        tenant_id=tenant_id,
        api_key=api_key,
        actor_id=actor_id,
        internal_token=None,
        require_tenant=True,
        require_api_key=True,
        require_actor_id=True,
    )
    try:
        payload = client.request_json(
            "GET",
            f"/v1/conversations/{conversation_id}",
            params={"tenant_id": ctx.tenant_id},
        )
    except ApiError as exc:
        _handle_api_error(exc)
    finally:
        client.close()
    echo_json(payload)


@template_app.command("list")
def template_list(
    status: str | None = typer.Option(default=None),
    profile: str | None = typer.Option(default=None),
    base_url: str | None = typer.Option(default=None),
    tenant_id: str | None = typer.Option(default=None),
    api_key: str | None = typer.Option(default=None),
    actor_id: str | None = typer.Option(default=None),
) -> None:
    client, ctx = _client_from_context(
        profile=profile,
        base_url=base_url,
        tenant_id=tenant_id,
        api_key=api_key,
        actor_id=actor_id,
        internal_token=None,
        require_tenant=True,
        require_api_key=True,
        require_actor_id=True,
    )
    params = {"tenant_id": ctx.tenant_id}
    if status:
        params["status"] = status
    try:
        payload = client.request_json("GET", "/v1/templates", params=params)
    except ApiError as exc:
        _handle_api_error(exc)
    finally:
        client.close()
    echo_json(payload)


@template_app.command("sync")
def template_sync(
    meta_waba_id: str = typer.Option(...),
    profile: str | None = typer.Option(default=None),
    base_url: str | None = typer.Option(default=None),
    tenant_id: str | None = typer.Option(default=None),
    api_key: str | None = typer.Option(default=None),
    actor_id: str | None = typer.Option(default=None),
) -> None:
    client, ctx = _client_from_context(
        profile=profile,
        base_url=base_url,
        tenant_id=tenant_id,
        api_key=api_key,
        actor_id=actor_id,
        internal_token=None,
        require_tenant=True,
        require_api_key=True,
        require_actor_id=True,
    )
    try:
        payload = client.request_json(
            "GET",
            "/v1/templates/sync",
            params={"tenant_id": ctx.tenant_id, "meta_waba_id": meta_waba_id},
        )
    except ApiError as exc:
        _handle_api_error(exc)
    finally:
        client.close()
    echo_json(payload)


@dlq_app.command("list")
def dlq_list(
    limit: int = typer.Option(default=50, min=1, max=200),
    tenant_id_filter: str | None = typer.Option(None, "--tenant-id-filter"),
    profile: str | None = typer.Option(default=None),
    base_url: str | None = typer.Option(default=None),
    internal_token: str | None = typer.Option(default=None),
) -> None:
    client, _ = _client_from_context(
        profile=profile,
        base_url=base_url,
        tenant_id=None,
        api_key=None,
        actor_id=None,
        internal_token=internal_token,
        require_internal_token=True,
    )
    params: dict[str, Any] = {"limit": limit}
    if tenant_id_filter:
        params["tenant_id"] = tenant_id_filter
    try:
        payload = client.request_json(
            "GET",
            "/internal/dlq",
            params=params,
            include_auth=False,
            include_internal=True,
        )
    except ApiError as exc:
        _handle_api_error(exc)
    finally:
        client.close()
    echo_json(payload)


@dlq_app.command("replay")
def dlq_replay(
    event_id: str = typer.Option(...),
    profile: str | None = typer.Option(default=None),
    base_url: str | None = typer.Option(default=None),
    internal_token: str | None = typer.Option(default=None),
) -> None:
    client, _ = _client_from_context(
        profile=profile,
        base_url=base_url,
        tenant_id=None,
        api_key=None,
        actor_id=None,
        internal_token=internal_token,
        require_internal_token=True,
    )
    try:
        payload = client.request_json(
            "POST",
            f"/internal/dlq/{event_id}/replay",
            include_auth=False,
            include_internal=True,
        )
    except ApiError as exc:
        _handle_api_error(exc)
    finally:
        client.close()
    echo_json(payload)


@audit_app.command("list")
def audit_list(
    tenant_id: str = typer.Option(...),
    limit: int = typer.Option(default=50, min=1, max=200),
    profile: str | None = typer.Option(default=None),
    base_url: str | None = typer.Option(default=None),
    internal_token: str | None = typer.Option(default=None),
) -> None:
    client, _ = _client_from_context(
        profile=profile,
        base_url=base_url,
        tenant_id=None,
        api_key=None,
        actor_id=None,
        internal_token=internal_token,
        require_internal_token=True,
    )
    try:
        payload = client.request_json(
            "GET",
            "/internal/audit",
            params={"tenant_id": tenant_id, "limit": limit},
            include_auth=False,
            include_internal=True,
        )
    except ApiError as exc:
        _handle_api_error(exc)
    finally:
        client.close()
    echo_json(payload)


@local_app.command("up")
def local_up(detach: bool = typer.Option(False, "--detach")) -> None:
    command = ["docker", "compose", "up", "--build"]
    if detach:
        command.append("-d")
    _run_local(command)


@local_app.command("down")
def local_down() -> None:
    _run_local(["docker", "compose", "down"])


@local_app.command("migrate")
def local_migrate() -> None:
    _run_local(
        [
            "docker",
            "compose",
            "exec",
            "api",
            "alembic",
            "-c",
            "/app/packages/wa_runtime/wa_runtime/db/migrations/alembic.ini",
            "upgrade",
            "head",
        ]
    )


@local_app.command("seed")
def local_seed() -> None:
    _run_local(["docker", "compose", "exec", "api", "python", "scripts/dev_seed.py"])


@local_app.command("configure-meta")
def local_configure_meta(
    tenant_id: str = typer.Option(...),
    meta_waba_id: str = typer.Option(...),
    meta_phone_number_id: str = typer.Option(...),
    display_phone_number: str | None = typer.Option(default=None),
    access_token: str | None = typer.Option(default=None),
    phone_number_uuid: str | None = typer.Option(default=None),
) -> None:
    command = [
        "docker",
        "compose",
        "exec",
        "api",
        "python",
        "scripts/configure_meta_test.py",
        "--tenant-id",
        tenant_id,
        "--meta-waba-id",
        meta_waba_id,
        "--meta-phone-number-id",
        meta_phone_number_id,
    ]
    if display_phone_number:
        command.extend(["--display-phone-number", display_phone_number])
    if access_token:
        command.extend(["--access-token", access_token])
    if phone_number_uuid:
        command.extend(["--phone-number-uuid", phone_number_uuid])
    _run_local(command)


if __name__ == "__main__":
    app()
