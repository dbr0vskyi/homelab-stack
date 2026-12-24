"""What git says a commit adds: lines, names, message and addresses.

The commit is the one being made, one that a push brings to a remote, or one of a
range. Only git's plumbing commands are read, so the user's diff settings change nothing.
git's output is captured and never passed on: it may hold what the check looks for.
"""

import os
import re
import shutil
import subprocess
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal


class CannotRunError(Exception):
    """The check could not run. The message is safe to print."""


def _run(*arguments: str, stdin: bytes = b"") -> subprocess.CompletedProcess[bytes]:
    git = shutil.which("git")
    if git is None:
        msg = "git is not installed"
        raise CannotRunError(msg)
    # S603: no shell runs, and the output is captured and never passed on.
    return subprocess.run([git, *arguments], input=stdin, capture_output=True, check=False)  # noqa: S603


def _git(*arguments: str, stdin: bytes = b"") -> bytes:
    result = _run(*arguments, stdin=stdin)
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


def _parse(output: bytes) -> list[tuple[FileChange, str]]:
    """Read `--raw --patch -z`: NUL-ended entries, an empty field, then the patch.

    Each change comes with the id of the file's new content.
    """
    entries: list[tuple[str, str, str]] = []  # the status letter, the new path and its content
    position = 0

    def field() -> bytes:
        nonlocal position
        end = output.index(b"\0", position)
        value = output[position:end]
        position = end + 1
        return value

    while output.startswith(b":", position):
        # `:<old mode> <new mode> <old id> <new id> <status>`
        _, _, _, object_id, letters = field().decode().split()
        status = letters[:1]
        name = field()
        if status in "RC":  # the old path came first
            name = field()
        entries.append((status, name.decode(errors="replace"), object_id))

    parts: list[list[bytes]] = []
    for line in output[position:].removeprefix(b"\0").split(b"\n"):
        if line.startswith(b"diff --git "):
            parts.append([])
        elif parts:
            parts[-1].append(line)

    changes: list[tuple[FileChange, str]] = []
    remaining = iter(parts)
    for status, path, object_id in entries:
        if status == "D":
            next(remaining)
            continue
        lines = _added_lines(next(remaining))
        if status == "T":  # a change of type is two patches: the removal and the addition
            lines = _added_lines(next(remaining))
        changes.append((FileChange(path, status in "ARC", lines), object_id))
    return changes


def _binary(object_ids: list[str]) -> set[str]:
    """Those of the objects that are binary: their content holds a NUL byte."""
    if not object_ids:
        return set()
    # For each name in turn: `<id> <type> <size>`, a line break, the content, a line break.
    output = _git("cat-file", "--batch", stdin="".join(f"{i}\n" for i in object_ids).encode())
    binary = set()
    position = 0
    for object_id in object_ids:
        end = output.index(b"\n", position)
        header = output[position:end].split()
        position = end + 1
        if header[-1] == b"missing":  # a submodule's commit, which the clone need not hold
            continue
        size = int(header[-1])
        if b"\0" in output[position : position + size]:
            binary.add(object_id)
        position += size + 1
    return binary


def _diff(command: str, *revisions: str) -> dict[str, FileChange]:
    # `--text`: without it, a file that `.gitattributes` marks `-diff` or `binary` has
    # no lines in the patch. Which file is binary is decided here, by its content.
    options = ("--raw", "--patch", "-z", "-M", "--unified=0", "--text")
    output = _git(command, *options, "--no-ext-diff", "--no-textconv", *revisions, "--")
    changes = _parse(output)
    binary = _binary([object_id for change, object_id in changes if change.lines])
    return {
        change.path: replace(change, lines={}) if object_id in binary else change
        for change, object_id in changes
    }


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


def file_at(revision: str, path: str) -> str:
    """What a commit holds for a file at the repository's root, or an empty text.

    With an empty `revision`, what the index holds.
    """
    result = _run("cat-file", "blob", f"{revision}:{path}")
    return result.stdout.decode(errors="replace") if result.returncode == 0 else ""


