"""Tests for dev-checks.spec.md: the checks themselves are configured as specified."""

from __future__ import annotations

import os
import re
import shutil
import socket
import subprocess
import sys
import tomllib
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
import yaml
from pytest_socket import SocketBlockedError

from homespeaker.personal_details import words
from homespeaker.personal_details.__main__ import main
from homespeaker.personal_details.words import entry_of
from tests.conftest import REPO_ROOT


def pyproject() -> dict[str, Any]:
    with (REPO_ROOT / "pyproject.toml").open("rb") as handle:
        return tomllib.load(handle)


# Packages that run a speech model or talk to a sound device (DEV-B8). They may
# only be optional extras, which `make check` and CI do not install.
SPEECH_OR_SOUND_PACKAGES = {
    "faster-whisper",
    "openai-whisper",
    "piper-tts",
    "pyaudio",
    "sounddevice",
}


def package_name(requirement: str) -> str:
    """The package of a requirement such as `pipecat-ai[silero]>=1.0`."""
    match = re.match(r"[A-Za-z0-9._-]+", requirement)
    assert match is not None
    return match.group().lower().replace("_", "-")


# DEV-AC8 (DEV-B8)
def test_the_checks_install_no_speech_engine_and_no_sound_device_package() -> None:
    project = pyproject()
    installed = project["project"]["dependencies"] + project["dependency-groups"]["dev"]
    assert not SPEECH_OR_SOUND_PACKAGES & {package_name(item) for item in installed}


