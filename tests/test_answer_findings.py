"""Tests of `answer-findings.spec.md`: what the home keeps of a reading of a conversation."""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from homespeaker import cli
from homespeaker.conversation import Exchange
from homespeaker.marked import store
from homespeaker.marked.answers import (
    Details,
    Finding,
    KeptAnswer,
    Reason,
    SignKind,
    Verdict,
    details_of,
)
from homespeaker.marked.store import AnswerStore
from homespeaker.records import ToolCall
from homespeaker.settings import Settings
from homespeaker.unanswered import WayIn

NOW = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
CHAT = "telegram-4242424"
HOUR = timedelta(hours=1)
DAY = timedelta(days=1)
SENTENCE = "The person corrected the first answer."


@pytest.fixture
def data_dir(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = clean_env / "data"
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(folder))
    return folder


class Clock:
    """A clock that a test sets."""

    def __init__(self) -> None:
        self.at = NOW

    def __call__(self) -> datetime:
        return self.at


def answers(clock: Callable[[], datetime] | None = None) -> AnswerStore:
    return AnswerStore(Settings(), now=clock or (lambda: NOW))


def details(question: str = "Will it rain tomorrow?", way_in: WayIn = WayIn.TELEGRAM) -> Details:
    return details_of(
        asked_at=NOW - timedelta(seconds=20),
        way_in=way_in,
        question=question,
        earlier=(),
        tool_calls=(),
        model_calls=(),
    )


def finding(sentence: str = SENTENCE, *, read_at: datetime = NOW) -> Finding:
    return Finding(
        verdict=Verdict.BAD,
        kind=SignKind.CORRECTED,
        reasons=[Reason.WRONG_FACTS],
        sentence=sentence,
        read_at=read_at,
    )


def keep(kept: AnswerStore, answer_id: str | None = None) -> str:
    given = kept.keep(details(), answer="Yes, at noon.", chat=CHAT, answer_id=answer_id)
    assert given is not None
    return given


def keep_with_finding(kept: AnswerStore, *, read_at: datetime = NOW) -> str:
    answer_id = keep(kept)
    kept.add_finding(answer_id, finding(read_at=read_at))
    return answer_id


def held(kept: AnswerStore, answer_id: str) -> KeptAnswer:
    answer = kept.get(answer_id)
    assert answer is not None
    return answer


def file_of(data_dir: Path, answer_id: str) -> Path:
    return data_dir / "marked" / f"{answer_id}.json"


def files(data_dir: Path) -> set[str]:
    folder = data_dir / "marked"
    return {file.name for file in folder.iterdir()} if folder.is_dir() else set()


def read_file(data_dir: Path, answer_id: str) -> dict[str, Any]:
    value: dict[str, Any] = json.loads(file_of(data_dir, answer_id).read_text(encoding="utf-8"))
    return value


def full_disk(*_args: object, **_kwargs: object) -> None:
    msg = "No space left: /made-up/folder"
    raise OSError(msg)


# FIND-AC1, AC 6
def test_a_finding_is_held_beside_an_unchanged_mark(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "made-up-key")
    kept = answers()
    answer_id = keep(kept)
    kept.mark(answer_id, Verdict.GOOD)
    before = read_file(data_dir, answer_id)

    kept.add_finding(answer_id, finding("They quoted made-up-key."))

    value = read_file(data_dir, answer_id)
    written = value.pop("finding")
    assert value == before
    assert datetime.fromisoformat(written.pop("read_at")) == NOW
    assert written == {
        "verdict": "bad",
        "kind": "corrected",
        "reasons": ["wrong_facts"],
        "sentence": "They quoted **********.",
    }
    found = held(kept, answer_id).finding
    assert found is not None
    assert found.read_at.utcoffset() is not None
    assert "quoted" not in repr(held(kept, answer_id))


# FIND-AC1, AC 6
def test_a_finding_for_an_answer_that_is_not_held_is_dropped(data_dir: Path) -> None:
    kept = answers()
    deleted = keep(kept)
    kept.discard(deleted)

    kept.add_finding(deleted, finding())
    kept.add_finding("20260101-000000-0123abcd", finding())

    assert files(data_dir) == set()


