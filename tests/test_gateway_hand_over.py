"""The gateway's hand-over to the brain, as voice-hand-over.spec.md states it.

The brain is a handler served on the agent's real socket, under a short `HOME`.
"""

from __future__ import annotations

import asyncio
import functools
import json
import logging
import math
import re
import shutil
import tempfile
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from contextlib import AbstractContextManager, nullcontext
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx2
import pytest
from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export import SpanExportResult
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from homespeaker import prompts, tracing
from homespeaker.brain import server
from homespeaker.brain.client import Incoming, Reply, Source, socket_path
from homespeaker.brain.messages import Request, failed
from homespeaker.brain.service import WORKING_ON_IT, BrainService
from homespeaker.conversation import Exchange
from homespeaker.costs import calls_cost
from homespeaker.gateway import service as gateway_service
from homespeaker.gateway.hand_over import HandOverRecord
from homespeaker.gateway.pacing import Pacer
from homespeaker.gateway.service import CONVERSATION_QUIET_SECONDS
from homespeaker.gateway.turn import APOLOGY, Turn, TurnParts
from homespeaker.journal import Entry, Journal
from homespeaker.records import ModelCall
from homespeaker.settings import Settings
from tests.fake_claude_brain import FakeClaude as BrainClaude
from tests.fake_claude_brain import brain as brain_home
from tests.fake_claude_brain import reply as brain_reply
from tests.fake_claude_brain import service_on_socket, tool_results
from tests.fake_claude_brain import use as brain_use
from tests.fake_device import QUESTION, Gateway, LabelledVoice, gateway, tone, wait_until
from tests.test_agent import API_KEY, FakeClaude, asks, use, words
from tests.test_agent_evaluation import HAND_OVER_DESCRIPTION, SPEECH_LINE
from tests.test_brain_client import serving
from tests.test_brain_service import Gate, left, outbox_holds
from tests.test_gateway_tracing import Phoenix
from tests.test_tracing import PHOENIX_KEY, attributes, spans_named

WORDS = "Let me check."
HAND_OVER = asks(use("ask_smart_agent", {}))
SAID = "The quokka office opens at nine"
REPLY = Reply(text="The long quokka text of the reply.", spoken=SAID)
PENDING = Reply(
    text="A quokka longer text", spoken="I will send the quokka by Telegram", pending=True
)
BUSY = failed("Sorry, I am still busy with the quokka question", "brain", "busy")
RUN_FAILED = failed("Sorry, I could not finish the quokka question", "brain", "limit")
OWN_ANSWER = "I cannot look that up"
LINE = (
    "When the answer needs information that you do not surely know, or that may have"
    " changed since you were trained, call ask_smart_agent. Never answer that you do"
    " not know something, cannot look it up or have no access to it before you have"
    " called it."
)
BRAIN_CALL = ModelCall("claude-sonnet-5-6", 100, 20, 0, 1)