# DEV-AC9 (DEV-B9)
def test_tests_with_real_models_run_only_when_asked_for() -> None:
    def collected(*options: str) -> str:
        """What pytest, run as `make check` runs it, would run of the marked tests."""
        command = [sys.executable, "-m", "pytest", "--collect-only", "-q", *options]
        return subprocess.run(
            [*command, "tests/test_real_models.py"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        ).stdout

    assert "::test_each_place_name_is_heard" not in collected()
    assert "::test_each_place_name_is_heard" in collected("-m", "real_models")


def test_tests_may_open_unix_sockets_and_no_network_connection() -> None:
    # Unix sockets are local to the machine; the network stays blocked (DEV-B7).
    addopts = pyproject()["tool"]["pytest"]["ini_options"]["addopts"]
    assert "--disable-socket" in addopts
    assert "--allow-unix-socket" in addopts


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


# DEV-AC5, AC 10
def test_ci_runs_make_check_on_pull_requests_and_main() -> None:
    workflow = ci_workflow()
    triggers = workflow[True]  # YAML 1.1 reads the key `on` as True
    assert "pull_request" in triggers
    assert triggers["push"]["branches"] == ["main"]
    steps = [step.get("run", "") for job in workflow["jobs"].values() for step in job["steps"]]
    assert any("make check" in run for run in steps)
    assert any("make firmware-check" in run for run in steps)


# DEV-AC12, AC 12
def test_ci_runs_the_merge_check_on_pull_requests_without_a_secret() -> None:
    job = ci_workflow()["jobs"]["check"]
    steps = job["steps"]
    checkout = next(s for s in steps if s.get("uses", "").startswith("actions/checkout"))
    # The check reads the base branch, which a shallow checkout does not hold.
    assert checkout["with"]["fetch-depth"] == 0
    runs = [step.get("run", "") for step in steps]
    command = 'uv run --locked homespeaker eval-check --base "origin/$BASE_REF"'
    assert runs.index(command) > runs.index("make check")
    step = steps[runs.index(command)]
    assert step["if"] == "github.event_name == 'pull_request'"
    assert step["env"] == {"BASE_REF": "${{ github.base_ref }}"}
    assert "secrets." not in yaml.safe_dump(job)


# DEV-AC19, AC 12
def test_ci_checks_the_commits_of_a_pull_request_for_personal_shapes() -> None:
    steps = ci_workflow()["jobs"]["check"]["steps"]
    runs = [step.get("run", "") for step in steps]
    command = (
        "uv run --locked python -m homespeaker.personal_details "
        'range "origin/$BASE_REF" "$HEAD_SHA"'
    )
    assert runs.index(command) > runs.index("uv sync --locked")
    step = steps[runs.index(command)]
    assert step["if"] == "github.event_name == 'pull_request'"
    assert step["env"] == {
        "BASE_REF": "${{ github.base_ref }}",
        "HEAD_SHA": "${{ github.event.pull_request.head.sha }}",
    }


def address(local: str, *domain: str) -> str:
    """Put together while the test runs, so that no tracked file holds it (DEV-B19)."""
    return "@".join((local, ".".join(domain)))


BAD_ADDRESS = address("nobody", "somewhere", "dev")


@dataclass
class PullRequest:
    """A temporary repository whose base branch already holds a personal shape."""

    folder: Path
    env: dict[str, str]
    base: str = ""

    def git(self, *arguments: str) -> str:
        return subprocess.run(
            ["git", *arguments],
            cwd=self.folder,
            env=self.env,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    def commit(self, name: str, text: str, message: str = "a change") -> None:
        (self.folder / name).write_text(text, encoding="utf-8")
        self.git("add", "--", name)
        self.git("commit", "--quiet", "-m", message)

    def check(self) -> subprocess.CompletedProcess[str]:
        """What the CI step runs, where there is no word list."""
        command = [sys.executable, "-m", "homespeaker.personal_details", "range"]
        return subprocess.run(
            [*command, self.base, self.git("rev-parse", "HEAD")],
            cwd=self.folder,
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
        )


@pytest.fixture
def pull_request(tmp_path: Path) -> PullRequest:
    dropped = ("GIT_", "XDG_", "PRIVATE_WORDS_FILE")
    env = {name: value for name, value in os.environ.items() if not name.startswith(dropped)}
    home = tmp_path / "home"
    home.mkdir()
    env |= {
        "HOME": str(home),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "Tester",
        "GIT_AUTHOR_EMAIL": "tester@example.com",
        "GIT_COMMITTER_NAME": "Tester",
        "GIT_COMMITTER_EMAIL": "tester@example.com",
    }
    repository = PullRequest(tmp_path / "repo", env)
    repository.folder.mkdir()
    repository.git("init", "--quiet", "-b", "main")
    repository.commit("old.txt", f"mail {BAD_ADDRESS}\n")
    repository.base = repository.git("rev-parse", "HEAD")
    return repository


@pytest.mark.parametrize(
    ("name", "text", "message", "place"),
    [
        ("new.txt", f"mail {BAD_ADDRESS}\n", "a change", "new.txt, line 1"),
        (BAD_ADDRESS, "clean\n", "a change", "name is not shown"),
        ("new.txt", "clean\n", f"ask {BAD_ADDRESS}", "commit message, line 1"),
    ],
    ids=["added line", "file name", "message"],
)
@pytest.mark.parametrize("removed", [False, True], ids=["kept", "removed later"])
# DEV-AC19, AC 12
def test_a_pull_request_that_adds_a_shape_fails(
    pull_request: PullRequest, name: str, text: str, message: str, place: str, removed: bool
) -> None:
    pull_request.commit(name, text, message)
    if removed:
        pull_request.git("rm", "--quiet", "--", name)
        pull_request.git("commit", "--quiet", "-m", "remove it")

    result = pull_request.check()

    assert result.returncode == 1, result.stderr
    assert place in result.stderr
    assert BAD_ADDRESS not in result.stdout + result.stderr


# DEV-AC19
def test_a_pull_request_that_adds_no_shape_passes(pull_request: PullRequest) -> None:
    # A word of some household's list: CI has no list, so it cannot know it.
    pull_request.commit("new.txt", "zorvex\n", "about zorvex")

    result = pull_request.check()

    assert result.returncode == 0, result.stderr


# DEV-AC22
def test_dependabot_may_sign_off_with_its_address(pull_request: PullRequest) -> None:
    sign_off = address("support", "github", "com")
    allowed = (REPO_ROOT / ".allowed-shapes").read_text(encoding="utf-8")
    assert sign_off in [entry_of(line) for line in allowed.splitlines()]
    pull_request.commit(
        ".allowed-shapes",
        allowed,
        f"bump a package\n\nSigned-off-by: dependabot[bot] <{sign_off}>",
    )

    result = pull_request.check()

    assert result.returncode == 0, result.stderr


# DEV-AC21, AC 13
def test_the_tracked_files_hold_no_shape_beyond_the_allowed_ones(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    listing = subprocess.run(
        ["git", "ls-files", "-z"], cwd=REPO_ROOT, capture_output=True, text=True, check=True
    ).stdout
    paths = [path for path in listing.split("\0") if path]
    names = tmp_path / "names.txt"
    names.write_text("\n".join(paths), encoding="utf-8")
    # No word list: the developer's own is not read.
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("PRIVATE_WORDS_FILE", raising=False)
    monkeypatch.chdir(REPO_ROOT)

    # A path that holds a value is not repeated: the output of CI is public. In the
    # text of the paths, the line of a finding is the number of the tracked file.
    assert paths
    assert main(["text", str(names)]) == 0, capsys.readouterr().err
    found: list[str] = []
    for path in paths:
        capsys.readouterr()
        if main(["text", str(REPO_ROOT / path)]) != 0:
            found.append(f"{path}: {capsys.readouterr().err}")

    assert found == []


def setup_guide() -> str:
    return (REPO_ROOT / "docs" / "setup-guide.md").read_text(encoding="utf-8")


# DEV-AC23, AC 14
def test_the_setup_guide_says_how_to_use_the_check_for_personal_details() -> None:
    guide = setup_guide()
    commands = "\n".join(re.findall(r"```bash\n(.*?)```", guide, re.DOTALL))
    assert re.search(r"^make hooks\b", commands, re.MULTILINE)
    assert re.search(r"existing clone.*`make hooks`|`make hooks`.*existing clone", guide)
    assert words.DEFAULT_PATH in guide
    assert words.VARIABLE in guide
    assert "one entry per line" in guide
    assert "`#`" in guide
    assert "`*`" in guide
    rule = next(line for line in guide.splitlines() if "before posting" in line)
    for part in ("pull request", "issue", "comment", "`make text-check"):
        assert part in rule


# DEV-B22: the comment at the top of the hook configuration is followed too.
def test_the_hook_configuration_says_to_install_with_make_hooks() -> None:
    text = (REPO_ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    header = text.partition("repos:")[0]

    assert "make hooks" in header
    # On its own it leaves out the commit-message and push checks.
    assert "pre-commit install" not in header


# DEV-AC24, AC 14
def test_claude_md_has_the_rule_to_check_a_text_before_posting_it() -> None:
    lines = (REPO_ROOT / "CLAUDE.md").read_text(encoding="utf-8").splitlines()
    rules = [line for line in lines if line.startswith("- ") and "make text-check" in line]
    assert any(
        all(part in rule for part in ("pull request", "issue", "comment", "before", "post"))
        for rule in rules
    )


def make_check(folder: Path, **env: str) -> subprocess.CompletedProcess[str]:
    """`make check` in `folder`, with the tools of this project and no sync."""
    return subprocess.run(
        ["make", "check"],
        cwd=folder,
        env={**os.environ, "UV_PROJECT": str(REPO_ROOT), "UV_NO_SYNC": "1", **env},
        capture_output=True,
        text=True,
        check=False,
    )


# DEV-AC1, AC 16
def test_make_check_passes_and_fails_on_an_unused_import(tmp_path: Path) -> None:
    # The tests are only collected: running them here would run this test inside itself.
    # The run that holds this test is the one that runs them.
    clean = make_check(REPO_ROOT, PYTEST_ADDOPTS="--collect-only -q")

    assert clean.returncode == 0, clean.stdout + clean.stderr

    for name in ("Makefile", "pyproject.toml"):
        shutil.copy(REPO_ROOT / name, tmp_path / name)
    shutil.copytree(
        REPO_ROOT / "src", tmp_path / "src", ignore=shutil.ignore_patterns("__pycache__")
    )
    (tmp_path / "src" / "homespeaker" / "unused.py").write_text("import os\n", encoding="utf-8")

    # The linter runs first, so `make` stops before it reaches the tests.
    broken = make_check(tmp_path)

    assert broken.returncode != 0
    assert "F401" in broken.stdout


# DEV-B1: the new scripts and the new package are within what `make check` checks.
def test_make_check_covers_the_check_for_personal_details() -> None:
    for script in ("personal-details-hook.sh", "install-hooks.sh"):
        assert (REPO_ROOT / "scripts" / script).is_file()
    syntax = subprocess.run(
        ["bash", "scripts/check-shell-syntax.sh"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert syntax.returncode == 0, syntax.stdout
    commands = subprocess.run(
        ["make", "-n", "check"], cwd=REPO_ROOT, capture_output=True, text=True, check=True
    ).stdout
    for command in ("ruff check", "mypy", "bash scripts/check-shell-syntax.sh", "pytest"):
        assert command in commands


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


@dataclass
class FirmwareCheck:
    """What one run of the firmware check did with a stand-in `uv`."""

    exit_code: int
    firmware: Path  # the firmware folder of the copied repository
    arguments: list[str]  # what `uv` was called with
    checked: Path  # a snapshot of the folder that held the checked configuration


def run_firmware_check(tmp_path: Path, uv_exit_code: int = 0) -> FirmwareCheck:
    """Run a copy of the firmware check in `tmp_path`, never the real ESPHome.

    The copy holds a developer's own `secrets.yaml`. A stand-in `uv`, first on
    `PATH`, records its arguments and the files it was given.
    """
    repo = tmp_path / "repo"
    firmware = repo / "firmware"
    shutil.copytree(
        REPO_ROOT / "firmware", firmware, ignore=shutil.ignore_patterns(".venv", ".esphome")
    )
    (firmware / "secrets.yaml").write_text('wifi_ssid: "developers_own"\n', encoding="utf-8")
    (repo / "scripts").mkdir()
    shutil.copy(REPO_ROOT / "scripts" / "firmware-check.sh", repo / "scripts")

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stand_in = bin_dir / "uv"
    stand_in.write_text(
        "#!/usr/bin/env bash\n"
        'printf \'%s\\n\' "$@" > "$RECORD/arguments"\n'
        'cp -R "$(dirname "${@: -1}")" "$RECORD/checked"\n'
        f"exit {uv_exit_code}\n",
        encoding="utf-8",
    )
    stand_in.chmod(0o755)
    record = tmp_path / "record"
    record.mkdir()

    result = subprocess.run(
        ["bash", str(repo / "scripts" / "firmware-check.sh")],
        cwd=tmp_path,
        env={**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "RECORD": str(record)},
        check=False,
    )
    return FirmwareCheck(
        exit_code=result.returncode,
        firmware=firmware.resolve(),
        arguments=(record / "arguments").read_text(encoding="utf-8").splitlines(),
        checked=record / "checked",
    )


# DEV-AC10, AC 10
@pytest.mark.parametrize("uv_exit_code", [0, 2])
def test_firmware_check_validates_with_the_example_secrets(
    tmp_path: Path, uv_exit_code: int
) -> None:
    run = run_firmware_check(tmp_path, uv_exit_code)

    assert run.exit_code == uv_exit_code
    assert run.arguments[:-1] == [
        "run",
        "--project",
        str(run.firmware),
        "--locked",
        "esphome",
        "config",  # validates only, never `compile`
    ]
    checked_config = Path(run.arguments[-1])
    assert checked_config.name == "speaker.yaml"
    assert not checked_config.parent.exists()  # the temporary folder is removed
    for checked, source in [
        ("speaker.yaml", "speaker.yaml"),
        ("secrets.yaml", "secrets.example.yaml"),
    ]:
        assert (run.checked / checked).read_bytes() == (run.firmware / source).read_bytes()
    own = (run.firmware / "secrets.yaml").read_text(encoding="utf-8")
    assert own == 'wifi_ssid: "developers_own"\n'


# DEV-AC10, AC 10
def test_make_firmware_check_is_apart_from_make_check() -> None:
    def commands(target: str) -> str:
        """What `make <target>` would run; `-n` runs nothing."""
        return subprocess.run(
            ["make", "-n", target], cwd=REPO_ROOT, capture_output=True, text=True, check=True
        ).stdout

    assert "scripts/firmware-check.sh" in commands("firmware-check")
    assert "firmware-check" not in commands("check")


# DEV-B7, AC 11: a fetch for which a test gave no fake feed fails
def test_urlopen_without_a_fake_feed_fails() -> None:
    with pytest.raises(AssertionError):
        urllib.request.urlopen("https://example.com/feed.zip")
