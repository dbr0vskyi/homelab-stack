"""Finding a personal detail in a text (personal-details.spec.md).

Every word here is made up, and every value of a shape is put together from parts
while the test runs, so no tracked file holds one (DEV-B19).
"""

import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from homespeaker.personal_details import report, shapes, words
from homespeaker.personal_details.shapes import Shape

# The line of a refusal that says which address to set.
ADDRESS_HINT = (
    "Then set the address that page shows: git config user.email "
    "'<your GitHub number and name>@users.noreply.github.com'"
)

DEFAULT_LIST = Path(".config/homelab/private-words.txt")


def address(local: str, *domain: str) -> str:
    return "@".join((local, ".".join(domain)))


def host(*names: str) -> str:
    return ".".join((*names, "ts", "net"))


def pairs(count: int, separator: str = ":") -> str:
    return separator.join(f"a{number}" for number in range(count))


def home_path(folder: str, user: str) -> str:
    return "/".join(("", folder, user))


@pytest.fixture(autouse=True)
def home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """A made-up home folder, so the developer's list and repository are never read."""
    for name in [name for name in os.environ if name.startswith("GIT_")]:
        monkeypatch.delenv(name)
    monkeypatch.delenv("PRIVATE_WORDS_FILE", raising=False)
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    # A temporary folder inside some repository must not count as one.
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    folder = tmp_path / "home"
    folder.mkdir()
    monkeypatch.setenv("HOME", str(folder))
    monkeypatch.chdir(tmp_path)
    return folder


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def listed(home: Path, *entries: str) -> words.WordList:
    write(home / DEFAULT_LIST, "".join(f"{entry}\n" for entry in entries))
    return words.load_word_list()


# PERS-AC1, AC 8
@pytest.mark.parametrize("variable", [None, ""])
def test_without_the_variable_the_file_in_the_home_folder_is_read(
    monkeypatch: pytest.MonkeyPatch, home: Path, variable: str | None
) -> None:
    if variable is not None:
        monkeypatch.setenv("PRIVATE_WORDS_FILE", variable)

    assert listed(home, "zorvex").find("a zorvex") == [1]


# PERS-AC1, AC 8
@pytest.mark.parametrize("named", ["{tmp}/lists/own.txt", "lists/own.txt", "~/own.txt"])
def test_the_variable_names_the_only_list_read(
    monkeypatch: pytest.MonkeyPatch, home: Path, tmp_path: Path, named: str
) -> None:
    write(home / DEFAULT_LIST, "zorvex\n")
    write(tmp_path / "lists" / "own.txt", "quillet\n")
    write(home / "own.txt", "quillet\n")
    monkeypatch.setenv("PRIVATE_WORDS_FILE", named.format(tmp=tmp_path))

    assert words.load_word_list().find("zorvex\nquillet") == [2]


# PERS-AC2
def test_comments_and_blank_lines_give_no_entry(home: Path) -> None:
    found = listed(home, "zorvex  # a neighbour", "quillet#9", "# brindle", "", "   ")

    assert len(found.patterns) == 2
    assert found.find("zorvex\nquillet#9\nbrindle\nquillet\nneighbour") == [1, 2]


# PERS-AC15, AC 9
@pytest.mark.parametrize("text", [None, "", "# nothing yet\n\n"])
def test_without_an_entry_one_line_says_only_shapes_were_checked(
    home: Path, text: str | None
) -> None:
    if text is not None:
        write(home / DEFAULT_LIST, text)

    found = words.load_word_list()
    notice = report.notice(found)

    assert notice is not None
    assert "\n" not in notice
    assert "only personal shapes were checked" in notice
    assert "~/.config/homelab/private-words.txt" in notice
    assert "PRIVATE_WORDS_FILE" in notice
    assert str(home) not in notice
    value = address("nobody", "somewhere", "dev")
    assert report.Checker(found).text(value) != []


def test_with_an_entry_there_is_no_such_line(home: Path) -> None:
    assert report.notice(listed(home, "zorvex")) is None


