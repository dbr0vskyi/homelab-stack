"""Recording thumbs and findings (docs/specs/feedback-recording.spec.md).

Phoenix is a fake in memory, and time is a clock that the test moves. The recording
thread is only run where a test is about the thread itself.
"""

# No `from __future__ import annotations` here: it would take the module's name, and
# Python 3.14 reads annotations late without it.

import asyncio
import json
import logging
import shutil
import stat
import tempfile
import threading
import urllib.error
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx2
import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from homespeaker import agent, cli, tracing
from homespeaker.brain.client import ask
from homespeaker.brain.messages import Incoming, Source
from homespeaker.clock import utc_now
from homespeaker.evaluation import judge
from homespeaker.feedback import annotations, history, recorder
from homespeaker.judging import brain as brain_judging
from homespeaker.judging import waiting
from homespeaker.judging.waiting import ChosenFor, key_of
from homespeaker.marked import store
from homespeaker.marked.answers import Finding, Reason, SignKind, Verdict, details_of
from homespeaker.records import Carried, ModelCall
from homespeaker.settings import Settings
from homespeaker.unanswered import WayIn
from tests.conftest import REPO_ROOT
from tests.fake_claude_brain import FakeClaude, reply, service_on_socket
from tests.fake_phoenix import FakeAnnotations, FakeSpans
from tests.test_agent import FakeClaude as JudgeClaude
from tests.test_agent import words
from tests.test_evaluation_in_phoenix import _connect_with, _reply
from tests.test_telegram_bot import journalled

KEY = "phoenix-fake-key-0123456789"  # gitleaks:allow
API_KEY = "sk-ant-fake"
TRACE = "ab" * 16
OTHER_TRACE = "cd" * 16
ACCOUNT = "1001"
CHAT = f"chat-{ACCOUNT}"
DAY = timedelta(days=1)

# FREC-AC10: what a line of the history holds, and nothing else.
FIELDS = {
    "asked_at",
    "way_in",
    "name",
    "verdict",
    "reasons",
    "kind",
    "chosen_for",
    "judge_model",
    "prompt_version",
    "prompts",
    "models",
    "fewer_earlier",
}


@pytest.fixture(autouse=True)
def data_dir(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(clean_env / "data"))
    return clean_env / "data"


@pytest.fixture
def key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PHOENIX_API_KEY", KEY)


@pytest.fixture
def phoenix(key: None, monkeypatch: pytest.MonkeyPatch) -> FakeAnnotations:
    return FakeAnnotations(monkeypatch)


class Clock:
    """Seconds that pass only when the test says."""

    def __init__(self) -> None:
        self.seconds = 1000.0

    def __call__(self) -> float:
        return self.seconds


def answers() -> store.AnswerStore:
    return store.AnswerStore(Settings())


def keep(*, trace_id: str | None = TRACE, question: str = "secretquestion?") -> str:
    """A sent answer in the store, asked an hour ago."""
    call = ModelCall(
        model="model-a",
        input_tokens=1,
        output_tokens=1,
        started_ns=0,
        ended_ns=1,
        carried=(Carried("assistant", "v1"),),
    )
    details = details_of(
        asked_at=utc_now() - timedelta(hours=1),
        way_in=WayIn.TELEGRAM,
        question=question,
        earlier=(),
        tool_calls=(),
        model_calls=(call,),
        trace_id=trace_id,
    )
    answer_id = answers().keep(details, answer="secretanswer.", chat=CHAT)
    assert answer_id is not None
    return answer_id


def finding(verdict: Verdict = Verdict.BAD) -> Finding:
    return Finding(
        verdict=verdict,
        kind=SignKind.CORRECTED,
        reasons=[Reason.WRONG_FACTS],
        sentence=f"They corrected secretsentence with {KEY}.",
        read_at=utc_now(),
    )


def lines() -> list[dict[str, Any]]:
    file = Settings().data_dir / "feedback" / "history.jsonl"
    if not file.exists():
        return []
    return [json.loads(line) for line in file.read_text().splitlines()]


def told() -> list[tuple[str, str | None]]:
    """Each line of the history as its name and verdict."""
    return [(line["name"], line["verdict"]) for line in lines()]


def pending() -> list[Path]:
    return list((Settings().data_dir / "feedback" / "pending").glob("*.json"))


