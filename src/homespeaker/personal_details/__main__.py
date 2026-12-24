"""The modes of the check: `commit <message file>` for the hook and `text [file]`.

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


def _check_commit(message_file: str) -> list[report.Finding]:
    options = command.committing_options()
    checker = _checker(changes.staged_file(".allowed-shapes"))
    files = changes.staged(options.amend)
    findings: list[report.Finding] = []
    for index, change in enumerate(files, start=1):
        if change.named:
            findings += checker.file_name(change.path, index, len(files))
        for first, text in _runs(change.lines):
            findings += checker.lines(text, change.path, index, len(files), first_line=first)
    findings += checker.message(changes.message(Path(message_file), options.cleanup))
    findings += checker.address("author", changes.address("author"))
    findings += checker.address("committer", changes.address("committer"))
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
