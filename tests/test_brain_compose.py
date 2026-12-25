"""The brain's Compose service and how the scripts start it (brain-service.spec.md).

The service is read from `docker-compose.yml`; its health check command and the
scripts are run, the scripts with a `docker` that only records what it is asked.
"""

from __future__ import annotations

import asyncio
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from homespeaker.brain import server
from homespeaker.brain.client import socket_path
from homespeaker.brain.messages import Reply, Request
from tests.conftest import REPO_ROOT
from tests.test_gateway_compose import compose, instructions


def brain() -> dict[str, Any]:
    service: dict[str, Any] = compose()["services"]["brain"]
    return service


@pytest.fixture
def home(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A home folder whose path is short enough for a Unix socket."""
    folder = Path(tempfile.mkdtemp(prefix="hs-", dir="/tmp"))
    monkeypatch.setenv("HOME", str(folder))
    yield folder
    shutil.rmtree(folder, ignore_errors=True)


# BSVC-AC1, AC 12
def test_the_brain_starts_only_with_its_own_profile() -> None:
    services: dict[str, dict[str, Any]] = compose()["services"]
    others = [service for name, service in services.items() if name != "brain"]

    assert brain()["profiles"] == ["brain"]
    assert not any("brain" in other.get("profiles", []) for other in others)


# BSVC-AC9, AC 4
def test_the_brain_gets_the_settings_for_noting_and_no_github_token() -> None:
    assert "SPEAKER_CASE_DAYS=${SPEAKER_CASE_DAYS:-}" in brain()["environment"]
    assert "SPEAKER_LLM_MODEL=${SPEAKER_LLM_MODEL:-}" in brain()["environment"]
    given = [str(item) for item in [*brain()["environment"], *brain()["secrets"]]]
    assert not any("GITHUB_ISSUES_TOKEN" in item for item in given)


# BSVC-AC2, AC 12
def test_the_brain_service_is_bounded_closed_and_not_root() -> None:
    environment = dict(str(item).split("=", 1) for item in brain()["environment"])
    mounts = {item.split(":")[1]: item.split(":")[0] for item in brain()["volumes"]}
    shared = compose()["volumes"][mounts[environment["SPEAKER_DATA_DIR"]]]
    assert shared["name"] == "homelab_gateway_data"  # the shared data volume

    assert brain()["deploy"]["resources"]["limits"]["memory"]
    lines = (REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8").splitlines()
    block = lines[lines.index("  brain:") :]
    limit = next(number for number, line in enumerate(block) if line.strip().startswith("memory:"))
    comment: list[str] = []
    for line in reversed(block[:limit]):
        if not line.strip().startswith("#"):
            break
        comment.insert(0, line)
    assert re.search(r"\d+ ?M", " ".join(comment)), "the measurement stands beside the limit"

    assert "ports" not in brain()
    assert brain().get("network_mode") != "host"

    dockerfile = brain()["build"]["dockerfile"]
    users = [words[1] for words in instructions(dockerfile) if words[0] == "USER"]
    assert users[-1].split(":")[0] not in {"root", "0"}
    assert str(brain().get("user", "1000")).split(":")[0] not in {"root", "0"}


# BSVC-AC3, AC 12
def test_the_health_check_follows_the_answers_on_the_socket(home: Path) -> None:
    command = brain()["healthcheck"]["test"]
    assert command[:2] == ["CMD", "python"]

    def check() -> int:
        """Run what Docker runs, with this environment's Python."""
        return subprocess.run([sys.executable, *command[2:]], check=False, timeout=30).returncode

    async def run() -> None:
        release = asyncio.Event()
        hanging = False

        async def handle(request: Request) -> Reply:
            if hanging:
                await release.wait()
            return Reply(text="ready")

        listening = await server.serve(handle, socket_path())
        try:
            assert await asyncio.to_thread(check) == 0
            hanging = True
            assert await asyncio.to_thread(check) != 0
        finally:
            release.set()
            listening.close()
            await listening.wait_closed()

    asyncio.run(run())


# BSVC-AC8
def test_the_brain_service_passes_both_models_from_env() -> None:
    environment = dict(str(item).split("=", 1) for item in brain()["environment"])

    for name in ("SPEAKER_BRAIN_MODEL", "SPEAKER_RESEARCHER_MODEL"):
        # Empty when `.env` has no value, which counts as not set (CFG-B2).
        assert environment[name] == f"${{{name}:-}}"


# BSVC-AC10
def test_the_brain_service_passes_the_judge_model_and_the_time_zone() -> None:
    environment = dict(str(item).split("=", 1) for item in brain()["environment"])

    for name in ("SPEAKER_JUDGE_MODEL", "SPEAKER_TIMEZONE"):
        assert environment[name] == f"${{{name}:-}}"


@pytest.mark.parametrize(
    ("in_env_file", "in_environment", "wanted"),
    [("true", None, True), (None, "true", True), (None, None, False), ("false", None, False)],
    ids=["in .env", "in the environment", "not set", "false"],
)
# BSVC-AC5, AC 12
def test_the_scripts_start_the_brain_only_when_it_is_enabled(
    tmp_path: Path, in_env_file: str | None, in_environment: str | None, wanted: bool
) -> None:
    example = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")
    # A `.env` without a line for a secret of the service.
    kept = [
        line
        for line in example.splitlines()
        if not line.startswith(("ENABLE_BRAIN=", "ANTHROPIC_API_KEY="))
    ]
    if in_env_file is not None:
        kept.append(f"ENABLE_BRAIN={in_env_file}")
    env_file = "\n".join(kept) + "\n"
    (tmp_path / ".env").write_text(env_file, encoding="utf-8")
    docker = tmp_path / "bin" / "docker"
    docker.parent.mkdir()
    docker.write_text('#!/bin/sh\necho "$@" >> "$HOME/docker.log"\n', encoding="utf-8")
    docker.chmod(0o755)
    environment = {"HOME": str(tmp_path), "PATH": f"{docker.parent}{os.pathsep}{os.defpath}"}
    if in_environment is not None:
        environment["ENABLE_BRAIN"] = in_environment

    for command in ("volumes", "services"):
        subprocess.run(
            ["bash", str(REPO_ROOT / "scripts" / "setup.sh"), command],
            cwd=tmp_path,
            env=environment,
            check=True,
            timeout=30,
        )

    calls = (tmp_path / "docker.log").read_text(encoding="utf-8").splitlines()
    assert ("volume create homelab_gateway_data" in calls) is wanted
    assert ("compose up -d --force-recreate brain" in calls) is wanted
    assert (tmp_path / ".local" / "share" / "homespeaker" / "run").is_dir() is wanted
    lines = (tmp_path / ".env").read_text(encoding="utf-8").splitlines()
    assert ("ANTHROPIC_API_KEY=" in lines) is wanted
