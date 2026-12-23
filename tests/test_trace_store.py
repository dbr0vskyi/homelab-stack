"""The trace store's Compose service and start-up program (trace-store.spec.md).

No container runs here: the service is read from `docker-compose.yml`, the health
check's program is run with its request replaced, and the start-up program is run
with a folder of fake secrets and without replacing the process. What a running
Phoenix does with these settings is checked on the Pi.
"""

from __future__ import annotations

import importlib.util
import os
import re
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml

from tests.conftest import REPO_ROOT

PROGRAM = "config/phoenix/start.py"
SECRETS = ("PHOENIX_SECRET", "PHOENIX_API_KEY", "PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD")


def compose() -> dict[str, Any]:
    text = (REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    data: dict[str, Any] = yaml.safe_load(text)
    return data


def service(name: str) -> dict[str, Any]:
    found: dict[str, Any] = compose()["services"][name]
    return found


def environment(name: str) -> dict[str, str]:
    return dict(str(item).split("=", 1) for item in service(name)["environment"])


# TRC-AC1, TRC-AC2, TRC-AC3, TRC-AC7, AC 8
def test_the_trace_store_is_optional_pinned_bounded_and_not_root() -> None:
    services: dict[str, dict[str, Any]] = compose()["services"]
    phoenix = services["phoenix"]

    assert phoenix["profiles"] == ["tracing"]
    others = [spec for name, spec in services.items() if name != "phoenix"]
    assert not any("tracing" in spec.get("profiles", []) for spec in others)
    starts = re.compile(
        r"--profile[ =]tracing|COMPOSE_PROFILES.*tracing|start_service \"phoenix\""
        r"|compose\b.*\b(up|start|restart|run)\b.*phoenix"
    )
    for script in sorted((REPO_ROOT / "scripts").rglob("*.sh")):
        assert not starts.search(script.read_text(encoding="utf-8")), script.name

    assert phoenix["image"] == "arizephoenix/phoenix:version-23.2.0-nonroot"
    assert str(phoenix.get("user", "nonroot")).split(":")[0] not in {"root", "0"}
    assert phoenix["container_name"] == "homelab-phoenix"
    assert phoenix["restart"] == "unless-stopped"
    assert phoenix["networks"] == ["homelab"]
    assert phoenix["deploy"]["resources"]["limits"] == {"memory": "1G", "cpus": "1.0"}


# TRC-AC8, TRC-AC9, TRC-AC10, AC 8, AC 9
def test_the_trace_store_keeps_its_data_and_is_published_on_loopback_only() -> None:
    phoenix = service("phoenix")

    mounts = {item.split(":")[1]: item.split(":")[0] for item in phoenix["volumes"]}
    volume = compose()["volumes"][mounts["/home/nonroot"]]
    assert volume == {"name": "homelab_phoenix_data", "external": True}
    assert environment("phoenix")["PHOENIX_WORKING_DIR"] == "/home/nonroot"

    assert "com.centurylinklabs.watchtower.enable=false" in phoenix["labels"]
    assert environment("phoenix")["TZ"] == "${TIMEZONE:-Europe/Warsaw}"
    check = phoenix["healthcheck"]
    timings = {name: value for name, value in check.items() if name != "test"}
    assert timings == {"interval": "30s", "timeout": "10s", "retries": 3, "start_period": "120s"}
    assert phoenix["ports"] == ["127.0.0.1:6006:6006"]
    assert "network_mode" not in phoenix


# TRC-AC4, TRC-AC5, TRC-AC12, TRC-AC15, TRC-AC16, TRC-AC17, AC 10
def test_the_trace_store_asks_for_a_login_and_is_bounded_and_quiet() -> None:
    wanted = {
        "PHOENIX_ENABLE_AUTH": "true",
        "PHOENIX_ENABLE_MCP_SERVER": "false",
        "PHOENIX_ALLOWED_SANDBOX_PROVIDERS": "NONE",
        "PHOENIX_DISABLE_AGENT_ASSISTANT": "true",
        "PHOENIX_TELEMETRY_ENABLED": "false",
        "PHOENIX_ALLOW_EXTERNAL_RESOURCES": "false",
        "PHOENIX_DEFAULT_RETENTION_POLICY_DAYS": "30",
        "PHOENIX_MAX_SPANS_QUEUE_SIZE": "2000",
        "PHOENIX_DATABASE_ALLOCATED_STORAGE_CAPACITY_GIBIBYTES": "2",
        "PHOENIX_DATABASE_USAGE_INSERTION_BLOCKING_THRESHOLD_PERCENTAGE": "100",
    }
    given = environment("phoenix")
    assert {name: given.get(name) for name in wanted} == wanted


# TRC-AC6
def test_the_health_check_asks_phoenix_and_fails_without_an_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = service("phoenix")["healthcheck"]["test"]
    assert command[:3] == ["CMD", "/usr/bin/python3", "-c"]
    asked: list[str] = []

    def answer(url: str, **options: object) -> None:
        asked.append(url)

    def silence(url: str, **options: object) -> None:
        raise TimeoutError

    def check() -> None:
        """Run the program that Docker runs."""
        exec(compile(command[3], "healthcheck", "exec"), {})  # noqa: S102

    monkeypatch.setattr(urllib.request, "urlopen", answer)
    check()
    assert asked == ["http://127.0.0.1:6006/healthz"]

    monkeypatch.setattr(urllib.request, "urlopen", silence)
    with pytest.raises(TimeoutError):
        check()


def start_function() -> Callable[[Path], None]:
    spec = importlib.util.spec_from_file_location("phoenix_start", REPO_ROOT / PROGRAM)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    start: Callable[[Path], None] = module.start
    return start


def secrets_folder(folder: Path, empty: str | None = None) -> Path:
    for name in SECRETS:
        value = "" if name == empty else f"fake-{name.lower()}"
        (folder / name).write_text(value, encoding="utf-8")
    return folder


def replacements(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, list[str], dict[str, str]]]:
    """Record what `os.execve` is asked to do, in place of doing it."""
    calls: list[tuple[str, list[str], dict[str, str]]] = []

    def execve(path: str, arguments: list[str], env: dict[str, str]) -> None:
        calls.append((path, list(arguments), dict(env)))

    monkeypatch.setattr(os, "execve", execve)
    return calls