# FIND-AC1, AC 6
@pytest.mark.parametrize("way", ["add_finding", "keep_finding"])
def test_a_finding_that_cannot_be_written_warns_once(
    data_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    way: str,
) -> None:
    kept = answers()
    answer_id = keep(kept)
    before = file_of(data_dir, answer_id).read_bytes()
    monkeypatch.setattr("pathlib.Path.replace", full_disk)

    if way == "add_finding":
        kept.add_finding(answer_id, finding("secret sentence"))
    else:
        kept.keep_finding(
            details("secret question"), answer="secret answer", finding=finding("secret sentence")
        )

    (warning,) = [record for record in caplog.records if record.levelno >= logging.WARNING]
    assert "OSError" in warning.getMessage()
    assert "secret" not in warning.getMessage()
    assert warning.exc_info is None
    assert files(data_dir) == {f"{answer_id}.json"}
    assert file_of(data_dir, answer_id).read_bytes() == before


# FIND-AC2, AC 6
def test_marking_and_keeping_anew_leave_the_finding(data_dir: Path) -> None:
    kept = answers()
    answer_id = keep_with_finding(kept)
    written = read_file(data_dir, answer_id)["finding"]
    changes: list[Callable[[], object]] = [
        lambda: keep(kept, answer_id),
        lambda: kept.mark(answer_id, Verdict.GOOD),
        lambda: keep(kept, answer_id),
        lambda: kept.mark(answer_id, Verdict.BAD),
        lambda: kept.toggle_reason(answer_id, Reason.TOO_LONG),
        lambda: kept.toggle_reason(answer_id, Reason.TOO_LONG),
        lambda: kept.take_back(answer_id),
    ]

    for change in changes:
        change()
        assert read_file(data_dir, answer_id)["finding"] == written


# FIND-AC3, AC 6
def test_a_spoken_answer_is_kept_with_its_finding_and_no_chat(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "made-up-key")
    kept = answers()

    kept.keep_finding(
        details("what is made-up-key", WayIn.SPEAKER), answer="A key.", finding=finding()
    )

    (name,) = files(data_dir)
    value = read_file(data_dir, name.removesuffix(".json"))
    assert value["chat"] is None
    assert value["way_in"] == "speaker"
    assert value["question"] == "what is **********"
    assert value["answer"] == "A key."
    assert value["finding"]["kind"] == "corrected"
    assert value["verdict"] is None


# FIND-AC3, AC 11
def test_with_zero_days_no_spoken_answer_is_kept(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")

    answers().keep_finding(details(way_in=WayIn.SPEAKER), answer="Yes.", finding=finding())

    assert files(data_dir) == set()


# FIND-AC5, AC 7
@pytest.mark.parametrize("deletion", [AnswerStore.tidy, AnswerStore.tidy_findings])
@pytest.mark.parametrize(
    ("days", "marked", "stays"),
    [(29, False, True), (31, False, False), (40, True, True)],
)
def test_an_unmarked_finding_stays_30_days(
    data_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    deletion: Callable[[AnswerStore], None],
    days: int,
    marked: bool,
    stays: bool,
) -> None:
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "2")
    clock = Clock()
    kept = answers(clock)
    answer_id = keep_with_finding(kept)
    if marked:
        kept.mark(answer_id, Verdict.GOOD)

    clock.at = NOW + days * DAY
    deletion(kept)

    assert file_of(data_dir, answer_id).exists() is stays


# FIND-AC5, AC 7
@pytest.mark.parametrize("deletion", [AnswerStore.tidy, AnswerStore.tidy_findings])
@pytest.mark.parametrize(("hours", "stays"), [(23, True), (25, False)])
def test_a_finding_whose_mark_was_taken_back_stays_another_day(
    data_dir: Path, deletion: Callable[[AnswerStore], None], hours: int, stays: bool
) -> None:
    clock = Clock()
    kept = answers(clock)
    answer_id = keep_with_finding(kept)
    kept.mark(answer_id, Verdict.GOOD)
    clock.at = NOW + 40 * DAY
    kept.take_back(answer_id)

    clock.at += hours * HOUR
    deletion(kept)

    assert file_of(data_dir, answer_id).exists() is stays


# FIND-AC5, AC 7
@pytest.mark.parametrize("days", ["30", "0"])
def test_the_findings_pass_deletes_no_answer_without_a_finding(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch, days: str
) -> None:
    clock = Clock()
    kept = answers(clock)
    plain = keep(kept)
    (data_dir / "marked" / "left.tmp").write_text("cut short")
    monkeypatch.setenv("SPEAKER_CASE_DAYS", days)

    clock.at = NOW + 400 * DAY
    answers(clock).tidy_findings(at_start=True)

    assert files(data_dir) == {f"{plain}.json", "left.tmp"}


