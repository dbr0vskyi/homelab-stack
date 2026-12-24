"""The private word list and how its entries are found in a text (PERS-B1 to B5, B16 to B19).

No message here holds an entry or a path: the list and where it lies are private.
"""

import os
import re
import shutil
import subprocess
import unicodedata
from dataclasses import dataclass
from pathlib import Path

VARIABLE = "PRIVATE_WORDS_FILE"
DEFAULT_PATH = "~/.config/homelab/private-words.txt"

# Letters that Unicode does not split into a letter and a mark.
_PLAIN_LETTERS = str.maketrans(
    {
        "ł": "l",
        "đ": "d",
        "ð": "d",
        "ø": "o",
        "ħ": "h",
        "ŧ": "t",
        "ı": "i",  # noqa: RUF001 (the dotless i is meant)
        "æ": "ae",
        "œ": "oe",
        "þ": "th",
    }
)
# What may stand between the parts of a phrase in a text (PERS-B4).
_BETWEEN_PARTS = r"[ \t\r\n_-]+"
# A letter or a digit: `\w` without the underscore.
_WORD_CHARACTER = r"[^\W_]"
# A comment starts at a `#` that begins the line or follows white space (PERS-B2).
_COMMENT = re.compile(r"(?:^|(?<=\s))#")
# Set by git for a hook. With them, git would not look at the work tree that holds the list.
_HOOK_VARIABLES = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")


class ListError(Exception):
    """The word list cannot be used. The message is safe to print."""


def entry_of(line: str) -> str | None:
    """The entry that a line holds, without its comment, or `None` (PERS-B2)."""
    return _COMMENT.split(line.removeprefix("\ufeff"), maxsplit=1)[0].strip() or None


def _fold_line(line: str) -> str:
    decomposed = unicodedata.normalize("NFKD", line).casefold()
    bare = "".join(c for c in decomposed if not unicodedata.category(c).startswith("M"))
    return bare.translate(_PLAIN_LETTERS)


def fold(text: str) -> str:
    """The form in which an entry and a text are compared. It keeps every line break."""
    return "\n".join(_fold_line(line) for line in text.split("\n"))


def _pattern(entry: str) -> re.Pattern[str] | None:
    """What finds an entry in a folded text, or `None` for an entry with no letter or digit."""
    folded = fold(entry)
    anywhere = folded.startswith("*")
    body = folded.removeprefix("*")
    if not any(c.isalnum() for c in body):
        return None
    parts = [part for part in re.split(r"[ \t_-]+", body) if part]
    pattern = _BETWEEN_PARTS.join(re.escape(part) for part in parts)
    if not anywhere:
        if parts[0][0].isalnum():
            pattern = f"(?<!{_WORD_CHARACTER}){pattern}"
        if parts[-1][-1].isalnum():
            pattern = f"{pattern}(?!{_WORD_CHARACTER})"
    return re.compile(pattern)


@dataclass(frozen=True)
class WordList:
    """The entries of the list, ready to be searched for. Empty when there is no list."""

    patterns: tuple[re.Pattern[str], ...] = ()

    def find(self, text: str) -> list[int]:
        """The numbers of the lines at which a listed word starts, the first line being 1."""
        folded = fold(text)
        return sorted(
            {
                folded.count("\n", 0, match.start()) + 1
                for pattern in self.patterns
                for match in pattern.finditer(folded)
            }
        )


def _git(folder: Path, *arguments: str) -> subprocess.CompletedProcess[bytes]:
    git = shutil.which("git")
    if git is None:
        msg = "git is not installed, so where the word list lies cannot be checked"
        raise ListError(msg)
    environment = {k: v for k, v in os.environ.items() if k not in _HOOK_VARIABLES}
    # S603: no shell runs, and the output is captured and never passed on.
    return subprocess.run(  # noqa: S603
        [git, *arguments], cwd=folder, env=environment, capture_output=True, check=False
    )


def _refuse_unignored(path: Path) -> None:
    """Refuse a list in a work tree of this repository that git does not ignore (PERS-B19)."""
    # Without `-z`, which git has only from 2.36: an older one would fail here.
    listing = _git(Path.cwd(), "worktree", "list", "--porcelain")
    if listing.returncode != 0:  # not in a repository
        return
    trees = [
        Path(os.fsdecode(line.removeprefix(b"worktree ")))
        for line in listing.stdout.split(b"\n")
        if line.startswith(b"worktree ")
    ]
    real = path.resolve()
    # `samefile`, not a comparison of names: a file system may ignore letter case.
    for folder in real.parents:
        if any(tree.is_dir() and folder.samefile(tree) for tree in trees):
            ignored = _git(folder, "check-ignore", "--quiet", "--", str(real.relative_to(folder)))
            if ignored.returncode == 0:
                return
            if ignored.returncode == 1:
                msg = "the word list lies inside the repository and git does not ignore it"
            else:
                msg = "git could not say whether it ignores the word list inside the repository"
            raise ListError(msg)


def load_word_list() -> WordList:
    """Read the list that the variable names, or the one in the home folder (PERS-B1)."""
    named = os.environ.get(VARIABLE)
    path = Path(named or DEFAULT_PATH).expanduser()
    try:
        data = path.read_bytes()
    except FileNotFoundError, NotADirectoryError:
        if named:
            msg = f"the file that {VARIABLE} names is missing"
            raise ListError(msg) from None
        return WordList()
    except OSError:
        msg = "the word list cannot be read"
        raise ListError(msg) from None
    _refuse_unignored(path)

    patterns: list[re.Pattern[str]] = []
    for number, raw in enumerate(data.splitlines(), start=1):
        try:
            line = raw.decode()
        except UnicodeDecodeError:
            msg = f"the word list cannot be read: line {number} is not UTF-8"
            raise ListError(msg) from None
        entry = entry_of(line)
        if entry is None:
            continue
        # Only a leading `*` is a mark. Taken as a letter, the last one would never be found.
        if entry.endswith("*") and any(c.isalnum() for c in entry):
            msg = f"the entry on line {number} of the word list ends with `*`, a mark for its start"
            raise ListError(msg)
        pattern = _pattern(entry)
        if pattern is None:
            msg = f"the entry on line {number} of the word list has no letter or digit"
            raise ListError(msg)
        patterns.append(pattern)
    return WordList(tuple(patterns))
