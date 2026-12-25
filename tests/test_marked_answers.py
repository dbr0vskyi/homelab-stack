"""Tests of `marked-answers.spec.md`: kept answers in the data folder and their marks."""

from __future__ import annotations

import json
import logging
import os
import stat
import threading
from collections.abc import Callable, Sequence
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
    Signal,
    SignKind,
    Verdict,
    details_of,
)
from homespeaker.marked.store import AnswerStore
from homespeaker.records import Carried, ModelCall, ToolCall
from homespeaker.settings import Settings
from homespeaker.unanswered import WayIn
from tests.conftest import REPO_ROOT

NOW = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
ASKED = NOW - timedelta(seconds=20)
CHAT = "telegram-4242424"
HOUR = timedelta(hours=1)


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


def call(result: str = "Rain at noon.", **arguments: object) -> ToolCall:
    return ToolCall(
        name="web_search",
        arguments=arguments or {"query": "rain"},
        output=result,
        failed=False,
        started_ns=1,
        ended_ns=2,
    )


def request(model: str, *carried: Carried) -> ModelCall:
    return ModelCall(model, 10, 5, 1, 2, carried=carried)


def details(
    question: str = "Will it rain tomorrow?",
    *,
    asked_at: datetime = ASKED,
    way_in: WayIn = WayIn.TELEGRAM,
    earlier: Sequence[Exchange] = (),
    tool_calls: Sequence[ToolCall] | None = (),
    model_calls: Sequence[ModelCall] = (),
) -> Details:
    return details_of(
        asked_at=asked_at,
        way_in=way_in,
        question=question,
        earlier=earlier,
        tool_calls=tool_calls,
        model_calls=model_calls,
    )


def keep(
    kept: AnswerStore,
    question: str = "Will it rain tomorrow?",
    answer: str = "Yes, at noon.",
    *,
    asked_at: datetime = ASKED,
) -> str:
    answer_id = kept.keep(details(question, asked_at=asked_at), answer=answer, chat=CHAT)
    assert answer_id is not None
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


def age(file: Path, moment: datetime) -> None:
    os.utime(file, (moment.timestamp(), moment.timestamp()))


def full_disk(*_args: object, **_kwargs: object) -> None:
    msg = "No space left: /made-up/folder"
    raise OSError(msg)


# MARK-AC4, AC 7: written, spoken and task answers.
@pytest.mark.parametrize(
    ("way_in", "question", "answer"),
    [
        (WayIn.TELEGRAM, "Will it rain tomorrow?", "Yes.\n\n" + "A long answer. " * 500),
        (WayIn.SPEAKER, "will it rain tomorrow", "Yes, at noon."),
        (WayIn.TELEGRAM, "Compare the trams.", "Your task: Compare the trams.\n\nTram 1 wins."),
    ],
)
def test_a_kept_answer_holds_what_was_asked_and_answered(
    data_dir: Path, way_in: WayIn, question: str, answer: str
) -> None:
    kept = answers()

    answer_id = kept.keep(details(question, way_in=way_in), answer=answer, chat=CHAT)

    assert answer_id is not None
    found = held(kept, answer_id)
    shown = found.shown()
    assert shown["id"] == answer_id
    assert datetime.fromisoformat(str(shown["asked_at"])) == ASKED
    assert datetime.fromisoformat(str(shown["asked_at"])).utcoffset() is not None
    assert shown["way_in"] == way_in.value
    assert shown["question"] == question
    assert shown["answer"] == answer
    assert shown["spoken"] is None
    assert "chat" not in shown
    assert "kept_at" not in shown
    assert "taken_back_at" not in shown
    assert found.chat == CHAT
    assert question not in repr(found)
    assert answer not in repr(found)


# MARK-AC5, AC 7
@pytest.mark.parametrize(
    "earlier",
    [(), (Exchange("Older?", "Older."), Exchange("Newer?", "Newer."))],
)
def test_earlier_exchanges_are_kept_in_their_order(
    data_dir: Path, earlier: tuple[Exchange, ...]
) -> None:
    kept = answers()

    answer_id = kept.keep(details(earlier=earlier), answer="Yes.", chat=CHAT)

    assert answer_id is not None
    assert held(kept, answer_id).shown()["earlier"] == [
        {"question": exchange.question, "answer": exchange.answer} for exchange in earlier
    ]


