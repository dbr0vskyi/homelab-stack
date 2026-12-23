"""Tests of `feature-requests.spec.md`: feature requests in the data folder."""

from __future__ import annotations

import errno
import logging
import stat
import tempfile
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import NoReturn

import pytest

from homespeaker import cli, tracing
from homespeaker.settings import Settings
from homespeaker.unanswered import WayIn
from homespeaker.unanswered.cases import Ability, Cause
from homespeaker.unanswered.requests import FeatureRequest, RequestStore, State, keep
from homespeaker.unanswered.store import CaseStore, tidied
from tests.conftest import REPO_ROOT

NOW = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)

# Made-up words that stand out in a log line.
TITLE = "Zebrafish alarm"
TEXT = "Wake the quokka at dawn."
WORDS = ("Zebrafish", "quokka")


@pytest.fixture
def data_dir(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = clean_env / "data"
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(folder))
    monkeypatch.setenv("SPEAKER_TIMEZONE", "Europe/Warsaw")
    return folder


def clock(moment: datetime) -> Callable[[], datetime]:
    return lambda: moment


def noted(
    title: str = TITLE,
    text: str = TEXT,
    *,
    ability: str = Ability.TIMERS,
    way_in: str = WayIn.SPEAKER,
    moment: datetime = NOW,
) -> State:
    """Keep one feature request as if it were `moment`, and return what became of it."""
    return keep(
        Settings(),
        title=title,
        what_it_should_do=text,
        ability=ability,
        way_in=way_in,
        now=clock(moment),
    ).state


def listed() -> list[FeatureRequest]:
    return RequestStore(Settings()).kept()


def request_files(data_dir: Path) -> list[Path]:
    folder = data_dir / "feature-requests"
    return sorted(folder.iterdir()) if folder.is_dir() else []


@pytest.mark.parametrize(
    ("ability", "way_in"),
    [
        (Ability.TIMERS, WayIn.SPEAKER),
        ("music", "Telegram"),
        (Ability.OTHER, "speaker"),
    ],
)
# FREQ-AC1, AC 1
def test_a_feature_request_is_kept_with_what_was_asked(
    data_dir: Path, ability: str, way_in: str
) -> None:
    noted(ability=ability, way_in=way_in)

    (request,) = listed()
    assert request.title == TITLE
    assert request.what_it_should_do == TEXT
    assert request.ability == ability
    assert request.way_in == way_in
    assert request.at == NOW
    assert [file.name for file in request_files(data_dir)] == [f"{request.id}.json"]


# FREQ-AC8, AC 1
@pytest.mark.parametrize(("length", "kept"), [(100, 100), (101, 100)])
def test_a_long_title_is_cut(data_dir: Path, length: int, kept: int) -> None:
    title = "a" * (length - 1) + "z"

    noted(title=title)

    (request,) = listed()
    assert request.title == title[:kept]


# FREQ-AC8, AC 1
@pytest.mark.parametrize(("length", "kept"), [(1000, 1000), (1001, 1000)])
def test_a_long_text_is_cut(data_dir: Path, length: int, kept: int) -> None:
    text = "a" * (length - 1) + "z"

    noted(text=text)

    (request,) = listed()
    assert request.what_it_should_do == text[:kept]


# FREQ-AC8, AC 1
def test_white_space_in_front_does_not_use_up_the_length(data_dir: Path) -> None:
    noted(title=" " * 100 + "Timers", text="\n" * 1000 + "Set a timer.")

    (request,) = listed()
    assert request.title == "Timers"
    assert request.what_it_should_do == "Set a timer."


# FREQ-AC9, AC 1
def test_keys_are_masked_also_across_the_cut(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "made-up-anthropic-key")

    noted(title="Say made-up-anthropic-key", text="a" * 995 + "made-up-anthropic-key")

    (request,) = listed()
    assert request.title == "Say **********"
    assert request.what_it_should_do == "a" * 995 + "*****"
    (file,) = request_files(data_dir)
    assert "made-" not in file.read_text(encoding="utf-8")


# FREQ-AC10, AC 1
def test_only_the_owner_of_a_file_reads_a_feature_request(data_dir: Path) -> None:
    noted()

    (file,) = request_files(data_dir)
    assert stat.S_IMODE(file.stat().st_mode) == 0o600


