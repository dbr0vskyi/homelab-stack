"""The check for personal details at commit and on a text (dev-checks.spec.md).

Real git runs in temporary repositories with the hooks that `scripts/install-hooks.sh`
installs, a made-up home folder and word list, and none of the developer's git settings.
Every word here is made up, and every value of a shape is put together from parts
while the test runs, so no tracked file holds one (DEV-B19).
"""

from __future__ import annotations

import os
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

import pytest

from homespeaker.personal_details import words
from homespeaker.personal_details.__main__ import main
from tests.conftest import REPO_ROOT

PACKAGE = Path("src/homespeaker/personal_details")
INSTALL = REPO_ROOT / "scripts" / "install-hooks.sh"


def address(local: str, *domain: str) -> str:
    return "@".join((local, ".".join(domain)))


BAD_ADDRESS = address("nobody", "somewhere", "dev")
PRIVATE_ADDRESS = address("1+nobody", "users", "noreply", "github", "com")


def output(result: subprocess.CompletedProcess[str]) -> str:
    return result.stdout + result.stderr


@dataclass
class Clone:
    """A temporary repository and the environment its commands run in."""

    folder: Path
    home: Path
    env: dict[str, str]

    def run(
        self, *command: str, stdin: str | None = None, **env: str
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            command,
            cwd=self.folder,
            env={**self.env, **env},
            input=stdin,
            capture_output=True,
            text=True,
            check=False,
        )

    def git(self, *arguments: str) -> str:
        result = self.run("git", *arguments)
        assert result.returncode == 0, output(result)
        return result.stdout.strip()

    def write(self, name: str, text: str) -> Path:
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def stage(self, name: str, text: str) -> None:
        self.write(name, text)
        self.git("add", "--", name)

    def unchecked_commit(self, name: str, text: str) -> None:
        """A commit made past the hooks, as one that came from elsewhere."""
        self.stage(name, text)
        self.git("commit", "--quiet", "--no-verify", "-m", "from elsewhere")

    def head(self) -> str:
        return self.run("git", "rev-parse", "--verify", "--quiet", "HEAD").stdout.strip()

    def commit(self, *arguments: str, **env: str) -> subprocess.CompletedProcess[str]:
        return self.run("git", "commit", *(arguments or ("-m", "a change")), **env)

    def assert_refused(self, *command: str, **env: str) -> str:
        before = self.head()
        result = self.run(*command, **env)
        assert result.returncode != 0, output(result)
        assert self.head() == before
        return output(result)

    def assert_made(self, *command: str, **env: str) -> str:
        before = self.head()
        result = self.run(*command, **env)
        assert result.returncode == 0, output(result)
        assert self.head() != before
        return output(result)

    def list_words(self, *entries: str) -> None:
        path = self.home / ".config" / "homelab" / "private-words.txt"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(f"{entry}\n" for entry in entries), encoding="utf-8")

    def install(self) -> subprocess.CompletedProcess[str]:
        return self.run("bash", str(INSTALL))


@pytest.fixture(scope="module")
def python_folder() -> str:
    """Where uv keeps its interpreters, asked before a test moves `HOME`."""
    result = subprocess.run(["uv", "python", "dir"], capture_output=True, text=True, check=True)
    return result.stdout.strip()


@pytest.fixture
def empty_clone(tmp_path: Path, python_folder: str) -> Clone:
    """A repository with no commit yet and the hooks installed."""
    dropped = ("GIT_", "XDG_", "MAKE", "MFLAGS", "VIRTUAL_ENV", "PRIVATE_WORDS_FILE", "FILE")
    env = {name: value for name, value in os.environ.items() if not name.startswith(dropped)}
    home = tmp_path / "home"
    home.mkdir()
    env |= {
        "HOME": str(home),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CEILING_DIRECTORIES": str(tmp_path.parent),
        "PRE_COMMIT_ALLOW_NO_CONFIG": "1",
        "UV_PROJECT": str(REPO_ROOT),
        "UV_NO_SYNC": "1",
        "UV_PYTHON_INSTALL_DIR": python_folder,
        "UV_PYTHON_DOWNLOADS": "never",
    }
    clone = Clone(tmp_path / "clone", home, env)
    # A clone of this project holds the package, so the hook runs it from the project.
    (clone.folder / PACKAGE).mkdir(parents=True)
    clone.git("init", "--quiet", "-b", "main")
    clone.git("config", "user.name", "Tester")
    clone.git("config", "user.email", "tester@example.com")
    installed = clone.install()
    assert installed.returncode == 0, output(installed)
    clone.list_words("zorvex", "velvet otter")
    return clone


