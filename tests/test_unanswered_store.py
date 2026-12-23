"""Tests of `case-store.spec.md`: cases in the data folder and `homespeaker unanswered`."""

from __future__ import annotations

import logging
import os
import stat
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from homespeaker import cli
from homespeaker.settings import Settings
from homespeaker.unanswered import WayIn, store
from homespeaker.unanswered.cases import Ability, Case, Cause
from homespeaker.unanswered.store import CaseStore
from tests.conftest import REPO_ROOT

NOW = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)


@pytest.fixture
def data_dir(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = clean_env / "data"
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(folder))
    monkeypatch.setenv("SPEAKER_TIMEZONE", "Europe/Warsaw")
    return folder


def clock(moment: datetime) -> Callable[[], datetime]:
    return lambda: moment


def add_case(
    moment: datetime,
    question: str = "Will it rain tomorrow?",
    *,
    way_in: WayIn = WayIn.SPEAKER,
    ability: Ability | None = Ability.WEATHER,
) -> Case:
    """Keep one case as if it were `moment`, and return it."""
    cases = CaseStore(Settings(), now=clock(moment))
    before = {case.id for case in cases.kept()}
    cases.add(way_in=way_in, cause=Cause.COULD_NOT_HELP, question=question, ability=ability)
    (added,) = [case for case in cases.kept() if case.id not in before]
    return added


def files(data_dir: Path) -> set[str]:
    folder = data_dir / "unanswered"
    return {file.name for file in folder.iterdir()} if folder.is_dir() else set()


def age(file: Path, moment: datetime) -> None:
    os.utime(file, (moment.timestamp(), moment.timestamp()))


def wait_until_gone(file: Path) -> None:
    deadline = time.monotonic() + 30
    while file.exists():
        assert time.monotonic() < deadline, f"{file.name} was not deleted"
        time.sleep(0.01)


# STORE-AC2, AC 5
def test_a_case_is_one_file_that_only_its_owner_reads(data_dir: Path) -> None:
    case = add_case(NOW)

    assert files(data_dir) == {f"{case.id}.json"}
    mode = (data_dir / "unanswered" / f"{case.id}.json").stat().st_mode
    assert stat.S_IMODE(mode) == 0o600


# STORE-AC3, AC 6
def test_keys_are_masked_in_every_text_of_a_case(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "made-up-anthropic-key")
    monkeypatch.setenv("GITHUB_ISSUES_TOKEN", "made-up-github-token")
    cases = CaseStore(Settings())

    cases.add(
        way_in=WayIn.TELEGRAM,
        cause=Cause.MISUNDERSTOOD,
        question="What is made-up-anthropic-key?",
        answer="made-up-github-token is a word I do not know.",
        explanation="It quotes made-up-anthropic-key.",
    )

    (case,) = cases.kept()
    assert case.question == "What is **********?"
    assert case.answer == "********** is a word I do not know."
    assert case.explanation == "It quotes **********."
    (name,) = files(data_dir)
    assert "made-up" not in (data_dir / "unanswered" / name).read_text(encoding="utf-8")