# PERS-AC16
def test_a_named_list_that_is_missing_fails(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("PRIVATE_WORDS_FILE", str(tmp_path / "velvet-otter.txt"))

    with pytest.raises(words.ListError) as failure:
        words.load_word_list()

    message = str(failure.value)
    assert "PRIVATE_WORDS_FILE" in message
    assert "missing" in message
    assert "velvet-otter" not in message
    assert str(tmp_path) not in message


# PERS-AC17, AC 10
def test_a_list_that_cannot_be_read_fails(home: Path) -> None:
    # A folder in the list's place. Taking away the read right would not stop root,
    # which is the user in many containers.
    (home / DEFAULT_LIST).mkdir(parents=True)

    with pytest.raises(words.ListError) as failure:
        words.load_word_list()

    assert str(home) not in str(failure.value)


# PERS-AC17, AC 10
def test_a_list_that_is_not_utf8_fails_with_the_line_number(home: Path) -> None:
    path = write(home / DEFAULT_LIST, "")
    path.write_bytes(b"zorvex\nquillet\nbrin\xffdle\n")

    with pytest.raises(words.ListError) as failure:
        words.load_word_list()

    assert "line 3" in str(failure.value)
    assert "brin" not in str(failure.value)


# PERS-AC18, AC 10
def test_an_entry_of_punctuation_only_fails_with_the_line_number(home: Path) -> None:
    with pytest.raises(words.ListError) as failure:
        listed(home, "zorvex", "*?!*")

    assert "line 2" in str(failure.value)
    assert "?!" not in str(failure.value)


# PERS-AC18, AC 10
@pytest.mark.parametrize("entry", ["brimtok*", "*brimtok*", "brimtok *  # a comment"])
def test_an_entry_that_ends_with_the_mark_fails_with_the_line_number(
    home: Path, entry: str
) -> None:
    with pytest.raises(words.ListError) as failure:
        listed(home, "zorvex", entry)

    assert "line 2" in str(failure.value)
    assert "brimtok" not in str(failure.value)


# PERS-B18
def test_an_entry_with_the_mark_and_a_digit_is_used(home: Path) -> None:
    assert listed(home, "*a7").find("xa7y") == [1]


def git(folder: Path, *arguments: str) -> None:
    identity = ["-c", "user.name=Tester", "-c", "user.email=tester@example.com"]
    subprocess.run(["git", *identity, *arguments], cwd=folder, check=True, capture_output=True)


def put_an_old_git_first(monkeypatch: pytest.MonkeyPatch, folder: Path) -> None:
    """A `git` that, as before 2.36, does not know `-z` for `worktree list`."""
    real = shutil.which("git")
    script = write(
        folder / "git",
        f'#!/bin/sh\ncase "$*" in "worktree list"*" -z"*) exit 129 ;; esac\nexec "{real}" "$@"\n',
    )
    script.chmod(0o755)
    monkeypatch.setenv("PATH", f"{folder}{os.pathsep}{os.environ['PATH']}")


# PERS-AC19, AC 8
@pytest.mark.parametrize("old_git", [False, True], ids=["this git", "git before 2.36"])
def test_a_list_in_the_clone_is_read_only_when_git_ignores_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, old_git: bool
) -> None:
    if old_git:
        put_an_old_git_first(monkeypatch, tmp_path / "bin")
    clone = tmp_path / "clone"
    clone.mkdir()
    git(clone, "init", "-b", "main")
    write(clone / ".gitignore", "local/\n")
    git(clone, "add", ".gitignore")
    git(clone, "commit", "-m", "start")
    other = tmp_path / "other"
    git(clone, "worktree", "add", str(other))
    bare = write(clone / "words.txt", "zorvex\n")
    ignored = write(clone / "local" / "words.txt", "zorvex\n")

    for folder in (clone, other):
        monkeypatch.chdir(folder)
        monkeypatch.setenv("PRIVATE_WORDS_FILE", str(bare))
        with pytest.raises(words.ListError) as failure:
            words.load_word_list()
        assert "inside the repository" in str(failure.value)
        assert str(tmp_path) not in str(failure.value)

        monkeypatch.setenv("PRIVATE_WORDS_FILE", str(ignored))
        assert words.load_word_list().find("zorvex") == [1]


@pytest.mark.parametrize(
    ("entry", "written"),
    [
        ("zórvex", "ZORVEX"),
        ("zorvex", "Zórvex"),
        ("zorvex", "Zo\u0301rvex"),
        ("żółw", "ZOLW"),
        ("lddohti", "łđðøħŧı"),
        ("lddoht", "ŁĐÐØĦŦ"),
        ("aeoeth", "ÆŒÞ"),
        ("strasse", "Straße"),
    ],
)
# PERS-AC3, AC 4
def test_case_and_diacritics_make_no_difference(home: Path, entry: str, written: str) -> None:
    assert listed(home, entry).find(f"one\n{written} two") == [2]


