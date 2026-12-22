"""Tests for speaker-setup.spec.md: the firmware's pin, board, secrets and access.

No board and no network here, so the tests read the files. How the speaker then
behaves on the hardware is checked by the operator after flashing.
"""

from __future__ import annotations

import base64
import subprocess
import tomllib
from pathlib import Path
from typing import Any

import pytest

from tests.conftest import REPO_ROOT
from tests.esphome_yaml import Tagged, load_esphome_yaml
from tests.test_dev_checks import run_firmware_check

FIRMWARE = REPO_ROOT / "firmware"


def speaker() -> dict[str, Any]:
    return load_esphome_yaml(FIRMWARE / "speaker.yaml")


def example_secrets() -> dict[str, str]:
    return load_esphome_yaml(FIRMWARE / "secrets.example.yaml")


def secret_names(node: object) -> set[str]:
    """Every name that a `!secret` tag anywhere under `node` asks for."""
    if isinstance(node, Tagged):
        return {node.value} if node.tag == "!secret" else set()
    if isinstance(node, dict):
        return secret_names(list(node.values()))
    if isinstance(node, list):
        return {name for item in node for name in secret_names(item)}
    return set()


def toml(path: Path) -> dict[str, Any]:
    with path.open("rb") as handle:
        return tomllib.load(handle)


# SPS-AC1
def test_the_firmware_project_pins_one_esphome_and_python() -> None:
    project = toml(FIRMWARE / "pyproject.toml")["project"]
    assert project["dependencies"] == ["esphome==2026.12.2"]
    assert project["requires-python"] == "==3.13.*"
    assert (FIRMWARE / ".python-version").read_text(encoding="utf-8").strip() == "3.13"


# SPS-AC1
def test_the_firmware_lock_holds_the_pinned_esphome() -> None:
    packages = toml(FIRMWARE / "uv.lock")["package"]
    assert [p["version"] for p in packages if p["name"] == "esphome"] == ["2026.12.2"]


# SPS-AC1
def test_the_firmware_check_runs_the_locked_esphome(tmp_path: Path) -> None:
    run = run_firmware_check(tmp_path)
    assert run.arguments[:5] == ["run", "--project", str(run.firmware), "--locked", "esphome"]


# SPS-AC2
def test_the_configuration_is_for_the_board() -> None:
    config = speaker()
    esp32 = config["esp32"]
    assert esp32["board"] == "esp32-s3-devkitc-1"
    assert esp32["variant"] == "esp32s3"
    assert esp32["flash_size"] == "16MB"
    assert esp32["framework"]["type"] == "esp-idf"
    assert config["psram"] == {"mode": "octal", "speed": "80MHz"}
    assert config["logger"]["hardware_uart"] == "USB_SERIAL_JTAG"
    assert (config["i2c"]["sda"], config["i2c"]["scl"]) == (11, 10)


# SPS-AC3
def test_the_four_secrets_are_references_the_example_fills() -> None:
    config = speaker()
    assert config["wifi"]["ssid"] == Tagged("!secret", "wifi_ssid")
    assert config["wifi"]["password"] == Tagged("!secret", "wifi_password")
    assert config["api"]["encryption"]["key"] == Tagged("!secret", "api_encryption_key")
    assert [o["password"] for o in config["ota"]] == [Tagged("!secret", "ota_password")]
    assert secret_names(config) <= set(example_secrets())


# SPS-AC4
@pytest.mark.parametrize(
    "path", ["firmware/secrets.yaml", "firmware/.esphome/build/homespeaker/firmware.bin"]
)
def test_git_ignores_the_secrets_and_the_build(path: str) -> None:
    result = subprocess.run(["git", "check-ignore", "-q", path], cwd=REPO_ROOT, check=False)
    assert result.returncode == 0


# SPS-AC5
def test_the_example_holds_placeholders_only() -> None:
    secrets = example_secrets()
    key = base64.b64decode(secrets.pop("api_encryption_key"), validate=True)
    assert len(key) == 32
    assert len(set(key)) == 1
    assert key[0] != 0
    for name, value in secrets.items():
        assert value.startswith(("your_", "change_me")), name


# SPS-AC10
def test_the_api_is_encrypted() -> None:
    assert speaker()["api"]["encryption"]["key"]


# SPS-AC11
def test_the_only_update_over_the_air_needs_the_password() -> None:
    (ota,) = speaker()["ota"]
    assert ota["platform"] == "esphome"
    assert ota["password"]
    assert "encryption" not in ota


# SPS-AC12
def test_no_web_server_is_configured() -> None:
    config = speaker()
    assert "web_server" not in config
    assert "captive_portal" not in config


# SPS-AC13
def test_the_speaker_restarts_after_15_minutes_without_a_client() -> None:
    assert speaker()["api"]["reboot_timeout"] == "15min"


# SPS-AC6, SPS-AC8: one network, from the secrets, and no setting or lambda of
# its own, so ESPHome alone keeps a network given over USB.
def test_wifi_holds_only_the_network_of_the_secrets() -> None:
    config = speaker()
    assert config["wifi"] == {
        "ssid": Tagged("!secret", "wifi_ssid"),
        "password": Tagged("!secret", "wifi_password"),
    }
    assert "improv_serial" in config


# SPS-AC7
def test_another_network_can_be_given_over_usb() -> None:
    config = speaker()
    assert "improv_serial" in config
    assert config["logger"]["hardware_uart"] == "USB_SERIAL_JTAG"


# SPS-AC9
def test_the_speaker_opens_no_network_of_its_own() -> None:
    config = speaker()
    assert "ap" not in config["wifi"]
    assert "captive_portal" not in config
    assert "esp32_improv" not in config