def record_and_send(phoenix: FakeAnnotations) -> None:
    """One round of the recording thread."""
    recorder.pass_once(Settings())
    annotations.Sender(Settings()).send()


def warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [record.getMessage() for record in caplog.records if record.levelno >= logging.WARNING]


# The history.


def a_line(age: timedelta = timedelta()) -> history.Line:
    return history.Line(
        asked_at=utc_now() - age,
        way_in=WayIn.TELEGRAM,
        name="thumb",
        verdict="bad",
        reasons=[Reason.TOO_LONG],
    )


# FREC-AC10, FREC-AC11
def test_a_line_holds_the_listed_fields_in_a_private_file() -> None:
    history.add(Settings(), a_line())

    [line] = lines()
    # No field can hold a word, an account number or a trace id.
    assert set(line) == FIELDS
    assert (line["name"], line["verdict"], line["reasons"]) == ("thumb", "bad", ["too_long"])
    file = Settings().data_dir / "feedback" / "history.jsonl"
    assert stat.S_IMODE(file.stat().st_mode) == 0o600
    assert history.read(Settings()) == [history.Line.model_validate(line)]


# FREC-AC12
def test_a_line_older_than_a_year_is_deleted() -> None:
    history.add(Settings(), a_line(366 * DAY))
    history.add(Settings(), a_line(364 * DAY))

    history.prune(Settings())

    [line] = history.read(Settings())
    assert utc_now() - line.asked_at < 365 * DAY


def test_a_line_that_cannot_be_written_is_warned_about_by_its_type(
    caplog: pytest.LogCaptureFixture,
) -> None:
    Settings().data_dir.mkdir(parents=True)
    (Settings().data_dir / "feedback").write_text("in the way")

    history.add(Settings(), a_line())

    [warning] = warnings(caplog)
    assert "Error" in warning
    assert str(Settings().data_dir) not in warning


# The annotations that wait.


def thumb(
    verdict: Verdict = Verdict.BAD, trace_id: str | None = TRACE, age: timedelta = DAY
) -> None:
    annotations.record(Settings(), annotations.thumb(trace_id, verdict, []), utc_now() - age)


