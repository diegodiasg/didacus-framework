from __future__ import annotations

import json
import stat
from pathlib import Path

import httpx
import respx
from typer.testing import CliRunner
from wa_cli.cli import app
from wa_cli.config import CliConfig, Profile, save_config

runner = CliRunner()


def _write_profile(config_path: Path, *, api_key: str = "dev-api-key") -> None:
    config = CliConfig(
        active_profile="default",
        profiles={
            "default": Profile(
                name="default",
                base_url="http://localhost:8000",
                tenant_id="tenant-1",
                api_key=api_key,
                actor_id="actor-1",
                internal_token="internal-1",
            )
        },
    )
    save_config(config, config_path)


def test_init_creates_config_with_0600_permissions(tmp_path, monkeypatch) -> None:
    config_path = tmp_path / "config.toml"
    monkeypatch.setenv("DIDACUS_CONFIG_PATH", str(config_path))

    result = runner.invoke(
        app,
        ["init"],
        input="default\nhttp://localhost:8000\ntenant-1\ndev-api-key\nactor-1\ninternal-1\n",
    )
    assert result.exit_code == 0, result.stdout
    assert config_path.exists()
    assert stat.S_IMODE(config_path.stat().st_mode) == 0o600


def test_init_allows_optional_empty_values(tmp_path, monkeypatch) -> None:
    config_path = tmp_path / "config.toml"
    monkeypatch.setenv("DIDACUS_CONFIG_PATH", str(config_path))

    result = runner.invoke(
        app,
        ["init"],
        input="default\nhttp://localhost:8000\n\n\n\n\n",
    )
    assert result.exit_code == 0, result.stdout
    content = config_path.read_text(encoding="utf-8")
    assert "None" not in content


@respx.mock
def test_send_text_uses_flag_over_env_over_profile(tmp_path, monkeypatch) -> None:
    config_path = tmp_path / "config.toml"
    _write_profile(config_path, api_key="profile-key")
    monkeypatch.setenv("DIDACUS_CONFIG_PATH", str(config_path))
    monkeypatch.setenv("DIDACUS_API_KEY", "env-key")

    route = respx.post("http://localhost:8000/v1/messages/send").mock(
        return_value=httpx.Response(200, json={"messages": [{"id": "wamid.1"}]})
    )
    result = runner.invoke(
        app,
        [
            "msg",
            "send-text",
            "--phone-number-id",
            "phone-1",
            "--to-wa-id",
            "5511999999999",
            "--text",
            "oi",
            "--api-key",
            "flag-key",
        ],
    )
    assert result.exit_code == 0, result.stdout
    assert route.called
    request = route.calls[0].request
    assert request.headers["X-API-Key"] == "flag-key"
    assert request.headers["X-Actor-Id"] == "actor-1"
    assert json.loads(request.content.decode("utf-8"))["tenant_id"] == "tenant-1"


@respx.mock
def test_msg_listen_masks_output_by_default(tmp_path, monkeypatch) -> None:
    config_path = tmp_path / "config.toml"
    _write_profile(config_path)
    monkeypatch.setenv("DIDACUS_CONFIG_PATH", str(config_path))

    respx.get("http://localhost:8000/v1/messages/events").mock(
        return_value=httpx.Response(
            200,
            json={
                "items": [
                    {
                        "id": "m1",
                        "created_at": "2026-02-11T10:00:00+00:00",
                        "direction": "inbound",
                        "type": "text",
                        "preview": "hello",
                        "contact": {"wa_id_hash": "abc", "wa_id_last4": "4444"},
                    }
                ],
                "next_since": "2026-02-11T10:00:00+00:00",
                "count": 1,
            },
        )
    )

    result = runner.invoke(app, ["msg", "listen"])
    assert result.exit_code == 0, result.stdout
    assert "wa:***4444" in result.stdout
    assert "5511" not in result.stdout


@respx.mock
def test_agent_set_and_show(tmp_path, monkeypatch) -> None:
    config_path = tmp_path / "config.toml"
    _write_profile(config_path)
    monkeypatch.setenv("DIDACUS_CONFIG_PATH", str(config_path))

    set_route = respx.put("http://localhost:8000/v1/agents/config").mock(
        return_value=httpx.Response(200, json={"policy": {"agent_name": "echo", "enabled": True}})
    )
    show_route = respx.get("http://localhost:8000/v1/agents/config").mock(
        return_value=httpx.Response(
            200,
            json={"effective": {"agent_name": "echo", "scope": "tenant"}},
        )
    )

    set_result = runner.invoke(
        app,
        ["agent", "set", "--scope", "tenant", "--agent-name", "echo"],
    )
    assert set_result.exit_code == 0, set_result.stdout
    assert set_route.called

    show_result = runner.invoke(app, ["agent", "show"])
    assert show_result.exit_code == 0, show_result.stdout
    assert show_route.called


@respx.mock
def test_waba_bind_success_and_error(tmp_path, monkeypatch) -> None:
    config_path = tmp_path / "config.toml"
    _write_profile(config_path)
    monkeypatch.setenv("DIDACUS_CONFIG_PATH", str(config_path))

    success_route = respx.post("http://localhost:8000/v1/wabas/bind").mock(
        return_value=httpx.Response(200, json={"meta_waba_id": "waba_1", "token_stored": False})
    )
    ok = runner.invoke(
        app,
        [
            "waba",
            "bind",
            "--meta-waba-id",
            "waba_1",
            "--meta-phone-number-id",
            "pn_1",
        ],
    )
    assert ok.exit_code == 0, ok.stdout
    assert success_route.called

    error_route = respx.post("http://localhost:8000/v1/wabas/bind").mock(
        return_value=httpx.Response(403, json={"detail": "forbidden"})
    )
    fail = runner.invoke(
        app,
        [
            "waba",
            "bind",
            "--meta-waba-id",
            "waba_2",
            "--meta-phone-number-id",
            "pn_2",
        ],
    )
    assert fail.exit_code == 1
    assert error_route.called