# PERS-AC4, AC 4
@pytest.mark.parametrize("entry", ["velvet otter", "velvet-otter", "Velvet_Otter"])
@pytest.mark.parametrize("between", [" ", "\t", "-", "_", "\n", "\r\n", " \n  "])
def test_a_phrase_is_found_across_its_separators(home: Path, entry: str, between: str) -> None:
    assert listed(home, entry).find(f"one\nvelvet{between}otter") == [2]


# PERS-AC4
@pytest.mark.parametrize("text", ["velvet, otter", "otter velvet", "velvetotter"])
def test_a_phrase_is_not_found_otherwise(home: Path, text: str) -> None:
    assert listed(home, "velvet otter").find(text) == []


@pytest.mark.parametrize(
    ("entry", "text", "lines"),
    [
        ("zor", "zorvex\nzor7\nazor", []),
        ("*zor", "zorvex\nzor7\nazor", [1, 2, 3]),
        ("zor", "my_zor.txt", [1]),
        ("zor", "(zor)\nzor", [1, 2]),
    ],
)
# PERS-AC5, AC 4
def test_a_part_of_a_longer_word_needs_the_mark(
    home: Path, entry: str, text: str, lines: list[int]
) -> None:
    assert listed(home, entry).find(text) == lines


@pytest.mark.parametrize(
    "value",
    [
        address("nobody", "somewhere", "dev"),
        address("a.b+c%d_e-f", "mail", "somewhere", "dev"),
        address("nobody", "mail", "example", "org"),
        address("nobody", "example", "org", "dev"),
        address("nobody", "xn--bcher-kva", "xn--p1ai"),
        address("someone", "anthropic", "com"),
    ],
)
# PERS-AC6, AC 6
def test_an_email_address_is_reported(value: str) -> None:
    assert shapes.find(f"one\nwrite to <{value}>.") == [(Shape.EMAIL, 2)]


@pytest.mark.parametrize(
    "text",
    [
        "nobody@example.com",
        "nobody@EXAMPLE.org",
        "nobody@example.net",
        "1+nobody@users.noreply.github.com",
        "noreply@anthropic.com",
        "nobody@localhost",
        "setup-python@v5.6.0",
    ],
)
# PERS-AC6, AC 6
def test_an_allowed_or_unfinished_address_is_not_reported(text: str) -> None:
    assert shapes.find(text) == []


@pytest.mark.parametrize(
    "value",
    [
        host("box", "tail1234"),
        host("box"),
        host("<pi-name>", "tail1234"),
        host("box", "<tailnet-name>"),
    ],
)
# PERS-AC7, AC 6
def test_a_written_out_tailscale_host_name_is_reported(value: str) -> None:
    assert shapes.find(f"https://{value}:8443/") == [(Shape.TAILSCALE, 1)]


@pytest.mark.parametrize(
    "text",
    [
        "<pi-name>.<tailnet-name>.ts.net",
        "<your machine>.ts.net",
        "pi-name.tailnet-name.ts.net",
        "your-machine.your-tailnet.ts.net",
        "example.ts.net",
        "a name ending in .ts.net",
        "box.ts.network",
    ],
)
# PERS-AC7, AC 6
def test_a_placeholder_host_name_is_not_reported(text: str) -> None:
    assert shapes.find(text) == []


# PERS-AC8, AC 6
@pytest.mark.parametrize("value", [pairs(6), pairs(6, "-"), pairs(6).upper()])
def test_a_hardware_address_is_reported(value: str) -> None:
    assert shapes.find(f"one\nMAC:{value}, seen") == [(Shape.HARDWARE, 2)]


@pytest.mark.parametrize(
    "text",
    [pairs(5), pairs(5, "-"), pairs(5) + "-a5", pairs(7), pairs(16), pairs(6, "."), "12:30:45"],
)
# PERS-AC8
def test_another_run_of_pairs_is_not_a_hardware_address(text: str) -> None:
    assert shapes.find(text) == []


