"""Tests for the one audio form, 16 kHz, 16 bit, mono (voice-turn.spec.md)."""

from __future__ import annotations

import asyncio
import wave
from array import array
from pathlib import Path

import pytest

from homespeaker.voice.audio import AudioFileError, read_wav, resample, rms
from homespeaker.voice.text_to_speech import PiperSynthesizer
from tests.fake_device import served
from tests.fake_speech import FakeTranscriber, seconds_of, silence, speech, write_fake_piper
from tests.test_agent import API_KEY, FakeClaude, words


def write_wav(path: Path, *, rate: int, channels: int, width: int = 2, frames: bytes) -> None:
    with wave.open(str(path), "wb") as out:
        out.setnchannels(channels)
        out.setsampwidth(width)
        out.setframerate(rate)
        out.writeframes(frames)


# TURN-AC10
def test_the_devices_audio_is_read_and_sent_as_16_khz_mono(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    transcriber = FakeTranscriber("What time is it?")
    # A voice that makes its audio at 22.05 kHz, 0.1 s of it a sentence.
    voice = PiperSynthesizer(
        clean_env / "voice.onnx", command=write_fake_piper(clean_env, rate=22_050)
    )
    question = speech(0.5) + silence(1.2)

    async def run() -> None:
        try:
            async with served(
                FakeClaude(words("It is noon.")), transcriber=transcriber, synthesizer=voice
            ) as (device, _service):
                await device.wake()
                await device.send_speech(question)
                await device.turns_ended()

                # 0.1 s as 16 kHz, 16 bit, mono.
                assert len(device.received) == 3_200
        finally:
            await voice.close()

    asyncio.run(run())

    # Read sample for sample as it was sent: 0.5 s of speech and the 1 s pause.
    [heard] = transcriber.heard
    assert heard == question[: len(heard)]
    assert seconds_of(heard) == pytest.approx(1.5, abs=0.1)


def test_audio_of_another_rate_is_resampled_to_16_khz() -> None:
    one_second = array("h", [1000] * 22_050).tobytes()

    result = array("h", resample(one_second, 22_050))

    assert len(result) == 16_000
    assert result[8_000] == pytest.approx(1000, abs=20)


# FUP-AC15
@pytest.mark.parametrize(
    ("samples", "level"),
    # Loud both ways, so the level is not the mean, and loud enough to overflow
    # a 16-bit square.
    [([3000, -3000] * 100, 3000), ([0] * 100, 0), ([], 0)],
    ids=["one loudness", "silence", "no audio"],
)
def test_the_level_of_audio_is_the_root_mean_square_of_its_samples(
    samples: list[int], level: int
) -> None:
    assert rms(array("h", samples).tobytes()) == pytest.approx(level)


@pytest.mark.parametrize(("rate", "channels"), [(16_000, 1), (8_000, 1), (44_100, 2)])
def test_a_16_bit_wav_file_is_read_as_16_khz_mono(tmp_path: Path, rate: int, channels: int) -> None:
    # One second; with two channels the left is 1000 and the right 3000.
    frame = [1000, 3000][:channels]
    path = tmp_path / "question.wav"
    write_wav(path, rate=rate, channels=channels, frames=array("h", frame * rate).tobytes())

    result = array("h", read_wav(path))

    assert len(result) == 16_000
    assert result[8_000] == pytest.approx(sum(frame) / channels, abs=40)


@pytest.mark.parametrize("case", ["missing", "not a WAV", "empty", "8 bit", "three channels"])
def test_a_file_that_cannot_be_read_raises_one_line(tmp_path: Path, case: str) -> None:
    path = tmp_path / "question.wav"
    if case == "not a WAV":
        path.write_bytes(b"ID3 this is not a WAV file")
    elif case == "empty":
        path.write_bytes(b"")
    elif case == "8 bit":
        write_wav(path, rate=16_000, channels=1, width=1, frames=b"\x80" * 100)
    elif case == "three channels":
        write_wav(path, rate=16_000, channels=3, frames=b"\x00" * 600)

    with pytest.raises(AudioFileError) as raised:
        read_wav(path)

    message = str(raised.value)
    assert str(path) in message
    assert "\n" not in message
