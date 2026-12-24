"""The git command that runs the commit hook, and the two options the check needs.

git gives a hook no sign of `--amend` or `--cleanup`, so they are read from the
arguments of the nearest `git` among the parent processes. The arguments come from
the system as a list: `ps` would join them with spaces, and then the words of a
`-m` message could not be told from options.

Linux shows each process under `/proc`, so nothing else is needed there: a slim
container may have no `ps`. macOS has no `/proc` and is asked through `ps` and `sysctl`.
"""

import ctypes
import os
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from .changes import CannotRunError, git_value

# git's options before the subcommand that take the next word as their value.
_WITH_VALUE = frozenset({"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"})
# Options of `git commit` and `git merge` that take the next word as their value.
_LONG_WITH_VALUE = (
    "--message",
    "--file",
    "--author",
    "--date",
    "--template",
    "--trailer",
    "--reuse-message",
    "--reedit-message",
    "--fixup",
    "--squash",
    "--pathspec-from-file",
)
# The same as single letters, which may be written together: `-am "a message"`.
_SHORT_WITH_VALUE = frozenset("mFCct")
# Letters whose value, if any, is the rest of their own word.
_SHORT_WITH_JOINED_VALUE = frozenset("Su")
# macOS's names for "the arguments of a process", for its `sysctl` call.
_CTL_KERN = 1
_KERN_PROCARGS2 = 49
# Where Linux shows its processes.
PROC = Path("/proc")

_UNREADABLE = "the arguments of the committing command cannot be read"


@dataclass(frozen=True)
class Options:
    amend: bool = False
    cleanup: str | None = None


def _ps(pid: int, *fields: str) -> str:
    ps = shutil.which("ps")
    if ps is None:
        msg = "ps is not installed, so the committing command cannot be read"
        raise CannotRunError(msg)
    wanted = [word for field in fields for word in ("-o", f"{field}=")]
    # S603: no shell runs, and the output is captured and never passed on.
    result = subprocess.run(  # noqa: S603
        [ps, "-ww", *wanted, "-p", str(pid)], capture_output=True, check=False
    )
    if result.returncode != 0:
        msg = "ps failed, so the committing command cannot be read"
        raise CannotRunError(msg)
    return result.stdout.decode(errors="replace").strip()


def _arguments_on_macos(pid: int) -> list[bytes]:
    """Ask the macOS kernel, which has no `/proc`."""
    libc = ctypes.CDLL(None)
    name = (ctypes.c_int * 3)(_CTL_KERN, _KERN_PROCARGS2, pid)
    size = ctypes.c_size_t(0)
    # The first call says how much room the answer needs, the second gives it.
    if libc.sysctl(name, len(name), None, ctypes.byref(size), None, 0) != 0:
        raise CannotRunError(_UNREADABLE)
    buffer = ctypes.create_string_buffer(size.value)
    if libc.sysctl(name, len(name), buffer, ctypes.byref(size), None, 0) != 0:
        raise CannotRunError(_UNREADABLE)
    data = buffer.raw[: size.value]
    # The number of arguments, the program's path, NUL bytes, the arguments, then
    # the environment. Each text ends with a NUL byte.
    count = int.from_bytes(data[: ctypes.sizeof(ctypes.c_int)], sys.byteorder)
    _, _, rest = data[ctypes.sizeof(ctypes.c_int) :].partition(b"\0")
    return rest.lstrip(b"\0").split(b"\0")[:count]


def _read_proc(pid: int, name: str) -> bytes:
    try:
        return (PROC / str(pid) / name).read_bytes()
    except OSError:
        raise CannotRunError(_UNREADABLE) from None


def _arguments(pid: int) -> list[str]:
    """The arguments of a process, each as it was given."""
    if sys.platform == "darwin":
        words = _arguments_on_macos(pid)
    else:
        words = _read_proc(pid, "cmdline").removesuffix(b"\0").split(b"\0")
    return [word.decode(errors="replace") for word in words]


def _parent_and_program(pid: int) -> tuple[int, str]:
    """The id of a process's parent, and the name of the process's own program."""
    if sys.platform == "darwin":
        parent, _, path = _ps(pid, "ppid", "comm").partition(" ")
        program = Path(path.strip()).name
    else:
        # One `Key:<tab>value` on each line.
        lines = _read_proc(pid, "status").decode(errors="replace").splitlines()
        fields = dict(line.partition(":")[::2] for line in lines)
        parent, program = fields["PPid"], fields["Name"].strip()
    return int(parent), program


def _git_words() -> list[str]:
    """The words after `git` in the nearest parent that is git, or none."""
    pid = os.getppid()
    while pid > 1:
        parent, program = _parent_and_program(pid)
        if program == "git":
            return _arguments(pid)[1:]
        pid = parent
    return []


def _subcommand(words: list[str]) -> str | None:
    skip = False
    for word in words:
        if skip:
            skip = False
        elif word in _WITH_VALUE:
            skip = True
        elif not word.startswith("-"):
            return word
    return None


def _expanded(words: list[str]) -> list[str]:
    """The words, with what a git alias among them stands for put first."""
    name = _subcommand(words)
    seen: set[str] = set()
    extra: list[str] = []
    while name is not None and name not in seen:
        seen.add(name)
        value = git_value("config", "--get", f"alias.{name}")
        if value is None:
            break
        expansion = shlex.split(value)  # git reads quotes in an alias as a shell does
        extra = [*expansion, *extra]
        name = _subcommand(expansion)
    return [*extra, *words]


def _takes_next_word(word: str) -> bool:
    """Whether the word after this option is its value and no option."""
    if word.startswith("--"):
        # git takes a shortened name too. With `=`, the value is in the word itself.
        return len(word) > len("--") and any(o.startswith(word) for o in _LONG_WITH_VALUE)
    if not word.startswith("-"):
        return False
    for position, letter in enumerate(word[1:], start=1):
        if letter in _SHORT_WITH_JOINED_VALUE:
            return False
        if letter in _SHORT_WITH_VALUE:
            return position == len(word) - 1  # else the value is the rest of the word
    return False


def options_of(words: list[str]) -> Options:
    """`--amend` and `--cleanup`, a unique abbreviation included, up to `--`."""
    amend = False
    cleanup = None
    remaining = iter(words)
    for word in remaining:
        if word == "--":
            break
        name, equals, value = word.partition("=")
        # Four characters are the shortest form of either that git takes as unique.
        long_enough = len(name) >= len("--am")
        if long_enough and "--amend".startswith(name) and not equals:
            amend = True
        elif long_enough and "--cleanup".startswith(name):
            cleanup = value if equals else next(remaining, None)
        elif _takes_next_word(word):
            next(remaining, None)  # a message or a file's name, whatever it looks like
    return Options(amend, cleanup)


def committing_options() -> Options:
    """The options of the command that runs the hook. Run by hand, there are none."""
    return options_of(_expanded(_git_words()))
