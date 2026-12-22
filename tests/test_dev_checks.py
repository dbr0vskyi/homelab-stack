"""Tests for dev-checks.spec.md: the checks themselves are configured as specified."""

from __future__ import annotations

import socket
import subprocess
import tomllib
import urllib.request
from pathlib import Path
from typing import Any

import pytest
import yaml
from pytest_socket import SocketBlockedError

from tests.conftest import REPO_ROOT


def pyproject() -> dict[str, Any]:
    with (REPO_ROOT / "pyproject.toml").open("rb") as handle:
        return tomllib.load(handle)


# DEV-AC2
def test_type_check_is_strict_over_src_and_tests() -> None:
    mypy = pyproject()["tool"]["mypy"]
    assert mypy["strict"] is True  # strict includes disallow_untyped_defs
    assert set(mypy["files"]) == {"src", "tests"}


# DEV-AC3
def test_shell_syntax_check_fails_on_broken_script(tmp_path: Path) -> None:
    broken = tmp_path / "broken.sh"
    broken.write_text("#!/bin/bash\nif true; then\n  echo hi\n", encoding="utf-8")
    result = subprocess.run(
        ["bash", str(REPO_ROOT / "scripts" / "check-shell-syntax.sh"), str(tmp_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "broken.sh" in result.stdout + result.stderr


# DEV-AC4
def test_pre_commit_runs_gitleaks_on_staged_changes() -> None:
    with (REPO_ROOT / ".pre-commit-config.yaml").open(encoding="utf-8") as handle:
        config: dict[str, Any] = yaml.safe_load(handle)
    hooks = [hook for repo in config["repos"] for hook in repo["hooks"]]
    assert any(hook["id"] == "gitleaks" for hook in hooks)
    # The upstream hook runs `gitleaks git --pre-commit --redact --staged`.
    gitleaks_repo = next(r for r in config["repos"] if "gitleaks" in r["repo"])
    assert gitleaks_repo["repo"] == "https://github.com/gitleaks/gitleaks"


def ci_workflow() -> dict[Any, Any]:
    with (REPO_ROOT / ".github" / "workflows" / "ci.yml").open(encoding="utf-8") as handle:
        data: dict[Any, Any] = yaml.safe_load(handle)
    return data


# DEV-AC5
def test_ci_runs_make_check_on_pull_requests_and_main() -> None:
    workflow = ci_workflow()
    triggers = workflow[True]  # YAML 1.1 reads the key `on` as True
    assert "pull_request" in triggers
    assert triggers["push"]["branches"] == ["main"]
    steps = [step.get("run", "") for job in workflow["jobs"].values() for step in job["steps"]]
    assert any("make check" in run for run in steps)


# DEV-AC6
def test_ci_scans_full_history_with_gitleaks() -> None:
    job = ci_workflow()["jobs"]["secrets"]
    checkout = next(s for s in job["steps"] if s.get("uses", "").startswith("actions/checkout"))
    assert checkout["with"]["fetch-depth"] == 0
    runs = [step.get("run", "") for step in job["steps"]]
    assert any("gitleaks git" in run and "--redact" in run for run in runs)


# DEV-AC7
def test_network_is_blocked_in_tests() -> None:
    with pytest.raises(SocketBlockedError):
        socket.create_connection(("example.com", 80), timeout=1)


# DEV-AC7, AC 11: a fetch for which a test gave no fake feed fails
def test_urlopen_without_a_fake_feed_fails() -> None:
    with pytest.raises(AssertionError):
        urllib.request.urlopen("https://example.com/feed.zip")
