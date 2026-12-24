"""Whisper, run as a program of its own by `speech_to_text.py` (TURN-B28).

Standard input holds one line of JSON with the settings and then the recordings;
standard output gets one empty reply once the model is loaded and then one reply
per recording. A request after the settings is the hint in UTF-8 and then the
recording; a hint of length 0 means the hint of the settings. Each hint,
recording and reply is its length, as 4 bytes, and its bytes. Before each
recording's reply a marker line on standard error ends what was printed for it.
Audio and text pass through these pipes only, never through a file.
"""

from __future__ import annotations

import json
import os
import struct
import sys
from collections.abc import Iterable
from typing import BinaryIO, Protocol, TypedDict

import numpy as np
from numpy.typing import NDArray

LENGTH = struct.Struct(">I")
# The line on standard error that says: all lines of this recording are written.
END_OF_RECORDING = "<<homespeaker: end of recording>>"
# The model was timed with these weights, threads and one worker: its speed and
# memory depend on them. On the busy Pi more threads wait for each other.
THREADS = 2
_COMPUTE_TYPE = "int8"
_RATE = 16_000
_FRAMES_A_SECOND = 100
_FULL_INPUT = 3_000  # the 30 seconds that Whisper reads
# Whisper reads 30 seconds whatever the recording's length, and that is most of
# its work. So the silence after the recording is cut to this many seconds; with
# less, the model starts to repeat itself.
_SILENCE_AFTER = 6
# 15 seconds of quick speech are about 90 tokens. The limit ends a repetition.
_MOST_TOKENS = 120
# In speech the model's own estimate that nobody spoke stays under 0.1; where it
# made words up from noise it was over 0.6.
_NOBODY_SPOKE = 0.5


class Config(TypedDict):
    """The settings, sent as the first line."""

    model: str
    language: str
    prompt: str | None


class _Segment(Protocol):
    @property
    def text(self) -> str: ...
    @property
    def no_speech_prob(self) -> float: ...


class _Model(Protocol):
    """The part of faster-whisper's `WhisperModel` used here.

    Written out because the engine is optional, so mypy does not see its classes.
    """

    def transcribe(
        self,
        audio: NDArray[np.float32],
        *,
        language: str,
        initial_prompt: str | None,
        condition_on_previous_text: bool,
        without_timestamps: bool,
        temperature: float,
        max_new_tokens: int,
    ) -> tuple[Iterable[_Segment], object]: ...


def input_frames(samples: int) -> int:
    """How much of Whisper's 30 second input a recording needs, in frames."""
    seconds = samples / _RATE + _SILENCE_AFTER
    return min(_FULL_INPUT, int(seconds * 2 + 1) * (_FRAMES_A_SECOND // 2))


class Whisper:
    """One loaded model."""

    def __init__(self, config: Config) -> None:
        # Imported here: the engine is part of the optional `speech` extra.
        from faster_whisper import WhisperModel

        frames = _FULL_INPUT
        # What was read of the last recording's sound, so that hearing it a second
        # time does not read it again. It is kept in memory only.
        read: dict[bytes, object] = {}
        self._read = read
        self._heard = b""

        class ShortInput(WhisperModel):  # type: ignore[misc]
            """Whisper on the first `frames` of its input, which hold the recording."""

            def encode(self, features: NDArray[np.float32]) -> object:
                cut = features[..., :frames]
                key = cut.tobytes()
                if key not in read:
                    read[key] = super().encode(cut)
                return read[key]

        def write(samples: NDArray[np.float32], hint: str | None) -> str:
            nonlocal frames
            frames = input_frames(len(samples))
            segments, _info = model.transcribe(
                samples,
                language=config["language"],
                initial_prompt=hint,
                # A question is one short piece: nothing before it, no times needed.
                condition_on_previous_text=False,
                without_timestamps=True,
                # One attempt: a second one, with another temperature, costs as
                # much again and was right no more often.
                temperature=0.0,
                max_new_tokens=_MOST_TOKENS,
            )
            return "".join(
                segment.text for segment in segments if segment.no_speech_prob < _NOBODY_SPOKE
            )

        model: _Model = ShortInput(
            config["model"],
            compute_type=_COMPUTE_TYPE,
            cpu_threads=THREADS,
            num_workers=1,
            local_files_only=True,
        )
        self._write = write

    def write(self, pcm: bytes, hint: str | None) -> str:
        """The words of 16 kHz, 16 bit, mono audio, written after the words of `hint`."""
        if pcm != self._heard:
            self._read.clear()
            self._heard = pcm
        # The engine takes samples from -1 to 1, straight from memory.
        return self._write(
            np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / np.float32(32768), hint
        )


def _reply(replies: BinaryIO, text: str) -> None:
    data = text.encode()
    replies.write(LENGTH.pack(len(data)) + data)
    replies.flush()


def _request(requests: BinaryIO, header: bytes) -> bytes:
    """The bytes whose length is `header`."""
    (length,) = LENGTH.unpack(header)
    return requests.read(length)


def _end_recording() -> None:
    # What was printed for this recording must be out before the marker.
    sys.stdout.flush()
    sys.stderr.write(f"\n{END_OF_RECORDING}\n")
    sys.stderr.flush()


def main() -> None:
    requests = sys.stdin.buffer
    # A library that prints must not write between the replies.
    replies = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)
    config: Config = json.loads(requests.readline())
    whisper = Whisper(config)
    _reply(replies, "")
    while header := requests.read(LENGTH.size):
        hint = _request(requests, header).decode()
        pcm = _request(requests, requests.read(LENGTH.size))
        text = whisper.write(pcm, hint or config["prompt"])
        _end_recording()
        _reply(replies, text)


if __name__ == "__main__":
    main()
