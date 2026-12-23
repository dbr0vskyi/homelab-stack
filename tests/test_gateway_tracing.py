"""Which turns are traced, and with what, as voice-turn.spec.md states it."""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Sequence
from pathlib import Path

import pytest
from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export import SpanExporter, SpanExportResult

from homespeaker import agent, tracing
from homespeaker.hand_over_tool import ask_smart_agent
from homespeaker.settings import Settings
from tests.fake_device import QUESTION, SPOKEN, LabelledVoice, gateway, tone, wait_until
from tests.fake_speech import FakeTranscriber, silence, speech
from tests.test_agent import API_KEY, FakeClaude, words
from tests.test_tracing import PUBLIC_KEY, SECRET_KEY, refused

STAGES = ["speech-to-text", "agent", "text-to-speech"]


class Langfuse(SpanExporter):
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
def langfuse(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Langfuse:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", PUBLIC_KEY)
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", SECRET_KEY)
    exporter = Langfuse()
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
    langfuse: Langfuse, ending: str, stages: list[str], outcome: str
) -> None:
    # TURN-AC21, AC 2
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
            await wait_until(lambda: langfuse.spans)

    asyncio.run(run())

    [turn] = langfuse.named("turn")
    assert [span.name for span in langfuse.spans if span.name in STAGES] == stages
    assert QUESTION in turn.to_json()
    # The answer is on the turn's span, a failed call's cause on the call's.
    assert any(outcome in span.to_json() for span in langfuse.spans)
    # The agent had all its tools, and no span holds audio.
    [request] = claude.requests
    # HAND-AC1: the gateway's agent is also offered the hand-over.
    tools = agent.default_tools(Settings()).with_tool(ask_smart_agent)
    assert request["tools"] == tools.definitions()
    audio = speech(0.002).hex()
    assert not [s for s in langfuse.spans if audio in s.to_json() or "\\u00" in s.to_json()]


@pytest.mark.parametrize(
    ("audio", "transcript"), [(silence(6), QUESTION), (SPOKEN, "")], ids=["no speech", "no words"]
)
def test_a_turn_without_words_sends_nothing(
    langfuse: Langfuse, audio: bytes, transcript: str
) -> None:
    # TURN-AC22
    async def run() -> None:
        async with gateway(FakeClaude(), transcriber=FakeTranscriber(transcript)) as rig:
            await rig.ask(audio)
            await rig.device.turns_ended()

    asyncio.run(run())

    assert langfuse.spans == []


def test_the_next_turn_does_not_wait_for_a_trace_to_be_sent(langfuse: Langfuse) -> None:
    async def run() -> None:
        async with gateway(FakeClaude(words("One."), words("Two."))) as rig:
            langfuse.held.clear()
            await rig.ask()
            await rig.device.turns_ended()
            await rig.ask()
            await rig.device.turns_ended(2)
            assert bytes(rig.device.received) == tone("One.") + tone("Two.")
            assert langfuse.spans == []
            langfuse.held.set()

    asyncio.run(run())

    assert len(langfuse.named("turn")) == 2