# FREQ-AC11, AC 1
def test_a_write_cut_before_its_end_leaves_no_feature_request(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def cut(*_args: object) -> NoReturn:
        raise OSError

    with monkeypatch.context() as patched:
        patched.setattr(Path, "replace", cut)
        assert noted() is State.FAILED

    assert [file for file in request_files(data_dir) if file.suffix == ".json"] == []


# FREQ-AC11, AC 1
def test_what_is_half_written_is_not_listed(
    data_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    noted()
    folder = data_dir / "feature-requests"
    (folder / "leftover.tmp").write_text('{"id": "cut')
    (folder / "20260101-000000-00000000.json").write_text('{"id": "cut')
    caplog.set_level(logging.DEBUG)

    assert [request.title for request in listed()] == [TITLE]
    assert caplog.records == []


def test_feature_requests_are_listed_the_oldest_first(data_dir: Path) -> None:
    noted("second", moment=NOW)
    noted("first", moment=NOW - timedelta(days=1))

    assert [request.title for request in listed()] == ["first", "second"]


# FREQ-AC2, FREQ-AC3, AC 2 (pytest-socket fails any network request)
def test_the_first_of_an_ability_and_every_other_are_noted(data_dir: Path) -> None:
    assert not data_dir.exists()

    assert noted(ability=Ability.TIMERS) is State.NOTED
    assert noted(ability=Ability.MUSIC) is State.NOTED
    assert noted(ability=Ability.OTHER) is State.NOTED
    assert noted(ability=Ability.OTHER) is State.NOTED


# FREQ-AC4, AC 2
def test_a_further_one_for_an_ability_is_known_and_kept(data_dir: Path) -> None:
    CaseStore(Settings()).add(way_in=WayIn.SPEAKER, cause=Cause.LACKED, ability=Ability.MUSIC)

    assert noted(ability=Ability.MUSIC) is State.NOTED
    assert noted(ability=Ability.MUSIC) is State.KNOWN
    assert len(listed()) == 2


# FREQ-AC3, AC 2
def test_a_deleted_feature_request_no_longer_counts(data_dir: Path) -> None:
    noted()
    (request,) = listed()
    assert RequestStore(Settings()).delete(request.id)

    assert noted() is State.NOTED


# FREQ-AC3, AC 2
def test_with_zero_kept_days_a_feature_request_is_noted(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")

    assert noted() is State.NOTED
    assert len(listed()) == 1


def check_failure(caplog: pytest.LogCaptureFixture, data_dir: Path, kind: str) -> None:
    """One warning names the type of the failure, and nothing of the request or a path."""
    (warning,) = [record for record in caplog.records if record.levelno >= logging.WARNING]
    assert warning.getMessage().endswith(f": {kind}")
    assert warning.exc_info is None
    for word in (*WORDS, str(data_dir), "No space left", "gardening"):
        assert word not in caplog.text


# FREQ-AC5, FREQ-AC7, FREQ-AC18, AC 2
def test_a_file_where_the_data_folder_should_be_is_failed(
    data_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    data_dir.write_text("a file where the folder should be")
    caplog.set_level(logging.DEBUG)

    assert noted() is State.FAILED

    (warning,) = [record for record in caplog.records if record.levelno >= logging.WARNING]
    kind = warning.getMessage().rsplit(": ", 1)[-1]
    assert kind in ("FileExistsError", "NotADirectoryError")
    check_failure(caplog, data_dir, kind)


# FREQ-AC5, FREQ-AC7, FREQ-AC18, AC 2
def test_a_full_disk_is_failed(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def full(*_args: object, **_kwargs: object) -> NoReturn:
        raise OSError(errno.ENOSPC, "No space left on device", str(data_dir))

    monkeypatch.setattr(tempfile, "mkstemp", full)
    caplog.set_level(logging.DEBUG)

    assert noted() is State.FAILED

    check_failure(caplog, data_dir, "OSError")
    assert listed() == []


@pytest.mark.parametrize(
    ("title", "text", "ability", "way_in"),
    [
        ("", TEXT, "timers", "speaker"),
        ("   ", TEXT, "timers", "speaker"),
        (TITLE, "", "timers", "speaker"),
        (TITLE, " \n\t", "timers", "speaker"),
        (TITLE, TEXT, "gardening", "speaker"),
        (TITLE, TEXT, "timers", "pigeon"),
    ],
)
# FREQ-AC6, FREQ-AC7, FREQ-AC18, AC 2
def test_blank_and_unknown_values_are_refused(
    data_dir: Path,
    caplog: pytest.LogCaptureFixture,
    title: str,
    text: str,
    ability: str,
    way_in: str,
) -> None:
    caplog.set_level(logging.DEBUG)

    assert noted(title, text, ability=ability, way_in=way_in) is State.FAILED

    check_failure(caplog, data_dir, "ValueError")
    assert "pigeon" not in caplog.text
    assert listed() == []


# AC 2
def test_a_character_that_cannot_be_written_is_failed(data_dir: Path) -> None:
    assert noted(title="\ud800") is State.FAILED
    assert listed() == []


# FREQ-AC18, AC 2
def test_keeping_puts_no_word_into_a_log_line_or_a_trace(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("PHOENIX_API_KEY", "made-up-phoenix-key")
    senders: list[Settings] = []
    monkeypatch.setattr(tracing, "make_exporter", senders.append)
    caplog.set_level(logging.DEBUG)

    assert noted() is State.NOTED
    assert noted() is State.KNOWN

    for word in WORDS:
        assert word not in caplog.text
    assert senders == []


# FREQ-AC12, AC 6
def test_a_feature_request_outlives_the_cases(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "30")
    noted(moment=datetime.now(UTC) - timedelta(days=31))

    for days in ("30", "0"):
        monkeypatch.setenv("SPEAKER_CASE_DAYS", days)
        CaseStore(Settings()).tidy()
        assert len(listed()) == 1
        with tidied(Settings()):
            assert len(listed()) == 1

    CaseStore(Settings()).delete_all()

    assert len(listed()) == 1


def command(*argv: str) -> int:
    return cli.main(["unanswered", "requests", *argv])


def add_case() -> None:
    CaseStore(Settings()).add(
        way_in=WayIn.SPEAKER,
        cause=Cause.COULD_NOT_HELP,
        question="Will it snow on the walrus?",
        ability=Ability.WEATHER,
    )


def case_files(data_dir: Path) -> list[Path]:
    return list((data_dir / "unanswered").glob("*.json"))


# FREQ-AC13, AC 6
def test_the_command_lists_every_feature_request_and_no_case(
    data_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    noted(moment=NOW - timedelta(days=1))
    noted("Second wish", "Do the other thing.", ability=Ability.OTHER, way_in=WayIn.TELEGRAM)
    add_case()
    first, second = listed()

    assert command() == 0

    assert capsys.readouterr().out.splitlines() == [
        f"id: {first.id}",
        "at: 2026-02-28 13:00",
        "way in: speaker",
        "ability: timers",
        f"title: {TITLE}",
        f"what it should do: {TEXT}",
        "",
        f"id: {second.id}",
        "at: 2026-03-01 13:00",
        "way in: Telegram",
        "ability: other",
        "title: Second wish",
        "what it should do: Do the other thing.",
    ]


# FREQ-AC13, AC 6
def test_the_command_says_when_there_is_no_feature_request(
    data_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    add_case()

    assert command() == 0

    assert capsys.readouterr().out == "No feature requests.\n"


# FREQ-AC14, AC 6
def test_deleting_one_feature_request_leaves_the_others(data_dir: Path) -> None:
    for days, title in enumerate(("third", "second", "first")):
        noted(title, moment=NOW - timedelta(days=days))
    middle = listed()[1]

    assert command("delete", middle.id) == 0

    assert [request.title for request in listed()] == ["first", "third"]


# FREQ-AC15, AC 6
def test_deleting_all_feature_requests_keeps_the_cases(data_dir: Path) -> None:
    noted()
    noted()
    add_case()

    assert command("delete", "--all") == 0

    assert listed() == []
    assert len(case_files(data_dir)) == 1


# AC 6
@pytest.mark.parametrize("request_id", ["20260101-000000-00000000", "../x"])
def test_an_unknown_feature_request_is_refused(
    data_dir: Path, capsys: pytest.CaptureFixture[str], request_id: str
) -> None:
    noted()
    (data_dir / "x.json").write_text("not a feature request")

    assert command("delete", request_id) == 2

    output = capsys.readouterr()
    assert output.out == ""
    assert output.err == f"No feature request has the id {request_id}.\n"
    assert len(listed()) == 1
    assert (data_dir / "x.json").exists()


def test_the_help_of_the_command_names_feature_requests(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit):
        cli.main(["--help"])

    assert "feature requests" in " ".join(capsys.readouterr().out.split())


# FREQ-AC19
def test_listing_puts_no_word_into_a_log_line(
    data_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "DEBUG")
    noted()
    caplog.set_level(logging.DEBUG)

    assert command() == 0

    assert TITLE in capsys.readouterr().out
    for word in WORDS:
        assert word not in caplog.text


# STORE-AC5, FREQ-AC12, AC 6
def test_with_zero_days_the_command_deletes_the_cases_and_lists_the_requests(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    add_case()
    noted()
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")

    assert command() == 0

    assert case_files(data_dir) == []
    assert f"title: {TITLE}" in capsys.readouterr().out


# FREQ-AC12, AC 6
def test_deleting_all_cases_leaves_the_feature_requests_listed(
    data_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    add_case()
    noted()

    assert cli.main(["unanswered", "delete", "--all"]) == 0
    assert command() == 0

    assert case_files(data_dir) == []
    assert f"title: {TITLE}" in capsys.readouterr().out


def guide_part() -> str:
    """The setup guide's part on feature requests, inside the part on the Telegram bot."""
    guide = (REPO_ROOT / "docs/setup-guide.md").read_text(encoding="utf-8")
    bot_part = guide.split("\n## The Telegram bot\n")[1].split("\n## ")[0]
    return bot_part.split("\n### Feature requests\n")[1].split("\n### ")[0]


# FREQ-AC16, AC 6
def test_the_setup_guide_says_how_long_a_feature_request_stays() -> None:
    part = guide_part()

    for named in (
        "data folder",
        "`feature-requests/`",
        "until you delete it",
        "No number of days deletes",
        "With `SPEAKER_CASE_DAYS=0` they are still kept, told to you and given issues",
    ):
        assert named in part


# FREQ-AC17, AC 6
def test_the_setup_guide_gives_the_commands_for_feature_requests() -> None:
    # Each command as it is typed: a comment may follow it on its line.
    typed = {line.split("#")[0].strip() for line in guide_part().splitlines()}

    for service in ("telegram", "gateway"):
        start = f"docker compose --profile {service} exec {service} homespeaker unanswered requests"
        for arguments in ("", " delete <id>", " delete --all"):
            assert start + arguments in typed
