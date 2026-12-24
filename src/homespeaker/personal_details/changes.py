"""What git says the commit being made adds: lines, names, message and addresses.

Only git's plumbing commands are read, so the user's diff settings change nothing.
git's output is captured and never passed on: it may hold what the check looks for.
"""

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Literal


class CannotRunError(Exception):
    """The check could not run. The message is safe to print."""


def _run(*arguments: str) -> subprocess.CompletedProcess[bytes]:
    git = shutil.which("git")
    if git is None:
        msg = "git is not installed"
        raise CannotRunError(msg)
    # S603: no shell runs, and the output is captured and never passed on.
    return subprocess.run([git, *arguments], input=b"", capture_output=True, check=False)  # noqa: S603


def _git(*arguments: str) -> bytes:
    result = _run(*arguments)
    if result.returncode != 0:
        msg = f"git {arguments[0]} failed, so the check for personal details could not run"
        raise CannotRunError(msg)
    return result.stdout


def git_value(*arguments: str) -> str | None:
    """What a git command prints, or `None` when it has nothing to say (a non-zero exit)."""
    result = _run(*arguments)
    if result.returncode != 0:
        return None
    return result.stdout.decode(errors="replace").strip()


@dataclass(frozen=True)
class FileChange:
    """What a commit adds to one file."""

    path: str
    named: bool  # the commit adds this name
    lines: dict[int, str]  # the added lines, by their number in the new file


_HUNK = re.compile(rb"@@ -\S+ \+(\d+)")


def _added_lines(part: list[bytes]) -> dict[int, str]:
    """The added lines in the patch of one file."""
    added: dict[int, str] = {}
    number: int | None = None  # no hunk yet: `+++` is a header, not an added line
    for line in part:
        if hunk := _HUNK.match(line):
            number = int(hunk[1])
        elif number is not None and line.startswith(b"+"):
            added[number] = line[1:].decode(errors="replace")
            number += 1
    return added


def _parse(output: bytes) -> dict[str, FileChange]:
    """Read `--raw --patch -z`: NUL-ended entries, an empty field, then the patch."""
    entries: list[tuple[str, str]] = []  # the status letter and the new path
    position = 0

    def field() -> bytes:
        nonlocal position
        end = output.index(b"\0", position)
        value = output[position:end]
        position = end + 1
        return value

    while output.startswith(b":", position):
        status = field().split()[-1][:1].decode()
        name = field()
        if status in "RC":  # the old path came first
            name = field()
        entries.append((status, name.decode(errors="replace")))

    parts: list[list[bytes]] = []
    for line in output[position:].removeprefix(b"\0").split(b"\n"):
        if line.startswith(b"diff --git "):
            parts.append([])
        elif parts:
            parts[-1].append(line)

    changes: dict[str, FileChange] = {}
    remaining = iter(parts)
    for status, path in entries:
        if status == "D":
            next(remaining)
            continue
        lines = _added_lines(next(remaining))
        if status == "T":  # a change of type is two patches: the removal and the addition
            lines = _added_lines(next(remaining))
        changes[path] = FileChange(path, status in "ARC", lines)
    return changes


def _diff(command: str, *revisions: str) -> dict[str, FileChange]:
    options = ("--raw", "--patch", "-z", "-M", "--unified=0", "--no-ext-diff", "--no-textconv")
    return _parse(_git(command, *options, *revisions, "--"))


def _merged(diffs: list[dict[str, FileChange]]) -> list[FileChange]:
    """What every one of the diffs adds: a merge adds only what no parent holds (PERS-B12)."""
    first, *others = diffs
    changes = []
    for path, change in first.items():
        if not all(path in other for other in others):
            continue
        same = [other[path] for other in others]
        named = change.named and all(other.named for other in same)
        lines = {
            number: text
            for number, text in change.lines.items()
            if all(number in other.lines for other in same)
        }
        changes.append(FileChange(path, named, lines))
    return changes


def _empty_tree() -> str:
    return _git("hash-object", "-t", "tree", "--stdin").decode().strip()


def _parents(amend: bool) -> list[str]:
    """The parents of the commit being made."""
    head = git_value("rev-parse", "--verify", "--quiet", "HEAD")
    if head is None:
        return []
    if amend:  # the new commit takes the place of `HEAD`, on the parents of `HEAD`
        return _git("rev-list", "--parents", "--max-count=1", head).decode().split()[1:]
    merge_head = Path(os.fsdecode(_git("rev-parse", "--git-path", "MERGE_HEAD").rstrip(b"\n")))
    if merge_head.exists():
        return [head, *merge_head.read_text(encoding="ascii").split()]
    # A merge without conflicts has not written it yet: `git merge` names each head
    # in a variable.
    merged = [
        name.removeprefix("GITHEAD_")
        for name in os.environ
        if re.fullmatch(r"GITHEAD_([0-9a-f]{40}|[0-9a-f]{64})", name)
    ]
    return [head, *merged]


def staged(amend: bool) -> list[FileChange]:
    """What the index adds to each parent of the commit being made."""
    parents = _parents(amend) or [_empty_tree()]
    return _merged([_diff("diff-index", "--cached", parent) for parent in parents])


def staged_file(path: str) -> str:
    """What the index holds for a file at the repository's root, or an empty text."""
    result = _run("cat-file", "blob", f":{path}")
    return result.stdout.decode(errors="replace") if result.returncode == 0 else ""


def _comment_prefix() -> str | None:
    """What starts a comment line in a message, or `None` when git chooses it itself."""
    settings = git_value("config", "--get-regexp", r"^core\.comment(char|string)$")
    if not settings:
        return "#"
    _, _, value = settings.splitlines()[-1].partition(" ")
    return None if value == "auto" else value or "#"


def message(path: Path, cleanup: str | None) -> str:
    """The message as git will keep it, so far as a hook can tell.

    `cleanup` is the `--cleanup` of the committing command. A line that git drops
    is left empty, so that each line keeps its number.
    """
    text = path.read_bytes().decode(errors="replace")
    if os.environ.get("GIT_EDITOR") == ":":  # no editor ran: git adds no comment
        return text
    mode = cleanup or git_value("config", "--get", "commit.cleanup") or "default"
    prefix = _comment_prefix()
    start = "." if prefix is None else re.escape(prefix)
    scissors = re.compile(rf"{start} -{{24}} >8 -{{24}}")
    lines = text.split("\n")
    for number, line in enumerate(lines):
        if scissors.fullmatch(line) and (
            mode == "scissors" or any(x.startswith("diff --git ") for x in lines[number + 1 :])
        ):
            del lines[number:]
            break
    if mode in ("default", "strip") and prefix is not None:
        lines = ["" if line.startswith(prefix) else line for line in lines]
    return "\n".join(lines)


def address(role: Literal["author", "committer"]) -> str:
    """The email address that the commit being made records."""
    ident = _git("var", f"GIT_{role.upper()}_IDENT").decode(errors="replace")
    return ident.rpartition("<")[2].partition(">")[0]
