"""Tests for noting and checking a question, as question-cases.spec.md states it.

The model is replaced at HTTP level. A check that must still be under way is held
in the fake model by an event that the test releases.
"""

from __future__ import annotations

import asyncio
import json
import logging
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# The SDK is built on `httpx2`, the successor of `httpx`.
import httpx2 as httpx
import pytest

from homespeaker import agent, cli, tracing
from homespeaker.clock import utc_now
from homespeaker.conversation import Exchange
from homespeaker.journal import Journal
from homespeaker.records import ToolCall
from homespeaker.settings import Settings
from homespeaker.unanswered import Notes, Question, WayIn, note_late_result
from homespeaker.unanswered import check as checking
from homespeaker.unanswered.cases import Ability, Case, Cause
from homespeaker.unanswered.store import CaseStore, new_case_id
from tests.fake_device import wait_until
from tests.test_agent import API_KEY, FakeClaude, Reply, message, text, words
from tests.test_gateway_command import gateway_env
from tests.test_say import Alone
from tests.test_tracing import PHOENIX_KEY
from tests.test_voice_check import Voice, wav

__all__ = ["gateway_env"]  # a fixture

pytestmark = pytest.mark.usefixtures("noting")

# Made-up words that must not show up anywhere but in a case and the check's call.
QUESTION = "Will Zanzibar get rain?"
ANSWER = "I cannot look at the Quagga."
EXPLANATION = "No Narwhal data."
SECRET_WORDS = ("Zanzibar", "Quagga", "Narwhal")
MODEL = "claude-test-model"
LINE = "Question answered:"


