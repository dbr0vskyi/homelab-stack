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


def guide_commands() -> list[str]:
    """The command lines of the guide's code blocks, from the top, continuations joined."""
    text = (REPO_ROOT / "docs" / "speaker-guide.md").read_text(encoding="utf-8")
    # Every second piece between the fences is inside a code block.
    blocks = text.replace("\\\n", " ").split("```")[1::2]
    lines = [line.strip() for block in blocks for line in block.splitlines()[1:]]
    return [" ".join(line.split()) for line in lines if line and not line.startswith("#")]


def first_command(part: str) -> int:
    """Where the guide first gives a command that holds `part`."""
    for position, command in enumerate(guide_commands()):
        if part in command:
            return position
    pytest.fail(f"the guide gives no command with {part!r}")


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


# AC 5
def test_the_firmware_check_validates_the_wake_words_cutoff(tmp_path: Path) -> None:
    run = run_firmware_check(tmp_path, 0)
    assert run.exit_code == 0
    checked = load_esphome_yaml(run.checked / "speaker.yaml")
    assert checked["micro_wake_word"]["models"] == [
        {"model": "hey_jarvis", "probability_cutoff": 0.9}
    ]


# This reads what a compile takes from the repository and does not compile: a compile
# downloads ESPHome's toolchain, so it is run by hand before merge (SPS-B2).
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

    # The example, copied as secrets.yaml, fills every name in a form ESPHome takes.
    secrets = example_secrets()
    assert secret_names(config) == {
        "wifi_ssid",
        "wifi_password",
        "ota_password",
        "api_encryption_key",
    }
    assert 1 <= len(secrets["wifi_ssid"]) <= 32
    assert 8 <= len(secrets["wifi_password"]) <= 64
    assert secrets["ota_password"]
    assert len(base64.b64decode(secrets["api_encryption_key"], validate=True)) == 32


# SPS-AC3, SPS-AC10, AC 8
def test_the_four_secrets_are_references_the_example_fills() -> None:
    config = speaker()
    assert config["wifi"]["ssid"] == Tagged("!secret", "wifi_ssid")
    assert config["wifi"]["password"] == Tagged("!secret", "wifi_password")
    assert config["api"]["encryption"]["key"] == Tagged("!secret", "api_encryption_key")
    assert [o["password"] for o in config["ota"]] == [Tagged("!secret", "ota_password")]
    assert secret_names(config) <= set(example_secrets())


IGNORED_PATHS = ["firmware/secrets.yaml", "firmware/.esphome/build/homespeaker/firmware.bin"]


# SPS-AC4, AC 8
@pytest.mark.parametrize("path", IGNORED_PATHS)
def test_git_ignores_the_secrets_and_the_build(path: str) -> None:
    result = subprocess.run(["git", "check-ignore", "-q", path], cwd=REPO_ROOT, check=False)
    assert result.returncode == 0


# SPS-AC5, AC 8
def test_the_example_holds_placeholders_only() -> None:
    secrets = example_secrets()
    key = base64.b64decode(secrets.pop("api_encryption_key"), validate=True)
    assert len(key) == 32
    assert len(set(key)) == 1
    assert key[0] != 0
    for name, value in secrets.items():
        assert value.startswith(("your_", "change_me")), name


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


# SPS-AC6, SPS-AC7, SPS-AC8: one network, from the secrets, and no setting or lambda of
# its own, so ESPHome alone keeps a network given over USB.
def test_wifi_holds_only_the_network_of_the_secrets() -> None:
    config = speaker()
    assert config["wifi"] == {
        "ssid": Tagged("!secret", "wifi_ssid"),
        "password": Tagged("!secret", "wifi_password"),
    }
    # Another network comes in over the USB port, which the logger opens.
    assert "improv_serial" in config
    assert config["logger"]["hardware_uart"] == "USB_SERIAL_JTAG"


# SPS-AC9
def test_the_speaker_opens_no_network_of_its_own() -> None:
    config = speaker()
    assert "ap" not in config["wifi"]
    assert "captive_portal" not in config
    assert "esp32_improv" not in config


# SPS-AC14, AC 11: the whole 16 MB is read, and its size checked, before anything is written.
def test_the_guide_saves_the_flash_before_it_writes_to_the_board() -> None:
    read = first_command("read-flash 0 0x1000000 speaker-flash.bin")
    size = first_command("wc -c speaker-flash.bin")
    assert read < size < first_command("esphome upload")
    assert size < first_command("write-flash")
    assert "16777216" in (REPO_ROOT / "docs" / "speaker-guide.md").read_text(encoding="utf-8")


# SPS-AC15, AC 11
def test_the_guide_writes_the_saved_copy_back() -> None:
    first_command("write-flash 0 speaker-flash.bin")


# SPS-AC16, AC 11
def test_the_guide_builds_and_flashes_over_usb() -> None:
    first_command("esphome compile firmware/speaker.yaml")
    first_command("esphome upload firmware/speaker.yaml --device <port>")


# SPS-AC17, AC 11
def test_the_guide_updates_over_the_air() -> None:
    first_command("esphome upload firmware/speaker.yaml --device homespeaker.local")


# SPS-AC18, AC 11
def test_the_guide_reads_the_logs() -> None:
    first_command("esphome logs firmware/speaker.yaml")


def guide_use() -> str:
    """The guide's part about using the speaker, up to its checks, in lower case."""
    text = (REPO_ROOT / "docs" / "speaker-guide.md").read_text(encoding="utf-8")
    use = text.split("## 5. Using the speaker")[1].split("### Checks on the board")[0]
    return use.lower()


def guide_says(*parts: str) -> bool:
    """Whether one paragraph, list item or table row of that part holds all of `parts`."""
    blocks = guide_use().replace("\n- ", "\n\n- ").replace("\n|", "\n\n|").split("\n\n")
    return any(all(part.lower() in block for part in parts) for block in blocks)


# SPS-AC19, SPS-AC20, SPS-AC21, AC 14
def test_the_guide_explains_talking_on_and_how_it_ends() -> None:
    assert guide_says("listens again", "answer", "without", "hey jarvis")
    assert guide_says("|", "blue, slow pulse", "listening again")
    assert guide_says("say nothing")
    assert guide_says("thanks", "that's all")
    assert guide_says("mute", "conversation")
    assert guide_says("SPEAKER_FOLLOW_UP_SECONDS", "SPEAKER_FOLLOW_UP_TURNS", "`0`", "off")


# SPS-AC22, SPS-AC23, AC 14
def test_the_guide_says_what_goes_to_claude_and_what_is_not_kept() -> None:
    assert guide_says("claude", "as text", "never as sound", "not meant for")
    assert guide_says("not meant for", "not kept", "conversation", "log", "trace")


# SPS-AC24, AC 4
def test_the_guide_says_how_to_tune_the_wake_word() -> None:
    assert guide_says(
        'wakes by itself, without "hey jarvis", raise `probability_cutoff`',
        "firmware/speaker.yaml",
        'misses "hey jarvis", lower it',
        "flash the speaker again",
    )


# SPS-AC1
def test_the_guide_runs_only_the_locked_tools() -> None:
    commands = [c for c in guide_commands() if "esphome " in c or "esptool " in c]
    assert commands
    for command in commands:
        assert command.startswith("uv run --project firmware --locked "), command
