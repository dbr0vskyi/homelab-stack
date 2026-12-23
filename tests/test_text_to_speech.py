"""Tests for speech made by a Piper process of its own (voice-turn.spec.md).

The process is the fake command line of `tests/fake_speech.py`.
"""

from __future__ import annotations

import asyncio
import logging
import os
import sys
from array import array
from collections.abc import Awaitable, Callable
from pathlib import Path

import pytest

from homespeaker.gateway import service
from homespeaker.settings import Settings
from homespeaker.voice.text_to_speech import PiperError, PiperSynthesizer
from tests.fake_device import SPOKEN, served, wait_until
from tests.fake_speech import fake_faster_whisper, fetched_models, write_fake_piper
from tests.test_agent import API_KEY, FakeClaude, words


def run[T](
    tmp_path: Path,
    use: Callable[[PiperSynthesizer], Awaitable[T]],
    *,
    rate: int = 16_000,
    sentence_seconds: float = 5,
) -> T:
    async def main() -> T:
        synthesizer = PiperSynthesizer(
            tmp_path / "en_US-ryan-low.onnx",
            command=write_fake_piper(tmp_path, rate=rate),
            sentence_seconds=sentence_seconds,
        )
        try:
            async with asyncio.timeout(20):
                return await use(synthesizer)
        finally:
            await synthesizer.close()

    return asyncio.run(main())


async def say(synthesizer: PiperSynthesizer, text: str) -> list[bytes]:
    return [audio async for audio in synthesizer.speak(text)]


def lengths_spoken(audio: list[bytes]) -> list[int]:
    """The fake's loudness is the length of the line it spoke."""
    return [array("h", piece)[len(piece) // 4] // 100 for piece in audio]


def lines(tmp_path: Path) -> list[str]:
    """What the process was given."""
    return (tmp_path / "lines.txt").read_text(encoding="utf-8").splitlines()


def starts(tmp_path: Path) -> list[str]:
    return (tmp_path / "starts.txt").read_text(encoding="utf-8").splitlines()


# TURN-AC23
def test_one_process_of_its_own_speaks_several_answers_with_the_english_voice(
    tmp_path: Path,
) -> None:
    async def use(synthesizer: PiperSynthesizer) -> list[bytes]:
        return await say(synthesizer, "First.") + await say(synthesizer, "Second one.")

    audio = run(tmp_path, use)

    assert lengths_spoken(audio) == [len("First."), len("Second one.")]
    [started] = starts(tmp_path)
    assert int(started.split(" ", 1)[0]) != os.getpid()
    assert started.endswith("en_US-ryan-low.onnx")
    assert not {"piper", "piper_tts"} & set(sys.modules)


# TURN-AC7, TURN-AC10, TURN-AC17, TURN-AC23, AC 3
def test_a_turn_speaks_english_from_a_piper_process_sentence_by_sentence(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    monkeypatch.setenv("SPEAKER_LANGUAGE", "en")
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(clean_env / "data"))
    engine = fake_faster_whisper(monkeypatch)
    fetched_models(clean_env / "data")
    # What `python -m piper_tts` runs from this folder.
    write_fake_piper(clean_env, name="piper_tts")
    claude = FakeClaude(words("It is noon. The slow tram comes."))

    async def run() -> None:
        loaded = service.load_models(Settings())
        try:
            async with served(
                claude, transcriber=loaded.transcriber, synthesizer=loaded.synthesizer
            ) as (device, _service):
                await device.wake()
                await device.send_speech(SPOKEN)
                await wait_until(lambda: device.received)

                # After the apology and `Let me check.`, made at start, comes the
                # first sentence: the second one, which takes half a second, has
                # not been turned into speech.
                assert len(device.received) == 3_200
                assert lines(clean_env)[1:] in (
                    ["Let me check.", "It is noon."],
                    ["Let me check.", "It is noon.", "The slow tram comes."],
                )

                await device.turns_ended()
                assert len(device.received) == 2 * 3_200
                assert device.dropped == b""
        finally:
            await loaded.transcriber.close()
            await loaded.synthesizer.close()

    asyncio.run(run())

    assert engine.asked["language"] == "en"
    [started] = starts(clean_env)
    assert int(started.split(" ", 1)[0]) != os.getpid()
    assert Path(started.split(" ", 1)[1]).name.startswith("en_US-")
    assert not {"piper", "piper_tts"} & set(sys.modules)


def test_the_first_sentences_audio_comes_before_the_second_is_given_to_piper(
    tmp_path: Path,
) -> None:
    async def use(synthesizer: PiperSynthesizer) -> tuple[list[str], list[str]]:
        answer = synthesizer.speak("It is Tuesday. The slow tram comes.")
        await anext(answer)
        at_first_audio = lines(tmp_path)
        _rest = [audio async for audio in answer]
        return at_first_audio, lines(tmp_path)

    at_first_audio, at_the_end = run(tmp_path, use)

    assert at_first_audio == ["It is Tuesday."]
    assert at_the_end == ["It is Tuesday.", "The slow tram comes."]


def test_an_answer_is_split_at_sentence_ends_and_line_breaks_become_spaces(
    tmp_path: Path,
) -> None:
    async def use(synthesizer: PiperSynthesizer) -> list[bytes]:
        return await say(synthesizer, "Is it 3.5 km?\nYes!  It is\nfar. ...")

    audio = run(tmp_path, use)

    assert lines(tmp_path) == ["Is it 3.5 km?", "Yes!", "It is far."]
    assert len(audio) == 3


def test_audio_of_a_voice_with_another_rate_is_resampled(tmp_path: Path) -> None:
    audio = run(tmp_path, lambda synthesizer: say(synthesizer, "Hello."), rate=22_050)

    # 0.1 s at 16 kHz, 2 bytes a sample.
    assert [len(piece) for piece in audio] == [3_200]


def test_a_cancelled_answer_leaves_no_old_audio_for_the_next(tmp_path: Path) -> None:
    async def use(synthesizer: PiperSynthesizer) -> list[bytes]:
        old = asyncio.create_task(say(synthesizer, "A slow old answer."))
        await asyncio.sleep(0.2)
        old.cancel()
        return await say(synthesizer, "New.")

    audio = run(tmp_path, use)

    assert lengths_spoken(audio) == [len("New.")]
    assert len(starts(tmp_path)) == 1


@pytest.mark.parametrize("trouble", ["Please hang.", "Please die."])
def test_a_stuck_or_dead_process_is_replaced_at_the_next_use(tmp_path: Path, trouble: str) -> None:
    async def use(synthesizer: PiperSynthesizer) -> list[bytes]:
        with pytest.raises(PiperError):
            await say(synthesizer, trouble)
        return await say(synthesizer, "Still here.")

    audio = run(tmp_path, use, sentence_seconds=1)

    assert lengths_spoken(audio) == [len("Still here.")]
    assert len(starts(tmp_path)) == 2


# CFG-B8
def test_the_processs_own_lines_are_logged_at_their_level(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)

    run(tmp_path, lambda synthesizer: say(synthesizer, "Hello."))

    logged = {record.getMessage(): record.levelname for record in caplog.records}
    for level in ("DEBUG", "INFO", "WARNING"):
        assert logged[f"{level}:piper_tts:fake {level} line"] == level
    # A line with no level may quote the text being spoken.
    assert logged["a line with no level"] == "DEBUG"