def test_a_folder_that_cannot_be_written_is_warned_about_once(
    data_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    data_dir.mkdir()
    (data_dir / "unanswered").write_text("a file where the folder should be")
    cases = CaseStore(Settings())

    for _ in range(2):
        cases.add(way_in=WayIn.SPEAKER, cause=Cause.FAILED, question="secret words")

    (warning,) = [record for record in caplog.records if record.levelno >= logging.WARNING]
    assert "FileExistsError" in warning.getMessage()
    assert "secret words" not in caplog.text
    assert str(data_dir) not in caplog.text


# STORE-AC4, AC 5
def test_tidy_deletes_what_is_older_than_the_kept_days(data_dir: Path) -> None:
    young = add_case(NOW - timedelta(days=29))
    add_case(NOW - timedelta(days=31))
    folder = data_dir / "unanswered"
    for name in ("old.tmp", "old.json", "young.tmp", "young.json"):
        (folder / name).write_text("cut short")
        age(folder / name, NOW - timedelta(days=31 if name.startswith("old") else 29))

    CaseStore(Settings(), now=clock(NOW)).tidy()

    assert files(data_dir) == {f"{young.id}.json", "young.tmp", "young.json"}


# STORE-AC4, AC 5
def test_kept_leaves_out_old_and_unreadable_files_and_is_oldest_first(data_dir: Path) -> None:
    second = add_case(NOW - timedelta(days=1))
    first = add_case(NOW - timedelta(days=2))
    add_case(NOW - timedelta(days=31))
    (data_dir / "unanswered" / "broken.json").write_text("cut short")

    kept = CaseStore(Settings(), now=clock(NOW)).kept()

    assert [case.id for case in kept] == [first.id, second.id]


@pytest.mark.parametrize(("days", "left"), [("0", 0), ("1", 1)])
# STORE-AC5, AC 5
def test_zero_days_deletes_every_case(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch, days: str, left: int
) -> None:
    add_case(NOW - timedelta(hours=23))
    monkeypatch.setenv("SPEAKER_CASE_DAYS", days)

    CaseStore(Settings(), now=clock(NOW)).tidy()

    assert len(files(data_dir)) == left


# STORE-AC4, AC 5
def test_tidied_deletes_at_once_and_again_while_it_lasts(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    long_ago = datetime.now(UTC) - timedelta(days=31)
    folder = data_dir / "unanswered"
    threads = set(threading.enumerate())

    first = add_case(long_ago)
    with store.tidied(Settings()):
        assert not (folder / f"{first.id}.json").exists()

    monkeypatch.setattr(store, "TIDY_SECONDS", 0.01)
    with store.tidied(Settings()):
        later = add_case(long_ago)
        wait_until_gone(folder / f"{later.id}.json")

    assert set(threading.enumerate()) == threads


# STORE-AC1, AC 7
# STORE-AC6, AC 7
def test_the_command_lists_the_cases_by_group(
    data_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    now = datetime.now(UTC)
    rain = add_case(now - timedelta(days=2))
    snow = add_case(now - timedelta(days=1), "Will it snow?", way_in=WayIn.TELEGRAM)
    old = add_case(now - timedelta(days=31))
    recent = now - timedelta(hours=1)
    cases = CaseStore(Settings(), now=clock(recent))
    cases.add(way_in=WayIn.SPEAKER, cause=Cause.FAILED, stage="agent", kind="TimeoutError")
    (failed,) = [case for case in cases.kept() if case.stage]
    local = recent.astimezone(ZoneInfo("Europe/Warsaw")).strftime("%Y-%m-%d %H:%M")

    assert cli.main(["unanswered"]) == 0

    listed = capsys.readouterr().out.splitlines()
    assert listed[:2] == ["agent, TimeoutError (1)", f"  {failed.id}  {local}  speaker  failed"]
    assert listed[2] == "weather (2)"
    assert [line.split()[0] for line in listed[3:]] == [rain.id, snow.id]
    assert listed[4].endswith("  Telegram  could not help")
    assert old.id not in "\n".join(listed)


# STORE-AC7, AC 7
def test_the_command_shows_one_group_in_full(
    data_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cases = CaseStore(Settings())
    for city in ("Gdansk", "Sopot"):
        cases.add(
            way_in=WayIn.SPEAKER,
            cause=Cause.COULD_NOT_HELP,
            question=f"Rain in {city}?",
            answer=f"I cannot check {city}.",
            ability=Ability.WEATHER,
            explanation=f"No weather for {city}.",
        )
    cases.add(
        way_in=WayIn.TELEGRAM,
        cause=Cause.NOT_TEXT,
        ability=Ability.READING,
        message_kind="photo",
    )

    assert cli.main(["unanswered", "show", "weather"]) == 0

    shown = capsys.readouterr().out
    for case in cases.kept():
        assert (case.id in shown) == (case.ability is Ability.WEATHER)
    for city in ("Gdansk", "Sopot"):
        assert f"Rain in {city}?" in shown
        assert f"I cannot check {city}." in shown
        assert f"No weather for {city}." in shown
    for value in ("speaker", "could not help", "weather"):
        assert value in shown
    assert "photo" not in shown

    assert cli.main(["unanswered", "show", "reading voice messages or photos"]) == 0
    assert "photo" in capsys.readouterr().out


# STORE-AC6, AC 4
def test_the_command_keeps_a_misheard_or_contradicted_case_under_its_ability(
    data_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    causes = (Cause.MISUNDERSTOOD, Cause.CONTRADICTED)
    cases = CaseStore(Settings())
    for cause in causes:
        cases.add(way_in=WayIn.SPEAKER, cause=cause, ability=Ability.WEATHER)
    ids = [case.id for case in cases.kept()]

    assert cli.main(["unanswered"]) == 0

    listed = capsys.readouterr().out.splitlines()
    assert listed[0] == "weather (2)"
    assert sorted(line.split()[0] for line in listed[1:]) == sorted(ids)
    for cause in causes:
        assert any(line.endswith(f"  speaker  {cause}") for line in listed[1:])

    assert cli.main(["unanswered", "show", "weather"]) == 0

    shown = capsys.readouterr().out
    for named in (*ids, *causes, "weather"):
        assert named in shown


# STORE-AC6, AC 7
def test_the_command_says_when_there_is_no_case(
    data_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["unanswered"]) == 0
    assert capsys.readouterr().out == "No cases.\n"


# STORE-AC8, AC 7
def test_deleting_one_case_leaves_the_others(data_dir: Path) -> None:
    now = datetime.now(UTC)
    first, second, third = (add_case(now - timedelta(hours=hours)) for hours in (3, 2, 1))

    assert cli.main(["unanswered", "delete", second.id]) == 0

    assert files(data_dir) == {f"{first.id}.json", f"{third.id}.json"}


# STORE-AC9, AC 7
def test_deleting_all_cases_leaves_none(data_dir: Path) -> None:
    add_case(datetime.now(UTC))
    add_case(datetime.now(UTC), way_in=WayIn.TELEGRAM)

    assert cli.main(["unanswered", "delete", "--all"]) == 0

    assert files(data_dir) == set()


@pytest.mark.parametrize(
    "argv",
    [["show", "music"], ["delete", "20260101-000000-00000000"], ["delete", "../kept"]],
)
# STORE-AC7, AC 7
# STORE-AC8, AC 7
def test_an_unknown_group_or_id_is_refused(
    data_dir: Path, capsys: pytest.CaptureFixture[str], argv: list[str]
) -> None:
    case = add_case(datetime.now(UTC))
    (data_dir / "kept.json").write_text("not a case")

    assert cli.main(["unanswered", *argv]) == 2

    output = capsys.readouterr()
    assert output.out == ""
    assert len(output.err.splitlines()) == 1
    assert files(data_dir) == {f"{case.id}.json"}
    assert (data_dir / "kept.json").exists()


@pytest.mark.parametrize(
    "argv", [[], ["show", "weather"], ["delete", "20260101-000000-00000000"], ["delete", "--all"]]
)
# STORE-AC5, AC 5
def test_with_zero_days_every_form_of_the_command_deletes_the_cases(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch, argv: list[str]
) -> None:
    add_case(datetime.now(UTC))
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")

    cli.main(["unanswered", *argv])

    assert files(data_dir) == set()


# STORE-AC10, AC 14
def test_the_setup_guide_says_what_is_kept() -> None:
    guide = (REPO_ROOT / "docs/setup-guide.md").read_text(encoding="utf-8")
    bot_part = guide.split("\n## The Telegram bot\n")[1].split("\n## ")[0]

    for named in (
        "guests",
        "data folder",
        "homelab_gateway_data",
        "`SPEAKER_CASE_DAYS`",
        "30 by default",
        "homespeaker unanswered",
        "`0` turns the keeping off",
    ):
        assert named in bot_part


# STORE-AC11, AC 8
def test_the_setup_guide_gives_the_commands_for_a_home_without_the_bot() -> None:
    guide = (REPO_ROOT / "docs/setup-guide.md").read_text(encoding="utf-8")
    bot_part = guide.split("\n## The Telegram bot\n")[1].split("\n## ")[0]
    # Each command as it is typed: a comment may follow it on its line.
    typed = {line.split("#")[0].strip() for line in bot_part.splitlines()}
    command = "docker compose --profile gateway exec gateway homespeaker unanswered"

    for arguments in ("", " show weather", " delete <id>", " delete --all"):
        assert command + arguments in typed
