"""Run a WAV file through the three stages without a device (TURN-B24).

The answer is turned into speech to time that stage, and the audio is thrown
away: nothing here writes audio.
"""

from __future__ import annotations

import asyncio
import functools
import sys
from collections.abc import Sequence
from enum import Enum, auto
from pathlib import Path
from typing import Protocol

from homespeaker import agent, tracing
from homespeaker.records import FailedTurn, StageTime
from homespeaker.settings import Settings
from homespeaker.trams.board import busiest_stops
from homespeaker.voice import stages
from homespeaker.voice.audio import read_wav
from homespeaker.voice.models import WHISPER, ModelError, ensure_model, voice_file, voice_for
from homespeaker.voice.speech_to_text import Transcriber, make_transcriber
from homespeaker.voice.text_to_speech import PiperSynthesizer, Synthesizer


class Outcome(Enum):
    """How a check ended."""

    ANSWERED = auto()
    NO_WORDS = auto()
    FAILED = auto()


class OwnTranscriber(Transcriber, Protocol):
    """A transcriber that the caller has to start and to close."""

    async def start(self) -> None: ...

    async def close(self) -> None: ...


class _OwnSynthesizer(Synthesizer, Protocol):
    """A synthesizer that this command started and has to close."""

    async def close(self) -> None: ...


def load_speech_models(settings: Settings) -> tuple[OwnTranscriber, _OwnSynthesizer]:
    """Fetch what is missing and make both stages. Tests replace it."""
    whisper = ensure_model(settings.data_dir, WHISPER)
    voice = ensure_model(settings.data_dir, voice_for(settings.language))
    # Called only for a second hearing, so that the timetable is read when it is needed.
    busy_stops = functools.partial(busiest_stops, settings.data_dir)
    return (
        make_transcriber(
            whisper, settings.language, more_names=settings.place_names, busy_stops=busy_stops
        ),
        PiperSynthesizer(voice_file(voice, settings.language)),
    )


def check_recording(path: Path, settings: Settings) -> Outcome:
    """Print the transcript, the answer and the stage times of one recording.

    Raises `AudioFileError` when the file cannot be read as audio.
    """
    pcm = read_wav(path)
    try:
        transcriber, synthesizer = load_speech_models(settings)
    except Exception as error:
        cause = str(error) if isinstance(error, ModelError) else type(error).__name__
        print(f"The speech models cannot be loaded: {cause}", file=sys.stderr)
        return Outcome.FAILED
    return asyncio.run(_check(pcm, settings, transcriber, synthesizer))


async def _check(
    pcm: bytes, settings: Settings, transcriber: OwnTranscriber, synthesizer: _OwnSynthesizer
) -> Outcome:
    try:
        try:
            # First, so that the time to load the model is not in the stage's time.
            await transcriber.start()
            transcript, heard = await stages.transcribe(transcriber, pcm)
        except Exception as error:
            _report_failure(stages.SPEECH_TO_TEXT, type(error).__name__)
            return Outcome.FAILED
        if not transcript:
            print("No words were recognised in the recording.", file=sys.stderr)
            return Outcome.NO_WORDS
        print(f"Transcript: {transcript}", flush=True)

        client = agent.make_client(settings)
        answered = await stages.answer(transcript, settings=settings, client=client)
        times = [heard, answered.time]
        if isinstance(answered.turn, FailedTurn):
            # The cause holds no key; it is what `ask` shows too.
            _report_failure(stages.AGENT, answered.turn.failed_call.cause)
            outcome = Outcome.FAILED
        else:
            print(f"Answer: {answered.turn.answer}", flush=True)
            outcome = await _speak(synthesizer, answered.turn.answer, times)
        if outcome is Outcome.ANSWERED:
            _print_times(times)
        # Last, because sending may take seconds and nobody should wait for it.
        tracing.send_trace(transcript, answered.turn, settings, stages=times)
        return outcome
    finally:
        await transcriber.close()
        await synthesizer.close()


async def _speak(synthesizer: Synthesizer, text: str, times: list[StageTime]) -> Outcome:
    try:
        async for _audio in stages.speak(synthesizer, text, times=times):
            pass
    except Exception as error:
        _report_failure(stages.TEXT_TO_SPEECH, type(error).__name__)
        return Outcome.FAILED
    return Outcome.ANSWERED


def _report_failure(stage: str, cause: str) -> None:
    print(f"{stage} failed: {cause}", file=sys.stderr, flush=True)


def _print_times(times: Sequence[StageTime]) -> None:
    for stage in times:
        print(f"{stage.name}: {(stage.ended_ns - stage.started_ns) / 1e9:.2f} s", flush=True)
