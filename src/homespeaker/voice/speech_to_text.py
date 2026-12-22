"""Speech-to-text with the repository's place names as hints (TURN-B16, TURN-B17).

The engine is faster-whisper with Whisper `base.en`, chosen by measurement
(docs/adr/speech-to-text-model-chosen-by-measurement.adr.md).
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Protocol

import numpy as np
from numpy.typing import NDArray

from homespeaker.settings import Language

PLACE_NAMES = Path(__file__).resolve().parent.parent / "place_names.txt"
THREADS = 4
# The model was timed with these weights and one worker: its speed and memory
# depend on them.
_COMPUTE_TYPE = "int8"
# What Whisper writes for a sound that is not speech: [BLANK_AUDIO], (coughs), *music*.
_SOUND_LABEL = re.compile(r"\[[^\]]*\]|\([^)]*\)|\*[^*]*\*")


class Transcriber(Protocol):
    """What the gateway and `voice-check` need of speech-to-text."""

    async def transcribe(self, pcm: bytes) -> str:
        """The words of 16 kHz, 16 bit, mono audio, or "" when there are none."""
        ...


def read_place_names(path: Path) -> list[str]:
    """One name per line; blank lines and lines starting with `#` are skipped."""
    lines = (line.strip() for line in path.read_text(encoding="utf-8").splitlines())
    return [line for line in lines if line and not line.startswith("#")]


class _Segment(Protocol):
    @property
    def text(self) -> str: ...


class _Model(Protocol):
    """The part of faster-whisper's `WhisperModel` used here.

    Written out because the engine is optional, so mypy does not see its classes.
    """

    def transcribe(
        self,
        audio: NDArray[np.float32],
        *,
        language: str,
        hotwords: str | None,
        condition_on_previous_text: bool,
        without_timestamps: bool,
    ) -> tuple[Iterable[_Segment], object]: ...


class WhisperTranscriber:
    """One loaded model that transcribes on a worker thread of its own."""

    def __init__(self, model: _Model, language: Language, names: Sequence[str]) -> None:
        self._model = model
        self._language = language
        self._hints = ", ".join(names) or None
        # One thread, so that two turns never run the model at the same time.
        self._worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="speech-to-text")

    async def transcribe(self, pcm: bytes) -> str:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(self._worker, self._transcribe, pcm)

    def _transcribe(self, pcm: bytes) -> str:
        # The engine takes samples from -1 to 1, straight from memory.
        samples = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / np.float32(32768)
        segments, _info = self._model.transcribe(
            samples,
            language=self._language.value,
            hotwords=self._hints,
            # A question is one short piece: nothing before it, no times needed.
            condition_on_previous_text=False,
            without_timestamps=True,
        )
        # `segments` is lazy: the work happens while it is read, on this thread.
        text = "".join(segment.text for segment in segments).strip()
        has_words = any(character.isalnum() for character in _SOUND_LABEL.sub("", text))
        return text if has_words else ""


def load_transcriber(
    model_dir: Path,
    language: Language,
    names_file: Path = PLACE_NAMES,
    more_names: Sequence[str] = (),
) -> WhisperTranscriber:
    """Read the place names and load the model from `model_dir`, with no download.

    `more_names` come first, before those of the file.
    """
    # A dictionary drops a name given twice and keeps the order.
    names = list(dict.fromkeys([*more_names, *read_place_names(names_file)]))
    # Imported here: the engine is part of the optional `speech` extra.
    from faster_whisper import WhisperModel

    model = WhisperModel(
        str(model_dir),
        compute_type=_COMPUTE_TYPE,
        cpu_threads=THREADS,
        num_workers=1,
        local_files_only=True,
    )
    return WhisperTranscriber(model, language, names)
