"""A turn that cannot answer, as voice-turn.spec.md states it."""

from __future__ import annotations

import asyncio
import threading
from pathlib import Path

import pytest

from homespeaker.gateway.turn import APOLOGY
from tests.fake_device import QUESTION, Gateway, gateway, tone, wait_until
from tests.fake_speech import FakeTranscriber
from tests.test_agent import API_KEY, FakeClaude, words
from tests.test_tracing import refused

SORRY = tone(APOLOGY)


@pytest.fixture(autouse=True)
def settings(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)


class BreaksOnce(FakeTranscriber):
    broken = True

    async def transcribe(self, pcm: bytes) -> str:
        if self.broken:
            self.broken = False
            raise RuntimeError("the model is gone")
        return await super().transcribe(pcm)


async def next_question_is_answered(rig: Gateway, turns: int = 2) -> None:
    before = len(rig.device.received)
    await rig.ask()
    await rig.device.turns_ended(turns)
    assert bytes(rig.device.received[before:]) == tone("Again.")


@pytest.mark.parametrize(
    "failing", ["model call", "speech-to-text", "text-to-speech", "text-to-speech later"]
)
def test_a_failure_is_apologised_for_and_the_next_question_answered(failing: str) -> None:
    # TURN-AC12, TURN-AC13, AC 6
    async def run() -> None:
        first = refused("overloaded") if failing == "model call" else words("One. Two.")
        replies = [first] if failing != "speech-to-text" else []
        transcriber = BreaksOnce(QUESTION) if failing == "speech-to-text" else None
        claude = FakeClaude(*replies, words("Again."))
        async with gateway(claude, transcriber=transcriber) as rig:
            if failing == "text-to-speech":
                rig.voice.fail_on = "One"
            elif failing == "text-to-speech later":
                # The first sentence is on the device before the second one fails.
                rig.voice.fail_on, rig.voice.delay = "Two", 0.2

            await rig.ask()
            await rig.device.turns_ended()

            part = tone("One") if failing == "text-to-speech later" else b""
            assert bytes(rig.device.received) == part + SORRY
            events = rig.device.events
            assert events.count("STT_VAD_END") == 1
            assert events.count("TTS_STREAM_START") == 1
            assert events[-2:] == ["TTS_STREAM_END", "RUN_END"]

            rig.voice.fail_on = None
            await next_question_is_answered(rig)

    asyncio.run(run())


def test_a_slow_answer_is_apologised_for_20_seconds_after_the_speech_ended() -> None:
    # TURN-AC12, TURN-AC13, AC 6
    async def run() -> None:
        release = threading.Event()
        # The reply is taken when a call returns: the second call returns first.
        claude = FakeClaude(words("Again."), words("Too late."))

        def hold_the_first_call() -> None:
            if len(claude.requests) == 1:
                release.wait(10)

        claude.on_call = hold_the_first_call
        # The event loop's clock, which the deadline runs on, is moved forward
        # instead of waiting.
        loop, skipped = asyncio.get_running_loop(), [0.0]
        real_time = loop.time
        loop.time = lambda: real_time() + skipped[0]  # type: ignore[method-assign]
        async with gateway(claude) as rig:
            await rig.ask()
            await wait_until(lambda: "STT_VAD_END" in rig.device.events)
            # 1 s of silence had passed when the recording ended: 19 s are left.
            skipped[0] += 18.5
            await asyncio.sleep(0.1)
            assert not rig.device.received
            skipped[0] += 0.5
            await wait_until(lambda: rig.device.received)
            await rig.device.turns_ended()
            assert bytes(rig.device.received) == SORRY

            # While the first call is still running.
            await next_question_is_answered(rig)
            release.set()

        assert tone("Too late.") not in rig.device.sent_audio
        assert rig.device.sent_audio.count(SORRY) == 1

    asyncio.run(run())
