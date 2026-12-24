"""Speech-to-text with the place names as hints (TURN-B16, TURN-B17, TURN-B28).

The engine is faster-whisper with Whisper `base.en`, chosen by measurement
(docs/adr/speech-to-text-model-chosen-by-measurement.adr.md). It runs as a program
of its own, because a transcription cannot be stopped from inside one program
(docs/adr/whisper-runs-as-a-program-of-its-own.adr.md).
"""

from __future__ import annotations

import asyncio
import contextvars
import json
import logging
import re
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Protocol

from homespeaker.settings import Language
from homespeaker.voice.whisper_program import END_OF_RECORDING, LENGTH, Config
from homespeaker.voice.words import holds_tram_word, is_ending

PLACE_NAMES = Path(__file__).resolve().parent.parent / "place_names.txt"
# The gateway apologises 20 seconds after the question ended (TURN-B12). A
# transcript that takes longer than this leaves no time for an answer.
RECORDING_SECONDS = 12.0
_LOAD_SECONDS = 60.0
# A second hearing follows only a first one that was quick, and is itself given up
# when it is not (HEAR-B3, HEAR-B8).
_FIRST_SECONDS = 4.0
_SECOND_SECONDS = 4.0
# The most names a second hint lists, and the most busy stops among them (HEAR-B6).
_MOST_NAMES = 25
_MOST_BUSY_STOPS = 20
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


def _words_of(text: str) -> str:
    """The text, or "" when it holds no word beside sound labels (TURN-B42)."""
    text = text.strip()
    has_words = any(character.isalnum() for character in _SOUND_LABEL.sub("", text))
    return text if has_words else ""


