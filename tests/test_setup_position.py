"""`./scripts/setup.sh position`: the home's position, stored in `.env`.

Each test runs the real script in a temporary folder. `tmp_path` holds the
folder of `.env` (`stack`), the temporary folder of the run (`tmp`), stand-in
programs (`bin`) and the log of their calls.
"""

from __future__ import annotations

import os
import pty
import select
import shlex
import shutil
import signal
import stat
import subprocess
import termios
import time
from collections.abc import Iterator, Sequence
from pathlib import Path

import pytest

from homespeaker.cli import main
from homespeaker.settings import MASK
from tests.conftest import REPO_ROOT

SETUP = REPO_ROOT / "scripts" / "setup.sh"
BASH = shutil.which("bash", path=os.defpath) or "/bin/bash"
PROMPT = b"latitude, longitude: "
TIMEOUT = 20

POSITION = b"52.5163,13.3777"
ENTRY = b"SPEAKER_HOME_POSITION=" + POSITION
OLD = b"SPEAKER_HOME_POSITION=52.52,13.41\n"
# A part of each number of the new and of the older position.
NUMBERS = (b"52.5", b"13.3", b"13.41")


def stand_in(tmp_path: Path, name: str, script: str) -> None:
    """Put a program of this name in front of the real one on the script's `PATH`."""
    program = tmp_path / "bin" / name
    program.parent.mkdir(exist_ok=True)
    program.write_text(f"#!/bin/sh\n{script}\n", encoding="utf-8")
    program.chmod(0o755)


def logging_line(tmp_path: Path, name: str) -> str:
    """The shell line that adds a call of `name` and its arguments to the log."""
    return f'echo "{name} $*" >> {shlex.quote(str(tmp_path / "calls.log"))}'


def calls(tmp_path: Path) -> str:
    log = tmp_path / "calls.log"
    return log.read_text(encoding="utf-8") if log.exists() else ""


def prepare(tmp_path: Path, env_file: bytes | None = OLD) -> Path:
    """Make the folders, `.env` and the stand-ins for `docker` and `systemctl`."""
    stack = tmp_path / "stack"
    stack.mkdir(exist_ok=True)
    (tmp_path / "tmp").mkdir(exist_ok=True)
    for name in ("docker", "systemctl"):
        stand_in(tmp_path, name, logging_line(tmp_path, name))
    if env_file is not None:
        (stack / ".env").write_bytes(env_file)
    return stack


def environment(tmp_path: Path, path: str | None = None) -> dict[str, str]:
    return {
        "HOME": str(tmp_path),
        "TMPDIR": str(tmp_path / "tmp"),
        "PATH": path or f"{tmp_path / 'bin'}{os.pathsep}{os.defpath}",
    }


