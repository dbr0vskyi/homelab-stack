"""A spoken turn against the fake device, as voice-turn.spec.md states it."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from tests.fake_device import QUESTION, SPOKEN, LabelledVoice, gateway, tone, wait_until
from tests.fake_speech import (
    FakeTranscriber,
    louder,
    noise,
    peak,
    seconds_of,
    silence,
    speech,
)
from tests.test_agent import API_KEY, FakeClaude, words

ANSWERED = [
    "RUN_START",
    "STT_VAD_END",
    "TTS_START",
    "TTS_STREAM_START",
    "TTS_END",
    "TTS_STREAM_END",
    "RUN_END",
]
UNANSWERED = ["RUN_START", "STT_VAD_END", "RUN_END"]
ANSWER = "It is noon."


@pytest.fixture(autouse=True)
def settings(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)


@pytest.mark.parametrize("hum", [silence(1.5), noise(1.5)], ids=["silence", "noise"])
def test_the_question_is_heard_and_its_answer_is_played(hum: bytes) -> None:
    # TURN-AC1, TURN-AC2, TURN-AC6, TURN-AC8, TURN-AC9, TURN-AC10, AC 1
    async def run() -> None:
        async with gateway(FakeClaude(words(ANSWER))) as rig:
            await rig.ask(speech(0.5) + hum)
            await rig.device.turns_ended()

            [heard] = rig.transcriber.heard
            assert heard.startswith(speech(0.5))
            assert seconds_of(heard) == pytest.approx(1.5, abs=0.1)
            [request] = rig.claude.requests
            assert request["messages"] == [{"role": "user", "content": QUESTION}]
            assert rig.device.events == ANSWERED
            # The answer is the one stream, and all of it fitted into the device.
            assert bytes(rig.device.received) == tone(ANSWER)
            assert rig.device.dropped == b""
            kinds = [kind if kind == "audio" else value for kind, value in rig.device.log]
            assert kinds.index("STT_VAD_END") < kinds.index("audio")
            assert kinds.index("TTS_END") < kinds.index("audio") < kinds.index("TTS_STREAM_END")
            # Port 0: the audio goes over the connection, and the run starts after that answer.
            assert rig.device.log.index(("response", 0)) < kinds.index("RUN_START")
            assert rig.device.event_data["TTS_END"]
            assert rig.device.event_data["TTS_END"]["url"]
            assert rig.device.event_data["TTS_START"]
            assert ANSWER not in rig.device.event_data["TTS_START"]["text"]

    asyncio.run(run())


def test_speech_that_does_not_stop_is_answered_after_15_seconds() -> None:
    # TURN-AC3, AC 5
    async def run() -> None:
        async with gateway(FakeClaude(words(ANSWER))) as rig:
            # 20 s of speech; what follows its first 15 s is louder, give or take a chunk.
            await rig.ask(speech(15.1) + louder(4.9))
            await rig.device.turns_ended()

            [heard] = rig.transcriber.heard
            assert seconds_of(heard) == pytest.approx(15, abs=0.1)
            assert peak(heard) == peak(speech(1))  # none of the later speech
            assert bytes(rig.device.received) == tone(ANSWER)

    asyncio.run(run())


@pytest.mark.parametrize(
    ("audio", "transcript", "transcribed"),
    [(silence(6), QUESTION, 0), (SPOKEN, "", 1)],
    ids=["no speech", "no words"],
)
def test_a_turn_without_words_ends_in_silence(
    audio: bytes, transcript: str, transcribed: int
) -> None:
    # TURN-AC4, TURN-AC9, AC 4
    async def run() -> None:
        async with gateway(FakeClaude(), transcriber=FakeTranscriber(transcript)) as rig:
            await rig.ask(audio)
            await rig.device.turns_ended()

            assert rig.device.events == UNANSWERED
            assert rig.device.sent_audio == b""
            assert rig.claude.requests == []
            assert len(rig.transcriber.heard) == transcribed

    asyncio.run(run())


def test_a_question_the_agent_answers_itself_gets_no_words_first() -> None:
    # HAND-AC7, AC 3
    async def run() -> None:
        async with gateway(FakeClaude(words(ANSWER))) as rig:
            await rig.ask()
            await rig.device.turns_ended()

            assert rig.device.sent_audio == tone(ANSWER)

    asyncio.run(run())


def test_the_first_sentence_plays_before_the_last_is_made() -> None:
    # TURN-AC7, AC 3
    async def run() -> None:
        voice = LabelledVoice(delay=0.3)
        async with gateway(FakeClaude(words("It is noon. Lunch is soon.")), voice=voice) as rig:
            made_at_start = len(voice.spoken)  # the apology, made at start
            await rig.ask()
            await wait_until(lambda: rig.device.received)

            assert len(voice.spoken) - made_at_start == 1

            await rig.device.turns_ended()
            assert bytes(rig.device.received) == tone("It is noon") + tone("Lunch is soon.")

    asyncio.run(run())