@pytest.mark.parametrize(
    "value",
    [
        home_path("home", "zed"),
        home_path("Users", "zed.q-1_x"),
        "file://" + home_path("home", "zed") + "/notes.",
        home_path("Users", "Pi2"),
        # Glued to a compiler's or Docker's flag, and in a link that opens a file.
        "-I" + home_path("Users", "zed") + "/include",
        "-L" + home_path("home", "zed") + "/lib",
        "-isystem" + home_path("Users", "zed"),
        "vscode://file" + home_path("Users", "zed") + "/notes.py:3",
        "sftp://box" + home_path("home", "zed"),
    ],
)
# PERS-AC9, AC 6
def test_a_home_folder_of_an_unknown_user_is_reported(value: str) -> None:
    assert shapes.find(f"cd {value}") == [(Shape.HOME, 1)]


@pytest.mark.parametrize(
    "text",
    [
        *(
            home_path(folder, user) + "/file"
            for folder in ("home", "Users")
            for user in ("pi", "gateway", "nonroot", "user", "username", "you", "alice", "bob")
        ),
        "~/.config/homelab",
        "/home/ and /Users/.",
        "/home/<user>/notes",
        "docs" + home_path("home", "zed"),
        "~" + home_path("home", "zed"),
        # A folder of a relative path, and a page of a website.
        "my-docs" + home_path("home", "zed"),
        "./docs" + home_path("home", "zed"),
        "https://example.com" + home_path("home", "zed"),
        "HTTP://example.com" + home_path("home", "zed"),
        "-I" + home_path("home", "pi") + "/include",
    ],
)
# PERS-AC9, AC 6
def test_a_listed_user_or_no_user_is_not_reported(text: str) -> None:
    assert shapes.find(text) == []


# DEV-B20: one long token, such as a minified line, must not stall the commit check.
@pytest.mark.parametrize("unit", ["a", "ab.", "a+"], ids=["letters", "dotted names", "plus signs"])
def test_a_long_run_of_characters_is_searched_in_time(unit: str) -> None:
    run = (unit * 100_000)[:100_000]
    # The `z` is a name before the ending where the run itself ends with a `+`.
    text = "\n".join((run, f"{run}@{'.'.join(('somewhere', 'dev'))}", host(f"{run}z")))

    start = time.perf_counter()
    found = shapes.find(text)

    # A generous limit: a search whose time grows with the square of the run takes a minute.
    assert time.perf_counter() - start < 10
    assert found == [(Shape.EMAIL, 2), (Shape.TAILSCALE, 3)]


@pytest.mark.parametrize(
    ("text", "shape", "values"),
    [
        (f"see <https://{host('box', 'tail1234')}/>.", Shape.TAILSCALE, [host("box", "tail1234")]),
        (f"<{host('box')}>.", Shape.TAILSCALE, [host("box")]),
        (f"cube.<{host('box')}>.{host()}", Shape.TAILSCALE, [f"cube.<{host('box')}>.{host()}"]),
        (f"=>.{host('box')}", Shape.TAILSCALE, [host("box")]),
        (f"{host('box')}.{host('cube')}", Shape.TAILSCALE, [f"{host('box')}.{host('cube')}"]),
        (
            f"{address('one', 'somewhere', 'dev')}%{address('two', 'else', 'dev')}",
            Shape.EMAIL,
            [address("one", "somewhere", "dev"), "%" + address("two", "else", "dev")],
        ),
    ],
    ids=["a link", "in brackets", "brackets in a name", "a stray >", "two endings", "glued"],
)
# PERS-AC6, PERS-AC7, PERS-AC10: where each value starts and ends, which an allow line
# has to write out.
def test_a_value_is_found_whatever_stands_around_it(
    text: str, shape: Shape, values: list[str]
) -> None:
    assert shapes.find(text) == [(shape, 1)] * len(values)
    assert shapes.find(text, "\n".join(values)) == []


@pytest.mark.parametrize(
    ("allowed", "others"),
    [
        (
            address("Nobody", "somewhere", "dev"),
            [address("nobody", "somewhere", "dev"), address("other", "somewhere", "dev")],
        ),
        (host("box", "tail1234"), [host("Box", "tail1234"), host("cube", "tail1234")]),
        (pairs(6), [pairs(6).upper(), pairs(6, "-")]),
        (home_path("home", "zed"), [home_path("home", "Zed"), home_path("Users", "zed")]),
    ],
)
# PERS-AC10, AC 11
def test_an_allow_line_removes_exactly_that_value(allowed: str, others: list[str]) -> None:
    allow_text = f"# made up\n\n{allowed}  # a reason\n"

    assert shapes.find(f"{allowed} {allowed}/file", allow_text) == []
    for other in others:
        assert [line for _, line in shapes.find(f"{allowed}\n{other}", allow_text)] == [2]


