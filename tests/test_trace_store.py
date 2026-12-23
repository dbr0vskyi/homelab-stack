"""The trace store's Compose service, start-up program and guide (trace-store.spec.md).

No container runs here: the service is read from `docker-compose.yml`, the health
check's program is run with its request replaced, and the start-up program is run
with a folder of fake secrets and without replacing the process. What a running
Phoenix does with these settings is checked on the Pi.
"""

from __future__ import annotations

import importlib.util
import os
import re
import shutil
import subprocess
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml

from homespeaker.settings import Settings
from tests.conftest import REPO_ROOT

PROGRAM = "config/phoenix/start.py"
SECRETS = ("PHOENIX_SECRET", "PHOENIX_API_KEY", "PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD")


def compose() -> dict[str, Any]:
    text = (REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    data: dict[str, Any] = yaml.safe_load(text)
    return data


def service(name: str) -> dict[str, Any]:
    found: dict[str, Any] = compose()["services"][name]
    return found


def environment(name: str) -> dict[str, str]:
    return dict(str(item).split("=", 1) for item in service(name)["environment"])


# TRC-AC1, TRC-AC2, TRC-AC3, TRC-AC7, AC 8
def test_the_trace_store_is_optional_pinned_bounded_and_not_root() -> None:
    services: dict[str, dict[str, Any]] = compose()["services"]
    phoenix = services["phoenix"]

    assert phoenix["profiles"] == ["tracing"]
    others = [spec for name, spec in services.items() if name != "phoenix"]
    assert not any("tracing" in spec.get("profiles", []) for spec in others)
    starts = re.compile(
        r"--profile[ =]tracing|COMPOSE_PROFILES.*tracing|start_service \"phoenix\""
        r"|compose\b.*\b(up|start|restart|run)\b.*phoenix"
    )
    for script in sorted((REPO_ROOT / "scripts").rglob("*.sh")):
        assert not starts.search(script.read_text(encoding="utf-8")), script.name

    assert phoenix["image"] == "arizephoenix/phoenix:version-23.2.0-nonroot"
    assert str(phoenix.get("user", "nonroot")).split(":")[0] not in {"root", "0"}
    assert phoenix["container_name"] == "homelab-phoenix"
    assert phoenix["restart"] == "unless-stopped"
    assert phoenix["networks"] == ["homelab"]
    assert phoenix["deploy"]["resources"]["limits"] == {"memory": "1G", "cpus": "1.0"}


# TRC-AC8, TRC-AC9, TRC-AC10, AC 8, AC 9
def test_the_trace_store_keeps_its_data_and_is_published_on_loopback_only() -> None:
    phoenix = service("phoenix")

    mounts = {item.split(":")[1]: item.split(":")[0] for item in phoenix["volumes"]}
    volume = compose()["volumes"][mounts["/home/nonroot"]]
    assert volume == {"name": "homelab_phoenix_data", "external": True}
    assert environment("phoenix")["PHOENIX_WORKING_DIR"] == "/home/nonroot"

    assert "com.centurylinklabs.watchtower.enable=false" in phoenix["labels"]
    assert environment("phoenix")["TZ"] == "${TIMEZONE:-Europe/Warsaw}"
    check = phoenix["healthcheck"]
    timings = {name: value for name, value in check.items() if name != "test"}
    assert timings == {"interval": "30s", "timeout": "10s", "retries": 3, "start_period": "120s"}
    assert phoenix["ports"] == ["127.0.0.1:6006:6006"]
    assert "network_mode" not in phoenix


# TRC-AC4, TRC-AC5, TRC-AC12, TRC-AC15, TRC-AC16, TRC-AC17, AC 10
def test_the_trace_store_asks_for_a_login_and_is_bounded_and_quiet() -> None:
    wanted = {
        "PHOENIX_ENABLE_AUTH": "true",
        "PHOENIX_ENABLE_MCP_SERVER": "false",
        "PHOENIX_ALLOWED_SANDBOX_PROVIDERS": "NONE",
        "PHOENIX_DISABLE_AGENT_ASSISTANT": "true",
        "PHOENIX_TELEMETRY_ENABLED": "false",
        "PHOENIX_ALLOW_EXTERNAL_RESOURCES": "false",
        "PHOENIX_DEFAULT_RETENTION_POLICY_DAYS": "30",
        "PHOENIX_MAX_SPANS_QUEUE_SIZE": "2000",
        "PHOENIX_DATABASE_ALLOCATED_STORAGE_CAPACITY_GIBIBYTES": "2",
        "PHOENIX_DATABASE_USAGE_INSERTION_BLOCKING_THRESHOLD_PERCENTAGE": "100",
    }
    given = environment("phoenix")
    assert {name: given.get(name) for name in wanted} == wanted


# TRC-AC6
def test_the_health_check_asks_phoenix_and_fails_without_an_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    command = service("phoenix")["healthcheck"]["test"]
    assert command[:3] == ["CMD", "/usr/bin/python3", "-c"]
    asked: list[str] = []

    def answer(url: str, **options: object) -> None:
        asked.append(url)

    def silence(url: str, **options: object) -> None:
        raise TimeoutError

    def check() -> None:
        """Run the program that Docker runs."""
        exec(compile(command[3], "healthcheck", "exec"), {})  # noqa: S102

    monkeypatch.setattr(urllib.request, "urlopen", answer)
    check()
    assert asked == ["http://127.0.0.1:6006/healthz"]

    monkeypatch.setattr(urllib.request, "urlopen", silence)
    with pytest.raises(TimeoutError):
        check()


def start_function() -> Callable[[Path], None]:
    spec = importlib.util.spec_from_file_location("phoenix_start", REPO_ROOT / PROGRAM)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    start: Callable[[Path], None] = module.start
    return start


def secrets_folder(folder: Path, empty: str | None = None) -> Path:
    for name in SECRETS:
        value = "" if name == empty else f"fake-{name.lower()}"
        (folder / name).write_text(value, encoding="utf-8")
    return folder


def replacements(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, list[str], dict[str, str]]]:
    """Record what `os.execve` is asked to do, in place of doing it."""
    calls: list[tuple[str, list[str], dict[str, str]]] = []

    def execve(path: str, arguments: list[str], env: dict[str, str]) -> None:
        calls.append((path, list(arguments), dict(env)))

    monkeypatch.setattr(os, "execve", execve)
    return calls


