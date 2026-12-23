"""The one form of audio inside the program: 16 kHz, 16 bit, mono (TURN-B10).

Everything here works on bytes in memory; no audio is written to a file.
"""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

# Pipecat's own resampler, a small package of its own. Importing it, unlike
# `pipecat`, logs nothing.
from pipecat_resampler import Resampler

RATE = 16_000
SAMPLE_WIDTH = 2  # bytes: 16 bit
BYTES_PER_SECOND = RATE * SAMPLE_WIDTH


class AudioFileError(Exception):
    """A file that cannot be read as audio. The message is one line."""


def resample(pcm: bytes, rate: int) -> bytes:
    """16-bit mono audio of `rate` samples a second, brought to 16 kHz."""
    return pcm if rate == RATE else Resampler(rate, RATE).resample(pcm)


def rms(pcm: bytes) -> float:
    """The level of 16-bit audio: the root mean square of its samples, 0 for none."""
    if not pcm:
        return 0.0
    # As floats, since the square of a 16-bit sample does not fit in 16 bits.
    samples = np.frombuffer(pcm, dtype=np.int16).astype(np.float64)
    return float(np.sqrt(np.mean(np.square(samples))))


def read_wav(path: Path) -> bytes:
    """The audio of a 16-bit PCM WAV file, mono or stereo at any rate, as 16 kHz mono."""
    try:
        with path.open("rb") as handle, wave.open(handle) as source:
            channels = source.getnchannels()
            width = source.getsampwidth()
            rate = source.getframerate()
            frames = source.readframes(source.getnframes())
    except OSError as error:
        msg = f"cannot read {path}: {error.strerror or type(error).__name__}"
        raise AudioFileError(msg) from error
    except (wave.Error, EOFError) as error:
        msg = f"{path} is not a PCM WAV file"
        raise AudioFileError(msg) from error
    if width != SAMPLE_WIDTH or channels not in (1, 2) or rate <= 0:
        msg = f"{path} is not 16-bit mono or stereo audio"
        raise AudioFileError(msg)

    # A file cut off in the middle of a frame loses that frame.
    whole = len(frames) - len(frames) % (width * channels)
    samples = np.frombuffer(frames[:whole], dtype=np.int16)
    if channels == 2:
        samples = samples.reshape(-1, 2).mean(axis=1).astype(np.int16)
    return resample(samples.tobytes(), rate)