@dataclass(frozen=True)
class PushedRef:
    """One ref that a push writes on the remote."""

    number: int  # its place among all the refs of the push
    object_id: str  # a commit, or an annotated tag
    remote_ref: str


def pushed_refs(lines: str) -> list[PushedRef]:
    """Read git's `pre-push` lines. A deletion is left out: it publishes nothing."""
    refs = []
    for number, line in enumerate(lines.splitlines(), start=1):
        # The local ref comes first and may hold spaces (`HEAD^{/some words}`).
        fields = line.rsplit(" ", 3)
        if len(fields) != 4:
            msg = "git's lines of the push are not understood"
            raise CannotRunError(msg)
        _, object_id, remote_ref, _ = fields
        if object_id.strip("0"):
            refs.append(PushedRef(number, object_id, remote_ref))
    return refs


def _look_up(names: list[str]) -> list[list[str]]:
    """What the clone knows of each object name: `<id> <type> <size>` or `<name> missing`."""
    output = _git("cat-file", "--batch-check", stdin="".join(f"{n}\n" for n in names).encode())
    return [line.split() for line in output.decode().splitlines()]


def _commits_of(object_ids: list[str]) -> list[str]:
    """The commits that the objects are or, for a tag, name. Others are left out."""
    found = _look_up([f"{object_id}^{{commit}}" for object_id in object_ids])
    return [fields[0] for fields in found if fields[1] == "commit"]


def _remote_tips(url: str) -> list[str]:
    """The commits at the remote's refs, asked now: a tracking ref may be stale."""
    listing = _git("ls-remote", url).decode(errors="replace")
    tips = list(dict.fromkeys(line.split("\t")[0] for line in listing.splitlines()))
    lacking = [fields[0] for fields in _look_up(tips) if fields[-1] == "missing"]
    if lacking:  # objects only: no ref of the clone changes
        _git(
            "fetch",
            "--stdin",
            "--no-tags",
            "--no-write-fetch-head",
            "--refmap=",
            url,
            stdin="".join(f"{object_id}\n" for object_id in lacking).encode(),
        )
    return _commits_of(tips)


def commits_new_to(url: str, object_ids: list[str]) -> list[str]:
    """The commits that pushing the objects brings to the remote at `url`, oldest first."""
    pushed = _commits_of(object_ids)
    if not pushed:
        return []
    revisions = [*pushed, *(f"^{tip}" for tip in _remote_tips(url))]
    output = _git(
        "rev-list",
        "--reverse",
        "--topo-order",
        "--stdin",
        stdin="".join(f"{revision}\n" for revision in revisions).encode(),
    )
    return output.decode().split()


def commits_between(base: str, head: str) -> list[str]:
    """The commits of `base..head`, oldest first."""
    return _git("rev-list", "--reverse", "--topo-order", f"{base}..{head}", "--").decode().split()


@dataclass(frozen=True)
class Commit:
    """What a commit that already exists adds, and what it records."""

    id: str
    files: list[FileChange]
    message: str
    author: str
    committer: str


def _email(ident: str) -> str:
    """The address in `Name <address>`."""
    return ident.rpartition("<")[2].partition(">")[0]


def read_commit(commit_id: str) -> Commit:
    """Read a commit and what it adds to its parents, a first commit to the empty tree."""
    raw = _git("cat-file", "commit", commit_id).decode(errors="replace")
    header, _, text = raw.partition("\n\n")
    fields = [line.partition(" ") for line in header.split("\n")]
    parents = [value for name, _, value in fields if name == "parent"] or [_empty_tree()]
    who = {name: _email(value) for name, _, value in fields if name in ("author", "committer")}
    files = _merged([_diff("diff-tree", "-r", parent, commit_id) for parent in parents])
    return Commit(commit_id, files, text, who["author"], who["committer"])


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
    return _email(_git("var", f"GIT_{role.upper()}_IDENT").decode(errors="replace"))