@pytest.fixture
def clone(empty_clone: Clone) -> Clone:
    empty_clone.unchecked_commit("notes.txt", "one\ntwo\nthree\n")
    return empty_clone


# DEV-AC13, AC 1
@pytest.mark.parametrize(
    ("name", "text", "message"),
    [
        ("notes.txt", "one\ntwo\nthree\nzorvex\n", "a change"),
        ("notes.txt", "one\nvelvet\notter\nthree\n", "a change"),
        ("docs/zorvex.md", "clean\n", "a change"),
        ("docs/clean.md", "clean\n", "about zorvex"),
    ],
    ids=["added line", "phrase over two lines", "added name", "message"],
)
def test_a_commit_with_a_listed_word_is_refused(
    clone: Clone, name: str, text: str, message: str
) -> None:
    clone.stage(name, text)

    assert "a private word" in clone.assert_refused("git", "commit", "-m", message)


# DEV-AC13, AC 1
def test_a_renamed_file_is_refused_for_its_new_name(clone: Clone) -> None:
    clone.git("mv", "notes.txt", "zorvex.txt")

    assert "name" in clone.assert_refused("git", "commit", "-m", "rename")


# DEV-AC13, AC 1
def test_a_word_in_a_removed_line_only_does_not_stop_the_commit(clone: Clone) -> None:
    clone.unchecked_commit("notes.txt", "one\nzorvex\nthree\n")
    clone.stage("notes.txt", "one\nthree\n")

    clone.assert_made("git", "commit", "-m", "remove it")


# DEV-AC13
def test_the_bytes_of_a_binary_file_are_not_searched(clone: Clone) -> None:
    (clone.folder / "picture.bin").write_bytes(b"\x00\x01 zorvex \x00\n")
    clone.git("add", "picture.bin")

    clone.assert_made("git", "commit", "-m", "a picture")


# DEV-AC13, AC 1
def test_a_file_that_changes_its_type_is_checked(clone: Clone) -> None:
    (clone.folder / "notes.txt").unlink()
    (clone.folder / "notes.txt").symlink_to("zorvex")
    clone.stage("other.txt", "clean\n")
    clone.git("add", "notes.txt")

    assert "notes.txt" in clone.assert_refused("git", "commit", "-m", "a link")


# DEV-AC13, AC 1
def test_a_first_commit_is_checked(empty_clone: Clone) -> None:
    empty_clone.stage("notes.txt", "zorvex\n")

    empty_clone.assert_refused("git", "commit", "-m", "start")


# DEV-AC13, AC 14
def test_a_work_tree_without_the_package_is_checked(clone: Clone) -> None:
    for folder in (PACKAGE, PACKAGE.parent, PACKAGE.parent.parent):
        (clone.folder / folder).rmdir()
    clone.stage("notes.txt", "zorvex\n")

    assert "a private word" in clone.assert_refused("git", "commit", "-m", "a change")

    clone.stage("notes.txt", "clean\n")
    clone.assert_made("git", "commit", "-m", "a change")


# AC 14
def test_installing_keeps_a_hook_of_someone_else(clone: Clone) -> None:
    hook = clone.folder / ".git" / "hooks" / "commit-msg"
    own = "#!/bin/sh\nexit 0\n"
    hook.write_text(own, encoding="utf-8")

    result = clone.install()

    assert result.returncode != 0
    assert "commit-msg" in output(result)
    assert hook.read_text(encoding="utf-8") == own