# FREC-AC7
@pytest.mark.parametrize("missing", ["key", "trace id"])
def test_without_a_key_or_a_trace_id_nothing_waits(
    monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    fake = FakeAnnotations(monkeypatch)
    if missing == "trace id":
        monkeypatch.setenv("PHOENIX_API_KEY", KEY)

    thumb(trace_id=None if missing == "trace id" else TRACE)
    annotations.remove(
        Settings(), None if missing == "trace id" else TRACE, "thumb", utc_now() - DAY
    )
    annotations.Sender(Settings()).send()

    assert pending() == []
    assert fake.requests == []


def test_the_newest_wish_replaces_an_older_one(phoenix: FakeAnnotations) -> None:
    thumb(Verdict.BAD)
    thumb(Verdict.GOOD)
    annotations.Sender(Settings()).send()

    assert len(phoenix.requests) == 1
    assert phoenix.on(TRACE)["thumb"]["result"] == {"label": "good", "score": 1}

    thumb(Verdict.BAD)
    annotations.remove(Settings(), TRACE, "thumb", utc_now() - DAY)
    annotations.Sender(Settings()).send()

    assert [sent.method for sent in phoenix.requests[1:]] == ["DELETE"]
    assert phoenix.on(TRACE) == {}
    assert pending() == []


# FREC-AC8, FREC-AC9
def test_the_key_is_in_the_header_alone_and_the_answer_is_waited_for_5_seconds(
    phoenix: FakeAnnotations,
) -> None:
    thumb()
    annotations.Sender(Settings()).send()
    annotations.remove(Settings(), TRACE, "thumb", utc_now())
    annotations.Sender(Settings()).send()

    for sent in phoenix.requests:
        assert sent.authorization == f"Bearer {KEY}"
        assert KEY not in sent.url
        assert KEY not in json.dumps(sent.body)
        assert sent.timeout == 5


# FREC-AC9
def test_no_annotation_holds_a_number_of_the_chat_or_account(phoenix: FakeAnnotations) -> None:
    recorder.pass_once(Settings())
    answer_id = keep()
    answers().mark(answer_id, Verdict.BAD)
    answers().add_finding(answer_id, finding())

    record_and_send(phoenix)

    assert len(phoenix.requests) == 2
    assert ACCOUNT not in json.dumps([sent.body for sent in phoenix.requests])


# FREC-AC8
def test_a_redirect_is_not_followed(key: None, monkeypatch: pytest.MonkeyPatch) -> None:
    opened = _connect_with(
        monkeypatch, _reply(302, "Location: http://elsewhere.example/v1/trace_annotations\r\n")
    )
    thumb()

    annotations.Sender(Settings()).send()

    assert len(opened) == 1
    assert len(pending()) == 1


@pytest.mark.parametrize(
    "fault",
    [401, 403, 429, 503, urllib.error.URLError("refused"), TimeoutError()],
    ids=["401", "403", "429", "503", "unreachable", "time-out"],
)
# AC 8, FREC-AC6
def test_an_outage_stops_the_round_and_is_warned_about_once(
    phoenix: FakeAnnotations, caplog: pytest.LogCaptureFixture, fault: int | Exception
) -> None:
    thumb(trace_id=TRACE)
    thumb(trace_id=OTHER_TRACE)
    clock = Clock()
    sender = annotations.Sender(Settings(), clock=clock)
    phoenix.fault = fault

    sender.send()
    assert len(phoenix.requests) == 1
    # Nothing is sent for 10 seconds, then for 20 more.
    clock.seconds += 9
    sender.send()
    assert len(phoenix.requests) == 1
    clock.seconds += 1
    sender.send()
    assert len(phoenix.requests) == 2
    clock.seconds += 19
    sender.send()
    assert len(phoenix.requests) == 2
    clock.seconds += 1
    sender.send()
    assert len(phoenix.requests) == 3
    assert len(warnings(caplog)) == 1
    assert "bad" not in warnings(caplog)[0]

    phoenix.fault = None
    clock.seconds += 40
    sender.send()
    assert pending() == []
    assert set(phoenix.on(TRACE)) == set(phoenix.on(OTHER_TRACE)) == {"thumb"}

    # A second outage is warned about again.
    thumb(Verdict.GOOD)
    phoenix.fault = fault
    sender.send()
    assert len(warnings(caplog)) == 2


# FREC-AC6
def test_the_pause_grows_to_an_hour_at_most(phoenix: FakeAnnotations) -> None:
    thumb()
    clock = Clock()
    sender = annotations.Sender(Settings(), clock=clock)
    phoenix.fault = 503
    for _ in range(12):
        sender.send()
        clock.seconds += 3600
    sent = len(phoenix.requests)
    sender.send()

    clock.seconds += 3599
    sender.send()
    assert len(phoenix.requests) == sent + 1
    clock.seconds += 1
    sender.send()
    assert len(phoenix.requests) == sent + 2


# FREC-AC6
def test_a_trace_that_has_not_arrived_pauses_its_own_item_only(
    phoenix: FakeAnnotations, caplog: pytest.LogCaptureFixture
) -> None:
    phoenix.not_arrived = {TRACE}
    thumb(trace_id=TRACE)
    thumb(trace_id=OTHER_TRACE)
    clock = Clock()
    sender = annotations.Sender(Settings(), clock=clock)

    sender.send()
    assert set(phoenix.on(OTHER_TRACE)) == {"thumb"}
    assert len(pending()) == 1
    assert warnings(caplog) == []

    phoenix.not_arrived = set()
    clock.seconds += 9
    sender.send()
    assert phoenix.on(TRACE) == {}
    clock.seconds += 1
    sender.send()
    assert set(phoenix.on(TRACE)) == {"thumb"}


# FREC-AC6
def test_what_waits_is_sent_at_once_after_a_restart(phoenix: FakeAnnotations) -> None:
    thumb()
    phoenix.fault = urllib.error.URLError("refused")
    annotations.Sender(Settings()).send()

    phoenix.fault = None
    annotations.Sender(Settings()).send()

    assert set(phoenix.on(TRACE)) == {"thumb"}


# FREC-AC6
def test_what_is_for_a_trace_older_than_37_days_is_dropped(phoenix: FakeAnnotations) -> None:
    thumb(trace_id=TRACE, age=38 * DAY)
    thumb(trace_id=OTHER_TRACE, age=36 * DAY)

    annotations.Sender(Settings()).send()

    assert [sent.body["data"][0]["trace_id"] for sent in phoenix.requests] == [OTHER_TRACE]
    assert pending() == []


def test_a_wish_that_changes_while_it_is_sent_is_kept(phoenix: FakeAnnotations) -> None:
    thumb(Verdict.BAD)
    sender = annotations.Sender(Settings())
    phoenix.during = lambda: thumb(Verdict.GOOD)
    sender.send()
    assert len(pending()) == 1

    phoenix.during = lambda: None
    sender.send()

    assert phoenix.on(TRACE)["thumb"]["result"]["label"] == "good"
    assert pending() == []


# What the passes over the kept answers record.


# FREC-AC16
def test_what_was_there_at_the_first_pass_is_left_out(phoenix: FakeAnnotations) -> None:
    answer_id = keep()
    answers().mark(answer_id, Verdict.GOOD)
    answers().add_finding(answer_id, finding())

    record_and_send(phoenix)

    assert phoenix.requests == []
    assert lines() == []

    answers().mark(answer_id, Verdict.BAD)
    record_and_send(phoenix)

    assert set(phoenix.on(TRACE)) == {"thumb"}
    assert told() == [("thumb", "bad")]


# AC 6, FREC-AC4, FREC-AC10
def test_a_thumb_follows_its_mark(phoenix: FakeAnnotations) -> None:
    recorder.pass_once(Settings())
    answer_id = keep()
    answers().mark(answer_id, Verdict.BAD)
    answers().toggle_reason(answer_id, Reason.TOO_LONG)
    answers().toggle_reason(answer_id, Reason.WRONG_FACTS)
    answers().add_finding(answer_id, finding())

    record_and_send(phoenix)

    assert phoenix.on(TRACE)["thumb"] == {
        "trace_id": TRACE,
        "name": "thumb",
        "identifier": f"{TRACE}:thumb",
        "annotator_kind": "HUMAN",
        "result": {"label": "bad", "score": 0},
        "metadata": {"reasons": ["wrong_facts", "too_long"]},
    }
    [marked_line] = [line for line in lines() if line["name"] == "thumb"]
    assert marked_line["reasons"] == ["wrong_facts", "too_long"]
    assert marked_line["way_in"] == "Telegram"
    assert marked_line["prompts"] == {"assistant": "v1"}
    assert marked_line["models"] == ["model-a"]

    answers().mark(answer_id, Verdict.GOOD)
    record_and_send(phoenix)
    assert phoenix.on(TRACE)["thumb"]["result"] == {"label": "good", "score": 1}
    assert phoenix.on(TRACE)["thumb"]["metadata"] == {"reasons": []}

    answers().take_back(answer_id)
    record_and_send(phoenix)
    # The finding's annotation is no thumb: it stays.
    assert set(phoenix.on(TRACE)) == {"reaction"}
    assert [verdict for name, verdict in told() if name == "thumb"] == ["bad", "good", None]


# FREC-AC4
def test_a_deleted_mark_takes_its_annotation(phoenix: FakeAnnotations) -> None:
    recorder.pass_once(Settings())
    answer_id = keep()
    answers().mark(answer_id, Verdict.BAD)
    record_and_send(phoenix)

    assert answers().delete_marked(answer_id)
    record_and_send(phoenix)

    assert phoenix.on(TRACE) == {}
    assert told() == [("thumb", "bad"), ("thumb", None)]


def test_an_answer_without_a_trace_gets_its_line_only(phoenix: FakeAnnotations) -> None:
    recorder.pass_once(Settings())
    answers().mark(keep(trace_id=None), Verdict.BAD)

    record_and_send(phoenix)

    assert phoenix.requests == []
    assert told() == [("thumb", "bad")]


# AC 7, AC 10, FREC-AC5, FREC-AC10
def test_a_finding_is_recorded_as_a_reaction(phoenix: FakeAnnotations) -> None:
    recorder.pass_once(Settings())
    answer_id = keep()
    answers().add_finding(answer_id, finding())

    record_and_send(phoenix)
    record_and_send(phoenix)

    assert len(phoenix.requests) == 1
    reaction = phoenix.on(TRACE)["reaction"]
    assert reaction["identifier"] == f"{TRACE}:reaction"
    assert reaction["annotator_kind"] == "LLM"
    assert reaction["result"] == {
        "label": "bad",
        "score": 0,
        "explanation": "They corrected secretsentence with **********.",
    }
    assert reaction["metadata"] == {"kind": "corrected", "reasons": ["wrong_facts"]}
    [line] = lines()
    assert (line["name"], line["verdict"], line["kind"]) == ("reaction", "bad", "corrected")
    # FREC-AC11: nothing of the words, the chat or the trace.
    for word in ("secret", ACCOUNT, TRACE):
        assert word not in json.dumps(line)


# AC 7, FREC-AC5, FREC-AC10
@pytest.mark.parametrize("which", ["id", "--all"])
def test_a_finding_the_owner_deletes_takes_its_annotation(
    phoenix: FakeAnnotations, which: str
) -> None:
    recorder.pass_once(Settings())
    answer_id = keep()
    answers().mark(answer_id, Verdict.BAD)
    answers().add_finding(answer_id, finding())
    record_and_send(phoenix)
    before = lines()

    assert cli.main(["findings", "delete", answer_id if which == "id" else which]) == 0
    record_and_send(phoenix)

    assert set(phoenix.on(TRACE)) == {"thumb"}
    assert lines() == before


# FREC-AC5
@pytest.mark.parametrize("how", ["age", "keeping off"])
def test_a_finding_that_ages_out_keeps_its_annotation(
    phoenix: FakeAnnotations, monkeypatch: pytest.MonkeyPatch, how: str
) -> None:
    recorder.pass_once(Settings())
    answer_id = keep()
    answers().add_finding(answer_id, finding())
    record_and_send(phoenix)

    if how == "age":

        def later() -> datetime:
            return utc_now() + 31 * DAY

        store.AnswerStore(Settings(), now=later).tidy_findings()
    else:
        monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")
        store.AnswerStore(Settings()).tidy_findings(at_start=True)
    assert not answers().holds(answer_id)
    record_and_send(phoenix)

    assert set(phoenix.on(TRACE)) == {"reaction"}
    assert told() == [("reaction", "bad")]


def test_an_answer_that_cannot_be_read_changes_nothing(phoenix: FakeAnnotations) -> None:
    recorder.pass_once(Settings())
    answer_id = keep()
    answers().mark(answer_id, Verdict.BAD)
    record_and_send(phoenix)
    file = Settings().data_dir / "marked" / f"{answer_id}.json"
    whole = file.read_text()

    file.write_text("cut short")
    record_and_send(phoenix)
    file.write_text(whole)
    record_and_send(phoenix)

    assert set(phoenix.on(TRACE)) == {"thumb"}
    assert told() == [("thumb", "bad")]


def test_a_line_names_why_the_answer_was_chosen_where_that_is_known() -> None:
    recorder.pass_once(Settings())
    answer_id = keep()
    answers().mark(answer_id, Verdict.BAD)
    asked_at = answers().all()[0].asked_at
    held = {key_of(asked_at, WayIn.TELEGRAM): ChosenFor.RANDOM}

    recorder.pass_once(Settings(), lambda asked_at, way_in: held.get(key_of(asked_at, way_in)))

    [line] = lines()
    assert line["chosen_for"] == "random"


# The results of the judge.


def said(verdict: str, why: str) -> dict[str, Any]:
    """A reply of the judge."""
    return words(json.dumps({"explanation": why, "verdict": verdict}))


def leave_to_judge(*, earlier_cut: bool = False) -> None:
    details = details_of(
        asked_at=utc_now() - timedelta(hours=1),
        way_in=WayIn.TELEGRAM,
        question="secretquestion?",
        earlier=(),
        tool_calls=(),
        model_calls=(),
        trace_id=TRACE,
        earlier_cut=earlier_cut,
    )
    waiting.leave(Settings(), details, "secretanswer.", ChosenFor.RANDOM)


# AC 4, AC 5, AC 14, FREC-AC1, FREC-AC2, FREC-AC3, JRN-AC24
@pytest.mark.parametrize("fewer", [False, True], ids=["all earlier", "fewer earlier"])
def test_each_result_of_the_judge_reaches_the_trace_and_the_history(
    phoenix: FakeAnnotations, fewer: bool
) -> None:
    leave_to_judge(earlier_cut=fewer)
    claude = JudgeClaude(
        said("pass", "It answers."),
        said("fail", f"It quotes {KEY}."),
        httpx2.Response(500, json={"type": "error"}),
    )

    brain_judging.pass_once(Settings(), claude.client)
    annotations.Sender(Settings()).send()

    on_trace = phoenix.on(TRACE)
    assert set(on_trace) == {"helpful", "grounded", "tone"}
    versions = {str(name): prompt.version for name, prompt in judge.load_prompts().items()}
    for name, item in on_trace.items():
        assert item["annotator_kind"] == "LLM"
        assert item["metadata"]["model"] == "claude-opus-5-6"
        assert item["metadata"]["prompt_version"] == versions[name]
        assert item["metadata"]["chosen_for"] == "random"
        assert item["metadata"]["fewer_earlier_exchanges"] is fewer
    assert on_trace["helpful"]["result"] == {
        "label": "pass",
        "score": 1.0,
        "explanation": "It answers.",
    }
    assert on_trace["grounded"]["result"]["explanation"] == "It quotes **********."
    assert on_trace["tone"]["result"] == {"label": "error"}
    assert told() == [("helpful", "pass"), ("grounded", "fail"), ("tone", "error")]
    for line in lines():
        assert line["judge_model"] == "claude-opus-5-6"
        assert line["prompt_version"] == versions[line["name"]]
        assert line["chosen_for"] == "random"
        assert line["fewer_earlier"] is fewer
        for word in ("secret", "answers", TRACE):
            assert word not in json.dumps(line)
    # One entry of the journal for each call, the failed one with nothing billed.
    entries = journalled()
    assert [(one["source"], one["judge"], len(one["usage"])) for one in entries] == [
        ("Telegram", True, 1),
        ("Telegram", True, 1),
        ("Telegram", True, 0),
    ]
    assert all(set(one) == {"at", "source", "usage", "judge"} for one in entries)


# FREC-AC1
def test_the_results_of_another_judge_stay_beside_the_new_ones(
    phoenix: FakeAnnotations, monkeypatch: pytest.MonkeyPatch
) -> None:
    for model in ("claude-opus-5-6", "claude-sonnet-5-6"):
        monkeypatch.setenv("SPEAKER_JUDGE_MODEL", model)
        shutil.rmtree(Settings().data_dir / "judging", ignore_errors=True)
        leave_to_judge()
        claude = JudgeClaude(*(said("pass", "Fine.") for _ in range(3)))
        brain_judging.pass_once(Settings(), claude.client)
        annotations.Sender(Settings()).send()

    assert len(phoenix.held) == 6


# AC 9, FREC-AC7
def test_the_line_of_a_thumb_names_why_the_brain_judged_the_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # With no Phoenix key, judging and the history work and nothing is sent.
    phoenix = FakeAnnotations(monkeypatch)
    recorder.pass_once(Settings())
    answer_id = keep()
    asked_at = answers().all()[0].asked_at
    details = details_of(
        asked_at=asked_at,
        way_in=WayIn.TELEGRAM,
        question="secretquestion?",
        earlier=(),
        tool_calls=(),
        model_calls=(),
        trace_id=TRACE,
    )
    waiting.leave(Settings(), details, "secretanswer.", ChosenFor.RANDOM)
    claude = JudgeClaude(*(said("pass", "Fine.") for _ in range(3)))
    brain_judging.pass_once(Settings(), claude.client)

    answers().mark(answer_id, Verdict.BAD)
    record_and_send(phoenix)

    assert [name for name, _ in told()] == ["helpful", "grounded", "tone", "thumb"]
    [line] = [line for line in lines() if line["name"] == "thumb"]
    assert line["chosen_for"] == "random"
    assert pending() == []
    assert phoenix.requests == []


# The results of the rejudging command.


# FREC-AC3, FREC-AC1, AC 8
def test_a_rejudged_result_lands_on_its_trace_and_says_fewer_earlier_exchanges(
    phoenix: FakeAnnotations, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    asked = utc_now() - timedelta(hours=1)
    held = FakeSpans(monkeypatch)
    none_given, one_given, two_given = "ef" * 16, "12" * 16, "34" * 16
    # The number of earlier exchanges the trace holds: none for an older trace.
    traces: list[tuple[str, str, int | None, bool]] = [
        (TRACE, "Hello?", None, True),
        (OTHER_TRACE, "Background task: Count.", None, False),
        (none_given, "None?", 0, False),
        (one_given, "One?", 2, True),
        (two_given, "Background task: Count again.", 3, False),
    ]
    for trace_id, question, earlier, _ in traces:
        attributes: dict[str, Any] = {
            "input.value": question,
            "output.value": "secretanswer.",
            "metadata.source": "telegram",
        }
        if earlier is not None:
            attributes["metadata.earlier_exchanges"] = earlier
        held.add(trace_id, f"{trace_id}-root", "turn", started=asked, attributes=attributes)
    keep()  # the answer of `TRACE`, asked a moment before its trace says
    claude = JudgeClaude(*(said("pass", "Fine.") for _ in range(15)))
    monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)

    since = (asked - DAY).date().isoformat()
    assert cli.main(["rejudge", "--since", since, "--yes"]) == 0

    for trace_id, _, _, fewer in traces:
        on_trace = phoenix.on(trace_id)
        assert set(on_trace) == {"helpful", "grounded", "tone"}
        for item in on_trace.values():
            assert item["metadata"]["fewer_earlier_exchanges"] is fewer
            assert item["metadata"]["chosen_for"] == "rejudged"
    kept_at = answers().all()[0].asked_at
    assert sorted((line["fewer_earlier"], line["asked_at"]) for line in history_times()) == sorted(
        [(True, kept_at)] * 3 + [(True, asked)] * 3 + [(False, asked)] * 9
    )


def history_times() -> list[dict[str, Any]]:
    return [
        {"fewer_earlier": line.fewer_earlier, "asked_at": line.asked_at}
        for line in history.read(Settings())
    ]


# The history command.

NOON = datetime(2026, 12, 20, 11, 0, tzinfo=UTC)


def noted(
    number: int,
    name: str = "helpful",
    verdict: str | None = "pass",
    *,
    at: datetime = NOON,
    chosen_for: ChosenFor | None = ChosenFor.RANDOM,
    fewer_earlier: bool = False,
    prompts: dict[str, str] | None = None,
) -> None:
    """A line of the history about answer `number`."""
    quality = name not in ("thumb", "reaction")
    history.add(
        Settings(),
        history.Line(
            asked_at=at + timedelta(seconds=number),
            way_in=WayIn.TELEGRAM,
            name=name,
            verdict=verdict,
            chosen_for=chosen_for,
            judge_model="judge-a" if quality else None,
            prompt_version="j1" if quality else None,
            prompts={"assistant": "v1"} if prompts is None else prompts,
            fewer_earlier=fewer_earlier,
        ),
    )


def printed(capsys: pytest.CaptureFixture[str], *options: str) -> str:
    assert cli.main(["feedback", *(options or ("--since", "2026-12-20"))]) == 0
    return capsys.readouterr().out


# AC 11, FREC-AC13
def test_the_history_command_prints_the_share_of_passes_of_random_answers(
    capsys: pytest.CaptureFixture[str],
) -> None:
    noted(0, verdict="fail")  # judged again below: the latest result counts
    for number in range(30):
        noted(number, verdict="pass" if number < 24 else "fail", fewer_earlier=number < 4)
    for number in range(30, 35):
        noted(number, verdict="fail", chosen_for=ChosenFor.BAD_SIGN)
    for number, verdict in enumerate(["unknown"] * 3 + ["error"] * 2, start=40):
        noted(number, verdict=verdict)
    for number in range(19):
        noted(number, "tone")
    for number in range(20):
        noted(number, "grounded", prompts={})

    out = printed(capsys)

    assert (
        "helpful, judge-a (prompt j1): 80% pass of 30, 4 with fewer earlier exchanges;"
        " unknown 3, error 2" in out
    )
    assert "tone, judge-a (prompt j1): not enough yet; unknown 0, error 0" in out
    assert "unknown prompt" in out
    assert "grounded, judge-a (prompt j1): 100% pass of 20" in out
    assert "assistant@v1" in out


# FREC-AC14
def test_the_history_command_prints_the_latest_thumbs_and_the_findings(
    capsys: pytest.CaptureFixture[str],
) -> None:
    noted(1, "thumb", "bad", chosen_for=None)
    noted(1, "thumb", "good", chosen_for=None)
    noted(2, "thumb", "bad", chosen_for=None)
    noted(2, "thumb", None, chosen_for=None)  # taken back
    noted(3, "thumb", "bad", chosen_for=None)
    noted(1, "reaction", "bad", chosen_for=None)
    noted(1, "reaction", "bad", chosen_for=None)
    noted(2, "reaction", "good", chosen_for=None)
    noted(9, "thumb", "good", chosen_for=None, prompts={"assistant": "v2"})

    out = printed(capsys)

    first, second = out.split("assistant@v2")
    assert "thumbs: 1 good, 1 bad" in first
    assert "findings: 1 good, 1 bad" in first
    assert "thumbs: 1 good, 0 bad" in second
    assert "findings: 0 good, 0 bad" in second


# FREC-AC13, FREC-AC14
def test_the_history_command_takes_the_days_of_the_time_zone(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SPEAKER_TIMEZONE", "Europe/Warsaw")
    # 23:30 UTC on the 19th is the 20th in Warsaw.
    noted(0, "thumb", "good", at=datetime(2026, 12, 19, 23, 30, tzinfo=UTC))
    noted(1, "thumb", "bad", at=datetime(2026, 12, 20, 23, 30, tzinfo=UTC))
    today = utc_now()
    noted(2, "thumb", "bad", at=today, prompts={"assistant": "now"})
    noted(3, "thumb", "bad", at=today - 31 * DAY, prompts={"assistant": "before"})

    one_day = printed(capsys, "--since", "2026-12-20", "--until", "2026-12-20")
    assert "thumbs: 1 good, 0 bad" in one_day

    by_default = printed(capsys, "--until", today.date().isoformat())
    assert "assistant@before" not in by_default
    assert "No feedback" in printed(capsys, "--since", "2020-01-01", "--until", "2020-01-02")


# FREC-AC15
def test_the_setup_guide_says_what_is_recorded_and_for_how_long() -> None:
    guide = (REPO_ROOT / "docs" / "setup-guide.md").read_text(encoding="utf-8")
    part = guide.split("\n## Judging real answers\n")[1].split("\n## ")[0]

    for needed in (
        "`thumb`",
        "`reaction`",
        "`feedback/history.jsonl`",
        "deleted with its trace",
        "a year",
    ):
        assert needed in part


# The recording thread.


@pytest.fixture
def home(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """A home folder whose path is short enough for a Unix socket."""
    folder = Path(tempfile.mkdtemp(prefix="hs-", dir="/tmp"))
    monkeypatch.setenv("HOME", str(folder))
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    yield
    shutil.rmtree(folder, ignore_errors=True)


# FREC-AC17, FREC-AC6
@pytest.mark.parametrize("case_days", ["30", "0"])
def test_the_brain_answers_and_stops_while_a_recording_is_under_way(
    home: None,
    phoenix: FakeAnnotations,
    monkeypatch: pytest.MonkeyPatch,
    case_days: str,
) -> None:
    monkeypatch.setenv("SPEAKER_CASE_DAYS", case_days)
    monkeypatch.setattr(tracing, "make_exporter", lambda settings: InMemorySpanExporter())
    claude = FakeClaude(monkeypatch)
    claude.script = lambda body: reply("Fine.")
    under_way, release, returned = threading.Event(), threading.Event(), threading.Event()

    def held() -> None:
        under_way.set()
        release.wait(30)
        returned.set()
        # It never gets through, so the item is still pending whenever it is looked at.
        raise urllib.error.URLError("refused")

    phoenix.during = held
    thumb()

    async def scenario() -> str:
        async with service_on_socket():
            assert await asyncio.to_thread(under_way.wait, 10)
            answer = await ask(Incoming("Hello.", "chat-1", Source.TELEGRAM))
        return answer.text

    try:
        assert asyncio.run(scenario()) == "Fine."
        # The brain has stopped, and the request has not come back.
        assert not returned.is_set()
        assert len(pending()) == 1
    finally:
        release.set()
        returned.wait(10)
