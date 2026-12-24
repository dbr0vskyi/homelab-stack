"""The check for personal details at commit, at push and on a text (dev-checks.spec.md).

Real git runs in temporary repositories with the hooks that `scripts/install-hooks.sh`
installs, a made-up home folder and word list, and none of the developer's git settings.
Every word here is made up, and every value of a shape is put together from parts
while the test runs, so no tracked file holds one (DEV-B19).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import pytest

from homespeaker.personal_details import command, words
from homespeaker.personal_details.__main__ import main
from tests.conftest import REPO_ROOT

# The line of a refusal that says which address to set.
ADDRESS_HINT = (
    "Then set the address that page shows: git config user.email "
    "'<your GitHub number and name>@users.noreply.github.com'"
)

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
    # The hook only looks for this file; `uv run` takes the package from `UV_PROJECT`.
    clone.write(str(PACKAGE / "__main__.py"), "")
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
# DEV-AC13, AC 1
def test_a_commit_with_a_listed_word_is_refused(
    clone: Clone, name: str, text: str, message: str
) -> None:
    clone.stage(name, text)

    assert "a private word" in clone.assert_refused("git", "commit", "-m", message)


# DEV-AC13, AC 1
def test_a_renamed_file_is_refused_for_its_new_name(clone: Clone) -> None:
    clone.git("mv", "notes.txt", "zorvex.txt")

    assert "name" in clone.assert_refused("git", "commit", "-m", "rename")


# DEV-AC13
def test_a_word_in_a_removed_line_only_does_not_stop_the_commit(clone: Clone) -> None:
    clone.unchecked_commit("notes.txt", "one\nzorvex\nthree\n")
    clone.stage("notes.txt", "one\nthree\n")

    clone.assert_made("git", "commit", "-m", "remove it")


# DEV-AC25
def test_the_bytes_of_a_binary_file_are_not_searched(clone: Clone) -> None:
    (clone.folder / "picture.bin").write_bytes(b"\x00\x01 zorvex \x00\n")
    clone.git("add", "picture.bin")

    clone.assert_made("git", "commit", "-m", "a picture")


# DEV-AC25, AC 1
@pytest.mark.parametrize("attribute", ["-diff", "binary"])
def test_a_text_file_marked_as_binary_is_searched(clone: Clone, attribute: str) -> None:
    clone.unchecked_commit(".gitattributes", f"*.txt {attribute}\n")
    clone.stage("notes.txt", "one\ntwo\nthree\nzorvex\n")

    refusal = clone.assert_refused("git", "commit", "-m", "a change")

    assert "a private word in notes.txt, line 4" in refusal


# DEV-B13: a submodule's entry names a commit that the clone does not hold.
def test_a_commit_that_adds_a_submodule_is_made(clone: Clone) -> None:
    clone.git("update-index", "--add", "--cacheinfo", f"160000,{'1' * 40},library")

    clone.assert_made("git", "commit", "-m", "a submodule")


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

    assert "a private word" in empty_clone.assert_refused("git", "commit", "-m", "start")


# DEV-AC13
@pytest.mark.parametrize("left_behind", [False, True], ids=["no folder", "compiled files only"])
def test_a_work_tree_without_the_package_is_checked(clone: Clone, left_behind: bool) -> None:
    (clone.folder / PACKAGE / "__main__.py").unlink()
    if left_behind:
        # git keeps a folder with ignored files in it when it switches to another branch.
        clone.write(str(PACKAGE / "__pycache__" / "words.cpython-314.pyc"), "compiled\n")
    else:
        for folder in (PACKAGE, PACKAGE.parent, PACKAGE.parent.parent):
            (clone.folder / folder).rmdir()
    # Such a branch gives `uv run` no package either: only the copy beside the hooks is left.
    empty = clone.home / "no-project"
    empty.mkdir()
    path = os.pathsep.join(
        entry
        for entry in clone.env["PATH"].split(os.pathsep)
        if not entry.startswith(str(REPO_ROOT))
    )
    clone.env |= {"UV_PROJECT": str(empty), "PATH": path}
    clone.stage("notes.txt", "zorvex\n")

    assert "a private word" in clone.assert_refused("git", "commit", "-m", "a change")

    clone.stage("notes.txt", "clean\n")
    clone.assert_made("git", "commit", "-m", "a change")


@pytest.mark.parametrize("name", ["commit-msg", "pre-push"])
def test_installing_keeps_a_hook_of_someone_else(clone: Clone, name: str) -> None:
    hook = clone.folder / ".git" / "hooks" / name
    own = "#!/bin/sh\nexit 0\n"
    hook.write_text(own, encoding="utf-8")

    result = clone.install()

    assert result.returncode != 0
    assert name in output(result)
    assert hook.read_text(encoding="utf-8") == own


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


# DEV-B13: a slim Linux container has no `ps`.
def test_on_linux_the_committing_command_is_read_without_ps(
    clone: Clone,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    clone.unchecked_commit("new.txt", "zorvex\n")
    message = clone.write(".git/MESSAGE", "reworded\n")
    # `/proc` as the kernel shows it: the hook's shell, started by `git commit --amend`.
    proc = tmp_path / "proc"
    for pid, parent, name, arguments in (
        (30, 20, "sh", ["sh", "commit-msg"]),
        (20, 1, "git", ["git", "commit", "--amend", "-m", "reworded"]),
    ):
        (proc / str(pid)).mkdir(parents=True)
        status = f"Name:\t{name}\nState:\tS (sleeping)\nPPid:\t{parent}\n"
        (proc / str(pid) / "status").write_text(status, encoding="utf-8")
        (proc / str(pid) / "cmdline").write_bytes("".join(f"{a}\0" for a in arguments).encode())
    tools = tmp_path / "tools"  # a `PATH` with git and no `ps`
    tools.mkdir()
    git = shutil.which("git")
    assert git is not None
    (tools / "git").symlink_to(git)
    for variable in [v for v in os.environ if v.startswith(("GIT_", "XDG_", "PRIVATE_WORDS"))]:
        monkeypatch.delenv(variable)
    monkeypatch.setenv("HOME", str(clone.home))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("PATH", str(tools))
    monkeypatch.chdir(clone.folder)
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(os, "getppid", lambda: 30)
    monkeypatch.setattr(command, "PROC", proc)

    # Only an amend adds `new.txt` again: the index holds nothing that `HEAD` does not.
    assert main(["commit", str(message)]) == 1
    assert "new.txt, line 1" in capsys.readouterr().err


# DEV-B13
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


@pytest.mark.parametrize(
    "amend",
    [
        ("commit", "--amend", "-m", "reworded"),
        ("commit", "--amend", "--no-edit", "--reset-author"),
        ("again", "--no-edit"),
        ("commit", "-qm", "reworded", "--amen"),
    ],
    ids=["plain", "reset author", "alias", "short form after the message"],
)
# DEV-AC13, AC 1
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


# DEV-B13
def test_an_amend_does_not_report_what_the_parent_holds(clone: Clone) -> None:
    clone.unchecked_commit("old.txt", "zorvex\n")
    clone.unchecked_commit("new.txt", "clean\n")

    clone.assert_made("git", "commit", "--amend", "-m", "reworded")


# DEV-AC13, AC 1
def test_an_amended_root_commit_is_checked(empty_clone: Clone) -> None:
    empty_clone.unchecked_commit("notes.txt", "zorvex\n")

    refusal = empty_clone.assert_refused("git", "commit", "--amend", "-m", "reworded")

    assert "a private word" in refusal


def two_branches(clone: Clone, side: str, main_file: str = "other.txt") -> None:
    """A commit on `side` that holds `side` in `notes.txt`, and one on `main` beside it."""
    clone.git("switch", "--quiet", "-c", "side")
    clone.unchecked_commit("notes.txt", side)
    clone.git("switch", "--quiet", "main")
    clone.unchecked_commit(main_file, "from main\n")


@pytest.mark.parametrize(
    "arguments",
    [("-m", "fix the --amend path"), ("-m", "--amend"), ("--message", "--amend")],
    ids=["inside the message", "the whole message", "long option"],
)
# DEV-B13
def test_a_message_that_names_an_option_is_not_read_as_one(
    clone: Clone, arguments: tuple[str, str]
) -> None:
    clone.unchecked_commit("old.txt", "zorvex\n")
    clone.stage("new.txt", "clean\n")

    clone.assert_made("git", "commit", *arguments)


# DEV-AC13, AC 1
def test_a_line_put_back_is_checked_when_the_message_names_an_option(clone: Clone) -> None:
    clone.unchecked_commit("notes.txt", "zorvex\n")
    clone.unchecked_commit("notes.txt", "one\n")
    clone.write("notes.txt", "zorvex\n")

    refusal = clone.assert_refused("git", "commit", "-am", "fix the --amend path")

    assert "notes.txt, line 1" in refusal


# PERS-AC12
def test_a_merge_message_that_names_an_option_changes_nothing(clone: Clone) -> None:
    two_branches(clone, "zorvex\n")

    clone.assert_made("git", "merge", "-m", "fix the --amend path", "side")


# PERS-AC12
def test_a_merge_does_not_report_what_a_parent_holds(clone: Clone) -> None:
    two_branches(clone, "one\ntwo\nthree\nzorvex\n")
    clone.git("switch", "--quiet", "side")
    clone.unchecked_commit("zorvex.txt", "clean\n")
    clone.git("switch", "--quiet", "main")

    clone.assert_made("git", "merge", "--no-edit", "side")


# DEV-AC13, AC 1
def test_a_merge_without_conflicts_is_checked(clone: Clone) -> None:
    two_branches(clone, "one\ntwo\nthree\nfour\n")

    refusal = clone.assert_refused("git", "merge", "-m", "take zorvex", "side")

    assert "a private word in the commit message" in refusal


@pytest.mark.parametrize(
    ("resolved", "made"),
    [("zorvex\nfrom main\n", True), ("zorvex\nfrom main\nvelvet otter\n", False)],
    ids=["a parent holds it", "the resolution writes it"],
)
# PERS-AC12, AC 1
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


# PERS-AC10, PERS-AC11, AC 11
def test_an_allowed_value_passes_at_commit(clone: Clone) -> None:
    clone.stage(".allowed-shapes", f"{BAD_ADDRESS}  # made up\n")
    clone.stage(f"mail/{BAD_ADDRESS}", f"write to {BAD_ADDRESS}\n")

    clone.assert_made(
        "git", "commit", "--author", f"Nobody <{BAD_ADDRESS}>", "-m", f"ask {BAD_ADDRESS}"
    )

    clone.stage(".allowed-shapes", f"{BAD_ADDRESS}\nzorvex  # a listed word\n")
    refusal = clone.assert_refused("git", "commit", "-m", "allow a word")
    assert "a private word in .allowed-shapes, line 2" in refusal


# PERS-AC15, AC 9
@pytest.mark.parametrize("missing", [True, False], ids=["no list", "empty list"])
def test_without_a_list_a_clean_commit_is_made_and_says_so(clone: Clone, missing: bool) -> None:
    clone.list_words()
    if missing:
        (clone.home / ".config" / "homelab" / "private-words.txt").unlink()
    clone.stage("notes.txt", "clean\n")

    said = clone.assert_made("git", "commit", "-m", "a change")

    assert len([line for line in said.splitlines() if "only personal shapes" in line]) == 1


# PERS-AC18, AC 10
def test_an_unusable_entry_stops_the_commit_and_names_its_line(clone: Clone) -> None:
    clone.list_words("zorvex", "*?!*")
    clone.stage("notes.txt", "clean\n")

    refusal = clone.assert_refused("git", "commit", "-m", "a change")

    assert "line 2" in refusal
    assert "?!" not in refusal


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
@pytest.mark.parametrize("arguments", [["zorvex"], ["range", "zorvex"], ["text", "one", "zorvex"]])
def test_a_wrong_argument_exits_2_and_is_not_repeated(
    arguments: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as stop:
        main(arguments)

    assert stop.value.code == 2
    assert "zorvex" not in "".join(capsys.readouterr())


def assert_address_refusal(refusal: str) -> None:
    assert "an email address" in refusal
    # The name GitHub gives the setting that turns its private address on.
    assert "Keep my email addresses private" in refusal
    assert ADDRESS_HINT in refusal.splitlines()
    assert BAD_ADDRESS not in refusal


@pytest.mark.parametrize(
    ("arguments", "env", "role"),
    [
        ((), {"GIT_AUTHOR_EMAIL": BAD_ADDRESS}, "author"),
        (("--author", f"Nobody <{BAD_ADDRESS}>"), {}, "author"),
        ((), {"GIT_COMMITTER_EMAIL": BAD_ADDRESS}, "committer"),
    ],
    ids=["author", "author option", "committer"],
)
# DEV-AC14, DEV-AC15, AC 7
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


# DEV-B14
def test_a_commit_under_the_private_address_is_made(clone: Clone) -> None:
    clone.git("config", "user.email", PRIVATE_ADDRESS)
    clone.stage("notes.txt", "clean\n")

    clone.assert_made("git", "commit", "-m", "a change")


def text_check(clone: Clone, *arguments: str, stdin: str = "") -> subprocess.CompletedProcess[str]:
    command = ("make", "-f", str(REPO_ROOT / "Makefile"), "text-check", *arguments)
    return clone.run(*command, stdin=stdin)


@pytest.mark.parametrize(
    ("text", "found"),
    [("the zorvex\n", True), (f"mail {BAD_ADDRESS}\n", True), ("nothing here\n", False)],
    ids=["word", "shape", "clean"],
)
@pytest.mark.parametrize("from_file", [True, False], ids=["file", "standard input"])
# DEV-AC18, AC 3
def test_make_text_check(clone: Clone, text: str, found: bool, from_file: bool) -> None:
    if from_file:
        clone.write("body.md", text)
        result = text_check(clone, "FILE=body.md")
    else:
        result = text_check(clone, stdin=text)

    assert (result.returncode != 0) is found, output(result)
    assert "zorvex" not in output(result)
    assert BAD_ADDRESS not in output(result)


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("Zórvex\n", True),
        ("Velvet_Otter\n", True),
        ("velvet\notter\n", True),
        ("zorvexes and velvet, otter\n", False),
    ],
    ids=["diacritics", "underscore", "line break", "not the word"],
)
# PERS-AC3, PERS-AC4, PERS-AC5, AC 4
def test_make_text_check_finds_a_word_however_it_is_written(
    clone: Clone, text: str, found: bool
) -> None:
    result = text_check(clone, stdin=text)

    assert (result.returncode != 0) is found, output(result)


@pytest.mark.parametrize(
    ("value", "kind"),
    [
        (BAD_ADDRESS, "an email address"),
        (".".join(("nas", "tail1234", "ts", "net")), "a Tailscale host name"),
        (":".join(f"a{number}" for number in range(6)), "a hardware address"),
        ("/".join(("", "home", "someone")), "a home folder path"),
    ],
    ids=["email", "tailscale", "hardware", "home folder"],
)
# PERS-AC6, PERS-AC7, PERS-AC8, PERS-AC9, AC 6
def test_make_text_check_refuses_each_shape_without_a_list(
    clone: Clone, value: str, kind: str
) -> None:
    (clone.home / ".config" / "homelab" / "private-words.txt").unlink()

    result = text_check(clone, stdin=f"see {value}\n")

    assert result.returncode != 0, output(result)
    assert f"{kind} in line 1 of the text" in output(result)
    assert value not in output(result)


# PERS-AC1, PERS-AC19, AC 8
def test_make_text_check_reads_the_named_list_and_none_that_git_would_take(clone: Clone) -> None:
    named = clone.home / "other.txt"
    named.write_text("# own list\n\nquillet  # a comment\n", encoding="utf-8")
    clone.env["PRIVATE_WORDS_FILE"] = str(named)

    assert text_check(clone, stdin="quillet\n").returncode != 0
    assert text_check(clone, stdin="zorvex\n").returncode == 0

    clone.env["PRIVATE_WORDS_FILE"] = str(clone.write("words.txt", "quillet\n"))
    result = text_check(clone, stdin="clean\n")

    assert result.returncode != 0
    assert "inside the repository" in output(result)


# DEV-AC18, AC 3
def test_make_text_check_takes_no_file_name_from_the_environment(clone: Clone) -> None:
    clone.write("other.md", "clean\n")
    clone.env["FILE"] = "other.md"

    result = text_check(clone, stdin="the zorvex\n")

    assert result.returncode != 0, output(result)
    assert "a private word in line 1 of the text" in output(result)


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


ZERO = "0" * 40


@pytest.fixture
def remote(clone: Clone) -> Path:
    """A bare repository that holds `main` of the clone, as its remote `origin`."""
    folder = clone.folder.parent / "remote.git"
    clone.git("init", "--quiet", "--bare", str(folder))
    clone.git("remote", "add", "origin", str(folder))
    clone.git("push", "--quiet", "--no-verify", "origin", "main")
    return folder


def refs(clone: Clone, folder: Path) -> str:
    return clone.git("--git-dir", str(folder), "for-each-ref")


def assert_push_refused(clone: Clone, remote: Path, *arguments: str) -> str:
    before = refs(clone, remote)
    result = clone.run("git", "push", *arguments)
    assert result.returncode != 0, output(result)
    assert refs(clone, remote) == before
    return output(result)


def assert_pushed(clone: Clone, *arguments: str) -> str:
    result = clone.run("git", "push", *arguments)
    assert result.returncode == 0, output(result)
    return output(result)


def run_push_hook(clone: Clone, url: Path, branch: str) -> subprocess.CompletedProcess[str]:
    """The installed hook with the line git gives it for a new branch."""
    hook = str(clone.folder / ".git" / "hooks" / "pre-push")
    line = f"refs/heads/{branch} {clone.git('rev-parse', branch)} refs/heads/{branch} {ZERO}\n"
    return clone.run(hook, "origin", str(url), stdin=line)


@pytest.mark.parametrize(
    ("name", "text", "message"),
    [
        ("notes.txt", "zorvex\n", "a change"),
        ("zorvex.txt", "clean\n", "a change"),
        ("notes.txt", "clean\n", "about zorvex"),
    ],
    ids=["line", "name", "message"],
)
# DEV-AC16, AC 2
def test_a_push_of_a_word_that_a_later_commit_removes_is_refused(
    clone: Clone, remote: Path, name: str, text: str, message: str
) -> None:
    clone.stage(name, text)
    clone.git("commit", "--quiet", "--no-verify", "-m", message)
    clone.git("rm", "--quiet", "--", name)
    clone.git("commit", "--quiet", "-m", "remove it")

    assert "a private word" in assert_push_refused(clone, remote, "origin", "main")


# DEV-AC16, AC 2
def test_a_push_checks_the_second_of_two_branches(clone: Clone, remote: Path) -> None:
    clone.git("switch", "--quiet", "-c", "source")
    clone.unchecked_commit("side.txt", "zorvex\n")
    clone.git("switch", "--quiet", "-c", "one", "main")
    clone.unchecked_commit("one.txt", "clean\n")
    clone.git("switch", "--quiet", "-c", "two", "main")
    clone.git("cherry-pick", "source")

    refusal = assert_push_refused(clone, remote, "origin", "one", "two")

    assert "side.txt, line 1" in refusal
    assert "zorvex" not in refusal


# DEV-AC16
def test_a_commit_that_the_remote_has_is_not_checked(clone: Clone, remote: Path) -> None:
    clone.unchecked_commit("old.txt", "zorvex\n")
    clone.git("push", "--quiet", "--no-verify", "origin", "main")
    clone.stage("new.txt", "clean\n")
    clone.git("commit", "--quiet", "-m", "more")

    assert_pushed(clone, "origin", "main")


# DEV-AC16
def test_a_push_from_a_work_tree_without_the_package_is_checked(clone: Clone, remote: Path) -> None:
    (clone.folder / PACKAGE / "__main__.py").unlink()
    for folder in (PACKAGE, PACKAGE.parent, PACKAGE.parent.parent):
        (clone.folder / folder).rmdir()
    clone.unchecked_commit("notes.txt", "zorvex\n")

    assert "a private word" in assert_push_refused(clone, remote, "origin", "main")


# DEV-AC16, AC 2
def test_a_commit_of_a_branch_deleted_on_the_remote_is_new(clone: Clone, remote: Path) -> None:
    clone.git("switch", "--quiet", "-c", "side")
    clone.unchecked_commit("side.txt", "zorvex\n")
    clone.git("push", "--quiet", "--no-verify", "origin", "side")
    # Deleted there, while the clone still has its tracking ref.
    clone.git("--git-dir", str(remote), "update-ref", "-d", "refs/heads/side")

    assert "a private word" in assert_push_refused(clone, remote, "origin", "side")


# DEV-AC16
def test_a_remote_ahead_of_the_clone_is_asked_without_changing_a_ref(
    clone: Clone, remote: Path
) -> None:
    clone.unchecked_commit("old.txt", "zorvex\n")
    clone.git("push", "--quiet", "--no-verify", "origin", "main")
    other = str(clone.folder.parent / "other")
    clone.git("clone", "--quiet", "--branch", "main", str(remote), other)
    identity = ("-c", "user.name=Other", "-c", "user.email=other@example.com")
    clone.git("-C", other, *identity, "commit", "--quiet", "--allow-empty", "-m", "ahead")
    clone.git("-C", other, "push", "--quiet", "origin", "main")
    clone.git("switch", "--quiet", "-c", "side")
    clone.unchecked_commit("new.txt", "clean\n")
    before = clone.git("for-each-ref")

    result = run_push_hook(clone, remote, "side")

    # The word is in a commit that only the remote's newer `main` leads to there.
    assert result.returncode == 0, output(result)
    assert clone.git("for-each-ref") == before
    assert not (clone.folder / ".git" / "FETCH_HEAD").exists()


# DEV-AC16, AC 2
def test_all_history_is_new_to_an_empty_remote(clone: Clone) -> None:
    clone.unchecked_commit("old.txt", "zorvex\n")
    clone.unchecked_commit("new.txt", "clean\n")
    empty = clone.folder.parent / "empty.git"
    clone.git("init", "--quiet", "--bare", str(empty))

    refusal = assert_push_refused(clone, empty, str(empty), "main")

    assert "old.txt, line 1" in refusal


def add_local_hook(clone: Clone, name: str, script: str, mode: int = 0o755) -> Path:
    """Another hook of the same kind, beside the installed one."""
    hook = clone.folder / ".git" / "hooks" / f"{name}.local"
    hook.write_text(f"#!/bin/sh\n{script}\n", encoding="utf-8")
    hook.chmod(mode)
    return hook


# DEV-AC26
def test_another_push_hook_runs_first_and_the_check_still_reads_the_push(
    clone: Clone, remote: Path
) -> None:
    hook = add_local_hook(clone, "pre-push", 'echo "$1" > seen.txt; cat >> seen.txt')
    clone.unchecked_commit("notes.txt", "clean\n")
    assert_pushed(clone, "origin", "main")
    seen = (clone.folder / "seen.txt").read_text(encoding="utf-8")
    assert seen.startswith("origin\nrefs/heads/main ")
    assert clone.head() in seen

    clone.unchecked_commit("notes.txt", "zorvex\n")
    assert "a private word" in assert_push_refused(clone, remote, "origin", "main")

    before = hook.read_bytes()
    assert clone.install().returncode == 0
    assert hook.read_bytes() == before


# DEV-AC26
@pytest.mark.parametrize(
    ("script", "mode"), [("exit 1", 0o755), ("exit 0", 0o644)], ids=["fails", "not executable"]
)
def test_a_push_is_refused_when_the_other_hook_does_not_pass(
    clone: Clone, remote: Path, script: str, mode: int
) -> None:
    add_local_hook(clone, "pre-push", script, mode)
    clone.unchecked_commit("notes.txt", "clean\n")

    assert "pre-push.local" in assert_push_refused(clone, remote, "origin", "main")


# DEV-B25
def test_a_push_that_only_deletes_passes_the_other_hook(clone: Clone, remote: Path) -> None:
    add_local_hook(clone, "pre-push", "cat > /dev/null")
    clone.git("push", "--quiet", "--no-verify", "origin", "main:old")

    assert_pushed(clone, "origin", "--delete", "old")

    assert "old" not in refs(clone, remote)


# DEV-B25
def test_another_commit_message_hook_runs_first(clone: Clone) -> None:
    hook = add_local_hook(clone, "commit-msg", 'grep -q ticket "$1"')
    clone.stage("notes.txt", "clean\n")
    assert "commit-msg.local" in clone.assert_refused("git", "commit", "-m", "a change")
    clone.assert_made("git", "commit", "-m", "a ticket")

    hook.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    clone.stage("notes.txt", "zorvex\n")
    assert "a private word" in clone.assert_refused("git", "commit", "-m", "a ticket")


# DEV-B16
def test_a_published_name_can_be_deleted(clone: Clone, remote: Path) -> None:
    clone.git("push", "--quiet", "--no-verify", "origin", "main:zorvex")

    assert_pushed(clone, "origin", "--delete", "zorvex")

    assert "zorvex" not in refs(clone, remote)


# DEV-AC16, AC 2
def test_the_commits_that_a_tag_pushes_are_checked(clone: Clone, remote: Path) -> None:
    clone.unchecked_commit("notes.txt", "zorvex\n")
    clone.git("tag", "-a", "-m", "a release", "v1")

    assert "a private word" in assert_push_refused(clone, remote, "origin", "v1")


# DEV-B16, PERS-AC14
def test_a_remote_that_cannot_be_listed_exits_2(clone: Clone) -> None:
    # git's own error would repeat the address, which here holds a listed word.
    result = run_push_hook(clone, clone.folder.parent / "zorvex-brindle.git", "main")

    assert result.returncode == 2, output(result)
    for part in ("zorvex", "brindle", "fatal", "Traceback"):
        assert part not in output(result)


@pytest.mark.parametrize(
    ("name", "kind", "part"),
    [
        ("topic/zorvex", "a private word", "zorvex"),
        (BAD_ADDRESS, "an email address", "somewhere"),
    ],
    ids=["word", "shape"],
)
@pytest.mark.parametrize("with_commits", [True, False], ids=["new commits", "no new commit"])
# DEV-AC17, PERS-AC13, PERS-AC14, AC 2, AC 5
def test_a_branch_name_with_a_detail_is_refused(
    clone: Clone, remote: Path, name: str, kind: str, part: str, with_commits: bool
) -> None:
    if with_commits:
        clone.unchecked_commit("new.txt", "clean\n")

    refusal = assert_push_refused(clone, remote, "origin", f"main:refs/heads/{name}")

    lines = refusal.splitlines()
    place = f"commit {clone.head()[:10]}, the name of pushed branch 1"
    assert any(kind in line and place in line for line in lines), refusal
    # git itself does not repeat the name when a hook refuses.
    assert part not in refusal


# DEV-B17
def test_the_name_of_a_local_branch_is_not_checked(clone: Clone, remote: Path) -> None:
    clone.git("switch", "--quiet", "-c", "zorvex-work")
    clone.unchecked_commit("new.txt", "clean\n")

    assert_pushed(clone, "origin", "zorvex-work:clean")


# DEV-AC16, DEV-AC15, AC 7
@pytest.mark.parametrize("role", ["author", "committer"])
def test_a_push_of_a_commit_under_a_refused_address_is_refused(
    clone: Clone, remote: Path, role: str
) -> None:
    clone.stage("notes.txt", "clean\n")
    variable = f"GIT_{role.upper()}_EMAIL"
    made = clone.run(
        "git", "commit", "--quiet", "--no-verify", "-m", "a change", **{variable: BAD_ADDRESS}
    )
    assert made.returncode == 0, output(made)

    refusal = assert_push_refused(clone, remote, "origin", "main")

    assert_address_refusal(refusal)
    assert f"commit {clone.head()[:10]}, the {role}'s address" in refusal


# DEV-AC23, AC 14
def test_the_guides_command_has_commits_and_pushes_checked(clone: Clone, remote: Path) -> None:
    guide = (REPO_ROOT / "docs" / "setup-guide.md").read_text(encoding="utf-8")
    assert "\nmake hooks " in guide
    # A new clone of this project: its files are there and no hook of the check is.
    for name in ("Makefile", "scripts/install-hooks.sh", "scripts/personal-details-hook.sh"):
        clone.write(name, (REPO_ROOT / name).read_text(encoding="utf-8"))
    for source in (REPO_ROOT / PACKAGE).glob("*.py"):
        clone.write(str(PACKAGE / source.name), source.read_text(encoding="utf-8"))
    for name in ("commit-msg", "pre-push"):
        (clone.folder / ".git" / "hooks" / name).unlink()

    installed = clone.run("make", "hooks")

    assert installed.returncode == 0, output(installed)
    clone.stage("notes.txt", "zorvex\n")
    assert "a private word" in clone.assert_refused("git", "commit", "-m", "a change")
    clone.git("commit", "--quiet", "--no-verify", "-m", "past the hooks")
    assert "a private word" in assert_push_refused(clone, remote, "origin", "main")


# PERS-AC10, AC 11
def test_an_allowed_value_passes_at_push(clone: Clone, remote: Path) -> None:
    clone.stage(f"mail/{BAD_ADDRESS}", f"write to {BAD_ADDRESS}\n")
    made = clone.run(
        "git",
        "commit",
        "--quiet",
        "--no-verify",
        "-m",
        f"ask {BAD_ADDRESS}",
        GIT_AUTHOR_EMAIL=BAD_ADDRESS,
        GIT_COMMITTER_EMAIL=BAD_ADDRESS,
    )
    assert made.returncode == 0, output(made)
    # The line that allows it comes later: it is read from the pushed tip.
    clone.unchecked_commit(".allowed-shapes", f"{BAD_ADDRESS}  # made up\n")

    assert_pushed(clone, "origin", f"main:refs/heads/{BAD_ADDRESS}")