@pytest.fixture(autouse=True)
def folder(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> Path:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    monkeypatch.setenv("SPEAKER_LLM_MODEL", MODEL)
    caplog.set_level(logging.INFO)
    return clean_env


def verdict(
    answered: bool = True,
    cause: str | None = None,
    ability: str | None = None,
    explanation: str = "",
) -> dict[str, Any]:
    reply = {
        "answered": answered,
        "cause": cause,
        "ability": ability,
        "explanation": explanation,
    }
    return words(json.dumps(reply), tokens=(30, 7))


NOT_ANSWERED = verdict(False, "could not help", "weather", EXPLANATION)


def tool(name: str = "tram_departures", output: str = "Line 4 in 3 minutes.") -> ToolCall:
    return ToolCall(name=name, arguments={}, output=output, failed=False, started_ns=1, ended_ns=2)


def asked(
    question: str | None = QUESTION,
    answer: str | None = ANSWER,
    way_in: WayIn = WayIn.SPEAKER,
    *,
    tool_calls: tuple[ToolCall, ...] = (),
    earlier: Exchange | None = None,
    failure: tuple[str, str] | None = None,
    undelivered: str | None = None,
    sent: bool = True,
    pending: bool = False,
    every_tool_call: bool = True,
) -> Question:
    return Question(
        every_tool_call=every_tool_call,
        way_in=way_in,
        question=question,
        answer=answer,
        tool_calls=tool_calls,
        earlier=earlier,
        failure=failure,
        undelivered=undelivered,
        sent=sent,
        pending=pending,
    )


@dataclass
class Rig:
    """`Notes` with a fake model, a real journal and what they left behind."""

    claude: FakeClaude
    caplog: pytest.LogCaptureFixture

    def __post_init__(self) -> None:
        self.settings = Settings()
        self.journal = Journal(self.settings)
        self.notes = Notes(self.settings, self.claude.client, self.journal)

    def cases(self) -> list[Case]:
        return CaseStore(self.settings).kept()

    def entries(self) -> list[dict[str, Any]]:
        files = (self.settings.data_dir / "journal").glob("*.jsonl")
        return [json.loads(line) for file in files for line in file.read_text().splitlines()]

    def lines(self) -> list[str]:
        return [line for line in self.logged() if line.startswith(LINE)]

    def logged(self, level: int = logging.INFO) -> list[str]:
        return [r.getMessage() for r in self.caplog.records if r.levelno >= level]

    async def note(self, *questions: Question) -> None:
        """Note each question and wait until every one has its line."""
        expected = len(self.lines()) + len(questions)
        for question in questions:
            await self.notes.note(question)
        await wait_until(lambda: len(self.lines()) >= expected)

    def run(self, *questions: Question) -> None:
        async def go() -> None:
            await self.note(*questions)
            await self.notes.close()

        asyncio.run(go())


def rig_with(caplog: pytest.LogCaptureFixture, *replies: Reply) -> Rig:
    return Rig(FakeClaude(*replies), caplog)


class Held:
    """Hold each model call until the test releases it, in the order the calls began."""

    def __init__(self, claude: FakeClaude) -> None:
        self.gates: list[threading.Event] = []
        self.events: list[str] = []
        claude.on_call = self._hold

    def _hold(self) -> None:
        gate = threading.Event()
        self.events.append("start")
        self.gates.append(gate)
        assert gate.wait(10), "the test never released this call"

    def release(self, number: int) -> None:
        self.events.append("end")
        self.gates[number].set()

    async def call(self, number: int) -> None:
        """Wait until the call of this number, from 0, is under way."""
        await wait_until(lambda: len(self.gates) > number)


@pytest.mark.parametrize(
    ("question", "cause", "stage", "kind", "line_cause"),
    [
        (
            asked(answer=None, failure=("agent", "the Claude API cannot be reached"), sent=False),
            Cause.FAILED,
            "agent",
            "the Claude API cannot be reached",
            "failed",
        ),
        (
            asked(None, None, failure=("speech-to-text", "SpeechToTextError"), sent=False),
            Cause.FAILED,
            "speech-to-text",
            "SpeechToTextError",
            "failed",
        ),
        (
            asked(answer=None, failure=("the deadline", "no answer audio in time"), sent=False),
            Cause.OUT_OF_TIME,
            "the deadline",
            "no answer audio in time",
            "out of time",
        ),
        (
            asked(answer=agent.COULD_NOT_FINISH),
            Cause.UNFINISHED,
            "agent",
            "unfinished answer",
            "unfinished",
        ),
        (
            asked(way_in=WayIn.TELEGRAM, undelivered="NetworkError", sent=False),
            Cause.NOT_DELIVERED,
            "sending the answer",
            "NetworkError",
            "not delivered",
        ),
        (
            asked(
                answer=None,
                way_in=WayIn.TELEGRAM,
                failure=("agent", "TimeoutError"),
                undelivered="TimedOut",
                sent=False,
            ),
            Cause.FAILED,
            "agent",
            "TimeoutError",
            "failed",
        ),
    ],
    ids=["agent", "speech-to-text", "deadline", "unfinished", "undelivered", "failed apology"],
)
# CASE-AC1, AC 1; CASE-AC2, AC 1; CASE-AC3, AC 1; CASE-AC4, AC 1; CASE-AC11, AC 3
def test_a_case_by_rule_is_kept_without_a_model_call(
    caplog: pytest.LogCaptureFixture,
    question: Question,
    cause: Cause,
    stage: str,
    kind: str,
    line_cause: str,
) -> None:
    rig = rig_with(caplog)

    rig.run(question)

    [case] = rig.cases()
    assert (case.way_in, case.cause, case.stage, case.kind) == (question.way_in, cause, stage, kind)
    assert (case.question, case.answer) == (question.question, question.answer)
    assert case.at is not None
    assert case.ability is None
    assert rig.claude.requests == []
    assert rig.lines() == [f"{LINE} no ({line_cause}); tools: none"]


# CASE-AC5, AC 1
def test_a_message_that_is_not_text_is_a_case_of_its_kind(caplog: pytest.LogCaptureFixture) -> None:
    rig = rig_with(caplog)

    asyncio.run(rig.notes.note_message("photo"))

    [case] = rig.cases()
    assert (case.way_in, case.cause) == (WayIn.TELEGRAM, Cause.NOT_TEXT)
    assert case.ability is Ability.READING
    assert case.message_kind == "photo"
    assert (case.question, case.answer) == (None, None)
    assert rig.claude.requests == []
    assert rig.lines() == [f"{LINE} no (not text); tools: none"]


# CASE-AC23, AC 5
def test_with_no_days_nothing_is_kept_or_checked(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")
    rig = rig_with(caplog)

    async def go() -> None:
        await rig.note(asked(answer=None, failure=("agent", "TimeoutError"), sent=False))
        await rig.note(asked(answer=agent.COULD_NOT_FINISH))
        await rig.note(asked(way_in=WayIn.TELEGRAM, undelivered="NetworkError", sent=False))
        await rig.note(asked())
        await rig.notes.note_message("photo")
        await rig.notes.close()

    asyncio.run(go())

    assert rig.cases() == []
    assert not (rig.settings.data_dir / "unanswered").exists()
    assert rig.claude.requests == []
    assert rig.lines() == [
        f"{LINE} no (failed); tools: none",
        f"{LINE} no (unfinished); tools: none",
        f"{LINE} no (not delivered); tools: none",
        f"{LINE} unchecked; tools: none",
        f"{LINE} no (not text); tools: none",
    ]


@pytest.mark.parametrize(
    "earlier", [None, Exchange("And the tram?", "In 2 minutes.")], ids=["none", "one"]
)
# CASE-AC6, AC 2; CASE-AC7, AC 2
def test_an_answered_question_gets_one_call_with_what_the_answer_rests_on(
    caplog: pytest.LogCaptureFixture, earlier: Exchange | None
) -> None:
    rig = rig_with(caplog, verdict())

    rig.run(asked(tool_calls=(tool(),), earlier=earlier))

    [request] = rig.claude.requests
    assert request["model"] == MODEL
    [sent] = request["messages"]
    assert sent["role"] == "user"
    content = sent["content"]
    given = json.loads(content if isinstance(content, str) else content[0]["text"])
    assert given["question"] == QUESTION
    assert given["answer"] == ANSWER
    assert given["tools"] == [{"name": "tram_departures", "result": "Line 4 in 3 minutes."}]
    assert given["earlier"] == (
        None if earlier is None else {"question": "And the tram?", "answer": "In 2 minutes."}
    )


# CASE-AC8, AC 2; CHK-AC6, AC 4
def test_the_model_is_told_what_counts_as_answered(caplog: pytest.LogCaptureFixture) -> None:
    rig = rig_with(caplog, verdict())

    rig.run(asked())

    [request] = rig.claude.requests
    system = " ".join(request["system"].lower().split())
    answers = ('"no"', '"there are none"')
    unanswered = ("part", "could not help", "lacked", "another question", "contradict")
    own_knowledge = ("by itself", "from the chat", "no reason to doubt")
    unknown_tools = ("null", "`tools_incomplete`")
    for named in answers + unanswered + own_knowledge + unknown_tools:
        assert named in system


# CHK-AC8, CHK-AC9, CHK-AC10, CHK-AC11, CASE-AC8, AC 1, AC 2
def test_the_model_is_told_of_asking_back_and_of_misheard_words(
    caplog: pytest.LogCaptureFixture,
) -> None:
    rig = rig_with(caplog, verdict())

    rig.run(asked())

    [request] = rig.claude.requests
    system = " ".join(request["system"].lower().split())
    asking_back = (
        "asks the person back",
        "answers the question where the question and `earlier` leave that open",
        "does not answer the question where it asks for what the question or `earlier` "
        "already settles",
        "nor does it where the assistant asks because it lacks the ability to do what was asked",
    )
    misheard = (
        "a spoken question may be misheard",
        "sound odd",
        "similar-sounding everyday request to a home assistant",
        "takes the odd words literally leaves it not answered",
        "its cause is `misunderstood`",
        "its missing ability is that of the likely request",
    )
    as_heard = (
        "makes sense as heard is judged by its own words",
        "not by a similar-sounding request",
        "a written question is never read as another request",
    )
    for named in asking_back + misheard + as_heard:
        assert named in system


# CHK-AC12, CHK-AC13, AC 2
def test_the_model_is_told_what_tool_results_show(caplog: pytest.LogCaptureFixture) -> None:
    rig = rig_with(caplog, verdict())

    rig.run(asked())

    [request] = rig.claude.requests
    system = " ".join(request["system"].lower().split())
    for named in (
        "use the tool results to see a name that was misheard",
        "may be cut off",
        "holds only titles and addresses",
        "does not show what the answer says does not contradict it",
    ):
        assert named in system


# CASE-AC8, CHK-AC16, CHK-AC17, AC 7
def test_the_model_is_told_of_offered_and_noted_feature_requests(
    caplog: pytest.LogCaptureFixture,
) -> None:
    rig = rig_with(caplog, verdict())

    rig.run(asked())

    [request] = rig.claude.requests
    assert "\n## Feature requests\n" in request["system"]
    system = " ".join(request["system"].lower().split())
    for named in (
        "says that the assistant cannot do what was asked and offers to note it as a feature "
        "request does not answer the question",
        "a feature request was noted, and that no tool result contradicts, answers a person "
        "who asked or agreed to have it noted",
        "answered even where it also says that the assistant still cannot do",
        'could not help or could not finish, save as "feature requests" says',
    ):
        assert named in system


# CHK-AC14, CHK-AC15, CHK-AC10, AC 2
def test_the_model_is_told_when_a_tool_contradicts(caplog: pytest.LogCaptureFixture) -> None:
    rig = rig_with(caplog, verdict())

    rig.run(asked())

    [request] = rig.claude.requests
    system = " ".join(request["system"].lower().split())
    for named in (
        "`contradicted by a tool`: a tool result contradicts what the answer says about "
        "the thing that was asked",
        "an answer about another thing than the one asked is `misunderstood`, also where "
        "a tool result shows it",
        "where a tool result contradicts what the answer says about the thing that was asked, "
        "the cause is `contradicted by a tool`, also for an answer that refuses, gives only "
        "a part or asks back",
        "an answer, a refusal included, or a question back, that takes the odd words "
        "literally leaves it not answered",
    ):
        assert named in system


# CASE-AC9, AC 3; JRN-AC12, AC 12
def test_an_answered_question_leaves_no_case_and_a_journal_entry_of_a_check(
    caplog: pytest.LogCaptureFixture,
) -> None:
    rig = rig_with(caplog, verdict())

    rig.run(asked(tool_calls=(tool(),)))

    assert rig.cases() == []
    [entry] = rig.entries()
    assert entry["check"] is True
    assert entry["source"] == "speaker"
    [used] = entry["usage"]
    assert used["model"] == MODEL
    assert (used["input_tokens"], used["output_tokens"]) == (30, 7)
    assert set(entry) == {"at", "source", "usage", "check"}
    assert rig.lines() == [f"{LINE} yes; tools: tram_departures"]


@pytest.mark.parametrize(
    ("cause", "ability"),
    [
        ("could not help", "weather"),
        ("lacked a tool or data", "trams: stop not found"),
        ("misunderstood", "other"),
        ("contradicted by a tool", "weather"),
    ],
)
# CASE-AC10, AC 3; CASE-AC11, AC 3; CASE-AC11, AC 2
def test_a_question_found_not_answered_is_one_case(
    caplog: pytest.LogCaptureFixture, cause: str, ability: str
) -> None:
    rig = rig_with(caplog, verdict(False, cause, ability, EXPLANATION))

    rig.run(asked(way_in=WayIn.TELEGRAM))

    [case] = rig.cases()
    assert (case.way_in, case.cause, case.ability) == (WayIn.TELEGRAM, cause, ability)
    assert (case.question, case.answer, case.explanation) == (QUESTION, ANSWER, EXPLANATION)
    assert case.at is not None
    assert [entry["check"] for entry in rig.entries()] == [True]
    assert rig.lines() == [f"{LINE} no ({cause}); tools: none"]


@pytest.mark.parametrize(
    ("reply", "kind", "journalled"),
    [
        (httpx.ConnectError(f"no route for {QUESTION}"), "APIConnectionError", 0),
        (message([text("{}")], "max_tokens"), "ValueError", 1),
        (verdict(False, "failed", "weather", EXPLANATION), "ValidationError", 1),
        (verdict(False, "could not help", "cooking", EXPLANATION), "ValidationError", 1),
        (verdict(False, None, None, EXPLANATION), "ValidationError", 1),
    ],
    ids=["unreachable", "cut off", "cause on no list", "ability on no list", "no cause"],
)
# CASE-AC12, AC 2
def test_a_check_that_fails_leaves_no_case_and_one_warning(
    caplog: pytest.LogCaptureFixture, reply: Reply, kind: str, journalled: int
) -> None:
    rig = rig_with(caplog, reply)

    rig.run(asked())

    assert rig.cases() == []
    assert rig.logged(logging.WARNING) == [f"A check failed: {kind}"]
    assert len(rig.entries()) == journalled
    assert rig.lines() == [f"{LINE} unchecked; tools: none"]


# CASE-AC12, AC 2
def test_a_late_reply_is_journalled_and_writes_no_case(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(checking, "CHECK_SECONDS", 0.1)
    rig = rig_with(caplog, NOT_ANSWERED)
    held = Held(rig.claude)

    async def go() -> None:
        await rig.note(asked())
        await held.call(0)
        assert rig.entries() == []
        held.release(0)
        await wait_until(rig.entries)
        await rig.notes.close()

    asyncio.run(go())

    assert rig.cases() == []
    assert rig.logged(logging.WARNING) == ["A check failed: TimeoutError"]
    assert rig.lines() == [f"{LINE} unchecked; tools: none"]


# CASE-AC14, AC 2
def test_checks_run_one_after_another(caplog: pytest.LogCaptureFixture) -> None:
    rig = rig_with(caplog, verdict(), verdict(), verdict())
    held = Held(rig.claude)

    async def go() -> None:
        before = set(threading.enumerate())
        for number in range(3):
            await rig.notes.note(asked(f"Question {number}?"))
        # Every task has now taken its first step, so each call that does not wait
        # for the one before it has started its thread.
        await asyncio.sleep(0)
        assert len(set(threading.enumerate()) - before) == 1
        for number in range(3):
            await held.call(number)
            held.release(number)
        await wait_until(lambda: len(rig.lines()) == 3)
        await rig.notes.close()

    asyncio.run(go())

    assert held.events == ["start", "end"] * 3
    assert rig.lines() == [f"{LINE} yes; tools: none"] * 3


# CASE-AC14, AC 2
def test_each_check_has_a_time_limit_of_its_own(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(checking, "CHECK_SECONDS", 2.0)
    rig = rig_with(caplog, verdict(), verdict())
    held = Held(rig.claude)

    async def go() -> None:
        await rig.notes.note(asked())
        await rig.notes.note(asked())
        # The first is never released, so it takes its whole limit.
        await held.call(1)
        held.release(1)
        await wait_until(lambda: len(rig.lines()) == 2)
        held.release(0)
        await wait_until(lambda: len(rig.entries()) == 2)
        await rig.notes.close()

    asyncio.run(go())

    assert rig.lines() == [f"{LINE} unchecked; tools: none", f"{LINE} yes; tools: none"]


# CASE-AC15, AC 2
def test_close_does_not_wait_for_checks(caplog: pytest.LogCaptureFixture) -> None:
    rig = rig_with(caplog, NOT_ANSWERED, NOT_ANSWERED, NOT_ANSWERED)
    held = Held(rig.claude)

    async def go() -> None:
        for _ in range(3):
            await rig.notes.note(asked())
        await held.call(0)
        async with asyncio.timeout(5):
            await rig.notes.close()
        assert rig.lines() == [f"{LINE} unchecked; tools: none"] * 3
        held.release(0)
        await wait_until(rig.entries)

    asyncio.run(go())

    assert rig.cases() == []
    assert len(rig.claude.requests) == 1


# CASE-AC17, AC 4; CASE-AC20, AC 4
def test_a_pending_question_keeps_no_case_and_says_pending(
    caplog: pytest.LogCaptureFixture,
) -> None:
    rig = rig_with(caplog)

    rig.run(asked(answer=None, pending=True))

    assert rig.cases() == []
    assert rig.claude.requests == []
    assert rig.lines() == [f"{LINE} pending; tools: none"]


@pytest.mark.parametrize("failed", [True, False], ids=["failure", "answer"])
# CASE-AC17, AC 4; CASE-AC20, AC 4
def test_a_late_result_is_noted_once_and_writes_no_line(
    caplog: pytest.LogCaptureFixture, failed: bool
) -> None:
    rig = rig_with(caplog, NOT_ANSWERED)

    async def go() -> None:
        await note_late_result(
            rig.notes,
            way_in=WayIn.SPEAKER,
            question=QUESTION,
            answer=None if failed else ANSWER,
            failure=("agent", "TimeoutError") if failed else None,
        )

    asyncio.run(go())

    [case] = rig.cases()
    assert case.way_in is WayIn.SPEAKER
    assert case.cause is (Cause.FAILED if failed else Cause.COULD_NOT_HELP)
    assert len(rig.claude.requests) == (0 if failed else 1)
    assert rig.lines() == []


# CASE-AC19, AC 7; CASE-AC21, AC 6
def test_each_question_has_one_line_without_its_words(caplog: pytest.LogCaptureFixture) -> None:
    rig = rig_with(
        caplog,
        verdict(explanation=EXPLANATION),
        NOT_ANSWERED,
        httpx.ConnectError(f"cannot send {QUESTION} {ANSWER}"),
    )
    tools = (tool("tram_departures", "Quagga"), tool("current_date_and_time", "Narwhal"))

    rig.run(asked(tool_calls=tools))
    rig.run(asked())
    rig.run(asked())
    rig.run(asked(answer=None, pending=True))

    assert rig.lines() == [
        f"{LINE} yes; tools: tram_departures, current_date_and_time",
        f"{LINE} no (could not help); tools: none",
        f"{LINE} unchecked; tools: none",
        f"{LINE} pending; tools: none",
    ]
    everything = "\n".join(rig.logged())
    for word in SECRET_WORDS:
        assert word not in everything


# CASE-AC22, AC 2
def test_a_check_is_not_traced(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    traced: list[object] = []
    monkeypatch.setattr(tracing, "send_trace", lambda *args, **kwargs: traced.append(args))
    monkeypatch.setattr(tracing, "make_exporter", traced.append)
    rig = rig_with(caplog, NOT_ANSWERED)

    rig.run(asked())

    assert traced == []
    assert len(rig.claude.requests) == 1


def given(request: dict[str, Any]) -> dict[str, Any]:
    """The JSON that one check gave the model."""
    [sent] = request["messages"]
    content = sent["content"]
    result: dict[str, Any] = json.loads(content if isinstance(content, str) else content[0]["text"])
    return result


async def late(rig: Rig, **changed: object) -> None:
    """Note one late result of a spoken question, an answer unless told otherwise."""
    arguments: dict[str, Any] = {"way_in": WayIn.SPEAKER, "question": QUESTION, "answer": ANSWER}
    arguments.update(changed)
    await note_late_result(rig.notes, **arguments)


# CHK-AC7, CASE-AC21, AC 2, AC 6
def test_a_check_is_told_whether_the_question_was_spoken(
    caplog: pytest.LogCaptureFixture,
) -> None:
    rig = rig_with(caplog, NOT_ANSWERED, NOT_ANSWERED, NOT_ANSWERED, NOT_ANSWERED)

    async def go() -> None:
        await rig.note(asked())
        await rig.note(asked(way_in=WayIn.TELEGRAM))
        await late(rig)
        await late(rig, way_in=WayIn.TELEGRAM)  # a background task's way in
        await rig.notes.close()

    asyncio.run(go())

    assert [given(request)["spoken"] for request in rig.claude.requests] == [
        True,
        False,
        True,
        False,
    ]
    everything = "\n".join(rig.logged()) + json.dumps(rig.entries())
    for word in SECRET_WORDS:
        assert word not in everything


@pytest.mark.parametrize(
    ("every_tool_call", "tool_calls", "tools", "names"),
    [
        (False, (), None, "unknown"),
        (
            False,
            (ToolCall("web_search", {"query": "Quagga"}, "A page.", False, 1, 2),),
            [{"name": "web_search", "result": "A page."}],
            "web_search",
        ),
        (True, (), [], "none"),
    ],
    ids=["unknown", "some known", "none used"],
)
# CHK-AC5, CASE-AC34, CASE-AC7, AC 3
def test_unknown_tool_calls_are_told_apart_from_none(
    caplog: pytest.LogCaptureFixture,
    every_tool_call: bool,
    tool_calls: tuple[ToolCall, ...],
    tools: list[dict[str, str]] | None,
    names: str,
) -> None:
    rig = rig_with(caplog, verdict(), verdict())

    async def go() -> None:
        await rig.note(asked(tool_calls=tool_calls, every_tool_call=every_tool_call))
        await late(rig, tool_calls=tool_calls, every_tool_call=every_tool_call)
        await rig.notes.close()

    asyncio.run(go())

    assert len(rig.claude.requests) == 2
    for request in rig.claude.requests:
        sent = given(request)
        assert sent["tools"] == tools
        if every_tool_call:
            assert "tools_incomplete" not in sent
        else:
            assert sent["tools_incomplete"] is True
    assert rig.lines() == [f"{LINE} yes; tools: {names}"]


# CASE-AC26, AC 2
def test_a_check_of_a_late_answer_is_told_of_a_limit(caplog: pytest.LogCaptureFixture) -> None:
    rig = rig_with(caplog, verdict(), verdict())

    async def go() -> None:
        await late(rig, at_limit=True)
        await late(rig)

    asyncio.run(go())

    [limited, plain] = [given(request) for request in rig.claude.requests]
    assert limited["limit_reached"] is True
    assert "limit_reached" not in plain


# CASE-AC32, AC 9
def test_the_model_is_told_the_tram_rules_and_the_limit(caplog: pytest.LogCaptureFixture) -> None:
    rig = rig_with(caplog, verdict())

    rig.run(asked())

    [request] = rig.claude.requests
    system = request["system"].lower()

    def rule(name: str) -> str:
        """The list item of one ability, on one line."""
        item = system.split(f"- `{name}`", 1)[1].split("\n- ")[0].split("\n## ")[0]
        return " ".join(item.split())

    assert "another stop than the person probably meant" in rule("trams: stop not found")
    line = rule("trams: line not served")
    for named in ("another line", "bus", "does not hold", "never `other`"):
        assert named in line
    assert "limit_reached" in system


# CASE-AC15, AC 3
def test_close_drops_the_checks_of_late_results(caplog: pytest.LogCaptureFixture) -> None:
    rig = rig_with(caplog, NOT_ANSWERED)
    held = Held(rig.claude)

    async def go() -> None:
        under_way = asyncio.create_task(late(rig))
        await held.call(0)
        waiting = asyncio.create_task(late(rig))
        # Two turns of the loop: it starts its check, and the check waits for its turn.
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        async with asyncio.timeout(5):
            await rig.notes.close()
            await under_way
            await waiting
        assert rig.cases() == []
        held.release(0)
        await wait_until(rig.entries)
        assert rig.cases() == []

        async with asyncio.timeout(5):
            await late(rig)
        assert len(rig.claude.requests) == 1
        assert rig.cases() == []

        await late(rig, answer=None, failure=("agent", "TimeoutError"))

    asyncio.run(go())

    [case] = rig.cases()
    assert (case.cause, case.kind) == (Cause.FAILED, "TimeoutError")
    assert len(rig.claude.requests) == 1


@pytest.mark.parametrize("failed", [True, False], ids=["failure", "verdict"])
# CASE-AC30, AC 10
def test_a_late_result_with_a_case_id_is_kept_once(
    caplog: pytest.LogCaptureFixture, failed: bool
) -> None:
    rig = rig_with(caplog, NOT_ANSWERED)
    case_id = new_case_id(utc_now())
    result: dict[str, Any] = (
        {"answer": None, "failure": ("agent", "TimeoutError")} if failed else {}
    )

    async def go() -> None:
        await late(rig, case_id=case_id, **result)
        await late(rig, case_id=case_id, **result)

    asyncio.run(go())

    assert [case.id for case in rig.cases()] == [case_id]
    assert len(rig.claude.requests) == (0 if failed else 1)


def test_the_store_replaces_a_case_written_again(caplog: pytest.LogCaptureFixture) -> None:
    store = CaseStore(Settings())
    case_id = new_case_id(utc_now())
    assert not store.has(case_id)

    store.add(way_in=WayIn.SPEAKER, cause=Cause.FAILED, case_id=case_id)
    store.add(way_in=WayIn.TELEGRAM, cause=Cause.FAILED, case_id=case_id)

    assert [(case.id, case.way_in) for case in store.kept()] == [(case_id, WayIn.TELEGRAM)]
    assert len(list((Settings().data_dir / "unanswered").iterdir())) == 1
    assert store.has(case_id)
    assert not store.has("../no-id")


def test_with_no_days_a_late_result_with_a_case_id_is_not_checked(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")
    rig = rig_with(caplog)

    asyncio.run(late(rig, case_id=new_case_id(utc_now())))

    assert rig.claude.requests == []
    assert rig.cases() == []


GOLDEN = """\
suite: voice-agent
cases:
  - id: greet
    question: Say hello.
    runs: 1
    expect:
      - contains: hello
"""


@pytest.mark.parametrize("command", ["ask", "eval", "voice-check", "say"])
# CASE-AC18, AC 4, AC 3
def test_the_other_commands_note_nothing(
    folder: Path, monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest, command: str
) -> None:
    noted: list[object] = []

    def record(*args: object, **kwargs: object) -> None:
        noted.append(args)

    async def record_async(*args: object, **kwargs: object) -> None:
        noted.append(args)

    monkeypatch.setattr(Notes, "note", record_async)
    monkeypatch.setattr(Notes, "note_message", record_async)
    monkeypatch.setattr(Notes, "check_later", record)
    monkeypatch.setattr(CaseStore, "add", record)
    if command == "ask":
        claude = FakeClaude(httpx.ConnectError("no route"))
        monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)
        assert cli.main(["ask", QUESTION]) == cli.EXIT_MODEL_FAILED
    elif command == "eval":
        claude = FakeClaude(words("hello"))
        monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)
        (folder / "evals").mkdir()
        (folder / "evals" / "golden.yaml").write_text(GOLDEN, encoding="utf-8")
        # No price is held for the model of this test's settings.
        assert cli.main(["eval", "--no-limit"]) == cli.EXIT_OK
    elif command == "voice-check":
        Voice(monkeypatch)
        assert cli.main(["voice-check", str(wav(folder / "question.wav"))]) == cli.EXIT_OK
    else:
        # A home folder whose path is short enough for the gateway's Unix socket.
        request.getfixturevalue("gateway_env")
        Alone(monkeypatch)
        assert cli.main(["say", QUESTION]) == cli.EXIT_OK

    assert noted == []
    assert not (Settings().data_dir / "unanswered").exists()