# AC 14
def test_a_second_install_refreshes_the_copies(clone: Clone) -> None:
    hooks = clone.folder / ".git" / "hooks"
    with (hooks / "commit-msg").open("a", encoding="utf-8") as hook:
        hook.write("# old\n")
    (hooks / "personal_details" / "words.py").write_text("old\n", encoding="utf-8")

    result = clone.install()

    assert result.returncode == 0, output(result)
    script = REPO_ROOT / "scripts" / "personal-details-hook.sh"
    assert (hooks / "commit-msg").read_bytes() == script.read_bytes()
    words_source = REPO_ROOT / PACKAGE / "words.py"
    assert (hooks / "personal_details" / "words.py").read_bytes() == words_source.read_bytes()


# DEV-AC13, AC 1
def test_comment_lines_and_the_verbose_diff_are_not_read(clone: Clone) -> None:
    clone.unchecked_commit("notes.txt", "one\nzorvex\nthree\n")
    clone.stage("notes.txt", "one\nthree\n")
    message = clone.home / "message.txt"
    message.write_text("a change\n\n# zorvex\n", encoding="utf-8")

    clone.assert_made("git", "commit", "-v", "-e", "-F", str(message), GIT_EDITOR="true")


# DEV-AC13, AC 1
def test_comment_lines_that_git_keeps_are_read(clone: Clone) -> None:
    clone.stage("notes.txt", "clean\n")
    message = clone.home / "message.txt"
    message.write_text("a change\n\n# zorvex\n", encoding="utf-8")

    refusal = clone.assert_refused(
        "git", "commit", "--cleanup=verbatim", "-e", "-F", str(message), GIT_EDITOR="true"
    )

    assert "commit message, line 3" in refusal


# DEV-AC13, AC 1
@pytest.mark.parametrize(
    "amend",
    [
        ("commit", "--amend", "-m", "reworded"),
        ("commit", "--amend", "--no-edit", "--reset-author"),
        ("again", "--no-edit"),
    ],
    ids=["plain", "reset author", "alias"],
)
def test_an_amend_checks_what_the_replaced_commit_added(
    clone: Clone, amend: tuple[str, ...]
) -> None:
    clone.git("config", "alias.again", "commit --amend")
    clone.git("switch", "--quiet", "-c", "side")
    clone.unchecked_commit("side.txt", "zorvex\n")
    clone.git("switch", "--quiet", "main")
    clone.unchecked_commit("other.txt", "clean\n")
    clone.git("cherry-pick", "side")

    assert "side.txt, line 1" in clone.assert_refused("git", *amend)


# DEV-AC13, AC 1
def test_an_amend_does_not_report_what_the_parent_holds(clone: Clone) -> None:
    clone.unchecked_commit("old.txt", "zorvex\n")
    clone.unchecked_commit("new.txt", "clean\n")

    clone.assert_made("git", "commit", "--amend", "-m", "reworded")


# DEV-AC13, AC 1
def test_an_amended_root_commit_is_checked(empty_clone: Clone) -> None:
    empty_clone.unchecked_commit("notes.txt", "zorvex\n")

    empty_clone.assert_refused("git", "commit", "--amend", "-m", "reworded")


def two_branches(clone: Clone, side: str, main_file: str = "other.txt") -> None:
    """A commit on `side` that holds `side` in `notes.txt`, and one on `main` beside it."""
    clone.git("switch", "--quiet", "-c", "side")
    clone.unchecked_commit("notes.txt", side)
    clone.git("switch", "--quiet", "main")
    clone.unchecked_commit(main_file, "from main\n")


# PERS-AC12, AC 1
def test_a_merge_does_not_report_what_a_parent_holds(clone: Clone) -> None:
    two_branches(clone, "one\ntwo\nthree\nzorvex\n")
    clone.git("switch", "--quiet", "side")
    clone.unchecked_commit("zorvex.txt", "clean\n")
    clone.git("switch", "--quiet", "main")

    clone.assert_made("git", "merge", "--no-edit", "side")