# FIND-AC6, AC 11
@pytest.mark.parametrize("deletion", [AnswerStore.tidy, AnswerStore.tidy_findings])
def test_with_zero_days_a_start_deletes_the_unmarked_findings(
    data_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    deletion: Callable[..., None],
) -> None:
    before = answers()
    unmarked, marked = keep_with_finding(before), keep_with_finding(before)
    before.mark(marked, Verdict.GOOD)
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")
    kept = answers()

    deletion(kept)
    assert files(data_dir) == {f"{unmarked}.json", f"{marked}.json"}

    deletion(kept, at_start=True)
    assert files(data_dir) == {f"{marked}.json"}


# FIND-AC6, AC 11
def test_with_zero_days_a_take_back_removes_the_mark_only(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = answers()
    answer_id = keep_with_finding(before)
    before.mark(answer_id, Verdict.GOOD)
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")

    taken_back = answers().take_back(answer_id)

    assert taken_back is not None
    assert taken_back.verdict is None
    assert taken_back.finding == finding()
    assert held(answers(), answer_id) == taken_back


# FIND-AC5, FIND-AC6, AC 7
def test_the_running_program_deletes_findings_at_the_start_and_again(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    long_ago = datetime.now(UTC) - 31 * DAY
    old = keep_with_finding(answers(), read_at=long_ago)

    with store.findings_tidied(Settings()):
        assert not file_of(data_dir, old).exists()

    later = "20260301-120000-deadbeef"
    awaited = file_of(data_dir, later)
    gone = threading.Event()
    real_unlink = Path.unlink

    def unlink(path: Path, missing_ok: bool = False) -> None:
        real_unlink(path, missing_ok=missing_ok)
        if path == awaited:
            gone.set()

    monkeypatch.setattr(Path, "unlink", unlink)
    monkeypatch.setattr(store, "TIDY_SECONDS", 0.01)
    with store.findings_tidied(Settings()):
        # Written after the pass at the start, so only a later pass can delete it.
        keep(answers(), later)
        answers().add_finding(later, finding(read_at=long_ago))

        assert gone.wait(30)


# FIND-AC6, AC 11
def test_a_start_with_zero_days_deletes_the_unmarked_findings_at_once(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    unmarked = keep_with_finding(answers())
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")

    with store.findings_tidied(Settings()):
        assert not file_of(data_dir, unmarked).exists()


# The command `homespeaker findings`.


def command(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, str, str]:
    code = cli.main(list(argv))
    out, err = capsys.readouterr()
    return code, out, err


@pytest.fixture
def three_kept(data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[str, str, str]:
    """The ids of an unmarked finding, a later marked one and a mark with no finding."""
    monkeypatch.setenv("SPEAKER_TIMEZONE", "Asia/Tokyo")
    kept = answers()
    unmarked = kept.keep(
        details_of(
            asked_at=NOW - HOUR,
            way_in=WayIn.SPEAKER,
            question="first question",
            earlier=[Exchange("older question", "older answer")],
            tool_calls=[
                ToolCall(
                    name="web_search",
                    arguments={"query": "rain"},
                    output="a tool result",
                    failed=False,
                    started_ns=1,
                    ended_ns=2,
                )
            ],
            model_calls=(),
        ),
        answer="first answer",
        chat=CHAT,
    )
    assert unmarked is not None
    marked = kept.keep(details("second question"), answer="second answer", chat=CHAT)
    assert marked is not None
    plain = keep(kept)
    kept.add_finding(unmarked, finding("first sentence"))
    kept.add_finding(marked, finding("second sentence"))
    kept.mark(marked, Verdict.GOOD)
    kept.mark(plain, Verdict.BAD)
    return unmarked, marked, plain


# FIND-AC7, AC 7
def test_findings_lists_the_answers_with_a_finding_without_their_words(
    three_kept: tuple[str, str, str], capsys: pytest.CaptureFixture[str]
) -> None:
    unmarked, marked, _ = three_kept

    code, out, _ = command(capsys, "findings")

    assert code == 0
    assert out.splitlines() == [
        f"{unmarked}  2026-03-01 20:00  speaker  bad  corrected",
        f"{marked}  2026-03-01 20:59  Telegram  bad  corrected",
    ]


# FIND-AC7, AC 7
def test_findings_says_when_there_are_none(
    data_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert command(capsys, "findings") == (0, "No findings.\n", "")


# FIND-AC7, AC 7
def test_findings_show_prints_one_answer_in_full(
    three_kept: tuple[str, str, str], capsys: pytest.CaptureFixture[str]
) -> None:
    unmarked, marked, _ = three_kept

    code, out, _ = command(capsys, "findings", "show", unmarked)

    assert code == 0
    lines = out.splitlines()
    for line in (
        f"id: {unmarked}",
        "asked_at: 2026-03-01 20:00",
        "way_in: speaker",
        "question: first question",
        "answer: first answer",
    ):
        assert line in lines
    for word in ("older question", "older answer", "web_search", "a tool result"):
        assert word in out
    (found,) = [line for line in lines if line.startswith("finding: ")]
    assert json.loads(found.removeprefix("finding: ")) == {
        "verdict": "bad",
        "kind": "corrected",
        "reasons": ["wrong_facts"],
        "sentence": "first sentence",
        "read_at": "2026-03-01 21:00",
    }
    # An unmarked answer has no mark to print.
    assert not [
        line
        for line in lines
        if line.startswith(("verdict:", "marked_at:", "signal:", "reasons:", "chat:"))
    ]
    assert "second question" not in out

    _, out, _ = command(capsys, "findings", "show", marked)

    for line in ("verdict: good", "marked_at: 2026-03-01 21:00", "signal: button", "reasons: []"):
        assert line in out.splitlines()
    assert "second sentence" in out


# FIND-AC7, AC 7
@pytest.mark.parametrize("action", ["show", "delete"])
@pytest.mark.parametrize("answer", ["marked without a finding", "20260101-000000-0123abcd"])
def test_an_id_without_a_finding_is_an_error(
    data_dir: Path,
    three_kept: tuple[str, str, str],
    capsys: pytest.CaptureFixture[str],
    action: str,
    answer: str,
) -> None:
    answer_id = three_kept[2] if answer == "marked without a finding" else answer
    before = files(data_dir)

    code, out, err = command(capsys, "findings", action, answer_id)

    assert code != 0
    assert out == ""
    assert err == f"No finding has the id {answer_id}.\n"
    assert files(data_dir) == before


# FIND-AC8, AC 7
@pytest.mark.parametrize("everything", [False, True])
def test_findings_delete_takes_an_unmarked_answer_and_keeps_a_marked_one(
    data_dir: Path,
    three_kept: tuple[str, str, str],
    capsys: pytest.CaptureFixture[str],
    everything: bool,
) -> None:
    unmarked, marked, plain = three_kept

    if everything:
        assert command(capsys, "findings", "delete", "--all")[0] == 0
    else:
        assert command(capsys, "findings", "delete", unmarked)[0] == 0
        assert files(data_dir) == {f"{marked}.json", f"{plain}.json"}
        assert command(capsys, "findings", "delete", marked)[0] == 0

    assert files(data_dir) == {f"{marked}.json", f"{plain}.json"}
    assert held(answers(), marked).verdict is Verdict.GOOD
    assert held(answers(), marked).finding is None
    assert command(capsys, "findings")[1] == "No findings.\n"


# MARK-AC27, AC 7
def test_marked_prints_no_finding_and_deletes_only_the_mark(
    data_dir: Path, three_kept: tuple[str, str, str], capsys: pytest.CaptureFixture[str]
) -> None:
    unmarked, marked, _ = three_kept

    for form in (
        [],
        ["show", marked],
        ["show", marked, "--json"],
        ["show", "--all"],
        ["show", "--all", "--json"],
    ):
        code, out, _ = command(capsys, "marked", *form)

        assert code == 0
        for word in ("finding", "sentence", "corrected", "read_at"):
            assert word not in out

    assert command(capsys, "marked", "delete", marked)[0] == 0

    # The mark is gone, and the answer and its finding stay.
    assert held(answers(), marked).verdict is None
    assert held(answers(), marked).finding is not None
    listed = command(capsys, "findings")[1].splitlines()
    assert [line.split()[0] for line in listed] == [unmarked, marked]