def run(
    tmp_path: Path,
    answer: bytes | None,
    *args: str,
    command: Sequence[str] | None = None,
    path: str | None = None,
) -> tuple[int, bytes]:
    """Run the command with `answer` on a pipe (`None`: no input at all).

    Returns the exit status and everything it printed.
    """
    command = command or [BASH, str(SETUP), "position", *args]
    try:
        result = subprocess.run(
            command,
            cwd=tmp_path / "stack",
            env=environment(tmp_path, path),
            input=answer,
            stdin=subprocess.DEVNULL if answer is None else None,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
            timeout=TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        pytest.fail(f"the command did not end within {TIMEOUT} seconds")
    return result.returncode, result.stdout


# Leads the session of a `Terminal`: it runs the command and then prints the
# terminal's settings, because on macOS they cannot be read once the session has
# ended. It traps the signals to outlive them; the command starts with their
# defaults.
STATE = b"terminal state:"
LEADER = (
    f'trap : INT TERM HUP; "$@"; status=$?; echo "{STATE.decode()}"; /bin/stty -a; exit $status'
)


class Terminal:
    """The command at a terminal of its own, in a session of its own.

    A signal to its process group does not reach pytest.
    """

    def __init__(self, tmp_path: Path, *bash_options: str, path: str | None = None) -> None:
        self.master, self.slave = pty.openpty()
        self.output = b""
        self.process = subprocess.Popen(
            ["/bin/sh", "-c", LEADER, "sh", BASH, *bash_options, str(SETUP), "position"],
            cwd=tmp_path / "stack",
            env=environment(tmp_path, path),
            stdin=self.slave,
            stdout=self.slave,
            stderr=self.slave,
            start_new_session=True,
        )

    def _collect(self) -> bool:
        """Take what the terminal has to say now; say whether there was anything."""
        if not select.select([self.master], [], [], 0.05)[0]:
            return False
        try:
            data = os.read(self.master, 4096)
        except OSError:  # Linux says this, not end of file, when the other end closed.
            return False
        self.output += data
        return bool(data)

    def wait_for_prompt(self) -> None:
        deadline = time.monotonic() + TIMEOUT
        while PROMPT not in self.output:
            if not self._collect() and self.process.poll() is not None:
                pytest.fail(f"the command ended without a prompt: {self.output!r}")
            if time.monotonic() > deadline:
                pytest.fail(f"no prompt within {TIMEOUT} seconds: {self.output!r}")

    def type(self, keys: bytes) -> None:
        os.write(self.master, keys)

    def end(self) -> int:
        """Wait for the command to end and return its status."""
        deadline = time.monotonic() + TIMEOUT
        while self._collect() or self.process.poll() is None:
            if time.monotonic() > deadline:
                pytest.fail(f"the command did not end within {TIMEOUT} seconds: {self.output!r}")
        return self.process.returncode

    def echoes(self) -> bool:
        """Whether the terminal shows what is typed, now or as the command left it."""
        if self.process.poll() is None:
            return bool(termios.tcgetattr(self.slave)[3] & termios.ECHO)
        _, found, settings = self.output.rpartition(STATE)
        assert found, self.output
        return b"echo" in settings.split()

    def close(self) -> None:
        if self.process.poll() is None:
            os.killpg(self.process.pid, signal.SIGKILL)
            self.process.wait(timeout=TIMEOUT)
        os.close(self.master)
        os.close(self.slave)


@pytest.fixture
def terminals() -> Iterator[list[Terminal]]:
    """Terminals to close after the test."""
    opened: list[Terminal] = []
    yield opened
    for terminal in opened:
        terminal.close()


@pytest.fixture
def handled_signals() -> Iterator[None]:
    """Handle the signals here, so that a child process starts with their defaults.

    A signal that this process ignores (as under `nohup`) would be ignored by the
    child too.
    """
    signals = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
    before = [signal.signal(number, lambda *_: None) for number in signals]
    yield
    for number, handler in zip(signals, before, strict=True):
        signal.signal(number, handler)


def files(tmp_path: Path) -> list[str]:
    """The files that are left, apart from the stand-ins and their log."""
    return sorted(
        str(path.relative_to(tmp_path))
        for path in tmp_path.rglob("*")
        if (path.is_file() or path.is_symlink())
        and path.name != "calls.log"
        and path.relative_to(tmp_path).parts[0] != "bin"
    )


# ------------------------------------------------- asking and storing (AC 4)


# POS-AC1, AC 4
def test_the_command_asks_before_anything_is_typed(
    tmp_path: Path, terminals: list[Terminal]
) -> None:
    stack = prepare(tmp_path)
    terminal = Terminal(tmp_path)
    terminals.append(terminal)

    terminal.wait_for_prompt()
    terminal.type(POSITION + b"\n")

    assert terminal.end() == 0
    assert (stack / ".env").read_bytes() == ENTRY + b"\n"


@pytest.mark.parametrize(
    "keys",
    [POSITION + b"\x04\x04", POSITION + b"\n1.0,2.0\n"],
    ids=["no line end", "second line"],
)
# POS-AC2, AC 4. At a terminal, Ctrl-D twice ends a line that has no line end.
def test_the_first_line_typed_is_the_answer(
    tmp_path: Path, terminals: list[Terminal], keys: bytes
) -> None:
    stack = prepare(tmp_path)
    terminal = Terminal(tmp_path)
    terminals.append(terminal)

    terminal.wait_for_prompt()
    terminal.type(keys)

    assert terminal.end() == 0
    assert (stack / ".env").read_bytes() == ENTRY + b"\n"


@pytest.mark.parametrize(
    "answer",
    [POSITION + b"\n", POSITION, POSITION + b"\n1.0,2.0\n"],
    ids=["line end", "no line end", "second line"],
)
# POS-AC2, AC 4
def test_the_first_line_of_a_pipe_is_the_answer(tmp_path: Path, answer: bytes) -> None:
    stack = prepare(tmp_path)

    status, _ = run(tmp_path, answer)

    assert status == 0
    assert (stack / ".env").read_bytes() == ENTRY + b"\n"


@pytest.mark.parametrize(
    ("answer", "stored"),
    [
        ("52.5163,13.3777", "52.5163,13.3777"),
        ("52.5163, 13.3777", "52.5163,13.3777"),
        ("  +52.5163 , 13.37770  ", "+52.5163,13.37770"),
    ],
)
# POS-AC3, AC 4
def test_a_position_is_stored_without_spaces_and_counts_as_set(
    clean_env: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    answer: str,
    stored: str,
) -> None:
    stack = prepare(clean_env, b"")

    status, _ = run(clean_env, f"{answer}\n".encode())

    assert status == 0
    assert (stack / ".env").read_bytes() == f"SPEAKER_HOME_POSITION={stored}\n".encode()
    monkeypatch.chdir(stack)
    assert main(["config"]) == 0
    assert f"SPEAKER_HOME_POSITION={MASK}" in capsys.readouterr().out.splitlines()


# ------------------------------------------------------------- refusals (AC 5)


@pytest.mark.parametrize(
    "answer",
    [
        b"\n",
        None,
        b"52.5163 13.3777\n",
        b"52.,13.3777\n",
        b".5,13.3777\n",
        b"52.5163,\t13.3777\n",
        b"52.5163,13.3777\r\n",
        b"90.0001,13.3777\n",
        b"-90.0001,13.3777\n",
        b"52.5163,180.0001\n",
        b"52.5163,-180.0001\n",
        b"91,13.3777\n",
        b"52.5163,1000\n",
    ],
)
# POS-AC4, POS-AC5, AC 5
def test_anything_else_is_refused_and_changes_nothing(tmp_path: Path, answer: bytes | None) -> None:
    env_file = b"A=1\n" + OLD
    stack = prepare(tmp_path, env_file)

    status, output = run(tmp_path, answer)

    assert status != 0
    assert b"with a comma between them" in output
    for number in (b"13.3777", b"180.0001", b"1000"):
        assert number not in output
    assert (stack / ".env").read_bytes() == env_file
    assert files(tmp_path) == ["stack/.env"]


@pytest.mark.parametrize("answer", ["90,-180", "-90.000,180.0", "0090,-000180.0"])
# POS-AC4, AC 5. The limits themselves are positions.
def test_the_limits_are_taken(tmp_path: Path, answer: str) -> None:
    stack = prepare(tmp_path, b"")

    status, _ = run(tmp_path, f"{answer}\n".encode())

    assert status == 0
    assert (stack / ".env").read_bytes() == f"SPEAKER_HOME_POSITION={answer}\n".encode()


# -------------------------------------------------- what `.env` holds (AC 6)


NEW = ENTRY + b"\n"


@pytest.mark.parametrize(
    ("before", "after"),
    [
        pytest.param(
            b"A='a\\\\b %s'\n"
            b'export SPEAKER_HOME_POSITION = "52.52,13.41"\n'
            b"B=2\n"
            b"  'SPEAKER_HOME_POSITION': 52.52,13.41\n"
            b"C=3\n",
            b"A='a\\\\b %s'\nB=2\n" + NEW + b"C=3\n",
            id="two forms become one in the place of the last",
        ),
        pytest.param(
            b"SPEAKER_HOME_POSITION\nspeaker_home_position=52.52,13.41 # old\nX=1\n",
            NEW + b"X=1\n",
            id="name alone and other letter case",
        ),
        pytest.param(
            b"SPEAKER_HOME_POSITION='52.52,\n13.41' # old\nX=1\n",
            NEW + b"X=1\n",
            id="quoted value over lines",
        ),
        pytest.param(
            b"# SPEAKER_HOME_POSITION=52.52,13.41\n"
            b'NOTE="say \\"\nSPEAKER_HOME_POSITION=52.52,13.41\n"\n',
            b"# SPEAKER_HOME_POSITION=52.52,13.41\n"
            b'NOTE="say \\"\nSPEAKER_HOME_POSITION=52.52,13.41\n"\n' + NEW,
            id="a comment and another name's value stay",
        ),
        pytest.param(
            b'SPEAKER_HOME_POSITION="52.52,13.41\nX=1\n',
            NEW + b"X=1\n",
            id="a quote that never closes",
        ),
        # A quote with more text after it closes nothing for the reader of the settings.
        pytest.param(
            b'SPEAKER_HOME_POSITION="52.52,13.41\nANTHROPIC_API_KEY=fake\nNOTE="x"\n',
            NEW + b'ANTHROPIC_API_KEY=fake\nNOTE="x"\n',
            id="a mistyped quote and a later quoted value",
        ),
        pytest.param(
            b"SPEAKER_HOME_POSITION='52.52,13.41\n# The bot's token\nX=1\n",
            NEW + b"# The bot's token\nX=1\n",
            id="a mistyped quote and a later apostrophe",
        ),
        pytest.param(
            b'NOTE="x\nSPEAKER_HOME_POSITION="52.52,13.41"\n',
            b'NOTE="x\n' + NEW,
            id="another name's mistyped quote hides no entry",
        ),
        # An escaped backslash does not escape the quote after it, so the value closes there.
        pytest.param(
            b"A='x\\\\'\n" + OLD + b"# the owners'\n",
            b"A='x\\\\'\n" + NEW + b"# the owners'\n",
            id="an escaped backslash before the closing quote",
        ),
        pytest.param(
            b"A='x\\\\\\\\'\n" + OLD + b"# the owners'\n",
            b"A='x\\\\\\\\'\n" + NEW + b"# the owners'\n",
            id="two escaped backslashes before the closing quote",
        ),
        pytest.param(b"X=1", b"X=1\n" + NEW, id="no entry and no final line end"),
        pytest.param(
            b"X=1\r\nSPEAKER_HOME_POSITION=52.52,13.41\r\nY=2\r\n",
            b"X=1\r\n" + ENTRY + b"\r\nY=2\r\n",
            id="CR LF",
        ),
        pytest.param(
            b"\xef\xbb\xbfSPEAKER_HOME_POSITION=52.52,13.41\nX=1\n",
            b"\xef\xbb\xbf" + NEW + b"X=1\n",
            id="byte order mark",
        ),
        pytest.param(
            b"X=1\nSPEAKER_HOME_POSITION=52.52,13.41",
            b"X=1\n" + ENTRY,
            id="entry without a line end",
        ),
    ],
)
# POS-AC8, POS-AC9, AC 6
def test_only_the_entries_change_and_one_is_left(
    tmp_path: Path, before: bytes, after: bytes
) -> None:
    stack = prepare(tmp_path, before)

    status, _ = run(tmp_path, POSITION + b"\n")

    assert status == 0
    assert (stack / ".env").read_bytes() == after


# POS-AC9, AC 6
def test_a_file_with_a_nul_byte_is_refused(tmp_path: Path) -> None:
    env_file = b"X=\x00\n" + OLD
    stack = prepare(tmp_path, env_file)

    status, _ = run(tmp_path, POSITION + b"\n")

    assert status != 0
    assert (stack / ".env").read_bytes() == env_file
    assert files(tmp_path) == ["stack/.env"]


@pytest.mark.parametrize("mode", [0o644, 0o600, 0o400])
# POS-AC10, AC 6
def test_the_file_keeps_its_mode(tmp_path: Path, mode: int) -> None:
    stack = prepare(tmp_path)
    (stack / ".env").chmod(mode)

    status, _ = run(tmp_path, POSITION + b"\n")

    assert status == 0
    assert stat.S_IMODE((stack / ".env").stat().st_mode) == mode
    assert (stack / ".env").read_bytes() == NEW


def link_env_file(tmp_path: Path, env_file: bytes | None) -> Path:
    """Make `.env` a relative link to a file in another folder; return that file."""
    stack = prepare(tmp_path, None)
    target = tmp_path / "elsewhere" / "env"
    target.parent.mkdir()
    if env_file is not None:
        target.write_bytes(env_file)
    (stack / ".env").symlink_to("../elsewhere/env")
    return target


# POS-AC11, AC 6
def test_a_link_stays_a_link(tmp_path: Path) -> None:
    target = link_env_file(tmp_path, OLD)

    status, _ = run(tmp_path, POSITION + b"\n")

    assert status == 0
    assert (tmp_path / "stack" / ".env").readlink() == Path("../elsewhere/env")
    assert target.read_bytes() == NEW
    assert files(tmp_path) == ["elsewhere/env", "stack/.env"]


# POS-AC11, AC 6
def test_a_link_to_nothing_is_refused(tmp_path: Path) -> None:
    target = link_env_file(tmp_path, None)

    status, _ = run(tmp_path, POSITION + b"\n")

    assert status != 0
    assert (tmp_path / "stack" / ".env").is_symlink()
    assert not target.exists()


# -------------------------------------------- ended runs, failed writes (AC 6)


@pytest.mark.parametrize("number", [signal.SIGINT, signal.SIGTERM, signal.SIGHUP])
# POS-AC12, POS-AC13, AC 6
def test_a_signal_at_the_prompt_changes_nothing(
    tmp_path: Path,
    terminals: list[Terminal],
    handled_signals: None,
    number: signal.Signals,
) -> None:
    stack = prepare(tmp_path)
    terminal = Terminal(tmp_path)
    terminals.append(terminal)
    terminal.wait_for_prompt()

    os.killpg(terminal.process.pid, number)

    assert terminal.end() != 0
    assert (stack / ".env").read_bytes() == OLD
    assert files(tmp_path) == ["stack/.env"]
    assert terminal.echoes()


@pytest.mark.parametrize(
    ("program", "script", "left"),
    [
        ("cp", '{real} "$@"\nkill -TERM $PPID', OLD),
        ("mv", "kill -TERM $PPID", OLD),
        ("mv", '{real} "$@"\nkill -TERM $PPID', NEW),
    ],
    ids=["after the copy", "before the rename", "after the rename"],
)
# POS-AC12, POS-AC13, AC 6. The stand-in ends the script while it writes.
def test_a_signal_while_writing_leaves_the_file_whole(
    tmp_path: Path,
    terminals: list[Terminal],
    handled_signals: None,
    program: str,
    script: str,
    left: bytes,
) -> None:
    stack = prepare(tmp_path)
    stand_in(tmp_path, program, script.format(real=shutil.which(program, path=os.defpath)))
    terminal = Terminal(tmp_path)
    terminals.append(terminal)
    terminal.wait_for_prompt()

    terminal.type(POSITION + b"\n")

    assert terminal.end() != 0
    assert (stack / ".env").read_bytes() == left
    assert files(tmp_path) == ["stack/.env"]
    assert terminal.echoes()


# POS-AC12, POS-AC13, AC 6. No file may grow, as on a full disk.
def test_content_that_cannot_be_written_changes_nothing(tmp_path: Path) -> None:
    target = link_env_file(tmp_path, OLD)
    limited = 'trap "" XFSZ; ulimit -f 0; exec bash "$0" position'

    status, output = run(tmp_path, POSITION + b"\n", command=[BASH, "-c", limited, str(SETUP)])

    assert status != 0
    assert target.read_bytes() == OLD
    assert files(tmp_path) == ["elsewhere/env", "stack/.env"]
    assert not any(number in output for number in NUMBERS)


# POS-AC12, POS-AC13, AC 6
def test_a_failed_rename_changes_nothing(tmp_path: Path, terminals: list[Terminal]) -> None:
    stack = prepare(tmp_path)
    stand_in(tmp_path, "mv", "exit 1")
    terminal = Terminal(tmp_path)
    terminals.append(terminal)
    terminal.wait_for_prompt()

    terminal.type(POSITION + b"\n")

    assert terminal.end() != 0
    assert (stack / ".env").read_bytes() == OLD
    assert files(tmp_path) == ["stack/.env"]
    assert terminal.echoes()


# POS-AC12, AC 6
def test_an_unreadable_file_is_left_alone(tmp_path: Path) -> None:
    stack = prepare(tmp_path)
    (stack / ".env").chmod(0o000)

    status, _ = run(tmp_path, POSITION + b"\n")

    (stack / ".env").chmod(0o600)
    assert status != 0
    assert (stack / ".env").read_bytes() == OLD
    assert files(tmp_path) == ["stack/.env"]


# ----------------------------------------------- what is shown and run (AC 7)


@pytest.mark.parametrize("options", [(), ("-x",)], ids=["plain", "traced"])
# POS-AC6, AC 7
def test_no_position_is_shown(
    tmp_path: Path, terminals: list[Terminal], options: tuple[str, ...]
) -> None:
    stack = prepare(tmp_path)
    terminal = Terminal(tmp_path, *options)
    terminals.append(terminal)
    terminal.wait_for_prompt()
    assert not terminal.echoes()

    terminal.type(POSITION + b"\n")

    assert terminal.end() == 0
    assert (stack / ".env").read_bytes() == NEW
    assert not any(number in terminal.output for number in NUMBERS)
    assert terminal.echoes()


# POS-AC7, POS-AC15, AC 7
def test_no_program_gets_a_position_and_docker_is_not_needed(
    tmp_path: Path, terminals: list[Terminal]
) -> None:
    target = link_env_file(tmp_path, OLD)
    # `PATH` holds only these: a program without a wrapper here is not found, and
    # there is no `docker` and no `systemctl` at all.
    (tmp_path / "bin" / "docker").unlink()
    (tmp_path / "bin" / "systemctl").unlink()
    names = "bash dirname stty readlink tr cmp mktemp cp chmod mv rm cat sed grep tail"
    for name in names.split():
        real = shutil.which(name, path=os.defpath)
        assert real is not None
        stand_in(tmp_path, name, f'{logging_line(tmp_path, name)}\nexec {real} "$@"')
    terminal = Terminal(tmp_path, path=str(tmp_path / "bin"))
    terminals.append(terminal)
    terminal.wait_for_prompt()

    terminal.type(POSITION + b"\n")

    assert terminal.end() == 0, terminal.output
    assert target.read_bytes() == NEW
    logged = calls(tmp_path).encode()
    assert b"mv " in logged
    assert not any(number in logged for number in NUMBERS)


# POS-AC14, POS-AC15, AC 7
def test_it_says_how_to_put_the_position_to_use(tmp_path: Path) -> None:
    stack = prepare(tmp_path)

    status, output = run(tmp_path, POSITION + b"\n", "52.52,0", "extra")

    assert status == 0
    assert (stack / ".env").read_bytes() == NEW
    assert b"stored" in output
    # One command for each service that gives the weather, so that the database
    # and Tailscale are not recreated for one changed value.
    lines = [line.strip() for line in output.decode().splitlines()]
    for service in ("gateway", "telegram", "brain"):
        assert f"docker compose --profile {service} up -d --force-recreate {service}" in lines
    assert b"setup.sh services" not in output
    assert not any(number in output for number in NUMBERS)
    assert calls(tmp_path) == ""


# ------------------------------------------- the rest of `setup.sh` (AC 4)


# POS-AC16, AC 4
def test_without_an_env_file_it_says_how_to_make_one(tmp_path: Path) -> None:
    stack = prepare(tmp_path, None)

    status, output = run(tmp_path, POSITION + b"\n")

    assert status != 0
    assert b"./scripts/setup.sh env" in output
    assert not (stack / ".env").exists()


# POS-AC17, AC 4
def test_the_help_lists_the_command(tmp_path: Path) -> None:
    prepare(tmp_path, None)

    status, output = run(tmp_path, None, command=[BASH, str(SETUP), "help"])

    assert status == 0
    lines = [line.split() for line in output.decode().splitlines()]
    listed = [" ".join(words[2:]) for words in lines if words[:1] == ["position"]]
    assert listed == ["Store the home's position in .env"]


# No criterion: the new command leaves the setup without a command as it was.
def test_setup_without_a_command_still_sets_the_stack_up(tmp_path: Path) -> None:
    stack = prepare(tmp_path, None)
    for name in (".env.example", "docker-compose.yml"):
        shutil.copy(REPO_ROOT / name, stack / name)
    # `jq` is there, so that nothing installs it. Tailscale answers as connected,
    # so that the test never asks the machine's own.
    for name, script in (("jq", "exit 0"), ("tailscale", "exit 0"), ("sudo", "exit 1")):
        stand_in(tmp_path, name, f"{logging_line(tmp_path, name)}\n{script}")

    status, output = run(tmp_path, None, command=[BASH, str(SETUP)])

    assert status == 0, output
    env_file = (stack / ".env").read_bytes()
    assert b"COMPOSE_PROJECT_NAME=homelab" in env_file
    made = calls(tmp_path).splitlines()
    for call in (
        "docker volume create homelab_postgres_data",
        "docker volume create homelab_prometheus_data",
        "docker volume create homelab_grafana_data",
        "docker compose up -d --force-recreate postgres",
        "docker compose --profile monitoring up -d --force-recreate",
    ):
        assert call in made

    # Again over that `.env`, now with an optional service enabled in it.
    enabled = env_file.replace(b"\nENABLE_TELEGRAM=false", b"\nENABLE_TELEGRAM=true")
    assert enabled != env_file
    (stack / ".env").write_bytes(enabled)
    (tmp_path / "calls.log").unlink()

    status, output = run(tmp_path, None, command=[BASH, str(SETUP)])

    assert status == 0, output
    assert (stack / ".env").read_bytes() == enabled
    made = calls(tmp_path).splitlines()
    for call in (
        "docker compose up -d --force-recreate postgres",
        "docker compose up -d --force-recreate telegram",
        "docker compose --profile monitoring up -d --force-recreate",
    ):
        assert call in made
