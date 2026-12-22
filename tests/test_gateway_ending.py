"""What ends a turn under way, as voice-turn.spec.md states it."""

from __future__ import annotations

import asyncio
import threading
from pathlib import Path

import pytest

from tests.fake_device import SPOKEN, LabelledVoice, gateway, tone, wait_until
from tests.fake_speech import speech
from tests.test_agent import API_KEY, FakeClaude, words


@pytest.fixture(autouse=True)
def settings(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)


def held_claude(*answers: str) -> tuple[FakeClaude, threading.Event]:
    """A Claude whose first call waits. The reply is taken when a call returns."""
    release = threading.Event()
    claude = FakeClaude(*[words(answer) for answer in answers])

    def hold_the_first_call() -> None:
        if len(claude.requests) == 1:
            release.wait(10)

    claude.on_call = hold_the_first_call
    return claude, release


def test_a_wake_word_during_an_answer_stops_it_and_records_the_next() -> None:
    # TURN-AC14, AC 7
    async def run() -> None:
        long = "A very long answer."
        voice = LabelledVoice(seconds=3.0)
        claude = FakeClaude(words(long), words("Short."))
        async with gateway(claude, voice=voice) as rig:
            await rig.ask()
            await wait_until(lambda: rig.device.received)

            rig.device.barge_in()
            assert rig.device.events[-2:] == ["TTS_STREAM_END", "RUN_END"]
            sent = len(rig.device.sent_audio)

            voice.seconds = 0.1
            await rig.ask()
            await rig.device.turns_ended(2)
            assert rig.device.sent_audio[sent:] == tone("Short.")

    asyncio.run(run())


@pytest.mark.parametrize("signal", ["wake word", "stop request"])
def test_a_turn_waiting_for_the_agent_is_ended_and_its_answer_never_sent(signal: str) -> None:
    # TURN-AC14, TURN-AC15, AC 7
    async def run() -> None:
        claude, release = held_claude("Next.", "Too late.")
        async with gateway(claude) as rig:
            await rig.ask()
            await wait_until(lambda: claude.requests)

            if signal == "wake word":
                rig.device.barge_in()
            else:
                await rig.device.stop_request()
            assert rig.device.events == ["RUN_START", "STT_VAD_END", "RUN_END"]

            await rig.ask()
            await rig.device.turns_ended(2)
            release.set()
            await asyncio.sleep(0.2)
            assert rig.device.sent_audio == tone("Next.")
            assert rig.device.events.count("RUN_END") == 2

    asyncio.run(run())


def test_a_wake_word_while_recording_records_the_next_question_only() -> None:
    # TURN-AC14, AC 7
    async def run() -> None:
        async with gateway(FakeClaude(words("Next."))) as rig:
            await rig.device.wake()
            await rig.device.send_speech(speech(2))
            await asyncio.sleep(0.05)

            # The new turn follows at once: the old turn's signal must not end it.
            rig.device.barge_in()
            assert rig.device.events == ["RUN_START", "STT_VAD_END", "RUN_END"]
            await rig.ask(SPOKEN)
            await rig.device.turns_ended(2)

            [heard] = rig.transcriber.heard
            assert heard.startswith(speech(0.5))
            assert len(heard) < len(speech(2))
            assert bytes(rig.device.received) == tone("Next.")

    asyncio.run(run())


def test_a_turn_the_device_replaced_sends_nothing_that_ends_the_later_one() -> None:
    # TURN-AC9, TURN-AC15
    async def run() -> None:
        claude, release = held_claude("Next.", "Too late.")
        async with gateway(claude) as rig:
            await rig.ask()
            await wait_until(lambda: claude.requests)

            await rig.ask()
            await rig.device.turns_ended()
            release.set()
            await asyncio.sleep(0.2)

            events = rig.device.events
            assert events.count("RUN_END") == 1
            assert events[-1] == "RUN_END"
            assert events.count("RUN_START") == 2
            assert rig.device.sent_audio == tone("Next.")

    asyncio.run(run())


def test_a_lost_connection_ends_the_turn_and_sends_nothing() -> None:
    # TURN-AC15
    async def run() -> None:
        claude, release = held_claude("Too late.")
        async with gateway(claude) as rig:
            await rig.ask()
            await wait_until(lambda: claude.requests)
            seen = list(rig.device.log)

            rig.device.drop()
            await asyncio.sleep(0.05)
            release.set()
            await asyncio.sleep(0.2)

            assert rig.device.log == seen

    asyncio.run(run())
