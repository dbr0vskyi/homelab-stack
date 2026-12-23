"""Tests for the gateway's noting of spoken questions, as question-cases.spec.md states it.

The model is replaced at HTTP level. The calls of checks have replies of their own,
so that a held check never takes the reply of a question asked meanwhile.
"""

from __future__ import annotations

import asyncio
import json
import logging
import threading
from collections.abc import Callable
from contextlib import suppress
from datetime import timedelta
from typing import Any

# The SDK is built on `httpx2`, the successor of `httpx`.
import httpx2 as httpx
import pytest

from homespeaker import agent
from homespeaker.clock import utc_now
from homespeaker.settings import Settings
from homespeaker.unanswered import WayIn, store
from homespeaker.unanswered.cases import Case, Cause
from homespeaker.unanswered.store import CaseStore
from tests.fake_device import QUESTION, LabelledVoice, gateway, tone, wait_until
from tests.fake_speech import FakeTranscriber
from tests.test_agent import FakeClaude, Reply, asks, use, words
from tests.test_gateway_command import Fakes, fakes, gateway_env, running_gateway
from tests.test_unanswered_notes import NOT_ANSWERED, verdict

__all__ = ["fakes", "gateway_env"]  # fixtures

pytestmark = pytest.mark.usefixtures("noting")

ANSWER = "It is noon"
LINE = "Question answered:"


@pytest.fixture(autouse=True)
def environment(clean_env: object, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)


