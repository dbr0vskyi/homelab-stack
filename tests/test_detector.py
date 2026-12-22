"""Tests for where a question's recording starts and ends (voice-turn.spec.md).

The recorder is tested with a fake detector. What Pipecat's Silero detector does
to a turn is checked through a gateway serving a fake device.
"""

from __future__ import annotations

import asyncio
import random
from array import array
from collections.abc import Callable
from pathlib import Path

import pytest

from homespeaker.voice.detector import Recorder, Recording, SileroDetector
from tests.fake_device import QUESTION, served, tone
from tests.fake_device import LabelledVoice as Voice
from tests.fake_speech import (
    FakeDetector,
    FakeTranscriber,
    louder,
    noise,
    peak,
    seconds_of,
    silence,
    speech,
)
from tests.test_agent import API_KEY, FakeClaude, words

CHUNK = 1024
ANSWER = "It is noon."


def queue_of(audio: bytes, *, ended: bool = False) -> asyncio.Queue[bytes | None]:
    queue: asyncio.Queue[bytes | None] = asyncio.Queue()
    for start in range(0, len(audio), CHUNK):
        queue.put_nowait(audio[start : start + CHUNK])
    if ended:
        queue.put_nowait(None)
    return queue


def record(audio: bytes, recorder: Recorder | None = None, *, ended: bool = False) -> Recording:
    async def run() -> Recording:
        chosen = recorder or Recorder(FakeDetector())
        async with asyncio.timeout(5):
            return await chosen.record(queue_of(audio, ended=ended))

    return asyncio.run(run())


@pytest.mark.parametrize("after", [silence, noise])
def test_the_recording_ends_after_the_end_pause(after: Callable[[float], bytes]) -> None:
    recording = record(speech(2) + after(3) + speech(2))

    # The speech and the 1 s pause that ended it; what comes later is not part.
    assert seconds_of(recording.audio) == pytest.approx(3, abs=0.05)
    assert recording.trailing_silence == pytest.approx(1, abs=0.05)


# AC 5
@pytest.mark.parametrize(("spoken", "kept"), [(20, 15), (14, 15)])
def test_a_recording_holds_at_most_15_seconds_of_speech(spoken: int, kept: int) -> None:
    recording = record(silence(3) + speech(spoken) + silence(3))

    # Up to 1 s before the speech, then the speech: 20 s are cut to its first
    # 15, 14 s are whole and followed by their 1 s pause.
    assert seconds_of(recording.audio) == pytest.approx(1 + kept, abs=0.05)
    assert peak(recording.audio[:32_000]) == 0
    assert peak(recording.audio[32_000:33_024]) == 20_000


def test_no_speech_within_5_seconds_gives_no_recording() -> None:
    assert record(noise(6) + speech(1) + silence(2)).audio == b""
    assert record(silence(4) + speech(1) + silence(2)).audio != b""


@pytest.mark.parametrize("before", [b"", silence(1)])
def test_audio_that_stops_before_any_speech_ends_the_wait(before: bytes) -> None:
    recorder = Recorder(FakeDetector(), speech_wait=0.05, total_wait=0.2)

    assert record(before, recorder).audio == b""


# TURN-B4: a detector reports speech a little after it began, so the wait for
# speech that begins at the last moment is that much longer.
def test_speech_that_begins_just_before_the_wait_ends_is_recorded() -> None:
    class Slow(FakeDetector):
        start_delay = 0.5

    async def run() -> Recording:
        chunks: asyncio.Queue[bytes | None] = asyncio.Queue()

        async def arrive() -> None:
            await asyncio.sleep(0.25)  # after the wait itself, within the delay
            chunks.put_nowait(speech(1))
            chunks.put_nowait(None)

        sending = asyncio.create_task(arrive())
        recording = await Recorder(Slow(), speech_wait=0.1, total_wait=2).record(chunks)
        await sending
        return recording

    assert seconds_of(asyncio.run(run()).audio) == pytest.approx(1, abs=0.05)


def test_audio_that_stops_during_speech_ends_the_recording() -> None:
    recorder = Recorder(FakeDetector(), speech_wait=0.05, total_wait=0.2)

    recording = record(speech(1), recorder)

    assert seconds_of(recording.audio) == pytest.approx(1, abs=0.05)
    # The time waited counts as silence after the speech.
    assert recording.trailing_silence == pytest.approx(0.2, abs=0.1)


def test_the_end_of_the_audio_ends_the_recording() -> None:
    assert seconds_of(record(speech(1), ended=True).audio) == pytest.approx(1, abs=0.05)


def test_the_next_recording_starts_clean() -> None:
    recorder = Recorder(FakeDetector())
    # Ends inside a pause, with the detector still in its speech.
    record(speech(1) + silence(0.5), recorder, ended=True)

    assert record(silence(6), recorder).audio == b""


def loud_is_speech(monkeypatch: pytest.MonkeyPatch) -> None:
    """Have Silero's model hear loud samples as speech; the rest of the detector is real."""
    from pipecat.audio.vad.silero import SileroVADAnalyzer

    def confidence(_self: object, buffer: bytes) -> float:
        return 1.0 if peak(buffer) >= 10_000 else 0.0

    monkeypatch.setattr(SileroVADAnalyzer, "voice_confidence", confidence)


# TURN-AC2, TURN-AC3, AC 5
@pytest.mark.parametrize(
    ("audio", "heard_seconds"),
    # In the second, what follows the first 15 s is louder, give or take the
    # detector's delay.
    [(speech(2) + silence(4), 3), (speech(15.2) + louder(4.8), 15)],
    ids=["silence after the question", "20 seconds of speech"],
)
def test_a_question_is_answered_by_itself_with_the_silero_detector(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch, audio: bytes, heard_seconds: int
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    transcriber = FakeTranscriber(QUESTION)
    claude = FakeClaude(words(ANSWER), words(ANSWER))

    async def run() -> None:
        detector = SileroDetector()
        loud_is_speech(monkeypatch)
        async with served(
            claude, transcriber=transcriber, synthesizer=Voice(), detector=detector
        ) as (device, _service):
            # Twice: the detector starts each question afresh.
            for turn in (1, 2):
                await device.wake()
                await device.send_speech(audio)
                await device.turns_ended(turn)

            assert bytes(device.received) == tone(ANSWER) * 2

    asyncio.run(run())

    for heard in transcriber.heard:
        assert heard.startswith(speech(0.5))
        assert seconds_of(heard) == pytest.approx(heard_seconds, abs=0.2)
        assert peak(heard) == peak(speech(1))  # none of the later speech


def hum(seconds: int) -> bytes:
    """The steady noise of a fan."""
    generator = random.Random(1)  # noqa: S311 (test noise, not a secret)
    return array("h", [generator.randint(-3000, 3000) for _ in range(seconds * 16_000)]).tobytes()


# TURN-AC4, AC 4
def test_a_wake_word_followed_by_a_hum_gets_no_answer(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    claude = FakeClaude()

    async def run() -> None:
        async with served(
            claude,
            transcriber=FakeTranscriber(QUESTION),
            synthesizer=Voice(),
            detector=SileroDetector(),  # its own model, on real noise
        ) as (device, _service):
            await device.wake()
            await device.send_speech(hum(6))
            await device.turns_ended()

            assert device.events == ["RUN_START", "STT_VAD_END", "RUN_END"]
            assert device.sent_audio == b""

    asyncio.run(run())

    assert claude.requests == []
