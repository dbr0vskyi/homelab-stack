"""Stand-ins for the speech models, so that no test needs a model or a sound device.

"Speech" is loud samples: `speech()` makes them, `silence()` and `noise()` do not.
"""

from __future__ import annotations

import asyncio
import sys
from array import array
from collections.abc import AsyncIterator, Sequence
from pathlib import Path

from homespeaker.voice.detector import Hearing

RATE = 16_000
# A sample this loud or louder is speech; noise stays well below it.
SPEECH_FROM = 10_000


def _samples(seconds: float, value: int) -> bytes:
    # The sign alternates, so that the audio is a wave and not a flat line.
    count = round(seconds * RATE)
    return array("h", [value if index % 2 else -value for index in range(count)]).tobytes()


def speech(seconds: float) -> bytes:
    return _samples(seconds, 20_000)


def silence(seconds: float) -> bytes:
    return _samples(seconds, 0)


def noise(seconds: float) -> bytes:
    return _samples(seconds, 3_000)


def seconds_of(pcm: bytes) -> float:
    return len(pcm) / (2 * RATE)


def peak(pcm: bytes) -> int:
    return max((abs(sample) for sample in array("h", pcm)), default=0)


class FakeDetector:
    """Hears speech in loud samples, and a pause of `end_pause` seconds ends it."""

    start_delay = 0.0

    def __init__(self, end_pause: float = 1.0) -> None:
        self._end_pause = end_pause
        self.reset()

    def reset(self) -> None:
        self._speaking = False
        self._quiet = 0.0

    async def hear(self, chunk: bytes) -> Hearing:
        if peak(chunk) >= SPEECH_FROM:
            self._speaking, self._quiet = True, 0.0
            return Hearing.SPEECH
        if self._speaking:
            self._quiet += seconds_of(chunk)
            if self._quiet < self._end_pause:
                return Hearing.PAUSE
            self._speaking = False
        return Hearing.QUIET


class FakeTranscriber:
    """Records what it is asked to transcribe and returns a scripted text."""

    def __init__(self, text: str, hints: Sequence[str] = (), language: str = "en") -> None:
        self.text = text
        self.hints = list(hints)
        self.language = language
        self.heard: list[bytes] = []

    async def transcribe(self, pcm: bytes) -> str:
        self.heard.append(pcm)
        return self.text


class FakeSynthesizer:
    """Gives 0.1 s of 16 kHz audio per sentence, after a delay or with a failure."""

    def __init__(self, delay: float = 0.0, failure: Exception | None = None) -> None:
        self.delay = delay
        self.failure = failure
        self.spoken: list[str] = []

    async def speak(self, text: str) -> AsyncIterator[bytes]:
        for sentence in text.split(". "):
            await asyncio.sleep(self.delay)
            if self.failure:
                raise self.failure
            self.spoken.append(sentence)
            yield speech(0.1)


# A command line that behaves like Piper's: one input line, one WAV file in
# `--output-dir`, then a "Wrote <file>" line on standard error. Words in a line
# say how it is to misbehave: "die" ends the process, "hang" never finishes,
# "slow" takes half a second.
_FAKE_PIPER = """\
import os
import sys
import time
import wave
from array import array
from pathlib import Path

options = dict(zip(sys.argv[1::2], sys.argv[2::2]))
here = Path(__file__).parent
output = Path(options["--output-dir"])
rate = int(options.get("--rate", "16000"))

with (here / "starts.txt").open("a") as starts:
    starts.write(f"{os.getpid()} {options['--model']}\\n")
for level in ("DEBUG", "INFO", "WARNING"):
    print(f"{level}:piper_tts:fake {level} line", file=sys.stderr, flush=True)
print("a line with no level", file=sys.stderr, flush=True)

for line in sys.stdin:
    line = line.strip()
    with (here / "lines.txt").open("a") as lines:
        lines.write(line + "\\n")
    if "die" in line:
        sys.exit(1)
    path = output / f"{time.monotonic_ns()}.wav"
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        if "hang" in line:
            time.sleep(60)
        if "slow" in line:
            time.sleep(0.5)
        # The loudness says which line the audio belongs to.
        out.writeframes(array("h", [len(line) * 100] * (rate // 10)).tobytes())
    print(f"INFO:__main__:Wrote {path}", file=sys.stderr, flush=True)
"""


def write_fake_piper(folder: Path, *, rate: int = RATE) -> list[str]:
    """Write the fake command line into `folder` and return the command that runs it."""
    script = folder / "fake_piper.py"
    script.write_text(_FAKE_PIPER, encoding="utf-8")
    return [sys.executable, str(script), "--rate", str(rate)]
