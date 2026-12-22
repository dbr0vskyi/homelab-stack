"""Speech made by Piper, run as a program of its own (TURN-B23).

Piper is GPL-3.0 and this project is MIT, so it is never imported: one Piper
process keeps the voice loaded, reads one sentence per input line and writes one
WAV file per line into a temporary folder. Those files hold the answer only,
never a recording, and are deleted once read.

After each file the process writes a "Wrote <file>" line to standard error. That
line ends the sentence: the file it names is whole.
"""

from __future__ import annotations

import asyncio
import logging
import re
import sys
import tempfile
from collections.abc import AsyncIterator, Sequence
from pathlib import Path
from typing import Protocol

from homespeaker.voice.audio import read_wav

SENTENCE_SECONDS = 20.0
_PIPER = (sys.executable, "-m", "piper_tts")
_SENTENCE_END = re.compile(r"(?<=[.!?]) ")
_LEVEL = re.compile(r"(DEBUG|INFO|WARNING|ERROR|CRITICAL):")
# The line that says a sentence's file is whole, as `INFO:<logger>:Wrote <file>`.
_WROTE = re.compile(r"INFO:[^:]+:Wrote (.+\.wav)$")

# The process's own lines, which Piper writes to standard error (CFG-B8).
_piper_log = logging.getLogger("piper")


class PiperError(Exception):
    """Piper did not turn a sentence into speech. The message quotes no text."""


class Synthesizer(Protocol):
    """What the gateway and `voice-check` need of text-to-speech."""

    def speak(self, text: str) -> AsyncIterator[bytes]:
        """16 kHz, 16 bit, mono audio of `text`, one piece per sentence."""
        ...


def split_sentences(text: str) -> list[str]:
    """The sentences of `text`, each on one line. Those with nothing to say are left out."""
    sentences = _SENTENCE_END.split(" ".join(text.split()))
    return [sentence for sentence in sentences if any(c.isalnum() for c in sentence)]


async def _forward_lines(stream: asyncio.StreamReader, written: asyncio.Queue[Path | None]) -> None:
    """Log what the process writes to standard error, at the level each line names.

    Every file it reports as written is put on `written`, and `None` once it has ended.
    """
    while True:
        try:
            line = await stream.readline()
        except ValueError:  # a line too long for the reader is dropped
            continue
        if not line:
            written.put_nowait(None)
            return
        text = line.decode(errors="replace").rstrip()
        if wrote := _WROTE.match(text):
            written.put_nowait(Path(wrote[1]))
        # A line with no level, as in a traceback, may quote the text being spoken.
        found = _LEVEL.match(text)
        level = logging.getLevelNamesMapping()[found[1]] if found else logging.DEBUG
        _piper_log.log(level, "%s", text)


class PiperSynthesizer:
    """One long-lived Piper process that speaks one sentence at a time."""

    def __init__(
        self,
        model: Path,
        *,
        command: Sequence[str] = _PIPER,
        sentence_seconds: float = SENTENCE_SECONDS,
    ) -> None:
        self._command = [*command, "--model", str(model)]
        self._sentence_seconds = sentence_seconds
        self._process: asyncio.subprocess.Process | None = None
        self._folder: tempfile.TemporaryDirectory[str] | None = None
        self._log_task: asyncio.Task[None] | None = None
        # The files the running process has reported as written.
        self._written: asyncio.Queue[Path | None] = asyncio.Queue()
        self._lock = asyncio.Lock()
        self._sentences: set[asyncio.Task[bytes]] = set()

    async def start(self) -> None:
        """Start the process, which loads the voice, unless it is running."""
        async with self._lock:
            await self._running_process()

    async def speak(self, text: str) -> AsyncIterator[bytes]:
        for sentence in split_sentences(text):
            # A task of its own that cancelling the caller does not cancel: the
            # sentence is read to its end, so none of it is left for the next.
            task = asyncio.create_task(self._synthesize(sentence))
            self._sentences.add(task)
            task.add_done_callback(self._forget)
            yield await asyncio.shield(task)

    async def close(self) -> None:
        """End the process and remove its folder."""
        for task in self._sentences:
            task.cancel()
        await asyncio.gather(*self._sentences, return_exceptions=True)
        async with self._lock:
            await self._stop()

    def _forget(self, task: asyncio.Task[bytes]) -> None:
        self._sentences.discard(task)
        # Reading the error keeps asyncio from reporting one nobody waited for.
        if not task.cancelled():
            task.exception()

    async def _running_process(self) -> asyncio.subprocess.Process:
        if self._process is None or self._process.returncode is not None:
            await self._stop()
            self._folder = tempfile.TemporaryDirectory(prefix="homespeaker-speech-")
            # A fixed command: the text to speak goes to standard input.
            self._process = await asyncio.create_subprocess_exec(
                *self._command,
                "--output-dir",
                self._folder.name,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE,
            )
            assert self._process.stderr is not None  # noqa: S101 (asked for above)
            self._written = asyncio.Queue()
            self._log_task = asyncio.create_task(
                _forward_lines(self._process.stderr, self._written)
            )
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
        if self._folder is not None:
            self._folder.cleanup()
            self._folder = None

    async def _synthesize(self, sentence: str) -> bytes:
        async with self._lock:
            try:
                async with asyncio.timeout(self._sentence_seconds):
                    return await self._ask(sentence)
            except BaseException as error:
                # What the process would still write belongs to no one: start anew.
                await self._stop()
                if isinstance(error, TimeoutError):
                    msg = f"Piper took over {self._sentence_seconds:g} s for a sentence"
                    raise PiperError(msg) from error
                if isinstance(error, OSError):
                    msg = f"Piper could not be run: {type(error).__name__}"
                    raise PiperError(msg) from error
                raise

    async def _ask(self, sentence: str) -> bytes:
        process = await self._running_process()
        assert process.stdin is not None  # noqa: S101 (asked for above)
        process.stdin.write(f"{sentence}\n".encode())
        await process.stdin.drain()

        file = await self._written.get()
        if file is None:
            msg = f"Piper ended with code {await process.wait()}"
            raise PiperError(msg)
        audio = read_wav(file)
        file.unlink()
        return audio