class WhisperTranscriber:
    """One long-lived Whisper process that transcribes one recording at a time.

    A recording that sounds like a tram question is heard a second time, with
    the busiest stops in the hint (second-hearing.spec.md). `names` are those of
    the first hint; without `busy_stops` there is no second hearing.
    """

    def __init__(
        self,
        config: Config,
        *,
        command: Sequence[str] = _PROGRAM,
        recording_seconds: float = RECORDING_SECONDS,
        names: Sequence[str] = (),
        busy_stops: Callable[[], Sequence[str]] | None = None,
        first_seconds: float = _FIRST_SECONDS,
        second_seconds: float = _SECOND_SECONDS,
    ) -> None:
        self.config = config
        self._command = command
        self._recording_seconds = recording_seconds
        self._names = tuple(names)
        self._busy_stops = busy_stops
        self._first_seconds = first_seconds
        self._second_seconds = second_seconds
        self._process: asyncio.subprocess.Process | None = None
        self._log_task: asyncio.Task[None] | None = None
        # Set when all the process's lines of the recording it was given are read.
        self._lines_read = asyncio.Event()
        # The context of the latest request: the process's lines are logged in it,
        # so that those of a follow-up turn wait with the turn (FUP-B13).
        self._context: contextvars.Context | None = None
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
        return await asyncio.shield(task)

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
            self._context = contextvars.copy_context()
            clock = asyncio.get_running_loop()
            started = clock.time()
            try:
                async with asyncio.timeout(self._recording_seconds):
                    # No hint: the program uses the one of its settings.
                    first = _words_of(await self._hear(process, "", pcm))
            except BaseException as error:
                await self._replace_process(error)
                if isinstance(error, TimeoutError):
                    msg = f"Whisper took over {self._recording_seconds:g} s for a recording"
                    raise SpeechToTextError(msg) from error
                raise
            if clock.time() - started > self._first_seconds:
                return first
            return await self._second_hearing(process, pcm, first)

    async def _second_hearing(
        self, process: asyncio.subprocess.Process, pcm: bytes, first: str
    ) -> str:
        """The transcript of a recording whose first text is `first` (HEAR-B1 to B8).

        Nothing that goes wrong here is an error: the first text is there.
        """
        if (
            not holds_tram_word(first)
            or is_ending(first)
            or len(self._names) >= _MOST_NAMES
            or self._busy_stops is None
        ):
            return first
        try:
            # In a thread: it may read a large timetable, and a slow disk must not
            # hold up the turn.
            async with asyncio.timeout(self._second_seconds):
                busy = await asyncio.to_thread(self._busy_stops)
        except Exception as error:
            logger.warning(
                "No second hearing, the busy stops could not be read: %s", type(error).__name__
            )
            return first
        if not busy:
            return first
        most = min(_MOST_BUSY_STOPS, _MOST_NAMES - len(self._names))
        more = [name for name in busy if name not in self._names][:most]
        hint = example_questions([*self._names, *more])
        assert hint is not None  # noqa: S101 (there is at least one busy stop)
        try:
            async with asyncio.timeout(self._second_seconds):
                second = _words_of(await self._hear(process, hint, pcm))
        except BaseException as error:
            await self._replace_process(error)
            logger.warning("The second hearing was given up: %s", type(error).__name__)
            return first
        if not holds_tram_word(second):
            return first
        if second != first:
            logger.debug("Replaced first text: %s", first)
        return second

    async def _replace_process(self, error: BaseException) -> None:
        """End a process that failed or was too slow, and start another.

        A reply that still comes belongs to no recording. What is no `Exception`
        is raised again: the gateway is closing.
        """
        await self._stop()
        if not isinstance(error, Exception):
            raise error
        # At once, so that the next question does not wait for the model.
        self._keep(asyncio.create_task(self.start()))

    async def _hear(self, process: asyncio.subprocess.Process, hint: str, pcm: bytes) -> str:
        """What the process writes from the recording, with all its lines logged."""
        self._lines_read.clear()
        words = hint.encode()
        request = LENGTH.pack(len(words)) + words + LENGTH.pack(len(pcm)) + pcm
        text = await self._ask(process, request)
        # The lines come through another pipe than the reply, maybe after it.
        await self._lines_read.wait()
        return text

    async def _running_process(self) -> asyncio.subprocess.Process:
        if self._process is not None and self._process.returncode is None:
            return self._process
        await self._stop()
        # What a new process logs while it loads belongs to no request, also when
        # it replaces one that failed during a follow-up turn.
        self._context = None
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
                # An empty context: a task would else keep its creator's, and with
                # it the held lines of a turn.
                self._log_task = asyncio.create_task(
                    self._forward_lines(self._process.stderr), context=contextvars.Context()
                )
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

    async def _forward_lines(self, stream: asyncio.StreamReader) -> None:
        """Log what the process writes to standard error, until it ends."""
        try:
            while True:
                try:
                    line = await stream.readline()
                except ValueError:  # a line too long for the reader is dropped
                    continue
                if not line:
                    return
                text = line.decode(errors="replace").rstrip()
                if text == END_OF_RECORDING:
                    self._lines_read.set()
                # The empty line before the marker says nothing either.
                elif text:
                    if self._context is None:  # loading, before any recording
                        _whisper_log.debug("%s", text)
                    else:
                        self._context.run(_whisper_log.debug, "%s", text)
        finally:
            self._lines_read.set()  # no line follows: nobody waits for one


def make_transcriber(
    model_dir: Path,
    language: Language,
    names_file: Path = PLACE_NAMES,
    more_names: Sequence[str] = (),
    busy_stops: Callable[[], Sequence[str]] | None = None,
) -> WhisperTranscriber:
    """Read the place names. The process starts, and loads the model, with `start`.

    `more_names` come first, before those of the file.
    """
    # A dictionary drops a name given twice and keeps the order.
    names = list(dict.fromkeys([*more_names, *read_place_names(names_file)]))
    config = Config(model=str(model_dir), language=language.value, prompt=example_questions(names))
    return WhisperTranscriber(config, names=names, busy_stops=busy_stops)
