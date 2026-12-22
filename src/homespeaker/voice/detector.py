"""Where a question's recording starts and ends (TURN-B2 to TURN-B4).

A speech detector says, chunk by chunk, whether someone is speaking; the
`Recorder` turns that into one recording. Lengths are counted in received
samples, so that they hold whatever the network does. A second, wall-clock guard
ends a recording whose audio stops arriving.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from homespeaker.voice.audio import BYTES_PER_SECOND, RATE

END_PAUSE_SECONDS = 1.0
NO_SPEECH_SECONDS = 5.0
MAX_SPEECH_SECONDS = 15.0
# The wall-clock guards, for a device that stops sending: for the first speech, and
# for the whole recording. Longer than the limits above, which count the audio, as
# the audio starts to arrive a little after the wait does.
SPEECH_GUARD_SECONDS = 6.0
TOTAL_GUARD_SECONDS = 22.0
# How much audio from before the speech the recording keeps.
LEAD_SECONDS = 1.0
# The detector is asked about this much audio at a time: 32 ms.
_CHUNK_BYTES = 1024
# Pipecat's analyser smooths the volume it measures, so it reports speech this
# much later than its start time alone says.
_VOLUME_RISE_SECONDS = 0.2
# It measures volume over a window that is empty at first: this much silence
# fills it, so that the first question is heard no later than the others.
_FILL_BYTES = 16 * _CHUNK_BYTES


class Hearing(StrEnum):
    """What the detector makes of the audio so far."""

    QUIET = "quiet"  # no speech: none yet, or it has been over for the end pause
    SPEECH = "speech"
    PAUSE = "pause"  # speech, then silence that is shorter than the end pause


class SpeechDetector(Protocol):
    """What the recorder needs of a speech detector."""

    @property
    def start_delay(self) -> float:
        """Seconds of speech it needs before it reports speech."""
        ...

    async def hear(self, chunk: bytes) -> Hearing: ...

    def reset(self) -> None:
        """Forget the speech of the last recording."""
        ...


class SileroDetector:
    """Pipecat's Silero detector, which ends speech after the end pause.

    Call `pipecat`'s loguru lines into `logging` (`logs.forward_loguru`) before
    making one, as Pipecat logs while it is imported.
    """

    def __init__(self) -> None:
        from pipecat.audio.vad.silero import SileroVADAnalyzer
        from pipecat.audio.vad.vad_analyzer import VADParams, VADState

        self._params = VADParams(stop_secs=END_PAUSE_SECONDS)
        self._analyzer = SileroVADAnalyzer(sample_rate=RATE, params=self._params)
        self._analyzer.set_sample_rate(RATE)
        self._filled = False
        self._heard = {
            VADState.QUIET: Hearing.QUIET,
            VADState.STARTING: Hearing.QUIET,
            VADState.SPEAKING: Hearing.SPEECH,
            VADState.STOPPING: Hearing.PAUSE,
        }

    @property
    def start_delay(self) -> float:
        return self._params.start_secs + _VOLUME_RISE_SECONDS

    async def hear(self, chunk: bytes) -> Hearing:
        if not self._filled:
            self._filled = True
            await self._analyzer.analyze_audio(bytes(_FILL_BYTES))
        return self._heard[await self._analyzer.analyze_audio(chunk)]

    def reset(self) -> None:
        # Setting the parameters again is how the analyser's state is cleared.
        self._analyzer.set_params(self._params)


@dataclass(frozen=True)
class Recording:
    """One question's audio, empty when no speech came."""

    audio: bytes
    # Seconds of silence at the end of the speech: the 20 s until the apology
    # count from the end of the speech, not of the recording (TURN-B12).
    trailing_silence: float = 0.0


def _bytes_of(seconds: float) -> int:
    return round(seconds * RATE) * 2


class Recorder:
    """Takes one question out of the audio that arrives in a queue."""

    def __init__(
        self,
        detector: SpeechDetector,
        *,
        speech_wait: float = SPEECH_GUARD_SECONDS,
        total_wait: float = TOTAL_GUARD_SECONDS,
    ) -> None:
        self._detector = detector
        self._speech_wait = speech_wait
        self._total_wait = total_wait

    async def record(self, chunks: asyncio.Queue[bytes | None]) -> Recording:
        """Read `chunks` until the question has ended. `None` means no audio follows."""
        self._detector.reset()
        lead_bytes = _bytes_of(LEAD_SECONDS + self._detector.start_delay)
        # A speech that begins at the last moment is reported a little later.
        no_speech_bytes = _bytes_of(NO_SPEECH_SECONDS + self._detector.start_delay)

        audio = bytearray()  # before speech, only its last `lead_bytes`
        waiting = bytearray()  # not yet given to the detector
        received = 0
        end_at: int | None = None  # the longest the recording may be, once speech began
        pause_bytes = 0
        started = last_arrival = time.monotonic()

        # A speech that begins at the last moment is reported a little later.
        speech_wait = self._speech_wait + self._detector.start_delay

        while True:
            wait = self._total_wait if end_at is not None else speech_wait
            try:
                async with asyncio.timeout(started + wait - time.monotonic()):
                    chunk = await chunks.get()
            except TimeoutError:
                # The time waited for more audio is silence too.
                silent = time.monotonic() - last_arrival
                break
            if chunk is None:
                silent = 0.0
                break
            last_arrival = time.monotonic()
            waiting += chunk

            while len(waiting) >= _CHUNK_BYTES:
                piece = bytes(waiting[:_CHUNK_BYTES])
                del waiting[:_CHUNK_BYTES]
                received += len(piece)
                audio += piece
                heard = await self._detector.hear(piece)
                pause_bytes = pause_bytes + len(piece) if heard is Hearing.PAUSE else 0

                if end_at is None:
                    if heard is Hearing.SPEECH:
                        # The speech began `start_delay` before this moment.
                        began = len(audio) - _bytes_of(self._detector.start_delay)
                        end_at = max(began, 0) + _bytes_of(MAX_SPEECH_SECONDS)
                    elif received >= no_speech_bytes:
                        return Recording(b"")
                    else:
                        del audio[:-lead_bytes]
                elif heard is Hearing.QUIET:
                    # The end pause has passed.
                    silence = END_PAUSE_SECONDS
                    return Recording(bytes(audio[:end_at]), silence)
                elif len(audio) >= end_at:
                    return Recording(bytes(audio[:end_at]), pause_bytes / BYTES_PER_SECOND)

        if end_at is None:
            return Recording(b"")
        return Recording(bytes(audio[:end_at]), pause_bytes / BYTES_PER_SECOND + silent)
