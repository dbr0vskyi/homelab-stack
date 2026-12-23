"""Tests for the three timed stages of a turn: transcribe, answer and speak.

The model is replaced at HTTP level and the speech models by fakes. What a turn
does with the stages is checked through a gateway serving a fake device.
"""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from homespeaker import agent, cli, tracing
from homespeaker.brain.client import Reply
from homespeaker.gateway.turn import APOLOGY
from homespeaker.records import FailedTurn, StageTime, TurnResult
from homespeaker.settings import Settings
from homespeaker.voice import stages
from tests.fake_device import QUESTION, gateway, tone, wait_until
from tests.fake_speech import FakeSynthesizer, FakeTranscriber, speech
from tests.test_agent import API_KEY, FakeClaude, asks, message, use, words
from tests.test_brain_client import Recording, serving
from tests.test_telegram_bot import OWNER, TOKEN, FakeTelegram, update
from tests.test_telegram_bot import run as run_bot
from tests.test_tracing import PHOENIX_KEY, attributes, refused
from tests.test_voice_check import Voice, wav

STAGES = ["speech-to-text", "agent", "text-to-speech"]
COULD_NOT_FINISH = "Sorry, I could not finish that."


@pytest.fixture
def settings(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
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


# FUP-AC9
def test_the_agent_is_told_of_a_follow_up_and_tells_of_a_tool_call(settings: Settings) -> None:
    claude = FakeClaude(asks(use("current_date_and_time", {})), words("It is noon."))
    told: list[str] = []

    async def turn() -> stages.Answered:
        return await stages.answer(
            QUESTION,
            settings=settings,
            client=claude.client,
            follow_up=True,
            on_tool_call=lambda: told.append("tool"),
        )

    result = asyncio.run(turn())

    assert isinstance(result.turn, TurnResult)
    assert all("SILENT" in request["system"] for request in claude.requests)
    assert told == ["tool"]


# HAND-AC3, AC 1
def test_ask_voice_check_and_the_bot_offer_no_hand_over_and_ask_no_brain(
    settings: Settings, clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", TOKEN)
    monkeypatch.setenv("TELEGRAM_ACCOUNTS", str(OWNER))
    voice = Voice(monkeypatch)  # fake speech models, model and Phoenix
    voice.claude = FakeClaude(words("One."), words("Two."), words("Three."))
    recording = str(wav(clean_env / "question.wav"))
    telegram = FakeTelegram(update(1, text=QUESTION))
    brain = Recording(Reply(text="Found.", spoken="Found."))

    # A home whose path is short enough for a Unix socket.
    with tempfile.TemporaryDirectory(prefix="hs-", dir="/tmp") as home:
        monkeypatch.setenv("HOME", home)
        with serving(brain):
            assert run_bot(monkeypatch, telegram, voice.claude) == cli.EXIT_OK
            assert cli.main(["voice-check", recording]) == cli.EXIT_OK
            assert cli.main(["ask", QUESTION]) == cli.EXIT_OK

    assert telegram.sent == [(OWNER, "One.")]
    assert len(voice.claude.requests) == 3
    for request in voice.claude.requests:
        assert request["tools"] == agent.default_tools(settings).definitions()
        assert request["system"] == agent.INSTRUCTIONS_PATH.read_text(encoding="utf-8")
    assert brain.requests == []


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
    # TURN-AC21, AC 1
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
    assert attributes(turn)["input.value"] == QUESTION
    assert [span.name for span in spans if span.name in STAGES] == ran