# MARK-AC6, AC 7
@pytest.mark.parametrize(
    ("result", "kept_result", "cut"),
    [
        ("x" * 1998, "x" * 1998, False),
        ("x" * 1999, "x" * 1999, False),
        ("x" * 2000, "x" * 1999, True),  # as long as a result that a reply cut
    ],
)
def test_a_tool_call_says_whether_its_result_was_shortened(
    data_dir: Path, result: str, kept_result: str, cut: bool
) -> None:
    kept = answers()

    answer_id = kept.keep(details(tool_calls=[call(result)]), answer="Yes.", chat=CHAT)

    assert answer_id is not None
    assert held(kept, answer_id).shown()["tool_calls"] == [
        {
            "name": "web_search",
            "arguments": {"query": "rain"},
            "result": kept_result,
            "result_cut": cut,
        }
    ]


# MARK-AC6, AC 7
@pytest.mark.parametrize(("tool_calls", "expected"), [(None, None), ((), [])])
def test_unknown_tool_calls_are_null_and_none_made_is_empty(
    data_dir: Path, tool_calls: tuple[ToolCall, ...] | None, expected: list[object] | None
) -> None:
    kept = answers()

    answer_id = kept.keep(details(tool_calls=tool_calls), answer="Yes.", chat=CHAT)

    assert answer_id is not None
    assert held(kept, answer_id).shown()["tool_calls"] == expected


# MARK-AC7, AC 7
def test_prompts_and_models_come_from_the_known_requests(data_dir: Path) -> None:
    main = Carried("brain", "aaa")
    calls = [
        request("model-a", main, Carried("time", "zzz", added_line=True)),
        request("model-b", Carried("researcher", "bbb")),
        request("model-a", Carried("brain", "ccc")),
        request("model-a", main),
    ]
    kept = answers()

    answer_id = kept.keep(details(model_calls=calls), answer="Yes.", chat=CHAT)
    unknown = keep(kept)

    assert answer_id is not None
    shown = held(kept, answer_id).shown()
    assert shown["prompts"] == {"brain": "aaa,ccc", "researcher": "bbb"}
    assert shown["models"] == ["model-a", "model-b"]
    assert held(kept, unknown).shown()["prompts"] == {}
    assert held(kept, unknown).shown()["models"] == []


@pytest.mark.parametrize(("trace_id", "earlier_cut"), [("ab" * 16, True), (None, False)])
# MARK-AC29, MARK-AC30
def test_a_kept_answer_holds_its_trace_and_whether_earlier_exchanges_were_cut(
    data_dir: Path, trace_id: str | None, earlier_cut: bool
) -> None:
    kept = answers()
    given = details_of(
        asked_at=ASKED,
        way_in=WayIn.TELEGRAM,
        question="Will it rain tomorrow?",
        earlier=[],
        tool_calls=[],
        model_calls=[],
        trace_id=trace_id,
        earlier_cut=earlier_cut,
    )

    answer_id = kept.keep(given, answer="Yes.", chat=CHAT)

    assert answer_id is not None
    shown = held(kept, answer_id).shown()
    assert (shown["trace_id"], shown["earlier_cut"]) == (trace_id, earlier_cut)
    value = read_file(data_dir, answer_id)
    assert (value["trace_id"], value["earlier_cut"]) == (trace_id, earlier_cut)

    # A file of an older program holds neither.
    del value["trace_id"], value["earlier_cut"]
    file_of(data_dir, answer_id).write_text(json.dumps(value), encoding="utf-8")
    older = held(kept, answer_id)
    assert (older.trace_id, older.earlier_cut) == (None, False)


# MARK-AC10, AC 7
def test_a_file_takes_the_names_and_kinds_of_a_report(data_dir: Path) -> None:
    answer_id = keep(answers())

    value = read_file(data_dir, answer_id)

    assert value["question"] == "Will it rain tomorrow?"
    assert value["answer"] == "Yes, at noon."
    assert value["earlier"] == []
    assert value["tool_calls"] == []
    assert value["spoken"] is None
    assert datetime.fromisoformat(value["asked_at"]) == ASKED
    assert not {"passed", "seconds", "error", "failures"} & value.keys()


# MARK-AC2, AC 8
def test_each_answer_is_one_file_that_only_its_owner_reads(data_dir: Path) -> None:
    kept = answers()
    first, second = keep(kept), keep(kept)

    assert files(data_dir) == {f"{first}.json", f"{second}.json"}
    assert stat.S_IMODE(file_of(data_dir, first).stat().st_mode) == 0o600

    kept.mark(first, Verdict.GOOD)

    assert files(data_dir) == {f"{first}.json", f"{second}.json"}
    assert stat.S_IMODE(file_of(data_dir, first).stat().st_mode) == 0o600


