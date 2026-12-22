"""Tests for the three timed stages of a turn: transcribe, answer and speak.

The model is replaced at HTTP level and the speech models by fakes.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from homespeaker import agent, tracing
from homespeaker.records import FailedTurn, StageTime, TurnResult
from homespeaker.settings import Settings
from homespeaker.voice import stages
from tests.fake_speech import FakeSynthesizer, FakeTranscriber, speech
from tests.test_agent import API_KEY, FakeClaude, words
from tests.test_tracing import PUBLIC_KEY, SECRET_KEY, attributes, refused

QUESTION = "When is the next tram from Salwator?"


@pytest.fixture
def settings(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", PUBLIC_KEY)
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", SECRET_KEY)
    return Settings()


async def answered(claude: FakeClaude, settings: Settings) -> stages.Answered:
    return await stages.answer(QUESTION, settings=settings, client=claude.client)


def test_the_transcript_is_answered_and_the_answer_is_spoken(settings: Settings) -> None:
    # TURN-AC5, TURN-AC6
    claude = FakeClaude(words("In 3 minutes."))
    transcriber = FakeTranscriber(QUESTION)
    synthesizer = FakeSynthesizer()
    spoke: list[StageTime] = []

    async def turn() -> tuple[StageTime, stages.Answered, list[bytes]]:
        transcript, heard = await stages.transcribe(transcriber, speech(1.0))
        result = await stages.answer(transcript, settings=settings, client=claude.client)
        assert isinstance(result.turn, TurnResult)
        audio = [
            piece async for piece in stages.speak(synthesizer, result.turn.answer, times=spoke)
        ]
        return heard, result, audio

    heard, result, audio = asyncio.run(turn())

    [request] = claude.requests
    assert request["messages"] == [{"role": "user", "content": QUESTION}]
    assert request["tools"] == agent.default_tools(settings).definitions()
    assert synthesizer.spoken == ["In 3 minutes."]
    assert len(audio) == 1
    times = [heard, result.time, *spoke]
    assert [time.name for time in times] == ["speech-to-text", "agent", "text-to-speech"]
    assert all(0 < time.started_ns <= time.ended_ns for time in times)


def test_speech_that_fails_still_has_its_time(clean_env: Path) -> None:
    # TURN-AC21
    times: list[StageTime] = []

    async def turn() -> None:
        synthesizer = FakeSynthesizer(failure=RuntimeError("no voice"))
        async for _ in stages.speak(synthesizer, "It is noon.", times=times):
            pass

    with pytest.raises(RuntimeError):
        asyncio.run(turn())
    assert [time.name for time in times] == ["text-to-speech"]


@pytest.mark.parametrize("cause", ["model call", "other error"])
def test_a_failed_turn_can_be_traced(
    settings: Settings, monkeypatch: pytest.MonkeyPatch, clean_env: Path, cause: str
) -> None:
    # TURN-AC21
    if cause == "other error":
        # A turn that fails before any model call: its instructions are gone.
        monkeypatch.setattr(agent, "INSTRUCTIONS_PATH", clean_env / "missing.md")
    claude = FakeClaude(refused("overloaded"))
    exported = InMemorySpanExporter()
    monkeypatch.setattr(tracing, "make_exporter", lambda settings: exported)

    result = asyncio.run(answered(claude, settings))

    assert isinstance(result.turn, FailedTurn)
    status = result.turn.failed_call.cause
    if cause == "other error":
        assert status == "FileNotFoundError"
    else:
        assert "overloaded" in status
    tracing.send_trace(QUESTION, result.turn, settings, stages=[result.time])
    spans = {span.name: span for span in exported.get_finished_spans()}
    assert set(spans) == {"turn", "model-call", "agent"}
    assert attributes(spans["turn"])["langfuse.trace.input"] == QUESTION
    assert attributes(spans["model-call"])["langfuse.observation.status_message"] == status
