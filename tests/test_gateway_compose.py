"""The gateway's Compose service and image, read from the files (voice-gateway.spec.md).

AC 11: the service has its own profile, a memory limit, no published port, a
health check, a user that is not root and its models in a named volume.
"""

from __future__ import annotations

from fnmatch import fnmatch
from typing import Any

import yaml

from tests.conftest import REPO_ROOT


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


# GATE-AC14, AC 11
def test_the_gateway_has_a_profile_of_its_own() -> None:
    services: dict[str, dict[str, Any]] = compose()["services"]
    own = set(services.pop("gateway")["profiles"])
    assert own
    assert not any(own & set(other.get("profiles", [])) for other in services.values())


# GATE-AC15, GATE-AC16, AC 11
def test_the_gateway_has_a_memory_limit_and_publishes_no_port() -> None:
    assert gateway()["deploy"]["resources"]["limits"]["memory"]
    assert "ports" not in gateway()


# GATE-AC17, AC 11
def test_the_gateway_image_does_not_run_as_root() -> None:
    build = gateway()["build"]
    users = [words[1] for words in instructions(build["dockerfile"]) if words[0] == "USER"]
    assert users
    assert users[-1].split(":")[0] not in {"root", "0"}
    assert str(gateway().get("user", "1000")).split(":")[0] not in {"root", "0"}


# GATE-AC18, AC 11
def test_the_health_check_asks_the_running_gateway() -> None:
    assert "homespeaker.gateway.health" in gateway()["healthcheck"]["test"]


# GATE-AC19, AC 11
def test_the_models_are_in_a_named_volume() -> None:
    data_dir = environment()["SPEAKER_DATA_DIR"]
    mounts = {item.split(":")[1]: item.split(":")[0] for item in gateway()["volumes"]}
    volume = compose()["volumes"][mounts[data_dir]]
    assert volume["external"] is True
    assert volume["name"] == "homelab_gateway_data"


# AC 11: only the gateway's own settings reach its container, never all of `.env`.
def test_the_gateway_gets_its_settings_one_by_one() -> None:
    assert "env_file" not in gateway()
    assert {"ANTHROPIC_API_KEY", "SPEAKER_HOST", "SPEAKER_API_KEY", "SPEAKER_LANGUAGE"} <= set(
        environment()
    )


# AC 11: the image is built from the repository root, where `.env` lies.
def test_no_env_file_can_enter_the_image() -> None:
    assert gateway()["build"]["context"] == "."
    lines = (REPO_ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
    patterns = [line.strip() for line in lines if line.strip() and not line.startswith("#")]
    assert patterns[0] == "*"
    kept = [pattern[1:] for pattern in patterns if pattern.startswith("!")]
    assert not any(fnmatch(".env", pattern.rstrip("/")) for pattern in kept)