# PERS-AC12, AC 1
def test_a_merge_without_conflicts_is_checked(clone: Clone) -> None:
    two_branches(clone, "one\ntwo\nthree\nfour\n")

    clone.assert_refused("git", "merge", "-m", "take zorvex", "side")


# PERS-AC12, AC 1
@pytest.mark.parametrize(
    ("resolved", "made"),
    [("zorvex\nfrom main\n", True), ("zorvex\nfrom main\nvelvet otter\n", False)],
    ids=["a parent holds it", "the resolution writes it"],
)
def test_a_resolved_conflict_adds_only_what_no_parent_holds(
    clone: Clone, resolved: str, made: bool
) -> None:
    two_branches(clone, "zorvex\n", main_file="notes.txt")
    assert clone.run("git", "merge", "side").returncode != 0
    clone.stage("notes.txt", resolved)

    if made:
        clone.assert_made("git", "commit", "--no-edit")
    else:
        assert "notes.txt, line 3" in clone.assert_refused("git", "commit", "--no-edit")


# PERS-AC10, AC 11
def test_an_allowed_value_passes_at_commit(clone: Clone) -> None:
    clone.stage(".allowed-shapes", f"{BAD_ADDRESS}  # made up\n")
    clone.stage(f"mail/{BAD_ADDRESS}", f"write to {BAD_ADDRESS}\n")

    clone.assert_made(
        "git", "commit", "--author", f"Nobody <{BAD_ADDRESS}>", "-m", f"ask {BAD_ADDRESS}"
    )


# PERS-AC13, PERS-AC14, AC 5
def test_a_refusal_names_the_places_and_repeats_nothing(clone: Clone) -> None:
    clone.stage("docs/list.md", f"a\nb\nc\nthe zorvex brindle\nmail {BAD_ADDRESS} brindle\n")
    clone.stage("docs/zorvex-brindle.md", "clean\n")

    refusal = clone.assert_refused("git", "commit", "-m", "subject\n\nvelvet otter brindle")

    for part in ("zorvex", "brindle", "velvet", BAD_ADDRESS, "somewhere"):
        assert part not in refusal
    lines = refusal.splitlines()
    for kind, place in (
        ("a private word", "docs/list.md, line 4"),
        ("an email address", "docs/list.md, line 5"),
        ("a private word", "name is not shown"),
        ("a private word", "commit message, line 3"),
    ):
        assert any(kind in line and place in line for line in lines), refusal


# PERS-AC14, AC 5
def test_a_failing_git_call_exits_2_and_repeats_nothing(clone: Clone) -> None:
    clone.stage("notes.txt", "zorvex brindle\n")
    blob = clone.git("rev-parse", ":notes.txt")
    (clone.folder / ".git" / "objects" / blob[:2] / blob[2:]).unlink()
    # git reads an unchanged work-tree file instead of the object, so that goes too.
    (clone.folder / "notes.txt").unlink()
    message = clone.write(".git/MESSAGE", "a change\n")

    result = clone.run(str(clone.folder / ".git" / "hooks" / "commit-msg"), str(message))

    assert result.returncode == 2, output(result)
    for part in ("zorvex", "brindle", blob, "Traceback", "fatal"):
        assert part not in output(result)


