"""The modes of the check: `commit <message file>` and `push <remote> <url>` for the hooks,
`range <base> <head>` for CI and `text [file]`.

Exit 0: nothing found. 1: a finding. 2: the check could not run. Everything is
written to standard error, and none of it repeats what was read.
"""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import NoReturn

from . import changes, command, report
from .words import ListError, load_word_list

FOUND = 1
CANNOT_RUN = 2


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        # argparse's own message repeats the argument, which may be private.
        self.exit(CANNOT_RUN, "the check for personal details was started with wrong arguments\n")


def _parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="personal_details", description="Refuse personal details.")
    modes = parser.add_subparsers(dest="mode", required=True)
    commit = modes.add_parser("commit", help="check the commit being made")
    commit.add_argument("message_file")
    push = modes.add_parser("push", help="check a push, git's lines on standard input")
    push.add_argument("remote")
    push.add_argument("url")
    commits = modes.add_parser("range", help="check the commits of base..head for shapes")
    commits.add_argument("base")
    commits.add_argument("head")
    text = modes.add_parser("text", help="check a file, or else standard input")
    text.add_argument("file", nargs="?")
    return parser


def _checker(allow_text: str) -> report.Checker:
    words = load_word_list()
    if notice := report.notice(words):
        print(notice, file=sys.stderr)
    return report.Checker(words, allow_text)


def _runs(lines: dict[int, str]) -> list[tuple[int, str]]:
    """Lines with consecutive numbers as one text, with the number of its first line.

    So a phrase is found over a line break.
    """
    runs: list[tuple[int, list[str]]] = []
    for number, line in sorted(lines.items()):
        if runs and number == runs[-1][0] + len(runs[-1][1]):
            runs[-1][1].append(line)
        else:
            runs.append((number, [line]))
    return [(first, "\n".join(texts)) for first, texts in runs]


def _check_files(
    checker: report.Checker, files: list[changes.FileChange], commit: str | None = None
) -> list[report.Finding]:
    """The added names and lines of one commit."""
    findings: list[report.Finding] = []
    for index, change in enumerate(files, start=1):
        if change.named:
            findings += checker.file_name(change.path, index, len(files), commit=commit)
        for first, text in _runs(change.lines):
            findings += checker.lines(
                text, change.path, index, len(files), first_line=first, commit=commit
            )
    return findings


def _check_commit(message_file: str) -> list[report.Finding]:
    options = command.committing_options()
    checker = _checker(changes.file_at("", ".allowed-shapes"))
    findings = _check_files(checker, changes.staged(options.amend))
    findings += checker.message(changes.message(Path(message_file), options.cleanup))
    findings += checker.address("author", changes.address("author"))
    findings += checker.address("committer", changes.address("committer"))
    return findings


def _check_push(url: str) -> list[report.Finding]:
    # git's lines are read before anything else runs.
    refs = changes.pushed_refs(sys.stdin.buffer.read().decode(errors="replace"))
    allowed = (changes.file_at(ref.object_id, ".allowed-shapes") for ref in refs)
    checker = _checker("\n".join(allowed))
    findings: list[report.Finding] = []
    # Every branch name, whether or not it brings a commit.
    for ref in refs:
        if ref.remote_ref.startswith("refs/heads/"):
            name = ref.remote_ref.removeprefix("refs/heads/")
            findings += checker.branch(name, ref.number, commit=ref.object_id)
    for commit_id in changes.commits_new_to(url, [ref.object_id for ref in refs]):
        commit = changes.read_commit(commit_id)
        findings += _check_files(checker, commit.files, commit.id)
        findings += checker.message(commit.message, commit=commit.id)
        findings += checker.address("author", commit.author, commit=commit.id)
        findings += checker.address("committer", commit.committer, commit=commit.id)
    return findings


def _check_range(base: str, head: str) -> list[report.Finding]:
    """Lines, names and messages only: CI checks no address and no branch name."""
    checker = _checker(changes.file_at(head, ".allowed-shapes"))
    findings: list[report.Finding] = []
    for commit_id in changes.commits_between(base, head):
        commit = changes.read_commit(commit_id)
        findings += _check_files(checker, commit.files, commit.id)
        findings += checker.message(commit.message, commit=commit.id)
    return findings


def _allow_file_of_the_work_tree() -> str:
    top = changes.git_value("rev-parse", "--show-toplevel")
    if not top:
        return ""
    path = Path(top) / ".allowed-shapes"
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


def _check_text(file: str | None) -> list[report.Finding]:
    try:
        data = Path(file).read_bytes() if file else sys.stdin.buffer.read()
    except OSError:
        msg = "the text to check cannot be read"
        raise changes.CannotRunError(msg) from None
    checker = _checker(_allow_file_of_the_work_tree())
    return checker.text(data.decode(errors="replace"))


def main(argv: Sequence[str] | None = None) -> int:
    arguments = _parser().parse_args(argv)
    try:
        if arguments.mode == "commit":
            findings = _check_commit(arguments.message_file)
        elif arguments.mode == "push":
            findings = _check_push(arguments.url)
        elif arguments.mode == "range":
            findings = _check_range(arguments.base, arguments.head)
        else:
            findings = _check_text(arguments.file)
        if not findings:
            return 0
        print(report.render(findings), file=sys.stderr)
        return FOUND
    except (ListError, changes.CannotRunError) as error:
        print(error, file=sys.stderr)
    # Any other error: a traceback would show what was being read.
    except (Exception, KeyboardInterrupt) as error:
        print(report.failure(error), file=sys.stderr)
    return CANNOT_RUN


if __name__ == "__main__":
    sys.exit(main())
