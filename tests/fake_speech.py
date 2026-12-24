"""Stand-ins for the speech models, so that no test needs a model or a sound device.

"Speech" is loud samples: `speech()` makes them, `silence()` and `noise()` do not.

`fake_faster_whisper`, `fetched_models` and `write_fake_piper` stand in one level
lower, for the engine and the Piper program, so that a test can run the code that
loads and drives them.
"""

from __future__ import annotations

import asyncio
import json
import sys
import tempfile
from array import array
from collections.abc import AsyncIterator, Sequence
from pathlib import Path
from typing import Any

import pytest

from homespeaker.settings import Language
from homespeaker.voice.detector import Hearing
from homespeaker.voice.models import WHISPER, voice_for

RATE = 16_000
# A sample this loud or louder is speech; noise stays well below it.
SPEECH_FROM = 10_000


def _samples(seconds: float, value: int) -> bytes:
    # The sign alternates, so that the audio is a wave and not a flat line.
    count = round(seconds * RATE)
    return array("h", [value if index % 2 else -value for index in range(count)]).tobytes()


def speech(seconds: float) -> bytes:
    return _samples(seconds, 20_000)


def louder(seconds: float) -> bytes:
    """Speech that a test can tell from `speech()`, to see which part was kept."""
    return _samples(seconds, 30_000)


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

    async def start(self) -> None:
        pass

    async def close(self) -> None:
        pass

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


def write_fake_piper(folder: Path, *, rate: int = RATE, name: str = "fake_piper") -> list[str]:
    """Write the fake command line into `folder` and return the command that runs it.

    With `name="piper_tts"` in the working directory, it is also what the program's
    own command, `python -m piper_tts`, runs.
    """
    script = folder / f"{name}.py"
    script.write_text(_FAKE_PIPER, encoding="utf-8")
    return [sys.executable, str(script), "--rate", str(rate)]


# A `faster_whisper` that writes what it is given into its own folder and reads
# there what to answer. The text "die" ends the process and "hang" never finishes;
# "{sound}" in a text stands for the sound that was read, to tell recordings apart.
# A call for the same audio as the call before it is that recording's second one.
_FAKE_WHISPER = """\
import hashlib
import json
import os
import time
from pathlib import Path
from types import SimpleNamespace

here = Path(__file__).parent


class WhisperModel:
    def __init__(self, path, **options):
        self.heard_once = None
        with (here / "built.txt").open("a") as built:
            built.write(json.dumps({"path": path, "pid": os.getpid(), **options}) + "\\n")
        print("a library that loads")

    def encode(self, features):
        # Only a reading that really runs comes here, not one that the program kept.
        sound = bytes(int(value) for value in features[0, :8]).hex()
        with (here / "read.txt").open("a") as read:
            read.write(sound + "\\n")
        return features.shape[-1], sound

    def transcribe(self, audio, **options):
        import numpy

        features = numpy.zeros((80, 3000), dtype=numpy.float32)
        features[0, :8] = list(hashlib.sha256(audio.tobytes()).digest()[:8])
        frames, sound = self.encode(features)
        asked = {**options, "samples": len(audio), "frames": frames, "loudest": float(audio.max())}
        (here / "asked.json").write_text(json.dumps(asked))
        with (here / "calls.txt").open("a") as calls:
            call = {"hint": options["initial_prompt"], "samples": len(audio)}
            calls.write(json.dumps(call) + "\\n")

        again = sound == self.heard_once
        self.heard_once = None if again else sound
        script = here / "again.json"
        if not (again and script.exists()):
            script = here / "answer.json"
        answer = json.loads(script.read_text())
        time.sleep(answer.pop("delay"))
        if answer["text"] == "die":
            os._exit(3)
        if answer["text"] == "hang":
            time.sleep(60)
        answer["text"] = answer["text"].replace("{sound}", sound)
        print("a library that quotes nothing")
        print("a library that prints:", answer["text"])
        return iter([SimpleNamespace(**answer)]), None
"""


class FakeWhisper:
    """What the fake engine was given, and what it writes."""

    def __init__(self) -> None:
        self._folder = tempfile.TemporaryDirectory(prefix="fake-whisper-")
        self.folder = Path(self._folder.name)
        (self.folder / "faster_whisper.py").write_text(_FAKE_WHISPER, encoding="utf-8")
        self.answer(" When is the next tram from Wawel?")

    def answer(self, text: str, no_speech_prob: float = 0.0, delay: float = 0.0) -> None:
        """What the engine writes from now on, after `delay` seconds."""
        (self.folder / "again.json").unlink(missing_ok=True)
        self._script("answer.json", text, no_speech_prob, delay)

    def answer_again(self, text: str, no_speech_prob: float = 0.0, delay: float = 0.0) -> None:
        """What the engine does instead when it is given a recording a second time.

        Call it after `answer`. "die" is a failure and "hang" a hang.
        """
        self._script("again.json", text, no_speech_prob, delay)

    def _script(self, name: str, text: str, no_speech_prob: float, delay: float) -> None:
        script = {"text": text, "no_speech_prob": no_speech_prob, "delay": delay}
        (self.folder / name).write_text(json.dumps(script), encoding="utf-8")

    @property
    def calls(self) -> list[dict[str, Any]]:
        """The hint and the number of samples of each transcription."""
        lines = (self.folder / "calls.txt").read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines]

    @property
    def reads(self) -> list[str]:
        """The sound of each reading that the engine really ran."""
        return (self.folder / "read.txt").read_text(encoding="utf-8").splitlines()

    @property
    def builds(self) -> list[dict[str, Any]]:
        """The options of each load of a model."""
        lines = (self.folder / "built.txt").read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines]

    @property
    def asked(self) -> dict[str, Any]:
        """The options of the last transcription."""
        asked: dict[str, Any] = json.loads((self.folder / "asked.json").read_text(encoding="utf-8"))
        return asked


def fake_faster_whisper(monkeypatch: pytest.MonkeyPatch) -> FakeWhisper:
    """Put a fake `faster_whisper` in place of the engine, for programs started later."""
    engine = FakeWhisper()
    monkeypatch.setenv("PYTHONPATH", str(engine.folder))
    return engine


def fetched_models(data_dir: Path) -> None:
    """Make the models' folders: a folder that is there counts as fetched."""
    for model in (WHISPER, voice_for(Language.EN)):
        (data_dir / "models" / f"{model.name}-{model.version}").mkdir(parents=True)
