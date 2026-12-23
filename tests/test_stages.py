"""Tests for the three timed stages of a turn: transcribe, answer and speak.

The model is replaced at HTTP level and the speech models by fakes. What a turn
does with the stages is checked through a gateway serving a fake device.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from homespeaker import agent, cli, tracing
from homespeaker.gateway.turn import APOLOGY
from homespeaker.records import FailedTurn, StageTime, TurnResult
from homespeaker.settings import Settings
from homespeaker.voice import stages
from tests.fake_device import QUESTION, gateway, tone, wait_until
from tests.fake_speech import FakeSynthesizer, FakeTranscriber, speech
from tests.test_agent import API_KEY, FakeClaude, message, words
from tests.test_tracing import PUBLIC_KEY, SECRET_KEY, attributes, refused

STAGES = ["speech-to-text", "agent", "text-to-speech"]
COULD_NOT_FINISH = "Sorry, I could not finish that."


@pytest.fixture
def settings(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", PUBLIC_KEY)
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", SECRET_KEY)
    return Settings()


@pytest.fixture
def exported(monkeypatch: pytest.MonkeyPatch) -> InMemorySpanExporter:
    exporter = InMemorySpanExporter()
    monkeypatch.setattr(tracing, "make_exporter", lambda settings: exporter)
    return exporter


def test_each_stage_returns_its_name_and_time(settings: Settings) -> None:
    claude = FakeClaude(words("In 3 minutes."))
    transcriber = FakeTranscriber(QUESTION)
    synthesizer = FakeSynthesizer()
    spoke: list[StageTime] = []

    async def turn() -> list[StageTime]:
        transcript, heard = await stages.transcribe(transcriber, speech(1.0))
        result = await stages.answer(transcript, settings=settings, client=claude.client)
        assert isinstance(result.turn, TurnResult)
        async for _ in stages.speak(synthesizer, result.turn.answer, times=spoke):
            pass
        return [heard, result.time, *spoke]

    times = asyncio.run(turn())

    [request] = claude.requests
    assert request["tools"] == agent.default_tools(settings).definitions()
    assert synthesizer.spoken == ["In 3 minutes."]
    assert [time.name for time in times] == STAGES
    assert all(0 < time.started_ns <= time.ended_ns for time in times)


# HAND-AC3, AC 1
@pytest.mark.usefixtures("exported")
def test_ask_and_a_call_without_a_hand_over_keep_their_tools_and_instructions(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    claude = FakeClaude(words("One."), words("Two."))
    monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)

    assert cli.main(["ask", QUESTION]) == cli.EXIT_OK

    async def as_voice_check_and_the_bot_call_it() -> None:
        await stages.answer(QUESTION, settings=settings, client=claude.client)

    asyncio.run(as_voice_check_and_the_bot_call_it())

    for request in claude.requests:
        assert request["tools"] == agent.default_tools(settings).definitions()
        assert request["system"] == agent.INSTRUCTIONS_PATH.read_text(encoding="utf-8")


@pytest.mark.usefixtures("settings", "exported")
def test_an_answer_that_says_it_could_not_finish_is_spoken_as_any_other() -> None:
    # TURN-AC5, TURN-AC6
    claude = FakeClaude(message([], "refusal"))

    async def run() -> None:
        async with gateway(claude) as rig:
            await rig.ask()
            await rig.device.turns_ended()

            assert bytes(rig.device.received) == tone(COULD_NOT_FINISH)

    asyncio.run(run())

    [request] = claude.requests
    assert request["messages"] == [{"role": "user", "content": QUESTION}]


def test_speech_that_fails_still_has_its_time(clean_env: Path) -> None:
    times: list[StageTime] = []

    async def turn() -> None:
        synthesizer = FakeSynthesizer(failure=RuntimeError("no voice"))
        async for _ in stages.speak(synthesizer, "It is noon.", times=times):
            pass

    with pytest.raises(RuntimeError):
        asyncio.run(turn())
    assert [time.name for time in times] == ["text-to-speech"]


@pytest.mark.parametrize("cause", ["model call", "other error"])
def test_a_failed_model_call_and_any_other_error_give_a_failed_turn(
    settings: Settings, monkeypatch: pytest.MonkeyPatch, clean_env: Path, cause: str
) -> None:
    if cause == "other error":
        # A turn that fails before any model call: its instructions are gone.
        monkeypatch.setattr(agent, "INSTRUCTIONS_PATH", clean_env / "missing.md")
    claude = FakeClaude(refused("overloaded"))

    async def turn() -> stages.Answered:
        return await stages.answer(QUESTION, settings=settings, client=claude.client)

    result = asyncio.run(turn())

    assert isinstance(result.turn, FailedTurn)
    if cause == "other error":
        assert result.turn.failed_call.cause == "FileNotFoundError"
    else:
        assert "overloaded" in result.turn.failed_call.cause


@pytest.mark.usefixtures("settings")
@pytest.mark.parametrize(
    ("failing", "ran"), [("the voice", STAGES), ("the agent's instructions", STAGES[:2])]
)
def test_a_turn_that_failed_is_traced_once_with_its_stages(
    exported: InMemorySpanExporter,
    monkeypatch: pytest.MonkeyPatch,
    clean_env: Path,
    failing: str,
    ran: list[str],
) -> None:
    # TURN-AC21
    if failing == "the agent's instructions":
        monkeypatch.setattr(agent, "INSTRUCTIONS_PATH", clean_env / "missing.md")

    async def run() -> None:
        async with gateway(FakeClaude(words("It is noon."))) as rig:
            if failing == "the voice":
                rig.voice.fail_on = "noon"
            await rig.ask()
            await rig.device.turns_ended()
            assert bytes(rig.device.received) == tone(APOLOGY)
            await wait_until(exported.get_finished_spans)

    asyncio.run(run())

    spans = exported.get_finished_spans()
    [turn] = [span for span in spans if span.name == "turn"]
    assert attributes(turn)["langfuse.trace.input"] == QUESTION
    assert [span.name for span in spans if span.name in STAGES] == ran