# MARK-AC2, AC 8
@pytest.mark.parametrize("failing", ["os.fdopen", "pathlib.Path.replace"])
def test_a_write_that_fails_leaves_the_files_as_they_were(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch, failing: str
) -> None:
    kept = answers()
    answer_id = keep(kept)
    before = file_of(data_dir, answer_id).read_bytes()
    real_fdopen = os.fdopen

    def takes_no_words(descriptor: int, mode: str, encoding: str) -> object:
        stream = real_fdopen(descriptor, mode, encoding=encoding)
        monkeypatch.setattr(stream, "write", full_disk)
        return stream

    monkeypatch.setattr(failing, takes_no_words if failing == "os.fdopen" else full_disk)

    assert kept.keep(details(), answer="Yes.", chat=CHAT) is None
    with pytest.raises(OSError, match="No space left"):
        kept.mark(answer_id, Verdict.GOOD)

    assert files(data_dir) == {f"{answer_id}.json"}
    assert file_of(data_dir, answer_id).read_bytes() == before


# MARK-AC21, AC 3: a message that is sent again is one kept answer.
def test_a_keep_under_an_id_writes_that_answer_and_leaves_a_mark(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = Clock()
    kept = answers(clock)
    answer_id = "20260301-120000-deadbeef"
    assert not kept.holds(answer_id)

    for hours in (0, 1):
        clock.at = NOW + hours * HOUR
        given = kept.keep(details(), answer="Yes.", chat=CHAT, answer_id=answer_id)
        assert given == answer_id

    assert kept.holds(answer_id)
    assert files(data_dir) == {f"{answer_id}.json"}
    found = held(kept, answer_id)
    assert (found.question, found.answer, found.verdict) == (details().question, "Yes.", None)
    assert found.kept_at == NOW + HOUR

    kept.mark(answer_id, Verdict.GOOD)
    before = file_of(data_dir, answer_id).read_bytes()
    clock.at = NOW + 2 * HOUR
    assert kept.keep(details(), answer="Yes.", chat=CHAT, answer_id=answer_id) == answer_id
    assert file_of(data_dir, answer_id).read_bytes() == before

    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")
    other = "20260301-120000-cafecafe"
    assert answers().keep(details(), answer="Yes.", chat=CHAT, answer_id=other) is None
    assert files(data_dir) == {f"{answer_id}.json"}


# MARK-AC3, AC 8
def test_keys_are_masked_in_every_text_and_the_account_stands_in_the_chat(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "made-up-key")
    kept = answers()
    # Every value of a call's arguments is text, as the brain records them.
    arguments = {"made-up-key": "is made-up-key"}

    answer_id = kept.keep(
        details(
            "What is made-up-key?",
            earlier=[Exchange("made-up-key?", "made-up-key.")],
            tool_calls=[call("found made-up-key", **arguments)],
        ),
        answer="made-up-key is a key.",
        chat=CHAT,
    )

    assert answer_id is not None
    text = file_of(data_dir, answer_id).read_text(encoding="utf-8")
    assert "made-up-key" not in text
    value = read_file(data_dir, answer_id)
    assert value["question"] == "What is **********?"
    assert value["answer"] == "********** is a key."
    assert value["earlier"] == [{"question": "**********?", "answer": "**********."}]
    assert value["tool_calls"][0]["arguments"] == {"**********": "is **********"}
    assert value["tool_calls"][0]["result"] == "found **********"
    assert value["chat"] == CHAT
    assert text.count("4242424") == 1


def test_keys_are_masked_at_any_depth_of_an_argument(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "made-up-key")
    kept = answers()
    nested: dict[str, object] = {"body": [{"made-up-key": "is made-up-key"}]}

    tool_calls = [call("Nothing found.", **nested)]
    answer_id = kept.keep(details(tool_calls=tool_calls), answer="Yes.", chat=CHAT)

    assert answer_id is not None
    [tool_call] = read_file(data_dir, answer_id)["tool_calls"]
    assert tool_call["arguments"] == {"body": [{"**********": "is **********"}]}


def test_only_an_id_names_a_file(data_dir: Path) -> None:
    kept = answers()
    answer_id = keep(kept)
    outside = data_dir / "outside.json"
    outside.write_text(file_of(data_dir, answer_id).read_text(encoding="utf-8"))

    assert kept.get("../outside") is None
    assert kept.mark("../outside", Verdict.GOOD) is None
    assert not kept.delete_marked("../outside")
    kept.discard("../outside")

    assert outside.exists()


def test_a_discarded_answer_and_an_unreadable_file_are_not_held(data_dir: Path) -> None:
    kept = answers()
    discarded, broken = keep(kept), keep(kept)
    file_of(data_dir, broken).write_text("cut short")

    kept.discard(discarded)

    assert kept.get(discarded) is None
    assert kept.get(broken) is None
    assert files(data_dir) == {f"{broken}.json"}


# MARK-AC8, AC 9
def test_a_mark_holds_verdict_time_and_signal(data_dir: Path) -> None:
    clock = Clock()
    kept = answers(clock)
    answer_id = keep(kept)

    clock.at = NOW + HOUR
    kept.mark(answer_id, Verdict.BAD)
    clock.at = NOW + 2 * HOUR
    kept.toggle_reason(answer_id, Reason.TOO_LONG)
    kept.mark(answer_id, Verdict.BAD)

    marked = held(kept, answer_id)
    assert marked.verdict is Verdict.BAD
    assert marked.signal is Signal.BUTTON
    assert marked.marked_at == NOW + HOUR
    assert marked.reasons == [Reason.TOO_LONG]
    assert read_file(data_dir, answer_id)["marked_at"].endswith(("Z", "+00:00"))


# MARK-AC9, AC 9
def test_reasons_are_the_chosen_words_of_a_bad_mark_only(data_dir: Path) -> None:
    kept = answers()
    answer_id = keep(kept)

    unmarked = kept.toggle_reason(answer_id, Reason.TOO_LONG)
    assert unmarked is not None
    assert unmarked.reasons == []

    kept.mark(answer_id, Verdict.BAD)
    assert held(kept, answer_id).shown()["reasons"] == []
    for reason in (Reason.TOO_LONG, Reason.WRONG_TONE, Reason.WRONG_FACTS, Reason.WRONG_TONE):
        kept.toggle_reason(answer_id, reason)
    assert held(kept, answer_id).shown()["reasons"] == ["wrong_facts", "too_long"]
    kept.toggle_reason(answer_id, Reason.NOT_HELPFUL)
    assert held(kept, answer_id).shown()["reasons"] == ["wrong_facts", "not_helpful", "too_long"]

    kept.mark(answer_id, Verdict.GOOD)
    good = kept.toggle_reason(answer_id, Reason.TOO_LONG)
    assert good is not None
    assert good.verdict is Verdict.GOOD
    assert good.reasons == []


def test_a_take_back_removes_the_mark(data_dir: Path) -> None:
    kept = answers()
    answer_id = keep(kept)
    kept.mark(answer_id, Verdict.BAD)
    kept.toggle_reason(answer_id, Reason.TOO_LONG)

    answer = kept.take_back(answer_id)

    assert answer is not None
    assert (answer.verdict, answer.marked_at, answer.signal, answer.reasons) == (
        None,
        None,
        None,
        [],
    )
    assert kept.marked() == []


def test_an_answer_that_is_not_held_cannot_be_marked(data_dir: Path) -> None:
    kept = answers()
    unknown = "20260101-000000-0123abcd"

    assert kept.mark(unknown, Verdict.GOOD) is None
    assert kept.toggle_reason(unknown, Reason.TOO_LONG) is None
    assert kept.take_back(unknown) is None


# MARK-AC11, AC 9
@pytest.mark.parametrize(("hours", "stays"), [(47, True), (49, False)])
def test_an_answer_nobody_marked_goes_after_48_hours(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch, hours: int, stays: bool
) -> None:
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "1")
    clock = Clock()
    kept = answers(clock)
    answer_id = keep(kept)

    clock.at = NOW + hours * HOUR
    kept.tidy()

    assert file_of(data_dir, answer_id).exists() is stays