class SortingClaude(FakeClaude):
    """Answer questions from one list of replies and checks from another."""

    def __init__(self, *replies: Reply, verdicts: tuple[Reply, ...] = ()) -> None:
        super().__init__(*replies)
        self.verdicts = list(verdicts)
        self.checks: list[dict[str, Any]] = []
        self.on_check: Callable[[], None] = lambda: None
        self.gate = threading.Event()  # a held check waits for it
        self.gate.set()
        self.released: list[bool] = []

    def _handle(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        if "output_config" not in body:
            return super()._handle(request)
        self.checks.append(body)
        self.on_check()
        reply = self.verdicts.pop(0)
        self.released.append(self.gate.wait(10))
        return httpx.Response(200, json=reply)

    def given(self, check: int) -> dict[str, Any]:
        """What the check of this number, from 0, was given."""
        content = self.checks[check]["messages"][0]["content"]
        text = content if isinstance(content, str) else content[0]["text"]
        given: dict[str, Any] = json.loads(text)
        return given


def held_until(release: threading.Event) -> Callable[[], None]:
    """A model call that waits for the test."""

    def wait() -> None:
        assert release.wait(10), "the test never released this call"

    return wait


class FailingTranscriber(FakeTranscriber):
    async def transcribe(self, pcm: bytes) -> str:
        raise RuntimeError("no model")


def cases() -> list[Case]:
    return CaseStore(Settings()).kept()


def questions_journalled() -> list[dict[str, Any]]:
    """The journal's entries of questions, not those of checks."""
    files = (Settings().data_dir / "journal").glob("*.jsonl")
    entries = [json.loads(line) for file in files for line in file.read_text().splitlines()]
    return [entry for entry in entries if "check" not in entry]


def lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    logged = [record.getMessage() for record in caplog.records]
    return [line for line in logged if line.startswith(LINE)]


@pytest.mark.parametrize(
    ("failing", "stage", "cause", "question", "answer"),
    [
        ("model", "agent", Cause.FAILED, QUESTION, None),
        ("speech-to-text", "speech-to-text", Cause.FAILED, None, None),
        # The agent's answer came too late to be spoken: the case keeps it.
        ("deadline", "the deadline", Cause.OUT_OF_TIME, QUESTION, ANSWER),
    ],
)
# CASE-AC1, AC 1
def test_a_failed_spoken_turn_is_one_case(
    caplog: pytest.LogCaptureFixture,
    failing: str,
    stage: str,
    cause: Cause,
    question: str | None,
    answer: str | None,
) -> None:
    release = threading.Event()
    claude = SortingClaude(httpx.ConnectError("no route") if failing == "model" else words(ANSWER))
    if failing == "deadline":
        claude.on_call = held_until(release)

    async def run() -> None:
        transcriber = FailingTranscriber("") if failing == "speech-to-text" else None
        # The deadline counts from the end of the speech, a second before the recording's.
        answer_seconds = 1.2 if failing == "deadline" else 20.0
        async with gateway(claude, transcriber=transcriber, answer_seconds=answer_seconds) as rig:
            await rig.ask()
            await rig.device.turns_ended()
            release.set()
            await wait_until(lambda: lines(caplog))

    asyncio.run(run())

    [case] = cases()
    assert (case.way_in, case.cause, case.stage) == (WayIn.SPEAKER, cause, stage)
    assert case.kind
    assert (case.question, case.answer) == (question, answer)
    assert claude.checks == []
    assert lines(caplog) == [f"{LINE} no ({cause}); tools: none"]


# CASE-AC1, AC 1
def test_a_silent_turn_is_no_case(caplog: pytest.LogCaptureFixture) -> None:
    claude = SortingClaude()

    async def run() -> None:
        async with gateway(claude, transcriber=FakeTranscriber("")) as rig:
            await rig.ask()
            await rig.device.turns_ended()

    asyncio.run(run())

    assert cases() == []
    assert lines(caplog) == []


# CASE-AC2, AC 1; JRN-AC10
def test_an_unfinished_answer_is_a_case_and_no_failure_in_the_journal(
    caplog: pytest.LogCaptureFixture,
) -> None:
    claude = SortingClaude(*[asks(use("current_date_and_time", {}))] * 20)

    async def run() -> None:
        async with gateway(claude) as rig:
            await rig.ask()
            await rig.device.turns_ended()
            await wait_until(lambda: lines(caplog))

    asyncio.run(run())

    [case] = cases()
    assert (case.cause, case.stage, case.kind) == (Cause.UNFINISHED, "agent", "unfinished answer")
    assert case.answer == agent.COULD_NOT_FINISH
    assert claude.checks == []
    [entry] = questions_journalled()
    assert "failed_stage" not in entry


# CASE-AC6, AC 2; CASE-AC7, AC 2
def test_an_answered_turn_is_checked_once_after_its_answer_was_sent(
    caplog: pytest.LogCaptureFixture,
) -> None:
    second = "Second answer"
    third = "First sentence. Second sentence"
    claude = SortingClaude(
        words(ANSWER),
        words(second),
        asks(use("current_date_and_time", {})),
        words(third),
        verdicts=(verdict(), verdict(), verdict()),
    )
    sent_at_check: list[bytes] = []

    async def run() -> None:
        async with gateway(claude) as rig:
            claude.on_check = lambda: sent_at_check.append(rig.device.sent_audio)

            async def question(number: int) -> None:
                await rig.ask()
                await rig.device.turns_ended(number)
                await wait_until(lambda: len(lines(caplog)) == number)

            for number in (1, 2, 3):
                await question(number)

    asyncio.run(run())

    heard_first = tone(ANSWER)
    heard_second = heard_first + tone(second)
    heard_third = heard_second + tone("First sentence") + tone("Second sentence")
    assert sent_at_check == [heard_first, heard_second, heard_third]
    assert len(claude.checks) == 3
    assert claude.given(0)["earlier"] is None
    given = claude.given(2)
    assert (given["question"], given["answer"]) == (QUESTION, third)
    # Two exchanges came before: the check is given the latest one.
    assert given["earlier"] == {"question": QUESTION, "answer": second}
    [tool] = given["tools"]
    assert tool["name"] == "current_date_and_time"
    assert tool["result"]
    assert cases() == []


# CASE-AC13, AC 2; CASE-AC15, AC 2
def test_a_held_check_delays_no_question_and_no_stop(caplog: pytest.LogCaptureFixture) -> None:
    claude = SortingClaude(words(ANSWER), words("Later"), verdicts=(NOT_ANSWERED, NOT_ANSWERED))
    claude.gate.clear()

    async def run() -> None:
        async with gateway(claude) as rig:
            await rig.ask()
            await rig.device.turns_ended()
            await wait_until(lambda: claude.checks)
            await rig.ask()
            await rig.device.turns_ended(2)
            assert rig.device.sent_audio == tone(ANSWER) + tone("Later")
            async with asyncio.timeout(5):
                await rig.service.close()
            assert claude.released == []  # the check is still held
        claude.gate.set()

    asyncio.run(run())

    assert cases() == []
    assert lines(caplog) == [f"{LINE} unchecked; tools: none"] * 2


# CASE-AC16, AC 3
def test_a_turn_ended_while_its_answer_plays_is_not_checked(
    caplog: pytest.LogCaptureFixture,
) -> None:
    claude = SortingClaude(words(ANSWER))

    async def run() -> None:
        async with gateway(claude, voice=LabelledVoice(seconds=3.0)) as rig:
            await rig.ask()
            await wait_until(lambda: rig.device.sent_audio)
            rig.device.barge_in()
            await wait_until(lambda: lines(caplog))

    asyncio.run(run())

    assert claude.checks == []
    assert cases() == []
    assert lines(caplog) == [f"{LINE} unchecked; tools: none"]


# CASE-AC16, AC 3
def test_an_ended_turn_whose_model_call_fails_is_a_case(
    caplog: pytest.LogCaptureFixture,
) -> None:
    release = threading.Event()
    claude = SortingClaude(httpx.ConnectError("no route"))
    claude.on_call = held_until(release)

    async def run() -> None:
        async with gateway(claude) as rig:
            await rig.ask()
            await wait_until(lambda: claude.requests)
            rig.device.barge_in()
            release.set()
            await wait_until(lambda: lines(caplog))

    asyncio.run(run())

    [case] = cases()
    assert (case.cause, case.stage, case.question) == (Cause.FAILED, "agent", QUESTION)


def keep_case(question: str, *, days_old: int) -> None:
    then = utc_now() - timedelta(days=days_old)
    CaseStore(Settings(), now=lambda: then).add(
        way_in=WayIn.SPEAKER, cause=Cause.FAILED, question=question
    )


def questions_on_disk() -> list[str]:
    questions = []
    for file in (Settings().data_dir / store.FOLDER).glob("*.json"):
        with suppress(FileNotFoundError):  # the running program may delete it meanwhile
            questions.append(json.loads(file.read_text())["question"])
    return sorted(questions)


# STORE-AC4, AC 5
def test_the_running_gateway_deletes_old_cases(
    fakes: Fakes, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(store, "TIDY_SECONDS", 0.01)

    async def run() -> None:
        async with running_gateway(fakes):
            keep_case("young", days_old=29)
            keep_case("old", days_old=31)
            await wait_until(lambda: questions_on_disk() == ["young"])

    asyncio.run(run())


# STORE-AC5, AC 5
def test_with_no_days_the_gateway_leaves_no_case_after_its_start(
    fakes: Fakes, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")
    keep_case("young", days_old=0)

    async def run() -> None:
        async with running_gateway(fakes):
            assert questions_on_disk() == []

    asyncio.run(run())