# PERS-AC10, AC 11
def test_an_allowed_home_folder_is_allowed_after_a_flag_and_in_a_link() -> None:
    allowed = home_path("Users", "zed")
    text = f"-I{allowed}/include vscode://file{allowed}/notes"

    assert shapes.find(text, allowed) == []


# PERS-AC10, AC 11
def test_an_allowed_value_is_reported_in_no_place(home: Path) -> None:
    value = address("nobody", "somewhere", "dev")
    checker = report.Checker(words.load_word_list(), f"{value}\n")

    assert checker.lines(value, value, 1, 1) == []
    assert checker.file_name(value, 1, 1) == []
    assert checker.message(value) == []
    assert checker.address("author", value) == []
    assert checker.branch(value, 1) == []
    assert checker.text(value) == []


# PERS-AC11, AC 11
def test_no_allow_line_allows_a_listed_word(home: Path) -> None:
    value = address("zorvex", "somewhere", "dev")
    checker = report.Checker(listed(home, "zorvex"), f"{value}\nzorvex\n")

    for text in (value, "zorvex"):
        output = report.render(checker.text(text))
        assert "a private word" in output
        assert "an email address" not in output


# PERS-AC13, PERS-AC14, AC 5
def test_a_report_names_the_kind_and_the_place_and_repeats_nothing(home: Path) -> None:
    checker = report.Checker(listed(home, "zorvex", "*quillet"))
    value = address("nobody", "somewhere", "dev")
    word_line = "the zorvex brindle"
    value_line = f"mail {value} brindle"
    commit = "0123456789abcdef0123456789abcdef01234567"

    findings = [
        *checker.lines(f"one\n{word_line}", "docs/notes.md", 1, 2, first_line=3),
        *checker.message(f"subject\n\n{value_line}", commit=commit),
        *checker.file_name("docs/zorvex-brindle.md", 2, 7),
        *checker.lines(value_line, "docs/aquillet.md", 3, 7),
        *checker.branch("topic/zorvex-brindle", 2, commit=commit),
        *checker.address("author", value),
        *checker.address("committer", value, commit=commit),
        *checker.text(f"one\n{word_line}"),
    ]
    output = report.render(findings)

    for part in ("zorvex", "quillet", "brindle", value, "nobody", "topic/"):
        assert part not in output
    lines = output.splitlines()

    def has(*parts: str) -> bool:
        return any(all(part in line for part in parts) for line in lines)

    assert has("a private word", "docs/notes.md", "line 4")
    assert has("an email address", "0123456789", "commit message", "line 3")
    assert has("a private word", "name", "not shown", "changed file 2 of 7")
    assert has("an email address", "not shown", "changed file 3 of 7", "line 1")
    assert has("a private word", "0123456789", "pushed branch 2")
    assert has("an email address", "author's address")
    assert has("an email address", "0123456789", "committer's address")
    assert has("a private word", "line 2", "text")
    assert ADDRESS_HINT in lines


# PERS-B13
def test_each_shape_is_named_and_one_place_is_reported_once(home: Path) -> None:
    checker = report.Checker(words.load_word_list())
    values = [host("box", "tail1234"), pairs(6), home_path("home", "zed")]

    findings = checker.text(" ".join(values))
    output = report.render([*findings, *findings])

    assert len(output.splitlines()) == 3
    for kind in ("a Tailscale host name", "a hardware address", "a home folder path"):
        assert kind in output
    for value in values:
        assert value not in output
    assert "git config" not in output


def test_an_address_is_not_searched_for_words(home: Path) -> None:
    checker = report.Checker(listed(home, "zorvex"))

    assert checker.address("author", "zorvex@example.com") == []


# PERS-AC14, AC 5
def test_an_unexpected_error_shows_its_type_only() -> None:
    message = report.failure(ValueError("zorvex brindle"))

    assert "ValueError" in message
    assert "zorvex" not in message
    assert "\n" not in message