# MARK-AC12, AC 9
@pytest.mark.parametrize(
    ("taken_back", "tidied_at", "stays"),
    [
        (120, 143, True),  # 23 hours after a late take-back
        (120, 168, False),  # 2 days after it
        (1, 47, True),  # early take-back: the 48 hours still hold
        (1, 49, False),
    ],
)
def test_a_take_back_leaves_time_to_mark_anew(
    data_dir: Path, taken_back: int, tidied_at: int, stays: bool
) -> None:
    clock = Clock()
    kept = answers(clock)
    answer_id = keep(kept)
    kept.mark(answer_id, Verdict.GOOD)
    clock.at = NOW + taken_back * HOUR
    kept.take_back(answer_id)

    clock.at = NOW + tidied_at * HOUR
    kept.tidy()

    assert file_of(data_dir, answer_id).exists() is stays
    assert (kept.mark(answer_id, Verdict.BAD) is not None) is stays


# MARK-AC13, AC 9
@pytest.mark.parametrize(("days", "later"), [("30", 365), ("1", 30)])
def test_a_marked_answer_is_not_deleted_for_its_age(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch, days: str, later: int
) -> None:
    monkeypatch.setenv("SPEAKER_CASE_DAYS", days)
    clock = Clock()
    kept = answers(clock)
    answer_id = keep(kept)
    kept.mark(answer_id, Verdict.GOOD)

    clock.at = NOW + timedelta(days=later)
    kept.tidy()

    assert file_of(data_dir, answer_id).exists()


