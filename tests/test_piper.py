"""Tests for how Piper (GPL-3.0) is used (voice-turn.spec.md).

Piper is an optional dependency that runs as a program of its own, and none of
its code is in this MIT repository.
"""

from __future__ import annotations

import re
import subprocess
import tomllib
from pathlib import Path
from typing import Any

from tests.conftest import REPO_ROOT


def toml(name: str) -> dict[str, Any]:
    with (REPO_ROOT / name).open("rb") as handle:
        return tomllib.load(handle)


def installed_without_extras() -> set[str]:
    """Every package the lock file installs for the project and its `dev` group."""
    packages: dict[str, list[dict[str, Any]]] = {}
    # The lock may hold one package in several versions; each is walked.
    for package in toml("uv.lock")["package"]:
        packages.setdefault(package["name"], []).append(package)

    project = packages["homespeaker"][0]
    waiting: list[dict[str, Any]] = project["dependencies"] + project["dev-dependencies"]["dev"]
    seen: set[tuple[str, str]] = set()
    names: set[str] = set()
    while waiting:
        dependency = waiting.pop()
        name = dependency["name"]
        # "" stands for the package itself, the rest for the extras asked of it.
        for extra in ["", *dependency.get("extra", [])]:
            if (name, extra) in seen:
                continue
            seen.add((name, extra))
            names.add(name)
            for package in packages[name]:
                if extra:
                    waiting += package.get("optional-dependencies", {}).get(extra, [])
                else:
                    waiting += package.get("dependencies", [])
    return names


# TURN-AC26
def test_piper_is_installed_only_with_the_speech_extra() -> None:
    speech = toml("pyproject.toml")["project"]["optional-dependencies"]["speech"]
    assert any(requirement.startswith("piper-tts") for requirement in speech)
    assert not {name for name in installed_without_extras() if name.startswith("piper")}


# TURN-AC27
def test_the_repository_holds_no_piper_code() -> None:
    listed = subprocess.run(
        ["git", "ls-files"], cwd=REPO_ROOT, capture_output=True, text=True, check=True
    )
    tracked = [Path(line) for line in listed.stdout.splitlines()]
    assert not [path for path in tracked if {"piper", "piper_tts"} & set(path.parts[:-1])]

    voice_class = re.compile(r"^\s*class PiperVoice\b", re.MULTILINE)
    # Joined here, so that this file does not hold the text it looks for.
    licence = "GNU General " + "Public License"
    for path in tracked:
        file = REPO_ROOT / path
        if path.suffix != ".py" or not file.is_file():
            continue
        text = file.read_text(encoding="utf-8")
        assert not voice_class.search(text), path
        assert licence not in text, path