# PERS-AC14, AC 5
def test_an_unexpected_error_exits_2_without_a_traceback(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def fail(_words: words.WordList, text: str) -> list[int]:
        raise ValueError(text)

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("PRIVATE_WORDS_FILE", raising=False)
    monkeypatch.setattr(words.WordList, "find", fail)
    text = tmp_path / "body.md"
    text.write_text("zorvex brindle\n", encoding="utf-8")

    assert main(["text", str(text)]) == 2

    written = "".join(capsys.readouterr())
    assert "ValueError" in written
    for part in ("zorvex", "brindle", "Traceback"):
        assert part not in written


# PERS-AC14, AC 5
@pytest.mark.parametrize("arguments", [["zorvex"], ["commit"], ["text", "one", "zorvex"]])
def test_a_wrong_argument_exits_2_and_is_not_repeated(
    arguments: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as stop:
        main(arguments)

    assert stop.value.code == 2
    assert "zorvex" not in "".join(capsys.readouterr())


def assert_address_refusal(refusal: str) -> None:
    assert "an email address" in refusal
    assert "git config user.email" in refusal
    assert "users.noreply.github.com" in refusal
    assert BAD_ADDRESS not in refusal


# DEV-AC14, DEV-AC15, AC 7
@pytest.mark.parametrize(
    ("arguments", "env", "role"),
    [
        ((), {"GIT_AUTHOR_EMAIL": BAD_ADDRESS}, "author"),
        (("--author", f"Nobody <{BAD_ADDRESS}>"), {}, "author"),
        ((), {"GIT_COMMITTER_EMAIL": BAD_ADDRESS}, "committer"),
    ],
    ids=["author", "author option", "committer"],
)
def test_a_commit_under_a_refused_address_is_refused(
    clone: Clone, arguments: tuple[str, ...], env: dict[str, str], role: str
) -> None:
    clone.stage("notes.txt", "clean\n")

    refusal = clone.assert_refused("git", "commit", *arguments, "-m", "a change", **env)

    assert_address_refusal(refusal)
    assert f"{role}'s address" in refusal


# DEV-AC14, DEV-AC15, AC 7
def test_a_merge_under_a_refused_address_is_refused(clone: Clone) -> None:
    two_branches(clone, "one\ntwo\nthree\nfour\n")
    clone.git("config", "user.email", BAD_ADDRESS)

    assert_address_refusal(clone.assert_refused("git", "merge", "--no-edit", "side"))


# DEV-AC14
def test_a_commit_under_the_private_address_is_made(clone: Clone) -> None:
    clone.git("config", "user.email", PRIVATE_ADDRESS)
    clone.stage("notes.txt", "clean\n")

    clone.assert_made("git", "commit", "-m", "a change")


def text_check(clone: Clone, *arguments: str, stdin: str = "") -> subprocess.CompletedProcess[str]:
    command = ("make", "-f", str(REPO_ROOT / "Makefile"), "text-check", *arguments)
    return clone.run(*command, stdin=stdin)


# DEV-AC18, AC 3
@pytest.mark.parametrize(
    ("text", "found"),
    [("the zorvex\n", True), (f"mail {BAD_ADDRESS}\n", True), ("nothing here\n", False)],
    ids=["word", "shape", "clean"],
)
@pytest.mark.parametrize("from_file", [True, False], ids=["file", "standard input"])
def test_make_text_check(clone: Clone, text: str, found: bool, from_file: bool) -> None:
    if from_file:
        clone.write("body.md", text)
        result = text_check(clone, "FILE=body.md")
    else:
        result = text_check(clone, stdin=text)

    assert (result.returncode != 0) is found, output(result)
    assert "zorvex" not in output(result)
    assert BAD_ADDRESS not in output(result)


# DEV-AC18, AC 3
def test_the_text_file_is_a_name_and_is_not_echoed(clone: Clone) -> None:
    name = "brindle; touch made `touch made`.md"
    clone.write(name, "the zorvex\n")

    result = text_check(clone, f"FILE={name}")

    assert result.returncode != 0
    assert "a private word in line 1 of the text" in output(result)
    assert "brindle" not in output(result)
    assert not (clone.folder / "made").exists()


# DEV-AC20, AC 15
def test_the_check_of_a_commit_takes_under_two_seconds(clone: Clone) -> None:
    clone.list_words(*(f"madeup{number} phrase" for number in range(200)))
    line = "a line of ordinary text, with a path/to/a_file.py and some words {}\n"
    clone.stage("large.txt", "".join(line.format(number) for number in range(1000)))
    message = clone.write(".git/MESSAGE", "a large change\n")
    hook = str(clone.folder / ".git" / "hooks" / "commit-msg")

    durations = []
    for _ in range(3):
        start = time.perf_counter()
        result = clone.run(hook, str(message))
        durations.append(time.perf_counter() - start)
        assert result.returncode == 0, output(result)

    assert min(durations) < 2
