"""Tests for where a question's recording starts and ends (voice-turn.spec.md)."""

from __future__ import annotations

import asyncio
import random
from array import array
from collections.abc import Callable

import pytest

from homespeaker.voice.detector import Recorder, Recording, SileroDetector, SpeechDetector
from tests.fake_speech import FakeDetector, noise, peak, seconds_of, silence, speech

CHUNK = 1024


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


# TURN-AC2, AC 4
@pytest.mark.parametrize("after", [silence, noise])
def test_the_recording_ends_after_the_end_pause(after: Callable[[float], bytes]) -> None:
    recording = record(speech(2) + after(3) + speech(2))

    # The speech and the 1 s pause that ended it; what comes later is not part.
    assert seconds_of(recording.audio) == pytest.approx(3, abs=0.05)
    assert recording.trailing_silence == pytest.approx(1, abs=0.05)


# TURN-AC3, AC 5
@pytest.mark.parametrize(("spoken", "kept"), [(20, 15), (14, 15)])
def test_a_recording_holds_at_most_15_seconds_of_speech(spoken: int, kept: int) -> None:
    recording = record(silence(3) + speech(spoken) + silence(3))

    # Up to 1 s before the speech, then the speech: 20 s are cut to its first
    # 15, 14 s are whole and followed by their 1 s pause.
    assert seconds_of(recording.audio) == pytest.approx(1 + kept, abs=0.05)
    assert peak(recording.audio[:32_000]) == 0
    assert peak(recording.audio[32_000:33_024]) == 20_000


# TURN-AC4, AC 4
def test_no_speech_within_5_seconds_gives_no_recording() -> None:
    assert record(noise(6) + speech(1) + silence(2)).audio == b""
    assert record(silence(4) + speech(1) + silence(2)).audio != b""


# TURN-AC4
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


# TURN-AC2
def test_audio_that_stops_during_speech_ends_the_recording() -> None:
    recorder = Recorder(FakeDetector(), speech_wait=0.05, total_wait=0.2)

    recording = record(speech(1), recorder)

    assert seconds_of(recording.audio) == pytest.approx(1, abs=0.05)
    # The time waited counts as silence after the speech.
    assert recording.trailing_silence == pytest.approx(0.2, abs=0.1)


# TURN-AC2
def test_the_end_of_the_audio_ends_the_recording() -> None:
    assert seconds_of(record(speech(1), ended=True).audio) == pytest.approx(1, abs=0.05)


# TURN-AC2, TURN-AC4
def test_the_next_recording_starts_clean() -> None:
    recorder = Recorder(FakeDetector())
    # Ends inside a pause, with the detector still in its speech.
    record(speech(1) + silence(0.5), recorder, ended=True)

    assert record(silence(6), recorder).audio == b""


def silero(monkeypatch: pytest.MonkeyPatch | None = None) -> SpeechDetector:
    """Pipecat's detector. With `monkeypatch`, its model hears loud samples as speech."""
    if monkeypatch:
        from pipecat.audio.vad.silero import SileroVADAnalyzer

        def confidence(_self: object, buffer: bytes) -> float:
            return 1.0 if peak(buffer) >= 10_000 else 0.0

        monkeypatch.setattr(SileroVADAnalyzer, "voice_confidence", confidence)
    return SileroDetector()


# TURN-AC2
def test_the_detector_ends_speech_after_one_second_of_silence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recorder = Recorder(silero(monkeypatch))

    for _turn in range(2):
        recording = record(speech(2) + silence(4), recorder)

        assert seconds_of(recording.audio) == pytest.approx(3, abs=0.2)
        assert recording.trailing_silence == pytest.approx(1, abs=0.1)


# TURN-AC2
def test_the_detector_hears_no_speech_in_steady_noise() -> None:
    generator = random.Random(1)  # noqa: S311 (test noise, not a secret)
    hum = array("h", [generator.randint(-3000, 3000) for _ in range(6 * 16_000)]).tobytes()

    assert record(hum, Recorder(silero())).audio == b""