# TRC-AC13, TRC-AC14, TRC-AC21, AC 11
def test_the_program_hands_phoenix_its_secrets_and_serves(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = replacements(monkeypatch)

    start_function()(secrets_folder(tmp_path))

    ((path, arguments, env),) = calls
    assert arguments == [path, "-m", "phoenix.server.main", "serve"]
    assert env["PHOENIX_SECRET"] == "fake-phoenix_secret"
    assert env["PHOENIX_ADMIN_SECRET"] == "fake-phoenix_api_key"
    assert env["PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD"] == (
        "fake-phoenix_default_admin_initial_password"
    )

    assert service("phoenix")["command"] == ["/opt/homelab/start.py"]
    assert f"./{PROGRAM}:/opt/homelab/start.py:ro" in service("phoenix")["volumes"]


# TRC-AC13, AC 11
@pytest.mark.parametrize("empty", SECRETS)
def test_the_program_refuses_an_empty_secret(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    empty: str,
) -> None:
    calls = replacements(monkeypatch)
    start = start_function()

    with pytest.raises(SystemExit) as stopped:
        start(secrets_folder(tmp_path, empty=empty))

    said = str(stopped.value.code) + "".join(capsys.readouterr())
    assert empty in said
    assert "fake-" not in said
    assert calls == []


# TRC-AC11, TRC-AC18, AC 9, AC 11
def test_the_services_get_addresses_and_phoenix_gets_files() -> None:
    assert set(service("phoenix")["secrets"]) == set(SECRETS)
    for name in SECRETS:
        assert compose()["secrets"][name] == {"environment": name}
    given = environment("phoenix")
    assert not set(given) & {*SECRETS, "PHOENIX_ADMIN_SECRET"}
    assert not any(f"${{{name}" in value for name in SECRETS for value in given.values())

    # The gateway is on the host's network: empty means the default, its loopback.
    assert service("gateway")["network_mode"] == "host"
    assert environment("gateway")["PHOENIX_URL"] == "${PHOENIX_URL:-}"
    assert service("telegram")["networks"] == ["homelab"]
    assert environment("telegram")["PHOENIX_URL"] == "${PHOENIX_URL:-http://phoenix:6006}"
