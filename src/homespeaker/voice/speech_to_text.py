"""Speech-to-text with the place names as hints (TURN-B16, TURN-B17, TURN-B28).

The engine is faster-whisper with Whisper `base.en`, chosen by measurement
(docs/adr/speech-to-text-model-chosen-by-measurement.adr.md). It runs as a program
of its own, because a transcription cannot be stopped from inside one program
(docs/adr/whisper-runs-as-a-program-of-its-own.adr.md).
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from homespeaker.settings import Language
from homespeaker.voice.whisper_program import END_OF_RECORDING, LENGTH, Config

PLACE_NAMES = Path(__file__).resolve().parent.parent / "place_names.txt"
# The gateway apologises 20 seconds after the question ended (TURN-B12). A
# transcript that takes longer than this leaves no time for an answer.
RECORDING_SECONDS = 12.0
_LOAD_SECONDS = 60.0
# `-u`: what a library prints is logged when it is printed.
_PROGRAM = (sys.executable, "-u", "-m", "homespeaker.voice.whisper_program")
# What Whisper writes for a sound that is not speech: [BLANK_AUDIO], (coughs), *music*.
_SOUND_LABEL = re.compile(r"\[[^\]]*\]|\([^)]*\)|\*[^*]*\*")

logger = logging.getLogger(__name__)
# The program's own lines, which may quote a transcript (TURN-B20).
_whisper_log = logging.getLogger("whisper")


class SpeechToTextError(Exception):
    """A recording was not transcribed. The message quotes no transcript."""


class Transcriber(Protocol):
    """What the gateway and `voice-check` need of speech-to-text."""

    async def transcribe(self, pcm: bytes) -> str:
        """The words of 16 kHz, 16 bit, mono audio, or "" when there are none."""
        ...


def read_place_names(path: Path) -> list[str]:
    """One name per line; blank lines and lines starting with `#` are skipped."""
    lines = (line.strip() for line in path.read_text(encoding="utf-8").splitlines())
    return [line for line in lines if line and not line.startswith("#")]


def example_questions(names: Sequence[str]) -> str | None:
    """The hint: Whisper goes on in the style and with the words of a text before.

    A list of the names alone made it write them, but not the words around them:
    "tram" became "trim" or "train". The question names no place, because in noise
    an unclear name was written as the name in it
    (docs/adr/speech-to-text-hint-lists-place-names-after-the-question.adr.md).
    """
    if not names:
        return None
    return f"When is the next tram? Tram 8 leaves {', '.join(names)}."


class WhisperTranscriber:
    """One long-lived Whisper process that transcribes one recording at a time."""

    def __init__(
        self,
        config: Config,
        *,
        command: Sequence[str] = _PROGRAM,
        recording_seconds: float = RECORDING_SECONDS,
    ) -> None:
        self.config = config
        self._command = command
        self._recording_seconds = recording_seconds
        self._process: asyncio.subprocess.Process | None = None
        self._log_task: asyncio.Task[None] | None = None
        self._lock = asyncio.Lock()
        self._tasks: set[asyncio.Task[str] | asyncio.Task[None]] = set()

    async def start(self) -> None:
        """Start the process and wait until it has loaded the model, unless it runs."""
        async with self._lock:
            await self._running_process()

    async def transcribe(self, pcm: bytes) -> str:
        # A task of its own that cancelling the caller does not cancel: the reply
        # is read, so that it is not taken for the next recording's.
        task = asyncio.create_task(self._transcribe(pcm))
        self._keep(task)
        text = (await asyncio.shield(task)).strip()
        has_words = any(character.isalnum() for character in _SOUND_LABEL.sub("", text))
        return text if has_words else ""

    async def close(self) -> None:
        """End the process."""
        tasks = list(self._tasks)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        async with self._lock:
            await self._stop()

    def _keep(self, task: asyncio.Task[str] | asyncio.Task[None]) -> None:
        self._tasks.add(task)
        task.add_done_callback(self._forget)

    def _forget(self, task: asyncio.Task[str] | asyncio.Task[None]) -> None:
        self._tasks.discard(task)
        # Reading the error keeps asyncio from reporting one nobody waited for.
        if not task.cancelled():
            task.exception()

    async def _transcribe(self, pcm: bytes) -> str:
        async with self._lock:
            process = await self._running_process()
            try:
                async with asyncio.timeout(self._recording_seconds):
                    # A hint of length 0: the program uses the one of its settings.
                    request = LENGTH.pack(0) + LENGTH.pack(len(pcm)) + pcm
                    return await self._ask(process, request)
            except BaseException as error:
                # A reply that still comes belongs to no recording: start anew.
                await self._stop()
                if not isinstance(error, Exception):
                    raise  # the gateway is closing
                # At once, so that the next question does not wait for the model.
                self._keep(asyncio.create_task(self.start()))
                if isinstance(error, TimeoutError):
                    msg = f"Whisper took over {self._recording_seconds:g} s for a recording"
                    raise SpeechToTextError(msg) from error
                raise

    async def _running_process(self) -> asyncio.subprocess.Process:
        if self._process is not None and self._process.returncode is None:
            return self._process
        await self._stop()
        try:
            async with asyncio.timeout(_LOAD_SECONDS):
                # A fixed command: the settings and the audio go to standard input.
                self._process = await asyncio.create_subprocess_exec(
                    *self._command,
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                assert self._process.stderr is not None  # noqa: S101 (asked for above)
                self._log_task = asyncio.create_task(_forward_lines(self._process.stderr))
                await self._ask(self._process, json.dumps(self.config).encode() + b"\n")
        except BaseException as error:
            await self._stop()
            if isinstance(error, TimeoutError):
                msg = f"Whisper took over {_LOAD_SECONDS:g} s to load"
                raise SpeechToTextError(msg) from error
            raise
        return self._process

    async def _stop(self) -> None:
        if self._process is not None:
            if self._process.returncode is None:
                self._process.kill()
            await self._process.wait()
            self._process = None
        if self._log_task is not None:
            await self._log_task
            self._log_task = None

    async def _ask(self, process: asyncio.subprocess.Process, request: bytes) -> str:
        assert process.stdin is not None and process.stdout is not None  # noqa: S101, PT018
        try:
            process.stdin.write(request)
            await process.stdin.drain()
            (length,) = LENGTH.unpack(await process.stdout.readexactly(LENGTH.size))
            return (await process.stdout.readexactly(length)).decode()
        except (asyncio.IncompleteReadError, OSError) as error:
            msg = f"Whisper ended with code {await process.wait()}"
            raise SpeechToTextError(msg) from error


async def _forward_lines(stream: asyncio.StreamReader) -> None:
    """Log what the process writes to standard error."""
    while True:
        try:
            line = await stream.readline()
        except ValueError:  # a line too long for the reader is dropped
            continue
        if not line:
            return
        text = line.decode(errors="replace").rstrip()
        # The program's marker, and the empty line before it, say nothing.
        if text and text != END_OF_RECORDING:
            _whisper_log.debug("%s", text)


def make_transcriber(
    model_dir: Path,
    language: Language,
    names_file: Path = PLACE_NAMES,
    more_names: Sequence[str] = (),
) -> WhisperTranscriber:
    """Read the place names. The process starts, and loads the model, with `start`.

    `more_names` come first, before those of the file.
    """
    # A dictionary drops a name given twice and keeps the order.
    names = list(dict.fromkeys([*more_names, *read_place_names(names_file)]))
    config = Config(model=str(model_dir), language=language.value, prompt=example_questions(names))
    return WhisperTranscriber(config)
