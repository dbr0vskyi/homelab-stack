"""The gateway's Compose service and image (voice-gateway.spec.md).

AC 11: the service has its own profile, a memory limit, no published port, a
health check, a user that is not root and its models in a named volume. All but
the health check are read from the files; the check's command is run.
"""

from __future__ import annotations

import asyncio
import configparser
import os
import re
import subprocess
import sys
import threading
from fnmatch import fnmatch
from pathlib import Path, PurePosixPath
from typing import Any

import pytest
import yaml

from homespeaker.brain import client
from homespeaker.gateway import control
from homespeaker.settings import Settings
from homespeaker.telegram import bot
from tests.conftest import REPO_ROOT
from tests.test_gateway_command import Fakes, fakes, gateway_env, running_gateway

__all__ = ["fakes", "gateway_env"]  # fixtures


def compose() -> dict[str, Any]:
    text = (REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    data: dict[str, Any] = yaml.safe_load(text)
    return data


def gateway() -> dict[str, Any]:
    service: dict[str, Any] = compose()["services"]["gateway"]
    return service


def environment() -> dict[str, str]:
    return dict(str(item).split("=", 1) for item in gateway()["environment"])


def instructions(dockerfile: str) -> list[list[str]]:
    """The words of each line of a Dockerfile, comments left out."""
    text = (REPO_ROOT / dockerfile).read_text(encoding="utf-8")
    return [line.split() for line in text.splitlines() if line.strip() and line[0] != "#"]


# GATE-AC14, GATE-AC15, GATE-AC16, GATE-AC17, GATE-AC19, AC 11
def test_the_gateway_service_is_bounded_closed_and_keeps_its_models() -> None:
    services: dict[str, dict[str, Any]] = compose()["services"]
    others = [service for name, service in services.items() if name != "gateway"]

    own = set(gateway()["profiles"])
    assert own
    assert not any(own & set(other.get("profiles", [])) for other in others)
    assert gateway()["deploy"]["resources"]["limits"]["memory"]
    assert "ports" not in gateway()
    assert gateway()["healthcheck"]["test"]

    dockerfile = gateway()["build"]["dockerfile"]
    users = [words[1] for words in instructions(dockerfile) if words[0] == "USER"]
    assert users
    assert users[-1].split(":")[0] not in {"root", "0"}
    assert str(gateway().get("user", "1000")).split(":")[0] not in {"root", "0"}

    data_dir = environment()["SPEAKER_DATA_DIR"]
    mounts = {item.split(":")[1]: item.split(":")[0] for item in gateway()["volumes"]}
    volume = compose()["volumes"][mounts[data_dir]]
    assert volume["external"] is True
    assert volume["name"] == "homelab_gateway_data"


# GATE-AC24, GATE-AC25, AC 5
def test_the_gateway_reaches_the_brains_socket_and_needs_no_brain() -> None:
    # The image's user is `gateway`, whose `HOME` this is.
    socket = PurePosixPath("/home/gateway") / client.SOCKET_PATH.removeprefix("~/")

    def host_folder(service: str) -> str:
        volumes = compose()["services"][service]["volumes"]
        mounts = {item.split(":")[1]: item.split(":")[0] for item in volumes}
        return str(mounts[str(socket.parent)])

    assert host_folder("gateway") == host_folder("brain")
    assert host_folder("gateway").startswith("${HOME}/")
    assert "brain" not in gateway().get("depends_on", [])


# GATE-AC21
def test_the_gateway_comes_first_on_busy_cores() -> None:
    services: dict[str, dict[str, Any]] = compose()["services"]
    in_the_slice = [
        name for name, spec in services.items() if spec.get("cgroup_parent") == "speaker.slice"
    ]
    assert in_the_slice == ["gateway"]

    unit = configparser.ConfigParser()
    unit.read(REPO_ROOT / "config/systemd/speaker.slice", encoding="utf-8")
    assert unit["Slice"]["CPUWeight"] == "1000"


# GATE-AC18, AC 11
def test_the_services_health_check_follows_the_models_and_the_process(fakes: Fakes) -> None:
    command = gateway()["healthcheck"]["test"]
    assert command[:2] == ["CMD", "python"]
    loaded = threading.Event()
    fakes.load_gate = lambda: loaded.wait(20)
    fakes.device.on = False

    def check() -> int:
        """Run what Docker runs, with this environment's Python."""
        return subprocess.run([sys.executable, *command[2:]], check=False, timeout=30).returncode

    async def run() -> None:
        async with running_gateway(fakes, connected=False):
            try:
                assert await asyncio.to_thread(check) != 0  # the models are loading
            finally:
                loaded.set()
            async with asyncio.timeout(20):
                # Loaded, and no device.
                while await asyncio.to_thread(check) != 0:
                    await asyncio.sleep(0.05)

        # A process that hangs: its socket is open and it never answers.
        release = asyncio.Event()

        async def hang(message: dict[str, object]) -> str:
            await release.wait()
            return "ready"

        server = await control.serve(hang)
        try:
            assert await asyncio.to_thread(check) != 0
        finally:
            release.set()
            await server.close()

    asyncio.run(run())


# Only the gateway's own settings reach its container, never all of `.env`.
def test_the_gateway_gets_its_settings_one_by_one() -> None:
    assert "env_file" not in gateway()
    assert {"SPEAKER_HOST", "SPEAKER_LANGUAGE"} <= set(environment())


# GATE-AC26
def test_the_gateway_gets_every_setting_it_reads_from_the_env_file() -> None:
    given = environment()
    follow_up = {
        "SPEAKER_FOLLOW_UP_SECONDS",
        "SPEAKER_FOLLOW_UP_PAUSE_MS",
        "SPEAKER_FOLLOW_UP_TURNS",
    }
    assert {
        "SPEAKER_HOST",
        "SPEAKER_LANGUAGE",
        "SPEAKER_PLACE_NAMES",
        "SPEAKER_LLM_MODEL",
        "SPEAKER_LOG_LEVEL",
        "SPEAKER_TIMEZONE",
        "SPEAKER_CASE_DAYS",
        "PHOENIX_URL",
        *follow_up,
    } <= set(given)
    # Not in `.env` means empty, and an empty value leaves the default.
    for name in follow_up:
        assert given[name] == f"${{{name}:-}}"


# GATE-AC20, TGB-AC4, BSVC-AC2, AC 5, AC 10, AC 11, AC 12
def test_each_service_gets_its_own_keys_as_secrets_and_none_in_its_environment() -> None:
    keys = {
        field.alias
        for field in Settings.model_fields.values()
        if "SecretStr" in str(field.annotation)
    }
    shared = {"ANTHROPIC_API_KEY", "PHOENIX_API_KEY"}
    shared |= {"SPEAKER_HOME_POSITION"}  # both offer the weather tool
    programs = {
        "gateway": shared | {"SPEAKER_API_KEY"},
        # The bot asks the smart agent: its own Claude request is the check.
        "telegram": {"TELEGRAM_BOT_TOKEN", "ANTHROPIC_API_KEY", "GITHUB_ISSUES_TOKEN"},
        "brain": shared,
    }
    own = {"PHOENIX_SECRET", "PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD"}
    expected = programs | {"phoenix": own | {"PHOENIX_API_KEY"}}
    services: dict[str, dict[str, Any]] = compose()["services"]
    given = {name: set(spec["secrets"]) for name, spec in services.items() if "secrets" in spec}
    assert given == expected
    assert programs["gateway"] | programs["telegram"] == keys
    secrets = keys | own
    for name in expected:
        assert not secrets & {str(item).split("=")[0] for item in services[name]["environment"]}
    # Each comes from the variable of its name, and `.env.example` has a line for it.
    assert compose()["secrets"] == {key: {"environment": key} for key in secrets}
    example = (REPO_ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    assert secrets <= {line.split("=")[0] for line in example}
    # AC 10: the file names the sources of the weather and their licence.
    text = (REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    for name in ("Open-Meteo", "GeoNames", "CC BY 4.0"):
        assert name in text


# TGB-AC4, AC 3, AC 5, AC 10, AC 11
def test_the_telegram_service_is_optional_bounded_and_closed() -> None:
    services: dict[str, dict[str, Any]] = compose()["services"]
    telegram = services["telegram"]
    others = [service for name, service in services.items() if name != "telegram"]
    own = set(telegram["profiles"])
    assert own
    assert not any(own & set(other.get("profiles", [])) for other in others)
    assert telegram["deploy"]["resources"]["limits"]["memory"]
    assert "ports" not in telegram
    assert "env_file" not in telegram
    # The journal and the control socket are where the gateway has them.
    mounts = {item.split(":")[1]: item.split(":")[0] for item in telegram["volumes"]}
    assert mounts == {item.split(":")[1]: item.split(":")[0] for item in gateway()["volumes"]}
    assert set(telegram["secrets"]) == {
        "TELEGRAM_BOT_TOKEN",
        "ANTHROPIC_API_KEY",
        "GITHUB_ISSUES_TOKEN",
    }
    given = {str(item).split("=")[0] for item in telegram["environment"]}
    assert not given & {"SPEAKER_HOME_POSITION", "PHOENIX_API_KEY", "PHOENIX_URL"}
    for token in ("TELEGRAM_BOT_TOKEN", "GITHUB_ISSUES_TOKEN"):
        assert not any(token in str(other) for other in others)


# CFG-AC2, BSVC-AC9, AC 5
def test_gateway_telegram_and_brain_get_the_number_of_days_cases_are_kept() -> None:
    services: dict[str, dict[str, Any]] = compose()["services"]
    for name in ("gateway", "telegram", "brain"):
        assert "SPEAKER_CASE_DAYS=${SPEAKER_CASE_DAYS:-}" in services[name]["environment"]
    # The brain checks its late answers with the model the stack names.
    assert "SPEAKER_LLM_MODEL=${SPEAKER_LLM_MODEL:-}" in services["brain"]["environment"]
    example = (REPO_ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    assert any(line.startswith("SPEAKER_CASE_DAYS=") for line in example)


# TGB-AC46
def test_the_telegram_service_reaches_the_folder_of_the_brains_socket() -> None:
    # The image's user is `gateway`, whose `HOME` this is.
    socket = PurePosixPath("/home/gateway") / client.SOCKET_PATH.removeprefix("~/")

    def host_folder(service: str) -> str:
        volumes = compose()["services"][service]["volumes"]
        mounts = {item.split(":")[1]: item.split(":")[0] for item in volumes}
        return str(mounts[str(socket.parent)])

    assert host_folder("telegram") == host_folder("brain")
    assert host_folder("telegram").startswith("${HOME}/")


# TGB-AC43, AC 4
def test_a_stop_of_the_telegram_service_leaves_time_for_an_answer() -> None:
    period = str(compose()["services"]["telegram"]["stop_grace_period"])
    assert period.endswith("s")
    # The client waits its margin longer than the bot asks it to (BASK-B23).
    assert float(period.removesuffix("s")) > bot.WAIT_SECONDS + client.MARGIN_SECONDS


# TGB-AC36, AC 12
def test_the_setup_guide_gives_the_steps_to_run_the_bot() -> None:
    guide = (REPO_ROOT / "docs/setup-guide.md").read_text(encoding="utf-8")
    part = guide.split("\n## The Telegram bot\n")[1].split("\n## ")[0]
    for step in (
        "@BotFather",
        "TELEGRAM_BOT_TOKEN",
        "--list-accounts",
        "not running",
        "TELEGRAM_ACCOUNTS",
        "docker compose --profile telegram up -d telegram",
    ):
        assert step in part


# TGB-AC47, ALR-AC13, AC 7
def test_the_setup_guide_says_the_bot_needs_the_smart_agent_and_what_the_alerts_count() -> None:
    guide = (REPO_ROOT / "docs/setup-guide.md").read_text(encoding="utf-8")

    def part(heading: str) -> str:
        return guide.split(f"\n## {heading}\n")[1].split("\n## ")[0]

    bot_part = part("The Telegram bot")
    for needed in ("smart agent", "has to run", "(#the-smart-agent)", "ENABLE_BRAIN=true"):
        assert needed in bot_part
    assert "does not ask it" not in guide

    for text in (bot_part, part("The smart agent")):
        [cost] = [line for line in text.split("\n\n") if "spending alerts" in line.lower()]
        for counted in ("web search", "cached tokens", "long prompt"):
            sentences = [sentence for sentence in cost.split(". ") if counted in sentence]
            assert sentences, counted
            for left_out in (" not ", "leaves out", "left out"):
                assert not any(left_out in sentence for sentence in sentences), counted


def run_setup(folder: Path, env_file: str, *commands: str) -> list[str]:
    """Run `scripts/setup.sh` beside `env_file` and return what Docker was asked to do."""
    (folder / ".env").write_text(env_file, encoding="utf-8")
    docker = folder / "bin" / "docker"  # records what it is asked to do
    docker.parent.mkdir()
    docker.write_text('#!/bin/sh\necho "$@" >> "$HOME/docker.log"\n', encoding="utf-8")
    docker.chmod(0o755)

    for command in commands:
        subprocess.run(
            ["bash", str(REPO_ROOT / "scripts" / "setup.sh"), command],
            cwd=folder,
            env={"HOME": str(folder), "PATH": f"{docker.parent}{os.pathsep}{os.defpath}"},
            check=True,
            timeout=30,
        )

    return (folder / "docker.log").read_text(encoding="utf-8").splitlines()


def env_with_telegram(enabled: str) -> str:
    example = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")
    return example.replace("ENABLE_TELEGRAM=false", f"ENABLE_TELEGRAM={enabled}")


# SYS-AC8
def test_setup_creates_the_storage_of_an_enabled_bot(tmp_path: Path) -> None:
    env_file = env_with_telegram("true")
    assert "ENABLE_GATEWAY=false" in env_file

    calls = run_setup(tmp_path, env_file, "volumes")

    assert "volume create homelab_gateway_data" in calls
    assert (tmp_path / ".local" / "share" / "homespeaker" / "run").is_dir()


# SYS-AC9
@pytest.mark.parametrize("enabled", ["true", "false", "yes"])
def test_setup_starts_the_bot_only_when_it_is_enabled(tmp_path: Path, enabled: str) -> None:
    calls = run_setup(tmp_path, env_with_telegram(enabled), "services")

    assert ("compose up -d --force-recreate telegram" in calls) is (enabled == "true")


def with_phoenix_values(env_file: str, written: str) -> str:
    """`env_file` with its empty Phoenix lines filled with the values that `written` holds."""
    for name in ("PHOENIX_API_KEY", "PHOENIX_SECRET", "PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD"):
        value = re.search(rf"^{name}=(p0[0-9a-f]{{48}})$", written, re.MULTILINE)
        assert value, name
        env_file = env_file.replace(f"{name}=\n", f"{name}={value[1]}\n")
    return env_file


# SYS-AC10, AC 10
def test_setup_completes_the_secret_lines_of_an_enabled_bot(tmp_path: Path) -> None:
    env_file = env_with_telegram("true")
    for line in ("SPEAKER_API_KEY=\n", "TELEGRAM_BOT_TOKEN=\n", "GITHUB_ISSUES_TOKEN=\n"):
        env_file = env_file.replace(line, "")
    env_file = env_file.rstrip("\n")

    run_setup(tmp_path, env_file, "volumes")

    after = (tmp_path / ".env").read_text(encoding="utf-8")
    kept = with_phoenix_values(env_file, after)
    added = "SPEAKER_API_KEY=\nTELEGRAM_BOT_TOKEN=\nGITHUB_ISSUES_TOKEN=\n"
    assert after == f"{kept}\n{added}"


# GATE-AC23
# The setup guide sets `ENABLE_GATEWAY` in `.env`, then runs these commands.
@pytest.mark.parametrize("position", [None, "52.52,13.41"], ids=["older", "position set"])
@pytest.mark.parametrize("enabled", ["true", "false"])
def test_the_setup_script_reads_from_env_file_whether_to_run_the_gateway(
    tmp_path: Path, enabled: str, position: str | None
) -> None:
    example = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")
    env_file = example.replace("ENABLE_GATEWAY=false", f"ENABLE_GATEWAY={enabled}")
    # An older `.env`, without secrets' names and without a last line end.
    env_file = env_file.replace("SPEAKER_API_KEY=\n", "")
    env_file = env_file.replace("SPEAKER_HOME_POSITION=\n", "").rstrip("\n")
    added = "SPEAKER_API_KEY=\n"
    if position is None:
        added += "SPEAKER_HOME_POSITION=\n"
    else:
        env_file += f"\nSPEAKER_HOME_POSITION={position}"

    calls = run_setup(tmp_path, env_file, "volumes", "services")

    wanted = enabled == "true"
    assert ("volume create homelab_gateway_data" in calls) is wanted
    assert ("compose up -d --force-recreate gateway" in calls) is wanted
    assert (tmp_path / ".local" / "share" / "homespeaker" / "run").is_dir() is wanted
    after = (tmp_path / ".env").read_text(encoding="utf-8")
    kept = with_phoenix_values(env_file, after)
    if wanted:
        assert after == f"{kept}\n{added}"
    else:
        # The `sed` of macOS ends the last line when it replaces another one.
        assert after in (kept, f"{kept}\n")
    assert "compose up -d --force-recreate telegram" not in calls


# The image is built from the repository root, where `.env` lies.
def test_no_env_file_can_enter_the_image() -> None:
    assert gateway()["build"]["context"] == "."
    lines = (REPO_ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
    patterns = [line.strip() for line in lines if line.strip() and not line.startswith("#")]
    assert patterns[0] == "*"
    kept = [pattern[1:] for pattern in patterns if pattern.startswith("!")]
    assert not any(fnmatch(".env", pattern.rstrip("/")) for pattern in kept)
