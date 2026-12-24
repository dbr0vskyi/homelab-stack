"""What was found and where, in words that repeat none of it (PERS-B13 to B15).

Everything written here is fixed wording, numbers, commit ids and paths in which
nothing was found.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

from . import shapes
from .words import DEFAULT_PATH, VARIABLE, WordList

PRIVATE_WORD = "a private word"
ADDRESS_ADVICE = (
    "Turn on GitHub's private email address: in your GitHub settings, under Emails, "
    "choose 'Keep my email addresses private'.\n"
    "Then set the address that page shows: git config user.email "
    "'<your GitHub number and name>@users.noreply.github.com'"
)


@dataclass(frozen=True)
class Finding:
    """One kind of personal detail at one place."""

    kind: str
    place: str
    refused_address: bool = False


def _in_commit(commit: str | None) -> str:
    return f"commit {commit[:10]}, " if commit else ""


@dataclass(frozen=True)
class Checker:
    """Searches each part of what is checked and names the place of what it finds."""

    words: WordList
    allow_text: str = ""

    def _search(self, text: str) -> list[tuple[str, int]]:
        found: list[tuple[str, int]] = [(PRIVATE_WORD, line) for line in self.words.find(text)]
        found += [(shape.value, line) for shape, line in shapes.find(text, self.allow_text)]
        return found

    def _file(self, path: str, number: int, total: int) -> str:
        """The path when nothing is found in it, else the file's number among the changed."""
        if self._search(path):
            return f"a file whose name is not shown (changed file {number} of {total})"
        return path

    def lines(
        self,
        text: str,
        path: str,
        number: int,
        total: int,
        *,
        first_line: int = 1,
        commit: str | None = None,
    ) -> list[Finding]:
        """Lines of a file, `text` starting at its line `first_line`."""
        place = f"{_in_commit(commit)}{self._file(path, number, total)}"
        return [
            Finding(kind, f"{place}, line {first_line + line - 1}")
            for kind, line in self._search(text)
        ]

    def file_name(
        self, path: str, number: int, total: int, *, commit: str | None = None
    ) -> list[Finding]:
        place = f"{_in_commit(commit)}the name of {self._file(path, number, total)}"
        return [Finding(kind, place) for kind, _ in self._search(path)]

    def message(self, text: str, *, commit: str | None = None) -> list[Finding]:
        place = f"{_in_commit(commit)}the commit message"
        return [Finding(kind, f"{place}, line {line}") for kind, line in self._search(text)]

    def branch(self, name: str, number: int, *, commit: str | None = None) -> list[Finding]:
        """A pushed branch, by its number among the pushed refs: its name is not shown."""
        place = f"{_in_commit(commit)}the name of pushed branch {number}"
        return [Finding(kind, place) for kind, _ in self._search(name)]

    def address(
        self,
        role: Literal["author", "committer"],
        address: str,
        *,
        commit: str | None = None,
    ) -> list[Finding]:
        """An address of a commit: only the email shape applies (DEV-B14, DEV-B16)."""
        place = f"{_in_commit(commit)}the {role}'s address"
        return [
            Finding(shape.value, place, refused_address=True)
            for shape, _ in shapes.find(address, self.allow_text)
            if shape is shapes.Shape.EMAIL
        ]

    def text(self, text: str) -> list[Finding]:
        """A text that does not go through git."""
        return [Finding(kind, f"line {line} of the text") for kind, line in self._search(text)]


def render(findings: Iterable[Finding]) -> str:
    """One line for each kind and place, and how to set an address that was refused."""
    once = list(dict.fromkeys(findings))
    lines = [f"{finding.kind} in {finding.place}" for finding in once]
    if any(finding.refused_address for finding in once):
        lines.append(ADDRESS_ADVICE)
    return "\n".join(lines)


def notice(words: WordList) -> str | None:
    """The line that says only shapes were checked, when the list holds no entry (PERS-B15)."""
    if words.patterns:
        return None
    return (
        "only personal shapes were checked: the word list belongs at "
        f"{DEFAULT_PATH} or in the file that {VARIABLE} names"
    )


def failure(error: BaseException) -> str:
    """For an error nobody expected. Its message and traceback may hold what was read."""
    return f"the check for personal details failed and could not finish ({type(error).__name__})"