# MARK-AC14, AC 9
def test_with_zero_days_nothing_new_is_kept_and_unmarked_answers_go(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = answers()
    marked, unmarked, taken_back = keep(before), keep(before), keep(before)
    before.mark(marked, Verdict.GOOD)
    before.mark(taken_back, Verdict.GOOD)
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")
    kept = answers()

    assert kept.keep(details(), answer="Yes.", chat=CHAT) is None
    assert kept.take_back(taken_back) is None
    assert files(data_dir) == {f"{marked}.json", f"{unmarked}.json"}
    (data_dir / "marked" / "new.tmp").write_text("cut short")
    kept.tidy()

    assert files(data_dir) == {f"{marked}.json"}


def test_tidy_deletes_old_leftovers_and_leaves_unreadable_files(data_dir: Path) -> None:
    kept = answers()
    folder = data_dir / "marked"
    folder.mkdir(parents=True)
    for name, hours in (("old.tmp", 49), ("young.tmp", 47), ("broken.json", 1000)):
        (folder / name).write_text("cut short")
        age(folder / name, NOW - hours * HOUR)

    kept.tidy()

    assert files(data_dir) == {"young.tmp", "broken.json"}


# MARK-AC25, AC 7
def test_what_an_unfinished_write_left_is_deleted_by_the_bot_and_by_delete_all(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = data_dir / "marked"
    folder.mkdir(parents=True)

    def left(name: str, age_of_it: timedelta) -> None:
        (folder / name).write_text("cut short")
        age(folder / name, NOW - age_of_it)

    left("old.tmp", 49 * HOUR)
    left("young.tmp", 47 * HOUR)
    answers().tidy()
    assert files(data_dir) == {"young.tmp"}

    with monkeypatch.context() as off:
        off.setenv("SPEAKER_CASE_DAYS", "0")
        left("new.tmp", timedelta())
        answers().tidy()
    assert files(data_dir) == set()

    # The command runs on the real clock, so the age of this one counts from it.
    (folder / "minute.tmp").write_text("cut short")
    age(folder / "minute.tmp", datetime.now(UTC) - timedelta(minutes=1))
    assert cli.main(["marked", "delete", "--all"]) == 0
    assert files(data_dir) == set()


# MARK-AC26, AC 6
def test_a_later_try_counts_the_48_hours_anew_and_leaves_a_marked_answer(data_dir: Path) -> None:
    clock = Clock()
    kept = answers(clock)
    answer_id = "20260301-120000-deadbeef"

    def try_to_send() -> None:
        assert kept.keep(details(), answer="Yes.", chat=CHAT, answer_id=answer_id) == answer_id

    try_to_send()
    clock.at = later = NOW + 24 * HOUR
    try_to_send()
    assert files(data_dir) == {f"{answer_id}.json"}

    clock.at = later + 47 * HOUR
    kept.tidy()
    assert files(data_dir) == {f"{answer_id}.json"}
    clock.at = later + 49 * HOUR
    kept.tidy()
    assert files(data_dir) == set()

    try_to_send()
    kept.mark(answer_id, Verdict.GOOD)
    before = file_of(data_dir, answer_id).read_bytes()
    clock.at += 24 * HOUR
    try_to_send()
    assert file_of(data_dir, answer_id).read_bytes() == before


# MARK-AC11, AC 9
def test_the_running_program_tidies_after_a_while_and_again(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    long_ago = AnswerStore(Settings(), now=lambda: datetime.now(UTC) - 72 * HOUR)
    old = keep(long_ago)

    # Not at the start: a press made while the bot was stopped may still wait for it.
    with store.tidied(Settings()):
        pass
    assert file_of(data_dir, old).exists()

    monkeypatch.setattr(store, "TIDY_SECONDS", 0.01)
    gone = threading.Event()
    real_unlink = Path.unlink
    awaited = file_of(data_dir, old)

    def unlink(path: Path, missing_ok: bool = False) -> None:
        real_unlink(path, missing_ok=missing_ok)
        if path == awaited:
            gone.set()

    monkeypatch.setattr(Path, "unlink", unlink)
    with store.tidied(Settings()):
        assert gone.wait(30)
        # A leftover, made aside and moved in with its age already old.
        aside = data_dir / "aside"
        aside.write_text("cut short")
        age(aside, datetime.now(UTC) - 72 * HOUR)
        gone.clear()
        awaited = data_dir / "marked" / "later.tmp"
        aside.rename(awaited)

        assert gone.wait(30)


# The order of the marked answers, and deleting them.
def test_marked_lists_and_deletes_marked_answers_only(data_dir: Path) -> None:
    kept = answers()
    later = keep(kept, asked_at=NOW - HOUR)
    first = keep(kept, asked_at=NOW - 2 * HOUR)
    third = keep(kept, asked_at=NOW)
    unmarked = keep(kept)
    for answer_id in (later, first, third):
        kept.mark(answer_id, Verdict.GOOD)

    assert [answer.id for answer in kept.marked()] == [first, later, third]
    assert not kept.delete_marked(unmarked)
    assert kept.delete_marked(later)
    assert [answer.id for answer in kept.marked()] == [first, third]

    (data_dir / "marked" / "left.tmp").write_text("cut short")
    kept.delete_all_marked()

    assert files(data_dir) == {f"{unmarked}.json"}


def a_finding() -> Finding:
    return Finding(
        verdict=Verdict.BAD,
        kind=SignKind.ASKED_AGAIN,
        reasons=[],
        sentence="The person asked twice.",
        read_at=NOW,
    )


# AC 6: a file without a finding is what an older program wrote and can still read.
def test_a_file_without_a_finding_is_read_and_written_without_one(data_dir: Path) -> None:
    kept = answers()
    answer_id = keep(kept)
    assert "finding" not in read_file(data_dir, answer_id)

    assert held(kept, answer_id).finding is None
    kept.mark(answer_id, Verdict.GOOD)

    assert "finding" not in read_file(data_dir, answer_id)


# MARK-AC24, AC 7
def test_a_damaged_file_is_listed_by_neither_listing_and_stays(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = Clock()
    kept = answers(clock)
    whole, damaged = keep(kept), keep(kept)
    for answer_id in (whole, damaged):
        kept.mark(answer_id, Verdict.GOOD)
        kept.add_finding(answer_id, a_finding())
    file = file_of(data_dir, damaged)
    file.write_text(file.read_text(encoding="utf-8")[:40])
    age(file, NOW - 400 * 24 * HOUR)

    assert [answer.id for answer in kept.marked()] == [whole]
    assert [answer.id for answer in kept.with_findings()] == [whole]

    clock.at = NOW + timedelta(days=400)
    kept.tidy()
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")
    answers(clock).tidy(at_start=True)
    answers(clock).tidy_findings(at_start=True)

    assert file.exists()


# MARK-AC27, MARK-AC18, AC 7
@pytest.mark.parametrize("everything", [False, True])
def test_deleting_a_marked_answer_with_a_finding_removes_the_mark_only(
    data_dir: Path, everything: bool
) -> None:
    clock = Clock()
    kept = answers(clock)
    plain, found = keep(kept), keep(kept)
    kept.add_finding(found, a_finding())
    for answer_id in (plain, found):
        kept.mark(answer_id, Verdict.BAD)
        kept.toggle_reason(answer_id, Reason.TOO_LONG)
    assert "finding" not in held(kept, found).shown()
    clock.at = NOW + HOUR

    if everything:
        assert kept.delete_all_marked() == 2
    else:
        assert kept.delete_marked(plain)
        assert kept.delete_marked(found)

    assert files(data_dir) == {f"{found}.json"}
    left = held(kept, found)
    assert (left.verdict, left.marked_at, left.signal, left.reasons) == (None, None, None, [])
    assert left.taken_back_at is None
    assert left.finding == a_finding()
    assert kept.marked() == []


# MARK-AC11, MARK-AC14, AC 7, AC 11
def test_the_rules_for_answers_without_a_finding_leave_one_with_it(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = Clock()
    kept = answers(clock)
    plain, found = keep(kept), keep(kept)
    kept.add_finding(found, a_finding())

    clock.at = NOW + 72 * HOUR
    kept.tidy()  # the 48 hours, as at and after a start

    assert files(data_dir) == {f"{found}.json"}
    assert not file_of(data_dir, plain).exists()

    young = keep(kept, asked_at=clock.at)  # kept while answers were still kept
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")
    assert file_of(data_dir, young).exists()
    answers(clock).tidy()

    assert files(data_dir) == {f"{found}.json"}


# MARK-AC15, AC 9
def test_a_failed_write_warns_once_by_the_type_of_its_error(
    data_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    data_dir.mkdir()
    (data_dir / "marked").write_text("a file where the folder should be")

    assert answers().keep(details("secret question"), answer="secret answer", chat=CHAT) is None

    (warning,) = [record for record in caplog.records if record.levelno >= logging.WARNING]
    assert warning.levelno == logging.WARNING
    assert "FileExistsError" in warning.getMessage()
    assert "secret" not in warning.getMessage()
    assert warning.exc_info is None


# MARK-AC15, AC 9
@pytest.mark.parametrize("change", ["mark", "toggle_reason", "take_back"])
def test_a_mark_that_cannot_be_kept_warns_once_and_raises(
    data_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    change: str,
) -> None:
    kept = answers()
    answer_id = keep(kept, "secret question", "secret answer")
    if change != "mark":
        kept.mark(answer_id, Verdict.BAD)
    monkeypatch.setattr("pathlib.Path.replace", full_disk)
    changes: dict[str, Callable[[], object]] = {
        "mark": lambda: kept.mark(answer_id, Verdict.GOOD),
        "toggle_reason": lambda: kept.toggle_reason(answer_id, Reason.TOO_LONG),
        "take_back": lambda: kept.take_back(answer_id),
    }

    with pytest.raises(OSError, match="No space left"):
        changes[change]()

    (warning,) = [record for record in caplog.records if record.levelno >= logging.WARNING]
    assert warning.levelno == logging.WARNING
    assert "OSError" in warning.getMessage()
    assert "secret" not in warning.getMessage()
    assert warning.exc_info is None


# MARK-AC15, AC 9
def test_keeping_and_marking_put_no_word_into_a_log(
    data_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    kept = answers()
    answer_id = keep(kept, "secret question", "secret answer")

    kept.mark(answer_id, Verdict.BAD)
    kept.toggle_reason(answer_id, Reason.TOO_LONG)
    kept.take_back(answer_id)
    kept.tidy()

    assert "secret" not in caplog.text
    # The journal and the messages that wait live in the data folder too: none was written.
    assert [entry.name for entry in data_dir.iterdir()] == ["marked"]


# MARK-AC21, AC 9
def test_an_answer_is_held_with_its_details_before_any_press(data_dir: Path) -> None:
    sent = details(tool_calls=[call()], model_calls=[request("model-a")])
    answer_id = answers().keep(sent, answer="Yes.", chat=CHAT)
    assert answer_id is not None

    # A store of its own, as after a restart, a day later.
    found = held(AnswerStore(Settings(), now=lambda: NOW + timedelta(days=1)), answer_id)

    assert found.question == sent.question
    assert found.tool_calls == sent.tool_calls
    assert found.models == ["model-a"]
    assert found.verdict is None
    assert found.chat == CHAT


# The command `homespeaker marked`.


def marked_command(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, str, str]:
    code = cli.main(["marked", *argv])
    out, err = capsys.readouterr()
    return code, out, err


@pytest.fixture
def two_marked(data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[str, str, str]:
    """The ids of a bad mark, a later good one and an unmarked answer."""
    monkeypatch.setenv("SPEAKER_TIMEZONE", "Asia/Tokyo")
    kept = answers()
    bad = keep(kept, "first question", "first answer", asked_at=NOW - HOUR)
    good = kept.keep(
        details(
            "second question",
            earlier=[Exchange("older question", "older answer")],
            tool_calls=[call("a tool result")],
        ),
        answer="second answer",
        chat=CHAT,
    )
    assert good is not None
    unmarked = keep(kept, "unmarked question", "unmarked answer")
    kept.mark(bad, Verdict.BAD)
    kept.toggle_reason(bad, Reason.TOO_LONG)
    kept.toggle_reason(bad, Reason.WRONG_FACTS)
    kept.mark(good, Verdict.GOOD)
    return bad, good, unmarked


# MARK-AC1, MARK-AC16, AC 12
def test_the_listing_prints_the_marked_answers_without_their_words(
    two_marked: tuple[str, str, str], capsys: pytest.CaptureFixture[str]
) -> None:
    bad, good, _ = two_marked

    code, out, _ = marked_command(capsys)

    assert code == 0
    # Asked at 11:00 and 12:00 UTC, printed in the home's time zone.
    assert out.splitlines() == [
        f"{bad}  2026-03-01 20:00  bad  wrong_facts, too_long",
        f"{good}  2026-03-01 20:59  good",
    ]


# AC 12
def test_the_listing_of_no_marked_answers_says_so(
    data_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    keep(answers())

    assert marked_command(capsys)[:2] == (0, "No marked answers.\n")
    assert marked_command(capsys, "show", "--all", "--json")[:2] == (0, "[]\n")


# MARK-AC16, AC 12
def test_show_prints_one_marked_answer_in_full(
    two_marked: tuple[str, str, str], capsys: pytest.CaptureFixture[str]
) -> None:
    bad, good, _ = two_marked

    code, out, _ = marked_command(capsys, "show", good)

    assert code == 0
    lines = out.splitlines()
    for line in (
        f"id: {good}",
        "question: second question",
        "answer: second answer",
        'earlier: [{"question": "older question", "answer": "older answer"}]',
        "spoken: null",
        "verdict: good",
        "reasons: []",
    ):
        assert line in lines
    assert "a tool result" in out
    assert any(line.startswith("asked_at: 2026-03-01 20:59") for line in lines)
    assert bad not in out
    assert "first" not in out
    assert CHAT not in out


# AC 12
def test_show_all_prints_every_marked_answer_and_no_other(
    two_marked: tuple[str, str, str], capsys: pytest.CaptureFixture[str]
) -> None:
    bad, good, unmarked = two_marked

    code, out, _ = marked_command(capsys, "show", "--all")

    assert code == 0
    first, second = out.split("\n\n")
    assert f"id: {bad}" in first.splitlines()
    assert f"id: {good}" in second.splitlines()
    assert unmarked not in out
    assert "unmarked" not in out


# MARK-AC17, AC 12
def test_the_json_forms_hold_the_marked_answers(
    two_marked: tuple[str, str, str], capsys: pytest.CaptureFixture[str]
) -> None:
    bad, good, _ = two_marked

    code, out, _ = marked_command(capsys, "show", "--all", "--json")
    one_code, one, _ = marked_command(capsys, "show", bad, "--json")

    assert (code, one_code) == (0, 0)
    everything = json.loads(out)
    assert [value["id"] for value in everything] == [bad, good]
    assert everything[1]["question"] == "second question"
    assert everything[1]["tool_calls"][0]["result"] == "a tool result"
    assert everything[1]["verdict"] == "good"
    assert "chat" not in everything[1]
    assert json.loads(one) == everything[0]


# MARK-AC18, AC 12
def test_delete_removes_one_marked_answer_or_all_of_them(
    data_dir: Path, two_marked: tuple[str, str, str], capsys: pytest.CaptureFixture[str]
) -> None:
    bad, good, unmarked = two_marked

    assert marked_command(capsys, "delete", bad)[0] == 0
    assert files(data_dir) == {f"{good}.json", f"{unmarked}.json"}

    assert marked_command(capsys, "delete", "--all")[0] == 0
    assert files(data_dir) == {f"{unmarked}.json"}


# MARK-AC19, AC 12
@pytest.mark.parametrize("action", ["show", "delete"])
@pytest.mark.parametrize("which", ["unmarked", "unknown"])
def test_an_id_that_no_marked_answer_has_changes_nothing(
    data_dir: Path,
    two_marked: tuple[str, str, str],
    capsys: pytest.CaptureFixture[str],
    action: str,
    which: str,
) -> None:
    answer_id = two_marked[2] if which == "unmarked" else "20260101-000000-0123abcd"
    before = {name: (data_dir / "marked" / name).read_bytes() for name in files(data_dir)}

    code, out, err = marked_command(capsys, action, answer_id)

    assert code == 2
    assert out == ""
    assert f"No marked answer has the id {answer_id}." in err.splitlines()
    assert {name: (data_dir / "marked" / name).read_bytes() for name in files(data_dir)} == before


# MARK-AC1, AC 12
def test_no_form_of_unanswered_shows_a_marked_answer(
    two_marked: tuple[str, str, str], capsys: pytest.CaptureFixture[str]
) -> None:
    for argv in (["unanswered"], ["unanswered", "requests"]):
        cli.main(argv)
    out, err = capsys.readouterr()

    for text in (*two_marked, "question", "answer:"):
        assert text not in out + err
    cli.main(["unanswered", "delete", "--all"])
    assert len(marked_command(capsys)[1].splitlines()) == 2


# MARK-AC20, AC 15: the guide is what the owner reads, so what it says is the behaviour.
def test_the_setup_guide_says_what_is_kept_and_how_to_delete_it() -> None:
    # MARK-AC20, AC 3: also an answer whose sending ended with no word whether it arrived.
    guide = (REPO_ROOT / "docs/setup-guide.md").read_text(encoding="utf-8")
    bot_part = guide.split("\n## The Telegram bot\n")[1].split("\n## ")[0]
    part = bot_part.split("\n### Marking answers\n")[1].split("\n### ")[0]
    command = "docker compose --profile telegram exec telegram homespeaker marked"

    for needed in (
        "👍",
        "👎",
        "Wrong facts",
        "Didn't help",
        "Wrong tone",
        "Too long",
        "with their questions",
        "2 days",
        "until you delete",
        "`marked/`",
        "`homelab_gateway_data`",
        f"{command} show <id>",
        f"{command} show --all --json",
        f"{command} delete <id>",
        f"{command} delete --all",
        "`SPEAKER_CASE_DAYS=0`",
        "whether it arrived",
        "30 days",  # MARK-AC20, AC 13: an answer with a finding stays that long
    ):
        assert needed in part
    assert any(line.split("#")[0].rstrip().endswith(command) for line in part.splitlines())
    # MARK-AC20, AC 13: a start with no days also takes the unmarked answers with a finding.
    [off] = [line for line in part.splitlines() if "`SPEAKER_CASE_DAYS=0`" in line]
    assert "unmarked answers with a finding" in off