@pytest.fixture(autouse=True)
def home(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """An API key, and a home folder whose path is short enough for a Unix socket."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    folder = Path(tempfile.mkdtemp(prefix="hs-", dir="/tmp"))
    monkeypatch.setenv("HOME", str(folder))
    yield
    shutil.rmtree(folder, ignore_errors=True)


class Brain:
    """A handler that keeps what it gets and replies once it is released."""

    def __init__(self, reply: Reply = REPLY, *, held: bool = False) -> None:
        self.reply = reply
        self.requests: list[Request] = []
        self.release = threading.Event()
        if not held:
            self.release.set()
        self.cancelled = threading.Event()
        self.finished = threading.Event()  # the work it went on with after a pending reply
        self._later: asyncio.Task[None] | None = None

    async def __call__(self, request: Request) -> Reply:
        self.requests.append(request)
        if self.reply.pending:
            self._later = asyncio.create_task(self._work())
            return self.reply
        await self._work()
        return self.reply

    async def _work(self) -> None:
        try:
            while not self.release.is_set():
                await asyncio.sleep(0.005)
        except asyncio.CancelledError:
            self.cancelled.set()
            raise
        self.finished.set()


async def breaks(request: Request) -> Reply:
    """A brain whose connection breaks before its reply."""
    raise asyncio.CancelledError


def brain_of(kind: str) -> AbstractContextManager[None]:
    """No brain at all, or one that breaks the connection."""
    return serving(breaks) if kind == "broken" else nullcontext()


@pytest.fixture
def turns(monkeypatch: pytest.MonkeyPatch) -> list[Turn]:
    """The spoken turns that the gateway starts, kept to read their records."""
    started: list[Turn] = []

    class Kept(Turn):
        def __init__(
            self,
            parts: TurnParts,
            on_finished: Callable[[Turn], None],
            **options: bool,
        ) -> None:
            super().__init__(parts, on_finished, **options)
            started.append(self)

    monkeypatch.setattr(gateway_service, "Turn", Kept)
    return started


@pytest.fixture
def exported(monkeypatch: pytest.MonkeyPatch) -> InMemorySpanExporter:
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    exporter = InMemorySpanExporter()
    monkeypatch.setattr(tracing, "make_exporter", lambda settings: exporter)
    return exporter


async def turn(rig: Gateway, count: int = 1) -> None:
    """One spoken question, to the end of its turn."""
    await rig.ask()
    await rig.device.turns_ended(count)


def said_in(request: dict[str, Any]) -> list[str]:
    """What the model was given: the earlier exchanges and the question."""
    return [message["content"] for message in request["messages"]]


def offered(request: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {tool["name"]: tool for tool in request["tools"]}


def journal() -> list[Entry]:
    today = datetime.now(UTC).date()
    return Journal(Settings()).read(today - timedelta(days=1), today + timedelta(days=1))


def loud_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [record.getMessage() for record in caplog.records if record.levelno >= logging.INFO]


# HAND-AC1, HAND-AC2, TURN-AC41, AC 1
def test_the_first_asking_offers_the_hand_over_and_asks_for_it() -> None:
    claude = FakeClaude(HAND_OVER)

    async def run() -> None:
        async with gateway(claude) as rig:
            await turn(rig)

    with serving(Brain()):
        asyncio.run(run())

    [request] = claude.requests
    tool = offered(request)["ask_smart_agent"]
    assert tool["input_schema"]["properties"] == {}
    assert tool["description"] == HAND_OVER_DESCRIPTION
    assert request["system"].endswith(f"\n{SPEECH_LINE}\n{LINE}\n")


# HAND-AC4, AC 2
def test_a_handed_over_question_reaches_the_brain_once() -> None:
    claude = FakeClaude(words("It is noon."), HAND_OVER, HAND_OVER)
    brain = Brain()

    async def run() -> None:
        async with gateway(claude) as rig:
            for count in (1, 2, 3):
                await turn(rig, count)

    with serving(brain):
        asyncio.run(run())

    first, second = (request.incoming for request in brain.requests)
    earlier = (Exchange(QUESTION, "It is noon."),)
    assert first == Incoming(QUESTION, "speaker", Source.VOICE, earlier)
    assert second is not None
    assert second.conversation == "speaker"
    assert len(claude.requests) == 3


# HAND-AC6, HAND-AC8, AC 3
def test_the_words_come_from_the_start_and_play_while_the_brain_works() -> None:
    brain = Brain(held=True)

    async def run() -> None:
        async with gateway(FakeClaude(HAND_OVER)) as rig:
            rig.voice.fail_on = "Let me"  # it cannot say them any more
            await rig.ask()
            await wait_until(lambda: bytes(rig.device.received) == tone(WORDS))
            brain.release.set()
            await rig.device.turns_ended()
            assert bytes(rig.device.received) == tone(WORDS) + tone(SAID)

    with serving(brain):
        asyncio.run(run())


# HAND-AC6, HAND-AC8, AC 3
def test_long_words_delay_no_question_and_the_reply_follows_them_at_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    brain = Brain()
    sent_at: list[float] = []
    # A clock that moves only when the pacer sleeps, and only once it may.
    now = time.monotonic()
    may_play = asyncio.Event()

    def clock() -> float:
        return now

    async def sleep(seconds: float) -> None:
        nonlocal now
        await may_play.wait()
        now += seconds
        await asyncio.sleep(0)

    monkeypatch.setattr(
        "homespeaker.gateway.turn.Pacer", functools.partial(Pacer, clock=clock, sleep=sleep)
    )

    async def run() -> None:
        nonlocal now
        async with gateway(FakeClaude(HAND_OVER), voice=LabelledVoice(seconds=1.0)) as rig:
            now = time.monotonic()  # not before the device began to count
            rig.device.clock = clock
            send = rig.device.send_voice_assistant_audio

            def timed(data: bytes) -> None:
                sent_at.append(clock())
                send(data)

            monkeypatch.setattr(rig.device, "send_voice_assistant_audio", timed)
            words_audio = tone(WORDS, 1.0)
            await rig.ask()
            await wait_until(lambda: brain.requests)
            assert len(rig.device.sent_audio) < len(words_audio)
            may_play.set()
            await rig.device.turns_ended()

            assert bytes(rig.device.received) == words_audio + tone(SAID, 1.0)
            assert rig.device.dropped == b""
            # The reply's first chunk follows the words as closely as the pacer
            # allows, long before the device has played them: no silence between.
            first_of_reply = sent_at[math.ceil(len(words_audio) / 1024)]
            behind = (len(words_audio) + 1024 - 8192) / 32000
            assert first_of_reply - sent_at[0] == pytest.approx(behind)

    with serving(brain):
        asyncio.run(run())


@pytest.mark.parametrize(
    ("reply", "spoken"),
    [
        (Reply(text="word " * 60, spoken=" ".join(["word"] * 40)), " ".join(["word"] * 40)),
        (BUSY, BUSY.spoken),
        (PENDING, PENDING.spoken),
        (Reply(text="It takes longer", pending=True), "It takes longer"),
    ],
    ids=["answered", "failed", "pending", "pending without spoken"],
)
# HAND-AC9, HAND-AC10, AC 4
def test_the_reply_is_spoken_whole_after_the_words(reply: Reply, spoken: str) -> None:
    brain = Brain(reply)

    async def run() -> None:
        async with gateway(FakeClaude(HAND_OVER)) as rig:
            await turn(rig)
            assert bytes(rig.device.received) == tone(WORDS) + tone(spoken)
            assert rig.device.sent_audio == tone(WORDS) + tone(spoken)
            assert rig.device.events.count("TTS_STREAM_START") == 1
            brain.release.set()

    with serving(brain):
        asyncio.run(run())


# HAND-AC10, AC 4
def test_a_pending_reply_of_the_brain_is_spoken_and_its_result_is_not(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The brain here is the service itself, as `homespeaker brain` runs it."""
    monkeypatch.setenv("TELEGRAM_ACCOUNTS", "1001")  # a late result has someone to go to
    monkeypatch.setattr("homespeaker.gateway.hand_over.WAIT_SECONDS", 0.1)
    brain_model = BrainClaude(monkeypatch)
    brain_model.script = lambda body: brain_reply(SAID)
    gate = Gate(brain_model, monkeypatch)
    gate.hold = lambda body: True  # the run cannot end before the gate is opened

    async def run() -> None:
        async with service_on_socket(), gateway(FakeClaude(HAND_OVER)) as rig:
            await turn(rig)
            # The voice speaks one sentence at a time.
            said = b"".join(tone(part) for part in (WORDS, *WORKING_ON_IT.split(". ")))
            assert rig.device.sent_audio == said
            gate.open()
            await outbox_holds(1)
            assert left() == [(SAID, None)]  # the result went to Telegram
            assert rig.device.sent_audio == said

    asyncio.run(run())


@pytest.mark.parametrize(
    ("missing", "kind"), [("absent", "FileNotFoundError"), ("broken", "ValidationError")]
)
# HAND-AC11, HAND-AC12, TURN-AC41, AGT-AC5, AC 5
def test_without_a_brain_the_agent_answers_as_before(
    missing: str, kind: str, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    claude = FakeClaude(words("It is noon."), HAND_OVER, words(OWN_ANSWER), words("Noon."))

    async def run() -> None:
        async with gateway(claude) as rig:
            await turn(rig)
            await turn(rig, 2)
            assert rig.device.sent_audio == tone("It is noon.") + tone(WORDS) + tone(OWN_ANSWER)
            await turn(rig, 3)

    with brain_of(missing):
        asyncio.run(run())

    _, first, second, following = claude.requests
    assert said_in(second) == said_in(first)
    assert "ask_smart_agent" not in offered(second)
    assert second["system"] == prompts.load("voice-agent").text
    assert "ask_smart_agent" in offered(following)
    assert following["system"].endswith(f"\n{SPEECH_LINE}\n{LINE}\n")
    [warning] = [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING]
    assert "connection" in warning
    assert kind in warning
    logged = " ".join(loud_lines(caplog))
    assert "Zanzibar" not in logged
    assert "next tram" not in logged


# HAND-AC11, BASK-AC14, AGT-AC5, AC 8
def test_a_question_that_a_stop_of_the_brain_cuts_short_is_answered_and_journalled_once(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The brain here is the service itself, stopped while the speaker waits for it."""
    brain_model = BrainClaude(monkeypatch)
    brain_model.script = lambda body: brain_reply(brain_use("current_date_and_time"))
    gate = Gate(brain_model, monkeypatch)
    gate.hold = lambda body: bool(tool_results(body))  # the run has had one reply
    claude = FakeClaude(HAND_OVER, words(OWN_ANSWER), words("Noon."))

    async def run() -> None:
        async with brain_home(tmp_path) as home_, gateway(claude) as rig:
            service = BrainService(home_.assistant)
            listening = await server.serve(service.handle, socket_path())
            try:
                await rig.ask()
                await gate.requests(2)
                await service.close(grace=0)
                await rig.device.turns_ended()
            finally:
                listening.close()
                await listening.wait_closed()
            assert rig.device.sent_audio == tone(WORDS) + tone(OWN_ANSWER)
            await turn(rig, 2)

    asyncio.run(run())

    _, second, following = claude.requests
    assert "ask_smart_agent" not in offered(second)
    assert second["system"] == prompts.load("voice-agent").text
    assert "ask_smart_agent" in offered(following)
    assert following["system"].endswith(f"\n{SPEECH_LINE}\n{LINE}\n")
    # One entry for each question, in either order. The first holds two calls of
    # the text agent and one of the brain.
    entries = journal()
    assert sorted(len(entry.usage) for entry in entries) == [1, 3]
    assert [(entry.failed_stage, entry.cause) for entry in entries] == [(None, None)] * 2


@pytest.mark.parametrize(
    ("answer_seconds", "lowest", "highest"), [(20.0, 12.0, 12.0), (8.0, 3.0, 7.9), (2.8, 0.0, 0.0)]
)
# HAND-AC5, AC 6
def test_the_brain_is_given_twelve_seconds_or_what_the_turn_has_left(
    answer_seconds: float, lowest: float, highest: float
) -> None:
    brain = Brain()

    async def run() -> None:
        async with gateway(FakeClaude(HAND_OVER), answer_seconds=answer_seconds) as rig:
            await turn(rig)

    with serving(brain):
        asyncio.run(run())

    [request] = brain.requests
    assert request.wait_seconds is not None
    assert lowest <= request.wait_seconds <= highest


# TURN-AC12, AC 6
def test_the_words_do_not_meet_the_deadline() -> None:
    brain = Brain(held=True)

    async def run() -> None:
        async with gateway(FakeClaude(HAND_OVER), answer_seconds=3.0) as rig:
            await turn(rig)
            assert bytes(rig.device.received) == tone(WORDS) + tone(APOLOGY)

    with serving(brain):
        asyncio.run(run())


# HAND-AC13, AC 7
@pytest.mark.parametrize("ending", ["wake word", "stop request", "lost connection", "apology"])
def test_a_turn_that_ends_before_the_reply_cancels_the_question(ending: str) -> None:
    brain = Brain(held=True)
    seconds = 3.0 if ending == "apology" else 20.0

    async def run() -> None:
        async with gateway(FakeClaude(HAND_OVER), answer_seconds=seconds) as rig:
            await rig.ask()
            await wait_until(lambda: brain.requests)
            if ending == "wake word":
                rig.device.barge_in()
            elif ending == "stop request":
                await rig.device.stop_request()
            elif ending == "lost connection":
                rig.device.drop()
            await wait_until(brain.cancelled.is_set)
            brain.release.set()
            await asyncio.sleep(0.1)
            assert tone(SAID) not in rig.device.sent_audio

    with serving(brain):
        asyncio.run(run())


# HAND-AC13, AC 7
def test_a_wake_word_after_a_pending_reply_leaves_the_brain_at_work() -> None:
    brain = Brain(PENDING, held=True)

    async def run() -> None:
        async with gateway(FakeClaude(HAND_OVER), voice=LabelledVoice(seconds=1.0)) as rig:
            await rig.ask()
            await wait_until(lambda: len(rig.device.sent_audio) > len(tone(WORDS, 1.0)))
            rig.device.barge_in()
            await rig.device.turns_ended()
            brain.release.set()
            await wait_until(brain.finished.is_set)
            assert not brain.cancelled.is_set()

    with serving(brain):
        asyncio.run(run())


# HAND-AC14, AC 7
def test_a_turn_that_ended_before_the_hand_over_asks_no_brain(turns: list[Turn]) -> None:
    claude = FakeClaude(HAND_OVER)
    release = threading.Event()

    def hold() -> None:
        release.wait(10)

    claude.on_call = hold
    brain = Brain()

    async def run() -> None:
        async with gateway(claude) as rig:
            await rig.ask()
            await wait_until(lambda: claude.requests)
            rig.device.barge_in()
            await rig.device.turns_ended()
            release.set()

    with serving(brain):
        asyncio.run(run())

    assert brain.requests == []
    assert turns[0].hand_over_record == HandOverRecord()


@pytest.mark.parametrize(
    ("ending", "remembered"),
    [
        ("answered", SAID),
        ("pending", PENDING.spoken),
        ("no brain", OWN_ANSWER),
        ("cut short in the reply", SAID),
        ("failed", None),
        ("cancelled after the words", None),
        ("apology", None),
    ],
)
# TURN-AC32, TURN-AC33, TURN-AC34, AC 8
def test_what_a_handed_over_question_leaves_in_the_conversation(
    ending: str, remembered: str | None
) -> None:
    reply = {"pending": PENDING, "failed": BUSY}.get(ending, REPLY)
    brain = Brain(reply, held=ending in ("cancelled after the words", "apology"))
    replies = [HAND_OVER, words("Noon.")]
    if ending == "no brain":
        replies.insert(1, words(OWN_ANSWER))
    claude = FakeClaude(*replies)
    slow = ending == "cut short in the reply"
    voice = LabelledVoice(seconds=1.0 if slow else 0.1)
    seconds = 3.0 if ending == "apology" else 20.0

    async def run() -> None:
        async with gateway(claude, voice=voice, answer_seconds=seconds) as rig:
            await rig.ask()
            if slow:
                await wait_until(lambda: len(rig.device.sent_audio) > len(tone(WORDS, 1.0)))
                rig.device.barge_in()
            elif ending == "cancelled after the words":
                await wait_until(lambda: bytes(rig.device.received) == tone(WORDS))
                rig.device.barge_in()
            await rig.device.turns_ended()
            await turn(rig, 2)

    with nullcontext() if ending == "no brain" else serving(brain):
        asyncio.run(run())

    carried = [] if remembered is None else [QUESTION, remembered]
    assert said_in(claude.requests[-1]) == [*carried, QUESTION]


@pytest.mark.parametrize(
    ("ending", "calls", "failure"),
    [
        ("answered", 3, None),
        ("failed", 3, ("brain", "limit")),
        ("no brain", 2, None),
        ("voice fails on a failed reply", 3, ("text-to-speech", "RuntimeError")),
        ("pending", None, None),
        ("cancelled", None, None),
        ("no reply", None, None),
    ],
)
# JRN-AC15, JRN-AC16, JRN-AC14, TGB-AC15, AC 9
def test_the_journal_entry_of_a_handed_over_turn(
    ending: str, calls: int | None, failure: tuple[str, str] | None
) -> None:
    reply = RUN_FAILED if "failed" in ending else REPLY
    # A run's reply holds its model calls. A pending one is sent before the run
    # ends and holds none.
    reply = replace(reply, model_calls=(BRAIN_CALL, BRAIN_CALL))
    brain = Brain(
        PENDING if ending == "pending" else reply,
        held=ending in ("cancelled", "no reply"),
    )
    claude = FakeClaude(HAND_OVER, words(OWN_ANSWER))
    seconds = 3.0 if ending == "no reply" else 20.0

    async def run() -> None:
        async with gateway(claude, answer_seconds=seconds) as rig:
            if ending == "voice fails on a failed reply":
                rig.voice.fail_on = "quokka"
            await rig.ask()
            if ending == "cancelled":
                await wait_until(lambda: brain.requests)
                rig.device.barge_in()
            await rig.device.turns_ended()

    with nullcontext() if ending == "no brain" else serving(brain):
        asyncio.run(run())

    # The gateway has closed, so everything the turn had to write is written.
    if calls is None:
        assert journal() == []
        return
    [entry] = journal()
    assert len(entry.usage) == calls
    assert (entry.failed_stage, entry.cause) == (failure or (None, None))


@pytest.mark.parametrize(
    ("ending", "record", "outcome"),
    [
        ("answered", HandOverRecord(True, False, False), "answered"),
        ("pending", HandOverRecord(True, True, False), "pending"),
        ("failed", HandOverRecord(True, False, True), "failed"),
        ("no brain", HandOverRecord(True, False, True), "failed"),
        ("cancelled", HandOverRecord(True, False, False), "cancelled"),
    ],
)
# HAND-AC15, HAND-AC16, TURN-AC20, AC 10
def test_the_record_and_the_log_line_of_a_hand_over(
    ending: str,
    record: HandOverRecord,
    outcome: str,
    turns: list[Turn],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    reply = {"pending": PENDING, "failed": BUSY}.get(ending, REPLY)
    brain = Brain(reply, held=ending == "cancelled")
    claude = FakeClaude(HAND_OVER, words(OWN_ANSWER))

    async def run() -> None:
        async with gateway(claude) as rig:
            await rig.ask()
            if ending == "cancelled":
                await wait_until(lambda: brain.requests)
                rig.device.barge_in()
            await rig.device.turns_ended()

    with nullcontext() if ending == "no brain" else serving(brain):
        asyncio.run(run())

    assert turns[0].hand_over_record == record
    [line] = [line for line in loud_lines(caplog) if "handed over" in line]
    assert outcome in line
    assert re.search(r"\d+\.\d s\b", line)  # how long the brain was waited for
    logged = " ".join(loud_lines(caplog))
    for word in ("Zanzibar", "next tram", "quokka", OWN_ANSWER):
        assert word not in logged


# HAND-AC17, AC 10, AC 7
@pytest.mark.parametrize("ending", ["answered", "no brain"])
def test_the_trace_holds_the_work_of_the_text_agent_only(
    ending: str, exported: InMemorySpanExporter, turns: list[Turn]
) -> None:
    claude = FakeClaude(HAND_OVER, words(OWN_ANSWER))
    brain = Brain(replace(REPLY, model_calls=(BRAIN_CALL, BRAIN_CALL)))

    async def run() -> None:
        async with gateway(claude) as rig:
            await turn(rig)

    with nullcontext() if ending == "no brain" else serving(brain):
        asyncio.run(run())

    spans = exported.get_finished_spans()
    # The turn's entry costs the text agent's calls, and none of the brain's.
    agents = [turns[0].agent, turns[0].second]
    made = [call for agent_ in agents if agent_ for call in agent_.result().turn.model_calls]
    [root] = [span for span in spans if span.name == "turn"]
    names = [span.name for span in spans]
    assert attributes(root)["input.value"] == QUESTION
    assert "ask_smart_agent" in names
    assert "quokka" not in json.dumps([span.to_json() for span in spans])
    cost = json.loads(attributes(root)["metadata"])["cost_usd"]
    assert cost == calls_cost(made) > 0
    if ending == "answered":
        assert not attributes(root).get("output.value")
        assert names.count("model-call") == 1
    else:
        assert attributes(root)["output.value"] == OWN_ANSWER
        assert names.count("model-call") == 2
        assert names.count("agent") == 2


# TURN-AC21, TURN-AC39, AC 8
def test_a_handed_over_turn_is_traced_once_and_waits_for_no_trace(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    phoenix = Phoenix()
    phoenix.held.clear()  # a Phoenix that does not answer
    monkeypatch.setattr(tracing, "make_exporter", lambda settings: phoenix)
    brain = Brain()

    async def run() -> None:
        async with gateway(FakeClaude(HAND_OVER, HAND_OVER)) as rig:
            await turn(rig)
            await turn(rig, 2)
            assert bytes(rig.device.received) == (tone(WORDS) + tone(SAID)) * 2
            assert phoenix.spans == []  # both were answered while the first trace was held
            phoenix.held.set()
            await wait_until(lambda: len(phoenix.named("turn")) == 2)

    with serving(brain):
        asyncio.run(run())

    assert len(brain.requests) == 2
    for request in brain.requests:
        assert request.incoming is not None
        assert request.incoming.text == QUESTION
        assert request.wait_seconds is not None
        assert 0 < request.wait_seconds <= 12
    assert len(phoenix.named("turn")) == 2


def told_of_traces(brain: Brain) -> list[tuple[str | None, str | None]]:
    """The trace context and the session name that came with each question."""
    incoming = [request.incoming for request in brain.requests]
    return [(sent.trace_context, sent.session_name) for sent in incoming if sent is not None]


# HAND-AC20, AC 1
def test_the_brain_is_told_where_the_turns_trace_is(exported: InMemorySpanExporter) -> None:
    brain = Brain()

    async def run() -> None:
        async with gateway(FakeClaude(HAND_OVER, HAND_OVER)) as rig:
            await turn(rig)
            await turn(rig, 2)

    with serving(brain):
        asyncio.run(run())

    calls = spans_named(exported, "ask_smart_agent")
    expected = [
        f"00-{span.context.trace_id:032x}-{span.context.span_id:016x}-01"
        for span in calls
        if span.context is not None
    ]
    assert [context for context, _ in told_of_traces(brain)] == expected
    assert len({span.context.trace_id for span in calls if span.context}) == 2


# HAND-AC20, AC 1
def test_without_the_phoenix_key_the_brain_is_told_of_no_trace() -> None:
    brain = Brain()

    async def run() -> None:
        async with gateway(FakeClaude(HAND_OVER)) as rig:
            await turn(rig)

    with serving(brain):
        asyncio.run(run())

    assert told_of_traces(brain) == [(None, None)]


# HAND-AC21, AC 5
def test_the_brain_is_told_the_conversations_session(
    exported: InMemorySpanExporter, monkeypatch: pytest.MonkeyPatch
) -> None:
    # No reading, which would take one of the scripted replies after the quiet time.
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")
    brain = Brain()
    now = time.monotonic()

    def clock() -> float:
        return now

    async def run() -> None:
        nonlocal now
        async with gateway(FakeClaude(HAND_OVER, HAND_OVER, HAND_OVER), clock=clock) as rig:
            await turn(rig)
            await turn(rig, 2)
            now += CONVERSATION_QUIET_SECONDS + 1
            await turn(rig, 3)

    with serving(brain):
        asyncio.run(run())

    held = [attributes(span).get("session.id") for span in spans_named(exported, "turn")]
    assert [name for _, name in told_of_traces(brain)] == held
    assert held[0] == held[1] != held[2]
    assert None not in held


class OneFirst(Phoenix):
    """Takes the run's part of a trace first, or the turn's, by holding the other's."""

    def __init__(self, *, run_first: bool) -> None:
        super().__init__()
        self.run_first = run_first
        self.first_taken = threading.Event()

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        [own] = [span for span in spans if span.name == "turn"]
        # A run's own entry lies below another, a turn's below none.
        first = (own.parent is not None) == self.run_first
        if not first:
            self.first_taken.wait(10)
        result = super().export(spans)
        if first:
            self.first_taken.set()
        return result


@pytest.mark.parametrize("run_first", [True, False], ids=["run first", "turn first"])
@pytest.mark.parametrize("ending", ["answered", "pending", "failed", "cancelled"])
# TRACE-AC6, TRACE-AC13, TRACE-AC19, AC 1, AC 2
def test_the_run_of_a_handed_over_question_joins_the_turns_trace(
    ending: str, run_first: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    monkeypatch.setenv("TELEGRAM_ACCOUNTS", "1001")  # a late result has someone to go to
    if ending == "pending":
        monkeypatch.setattr("homespeaker.gateway.hand_over.WAIT_SECONDS", 0.1)
    phoenix = OneFirst(run_first=run_first)
    monkeypatch.setattr(tracing, "make_exporter", lambda settings: phoenix)
    brain_model = BrainClaude(monkeypatch)
    refusal = {"type": "error", "error": {"type": "invalid_request_error", "message": "no"}}
    brain_model.script = lambda body: (
        httpx2.Response(400, json=refusal) if ending == "failed" else brain_reply(SAID)
    )
    gate = Gate(brain_model, monkeypatch)
    if ending in ("pending", "cancelled"):
        gate.hold = lambda body: True

    async def run() -> None:
        async with service_on_socket(), gateway(FakeClaude(HAND_OVER)) as rig:
            await rig.ask()
            if ending == "cancelled":
                await gate.requests(1)
                rig.device.barge_in()
                async with asyncio.timeout(10):
                    await gate.cancelled.wait()
            await rig.device.turns_ended()
            if ending == "pending":
                gate.open()
                await outbox_holds(1)
            await wait_until(lambda: len(phoenix.named("turn")) == 2, 15)

    asyncio.run(run())

    first, second = phoenix.named("turn")
    assert (first.parent is not None) == run_first
    of_run, of_turn = (first, second) if run_first else (second, first)
    assert of_turn.parent is None
    assert of_run.parent is not None
    [hand_over_entry] = phoenix.named("ask_smart_agent")
    assert hand_over_entry.context is not None
    assert of_run.parent.span_id == hand_over_entry.context.span_id
    traces = {span.context.trace_id for span in phoenix.spans if span.context}
    assert traces == {hand_over_entry.context.trace_id}
    assert (of_run.status.status_code == StatusCode.ERROR) == (ending in ("failed", "cancelled"))

    # Each part of the trace names the prompts of its own requests.
    for own, name in ((of_turn, "voice-agent"), (of_run, "voice-research")):
        sent = json.loads(str(attributes(own)["metadata"]))["prompts"]
        assert sent == {name: prompts.load(name).version}
    named = {attributes(span).get("prompt.id") for span in phoenix.spans} - {None}
    assert named == {"voice-agent,speech-recognition,hand-over", "voice-research"}


# TRACE-AC12, AC 6
def test_no_log_line_holds_the_session_name(
    exported: InMemorySpanExporter,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "INFO")
    caplog.set_level(logging.INFO)
    brain_model = BrainClaude(monkeypatch)
    brain_model.script = lambda body: brain_reply(SAID)

    async def run() -> None:
        async with service_on_socket(), gateway(FakeClaude(words("Noon."), HAND_OVER)) as rig:
            await turn(rig)
            await turn(rig, 2)

    asyncio.run(run())

    own = [s for s in spans_named(exported, "turn") if s.parent is None]
    names = {str(attributes(span)["session.id"]) for span in own}
    [name] = names
    logged = loud_lines(caplog)
    assert any("handed over" in line for line in logged)
    assert name not in " ".join(logged)