# TRC-AC13, TRC-AC14, AC 11
def test_the_program_hands_phoenix_its_secrets_and_serves(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = replacements(monkeypatch)

    start_function()(secrets_folder(tmp_path))

    ((path, arguments, env),) = calls
    assert arguments == [path, "-m", "phoenix.server.main", "serve"]
    assert env["PHOENIX_SECRET"] == "fake-phoenix_secret"
    assert env["PHOENIX_ADMIN_SECRET"] == "fake-phoenix_api_key"
    assert env["PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD"] == (
        "fake-phoenix_default_admin_initial_password"
    )

    assert service("phoenix")["command"] == ["/opt/homelab/start.py"]
    assert f"./{PROGRAM}:/opt/homelab/start.py:ro" in service("phoenix")["volumes"]


# TRC-AC22, AC 11
@pytest.mark.parametrize("empty", SECRETS)
def test_the_program_refuses_an_empty_secret(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    empty: str,
) -> None:
    calls = replacements(monkeypatch)
    start = start_function()

    with pytest.raises(SystemExit) as stopped:
        start(secrets_folder(tmp_path, empty=empty))

    said = str(stopped.value.code) + "".join(capsys.readouterr())
    assert empty in said
    assert "fake-" not in said
    assert calls == []


# TRC-AC11, TRC-AC18, AC 9, AC 11
def test_the_services_get_addresses_and_phoenix_gets_files(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert set(service("phoenix")["secrets"]) == set(SECRETS)
    for name in SECRETS:
        assert compose()["secrets"][name] == {"environment": name}
    given = environment("phoenix")
    assert not set(given) & {*SECRETS, "PHOENIX_ADMIN_SECRET"}
    assert not any(f"${{{name}" in value for name in SECRETS for value in given.values())

    # The gateway is on the host's network: empty means the default, its loopback.
    assert service("gateway")["network_mode"] == "host"
    assert environment("gateway")["PHOENIX_URL"] == "${PHOENIX_URL:-}"
    monkeypatch.setenv("PHOENIX_URL", "")
    assert str(Settings().phoenix_url) == "http://127.0.0.1:6006/"
    assert "homelab" in service("brain")["networks"]
    assert environment("brain")["PHOENIX_URL"] == "${PHOENIX_URL:-http://phoenix:6006}"
    # The bot sends no traces: the smart agent traces the runs it asks for.
    assert "PHOENIX_URL" not in environment("telegram")


def traces_part() -> str:
    """The guide's part on traces: from its heading to the next part."""
    guide = (REPO_ROOT / "docs/setup-guide.md").read_text(encoding="utf-8")
    found = re.search(r"^## Traces\n(.*?)(?=^## |\Z)", guide, re.MULTILINE | re.DOTALL)
    assert found is not None, "the setup guide has no part '## Traces'"
    return found[1]


def subsection(part: str, title: str) -> str:
    """One `###` subsection of a part, without its heading."""
    found = re.search(rf"^### {title}\n(.*?)(?=^### |\Z)", part, re.MULTILINE | re.DOTALL)
    assert found is not None, f"the guide has no subsection '### {title}'"
    return found[1]


def commands(part: str) -> list[str]:
    """The command lines that the part gives to run, without their comments."""
    blocks = re.findall(r"^ *```bash\n(.*?)```", part, re.MULTILINE | re.DOTALL)
    lines = (line.split(" #")[0].strip() for block in blocks for line in block.splitlines())
    return [line for line in lines if line and not line.startswith("#")]


# TRC-AC19, AC 12
def test_the_guide_says_how_to_start_read_and_empty_the_trace_store() -> None:
    part = traces_part()
    given = commands(part)
    start = "docker compose --profile tracing up -d phoenix"

    assert given.index("./scripts/setup.sh volumes") < given.index(start)
    emptied = [
        "docker compose --profile tracing rm -sf phoenix",
        "docker volume rm homelab_phoenix_data",
        "./scripts/setup.sh volumes",
        start,
    ]
    first = given.index(emptied[0])
    assert given[first : first + len(emptied)] == emptied
    assert "docker compose --profile tracing stop phoenix" in given
    # The gateway and the smart agent get the key only when they are recreated.
    for name in ("gateway", "brain"):
        recreate = f"docker compose --profile {name} up -d --force-recreate {name}"
        assert given.index(start) < given.index(recreate)
    # The bot gets no key.
    assert not any(line.endswith("--force-recreate telegram") for line in given)
    assert "docker compose --profile tracing up -d --force-recreate phoenix" in given

    signing_in = subsection(part, "Signing in the first time")
    assert "`http://127.0.0.1:6006`" in signing_in
    assert "`admin@localhost`" in signing_in
    password = "`PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD` in `.env`"
    assert f"first password is the value of {password}" in signing_in
    # TRC-AC21
    assert "asks for a new password" in signing_in
    assert "value in `.env` no longer applies" in signing_in
    # TRC-AC23
    kept = subsection(part, "How long traces are kept")
    assert "Once a week" in kept
    assert "37 days" in kept
    opening = subsection(part, "Opening a trace")
    assert "open `homespeaker`" in opening
    assert "`homespeaker-evaluation`" in opening
    assert "Click a trace" in opening

    for fact in (
        "`docker version`",
        "28.0.0",
        "Sunday",
        "00:00 UTC",
        "37 days",
        "2 GiB",
        "`PHOENIX_SECRET`",
        "`PHOENIX_API_KEY`",
        "`manage.sh reset`",
        "`manage.sh update`",
        "new password",
        "not made up",
        "store is new",
        "no backup",
        "users and passwords",
        "signs everyone out",
        "too short",
    ):
        assert fact in part, fact


# TRC-AC24, TRC-AC25, TRC-AC26, AC 12
def test_the_guide_says_what_a_reset_leaves_of_the_trace_store() -> None:
    after = subsection(traces_part(), "After a reset")

    for fact in (
        "does not stop a running",
        "keeps the volume with its traces",
        "keeps its password",
        "does not open it",
        "Delete all traces",
        "only once",
    ):
        assert fact in after, fact
    assert commands(after) == [
        "./scripts/setup.sh env",
        "./scripts/setup.sh volumes",
        "docker compose --profile tracing up -d --force-recreate phoenix",
    ]


# TRC-AC20, AC 9
def test_the_guide_adds_one_serve_entry_and_removes_only_it() -> None:
    part = traces_part()
    given = commands(part)
    serve = [line for line in given if "tailscale serve" in line]

    added = "sudo tailscale serve --bg --https=8446 http://127.0.0.1:6006"
    removed = "sudo tailscale serve --https=8446 off"
    inside = "docker exec homelab-tailscale "
    assert set(serve) == {
        "tailscale serve status",
        inside + "tailscale serve status",
        added,
        removed,
        inside + added.removeprefix("sudo "),
        inside + removed.removeprefix("sudo "),
    }
    assert given.index("tailscale serve status") < given.index(added)
    assert not any("funnel" in line or "serve reset" in line for line in given)
    assert "https://<pi-name>.<tailnet-name>.ts.net:8446" in part


# AC 7, and AC 13 as part of the tree that `make check` passes on
def test_no_tracked_file_outside_the_records_names_langfuse() -> None:
    git = shutil.which("git")
    assert git is not None
    tracked = subprocess.run(
        [git, "ls-files", "-z"], cwd=REPO_ROOT, check=True, capture_output=True, text=True
    ).stdout.split("\0")
    records = ("docs/adr/", "docs/research/", "docs/tasks/", "docs/plans/", "tests/")

    naming = [
        name
        for name in tracked
        if not name.startswith(records)
        and (REPO_ROOT / name).is_file()
        and b"langfuse" in (REPO_ROOT / name).read_bytes().lower()
    ]

    assert naming == []
