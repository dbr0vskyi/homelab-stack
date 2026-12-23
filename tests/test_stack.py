"""Tests for the infrastructure behaviours of overview.spec.md."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

import yaml

from tests.conftest import REPO_ROOT

INFRA_SERVICES = {
    "postgres",
    "tailscale",
    "redis",
    "prometheus",
    "grafana",
    "node-exporter",
    "thermal-exporter",
    "watchtower",
    "gateway",
    "telegram",
    "brain",
    "phoenix",
}


def compose() -> dict[str, Any]:
    with (REPO_ROOT / "docker-compose.yml").open(encoding="utf-8") as handle:
        data: dict[str, Any] = yaml.safe_load(handle)
    return data


# SYS-AC1
def test_stack_defines_only_infrastructure_services() -> None:
    services: dict[str, dict[str, Any]] = compose()["services"]
    assert set(services) == INFRA_SERVICES
    without_profile = {name for name, spec in services.items() if not spec.get("profiles")}
    assert without_profile == {"postgres"}


# SYS-AC2
def test_tailscale_has_no_serve_config() -> None:
    tailscale = compose()["services"]["tailscale"]
    assert not any(str(item).startswith("TS_SERVE_CONFIG") for item in tailscale["environment"])


def tracked_files() -> list[Path]:
    out = subprocess.run(
        ["git", "ls-files"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return [REPO_ROOT / line for line in out.splitlines() if line]


# SYS-AC3
def test_alerts_use_the_neutral_webhook_variable() -> None:
    this_file = Path(__file__).resolve()
    readers = []
    for path in tracked_files():
        if path.resolve() == this_file or not path.is_file() or path.suffix not in {".sh", ".py"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        assert "N8N_WEBHOOK_URL" not in text, path
        if "ALERT_WEBHOOK_URL" in text:
            readers.append(path.relative_to(REPO_ROOT).as_posix())
    assert "config/thermal-exporter/thermal_exporter.py" in readers
    assert "scripts/lib/wifi.sh" in readers


SECRET_NAME = re.compile(r"(PASSWORD|KEY|SECRET|TOKEN)", re.IGNORECASE)


# SYS-AC4
def test_env_example_holds_only_placeholders() -> None:
    lines = (REPO_ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    checked = 0
    for line in lines:
        if line.startswith("#") or "=" not in line:
            continue
        name, _, value = line.partition("=")
        if not SECRET_NAME.search(name):
            continue
        checked += 1
        value = value.split("#", 1)[0].strip()
        assert value == "" or value.startswith(("your_", "change_me")), name
    assert checked >= 5  # guard against the parser silently matching nothing


# FCST-AC13
def test_env_example_leaves_the_home_position_empty() -> None:
    lines = (REPO_ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    assert [line for line in lines if line.startswith("SPEAKER_HOME_POSITION")] == [
        "SPEAKER_HOME_POSITION="
    ]


# SYS-AC5
def test_dashboards_have_the_shape_grafana_loads_from_a_file() -> None:
    files = sorted((REPO_ROOT / "config/grafana/dashboards").glob("*.json"))
    assert files
    for file in files:
        dashboard = json.loads(file.read_text(encoding="utf-8"))
        assert dashboard.get("title"), file.name
        assert dashboard.get("panels"), file.name
