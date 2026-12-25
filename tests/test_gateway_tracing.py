"""Which turns are traced, and with what, as voice-turn.spec.md states it."""

from __future__ import annotations

import asyncio
import json
import threading
from collections.abc import Sequence
from pathlib import Path

import pytest
from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export import SpanExporter, SpanExportResult

from homespeaker import agent, tracing
from homespeaker.hand_over_tool import ask_smart_agent
from homespeaker.records import AskedFrom, FailedTurn, StageTime, TurnResult
from homespeaker.settings import Settings
from tests.fake_device import QUESTION, SPOKEN, LabelledVoice, gateway, tone, wait_until
from tests.fake_speech import FakeTranscriber, silence, speech
from tests.test_agent import API_KEY, FakeClaude, words
from tests.test_tracing import PHOENIX_KEY, refused

STAGES = ["speech-to-text", "agent", "text-to-speech"]


class Phoenix(SpanExporter):
    """Keeps what it is sent. While `held` is clear, sending does not return."""

    def __init__(self) -> None:
        self.spans: list[ReadableSpan] = []
        self.held = threading.Event()
        self.held.set()

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        self.held.wait(10)
        self.spans.extend(spans)
        return SpanExportResult.SUCCESS

    def named(self, name: str) -> list[ReadableSpan]:
        return [span for span in self.spans if span.name == name]


def hold(release: threading.Event) -> None:
    release.wait(10)


@pytest.fixture
def phoenix(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Phoenix:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    exporter = Phoenix()
    monkeypatch.setattr(tracing, "make_exporter", lambda settings: exporter)
    return exporter


@pytest.mark.parametrize(
    ("ending", "stages", "outcome"),
    [
        ("answered", STAGES, "It is noon."),
        ("failed", STAGES[:2], "500"),
        ("timed out", STAGES[:2], "It is noon."),
        ("interrupted", STAGES[:2], "It is noon."),
        ("interrupted answer", STAGES, "It is noon."),
    ],
)
def test_a_turn_that_asked_the_agent_is_traced_once(
    phoenix: Phoenix, ending: str, stages: list[str], outcome: str
) -> None:
    # TURN-AC21, AC 2
    # TRACE-AC1, AC 3, AC 7: the question was spoken.
    reply = refused("overloaded") if ending == "failed" else words("It is noon.")
    claude = FakeClaude(reply)
    release = threading.Event()
    if ending in ("timed out", "interrupted"):
        claude.on_call = lambda: hold(release)

    async def run() -> None:
        voice = LabelledVoice(seconds=3.0 if ending == "interrupted answer" else 0.1)
        seconds = 1.2 if ending == "timed out" else 20.0
        async with gateway(claude, voice=voice, answer_seconds=seconds) as rig:
            await rig.ask()
            if ending == "interrupted":
                await wait_until(lambda: claude.requests)
                rig.device.barge_in()
            elif ending == "interrupted answer":
                await wait_until(lambda: rig.device.received)
                rig.device.barge_in()
            await rig.device.turns_ended()
            release.set()
            await wait_until(lambda: phoenix.spans)

    asyncio.run(run())

    [turn] = phoenix.named("turn")
    assert [span.name for span in phoenix.spans if span.name in STAGES] == stages
    assert QUESTION in turn.to_json()
    assert json.loads(str((turn.attributes or {})["metadata"]))["source"] == "voice"
    # The answer is on the turn's span, a failed call's cause on the call's.
    assert any(outcome in span.to_json() for span in phoenix.spans)
    # The agent had all its tools, and no span holds audio.
    [request] = claude.requests
    # HAND-AC1: the gateway's agent is also offered the hand-over.
    tools = agent.default_tools(Settings()).with_tool(ask_smart_agent)
    assert request["tools"] == tools.definitions()
    audio = speech(0.002).hex()
    assert not [s for s in phoenix.spans if audio in s.to_json() or "\\u00" in s.to_json()]


@pytest.mark.parametrize(
    ("audio", "transcript"), [(silence(6), QUESTION), (SPOKEN, "")], ids=["no speech", "no words"]
)
def test_a_turn_without_words_sends_nothing(
    phoenix: Phoenix, audio: bytes, transcript: str
) -> None:
    # TURN-AC22
    async def run() -> None:
        async with gateway(FakeClaude(), transcriber=FakeTranscriber(transcript)) as rig:
            await rig.ask(audio)
            await rig.device.turns_ended()

    asyncio.run(run())

    assert phoenix.spans == []


def test_without_the_phoenix_key_a_question_is_answered_and_nothing_is_sent(
    phoenix: Phoenix, monkeypatch: pytest.MonkeyPatch
) -> None:
    # AC 3, AC 8
    monkeypatch.delenv("PHOENIX_API_KEY")
    send_trace = tracing.send_trace
    traced = threading.Event()

    def send_and_tell(
        question: str,
        turn: TurnResult | FailedTurn,
        settings: Settings,
        *,
        stages: Sequence[StageTime],
        source: AskedFrom,
        session: str | None = None,
        context: tracing.TraceContext | None = None,
        earlier_exchanges: int = 0,
    ) -> None:
        send_trace(
            question,
            turn,
            settings,
            stages=stages,
            source=source,
            session=session,
            context=context,
            earlier_exchanges=earlier_exchanges,
        )
        traced.set()

    # So that the test knows when the gateway is done with the turn's trace.
    monkeypatch.setattr(tracing, "send_trace", send_and_tell)

    async def run() -> None:
        async with gateway(FakeClaude(words("It is noon."))) as rig:
            await rig.ask()
            await rig.device.turns_ended()
            await wait_until(traced.is_set)
            assert bytes(rig.device.received) == tone("It is noon.")

    asyncio.run(run())

    assert phoenix.spans == []


def test_the_next_turn_does_not_wait_for_a_trace_to_be_sent(
    phoenix: Phoenix, monkeypatch: pytest.MonkeyPatch
) -> None:
    # TURN-AC39, AC 5
    # Longer than the hold, so that a turn that waited for its trace would see it sent.
    monkeypatch.setattr(tracing, "SEND_TIMEOUT_SECONDS", 60.0)

    async def run() -> None:
        async with gateway(FakeClaude(words("One."), words("Two."))) as rig:
            phoenix.held.clear()
            await rig.ask()
            await rig.device.turns_ended()
            await rig.ask()
            await rig.device.turns_ended(2)
            assert bytes(rig.device.received) == tone("One.") + tone("Two.")
            assert phoenix.spans == []
            phoenix.held.set()

    asyncio.run(run())

    assert len(phoenix.named("turn")) == 2


def test_a_turn_says_how_many_earlier_exchanges_the_agent_was_given(phoenix: Phoenix) -> None:
    # TRACE-AC22
    async def run() -> None:
        async with gateway(FakeClaude(words("One."), words("Two."))) as rig:
            await rig.ask()
            await rig.device.turns_ended()
            await wait_until(lambda: len(phoenix.named("turn")) == 1)
            await rig.ask()
            await rig.device.turns_ended(2)
            await wait_until(lambda: len(phoenix.named("turn")) == 2)

    asyncio.run(run())

    by_answer = {
        "Two." in span.to_json(): json.loads(str((span.attributes or {})["metadata"]))
        for span in phoenix.named("turn")
    }
    assert by_answer[False]["earlier_exchanges"] == 0
    assert by_answer[True]["earlier_exchanges"] == 1
    assert "One." not in json.dumps(by_answer[True])
