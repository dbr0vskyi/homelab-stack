"""`scripts/setup.sh` and the trace store: its volume, its secrets and the `.env` lines."""

import os
import re
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
GENERATED_NAMES = ("PHOENIX_API_KEY", "PHOENIX_SECRET", "PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD")
OTHER_SECRET_NAMES = (
    "ANTHROPIC_API_KEY",
    "SPEAKER_API_KEY",
    "TELEGRAM_BOT_TOKEN",
    "SPEAKER_HOME_POSITION",
    "GITHUB_ISSUES_TOKEN",
)
GENERATED_VALUE = re.compile(r"p0[0-9a-f]{48}")


def stand_in(folder: Path, name: str, script: str) -> None:
    """Put a program of this name in front of the real one on the script's `PATH`."""
    program = folder / "bin" / name
    program.parent.mkdir(exist_ok=True)
    program.write_text(f"#!/bin/sh\n{script}\n", encoding="utf-8")
    program.chmod(0o755)


def run_setup(folder: Path, command: str) -> subprocess.CompletedProcess[str]:
    """Run `scripts/setup.sh` in `folder`, with a `docker` that records its calls."""
    stand_in(folder, "docker", 'echo "$@" >> "$HOME/docker.log"')
    return subprocess.run(
        ["bash", str(REPO_ROOT / "scripts" / "setup.sh"), command],
        cwd=folder,
        env={"HOME": str(folder), "PATH": f"{folder / 'bin'}{os.pathsep}{os.defpath}"},
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )


def values(env_file: str) -> dict[str, str]:
    """What follows the `=` on the last line of each name, as Compose takes it."""
    pairs = (line.partition("=") for line in env_file.splitlines() if "=" in line)
    return {name: value for name, _, value in pairs}


# SYS-AC11
def test_setup_creates_the_trace_stores_volume_with_nothing_enabled(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("ENABLE_GATEWAY=false\n", encoding="utf-8")

    result = run_setup(tmp_path, "volumes")

    assert result.returncode == 0
    calls = (tmp_path / "docker.log").read_text(encoding="utf-8").splitlines()
    assert "volume create homelab_phoenix_data" in calls


# SYS-AC12, SYS-AC14, AC 11
@pytest.mark.parametrize(
    "empty",
    [None, "", '""', "''", "   ", " # written by setup", '""  # written by setup', "'' "],
)
def test_setup_writes_a_value_where_there_is_none(tmp_path: Path, empty: str | None) -> None:
    lines = "" if empty is None else "".join(f"{name}={empty}\n" for name in GENERATED_NAMES)
    # The last line has no line end.
    (tmp_path / ".env").write_text(f"{lines}TIMEZONE=Europe/Warsaw", encoding="utf-8")

    result = run_setup(tmp_path, "volumes")

    assert result.returncode == 0
    after = values((tmp_path / ".env").read_text(encoding="utf-8"))
    written = [after[name] for name in GENERATED_NAMES]
    assert all(GENERATED_VALUE.fullmatch(value) for value in written)
    assert len(set(written)) == 3
    assert after["TIMEZONE"] == "Europe/Warsaw"
    printed = result.stdout + result.stderr
    assert not any(value[2:] in printed for value in written)


# SYS-AC13, AC 11
@pytest.mark.parametrize("kept", ["short", '"quoted"', "#no-comment", "value # a comment"])
def test_setup_keeps_every_value_it_finds(tmp_path: Path, kept: str) -> None:
    env_file = (
        "ADDED_BY_HAND=also-kept\n"
        "PHOENIX_API_KEY=earlier\n"
        "PHOENIX_API_KEY=\n"
        "PHOENIX_SECRET=\n"
        f"PHOENIX_SECRET={kept}\n"
        f"PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD={kept}\n"
    )
    (tmp_path / ".env").write_text(env_file, encoding="utf-8")

    result = run_setup(tmp_path, "volumes")

    assert result.returncode == 0
    after = (tmp_path / ".env").read_text(encoding="utf-8")
    written = values(after)["PHOENIX_API_KEY"]
    assert GENERATED_VALUE.fullmatch(written)
    assert after == env_file.replace("PHOENIX_API_KEY=\n", f"PHOENIX_API_KEY={written}\n")


# SYS-AC15, AC 11
def test_setup_leaves_the_env_file_to_its_owner_only(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("TIMEZONE=Europe/Warsaw\n", encoding="utf-8")
    env_file.chmod(0o644)

    run_setup(tmp_path, "volumes")

    assert stat.S_IMODE(env_file.stat().st_mode) == 0o600


# AC 11
def test_setup_creates_no_env_file_and_says_how_to(tmp_path: Path) -> None:
    result = run_setup(tmp_path, "volumes")

    assert result.returncode == 0
    assert not (tmp_path / ".env").exists()
    assert "setup.sh env" in result.stdout


# AC 11
def test_setup_writes_no_value_when_openssl_fails(tmp_path: Path) -> None:
    env_file = "".join(f"{name}=\n" for name in GENERATED_NAMES)
    (tmp_path / ".env").write_text(env_file, encoding="utf-8")
    # Works once, then fails: not even the first value may be written.
    stand_in(
        tmp_path,
        "openssl",
        '[ -f "$HOME/called" ] && exit 1\ntouch "$HOME/called"\necho 0123456789abcdef',
    )

    result = run_setup(tmp_path, "volumes")

    assert result.returncode != 0
    assert (tmp_path / ".env").read_text(encoding="utf-8") == env_file


# SYS-AC10
@pytest.mark.parametrize("command", ["volumes", "services"])
@pytest.mark.parametrize("switch", ["ENABLE_GATEWAY", "ENABLE_TELEGRAM", "ENABLE_BRAIN"])
def test_setup_adds_a_line_for_every_secret(tmp_path: Path, switch: str, command: str) -> None:
    env_file = f"{switch}=true\nADDED_BY_HAND=kept\n"
    (tmp_path / ".env").write_text(env_file, encoding="utf-8")

    result = run_setup(tmp_path, command)

    assert result.returncode == 0
    after = (tmp_path / ".env").read_text(encoding="utf-8")
    assert after.startswith(env_file)
    added = values(after.removeprefix(env_file))
    assert sorted(added) == sorted((*GENERATED_NAMES, *OTHER_SECRET_NAMES))
    assert all(added[name] == "" for name in OTHER_SECRET_NAMES)
    for name in GENERATED_NAMES:
        # Only preparing the volumes writes values.
        if command == "volumes":
            assert GENERATED_VALUE.fullmatch(added[name])
        else:
            assert added[name] == ""


# AC 7
def test_setup_of_the_env_file_speaks_of_phoenix_and_not_langfuse(tmp_path: Path) -> None:
    shutil.copy(REPO_ROOT / ".env.example", tmp_path / ".env.example")

    result = run_setup(tmp_path, "env")

    assert result.returncode == 0
    assert "langfuse" not in result.stdout.lower()
    assert "Phoenix" in result.stdout
    assert "setup.sh volumes" in result.stdout
