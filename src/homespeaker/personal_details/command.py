"""The git command that runs the commit hook, and the two options the check needs.

git gives a hook no sign of `--amend` or `--cleanup`, so they are read from the
arguments of the nearest `git` among the parent processes.
"""

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .changes import CannotRunError, git_value

# git's options before the subcommand that take the next word as their value.
_WITH_VALUE = frozenset({"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"})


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


def _git_words() -> list[str]:
    """The words after `git` in the nearest parent that is git, or none."""
    pid = os.getppid()
    while pid > 1:
        parent, _, program = _ps(pid, "ppid", "comm").partition(" ")
        if Path(program.strip()).name == "git":
            return _ps(pid, "command").split()[1:]
        pid = int(parent)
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
        expansion = value.split()
        extra = [*expansion, *extra]
        name = _subcommand(expansion)
    return [*extra, *words]


def options_of(words: list[str]) -> Options:
    """`--amend` and `--cleanup`, a unique abbreviation included, up to `--`."""
    amend = False
    cleanup = None
    for index, word in enumerate(words):
        if word == "--":
            break
        name, equals, value = word.partition("=")
        # Four characters are the shortest form of either that git takes as unique.
        if len(name) < len("--am"):
            continue
        if "--amend".startswith(name) and not equals:
            amend = True
        elif "--cleanup".startswith(name):
            following = words[index + 1] if index + 1 < len(words) else None
            cleanup = value if equals else following
    return Options(amend, cleanup)


def committing_options() -> Options:
    """The options of the command that runs the hook. Run by hand, there are none."""
    return options_of(_expanded(_git_words()))
