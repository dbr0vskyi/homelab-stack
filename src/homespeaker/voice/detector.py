"""Where a question's recording starts and ends (TURN-B2 to TURN-B4).

A speech detector says, chunk by chunk, whether someone is speaking; the
`Recorder` turns that into one recording. Lengths are counted in received
samples, so that they hold whatever the network does. A second, wall-clock guard
ends a recording whose audio stops arriving.

After an interruption the first sound may be a scrap, a rest of the wake word or
of what the speaker was saying. A recorder told to drop scraps leaves it out and
listens on (question-recording.spec.md).
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Protocol

from homespeaker.voice.audio import BYTES_PER_SECOND, RATE, rms

END_PAUSE_SECONDS = 1.0
# Speech that is over sooner than this after the first audio is a scrap (QREC-B2).
SCRAP_SECONDS = 0.28
NO_SPEECH_SECONDS = 5.0
MAX_SPEECH_SECONDS = 15.0
# The wall-clock guards, for a device that stops sending, are longer than the limits
# above, which count the audio, as the audio starts to arrive a little after the
# wait does: by this much for the first speech, and for the whole recording.
SPEECH_GUARD_MARGIN_SECONDS = 1.0
TOTAL_GUARD_MARGIN_SECONDS = 2.0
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

logger = logging.getLogger(__name__)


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


@dataclass
class _Progress:
    """How far a recording has got. Starting over replaces the whole of it."""

    no_speech_bytes: int  # received without speech, this ends the recording
    speech_wait: float  # the wall-clock guard until speech
    total_wait: float  # the wall-clock guard for the whole recording
    started: float
    last_arrival: float = field(init=False)
    audio: bytearray = field(default_factory=bytearray)  # before speech, only its lead
    waiting: bytearray = field(default_factory=bytearray)  # not yet given to the detector
    received: int = 0
    end_at: int | None = None  # the longest the recording may be, once speech began
    pause_bytes: int = 0
    speech_end: int = 0  # received when speech was last heard

    def __post_init__(self) -> None:
        self.last_arrival = self.started

    def is_scrap(self) -> bool:
        """Whether all the speech heard was over soon after the first audio."""
        return self.speech_end < _bytes_of(SCRAP_SECONDS)

    def drop_scrap(self) -> None:
        """Log the scrap and forget it: the wait for speech goes on (QREC-B3)."""
        # So early in a recording nothing has been cut off the front of `audio`.
        scrap = bytes(self.audio[: self.speech_end])
        logger.debug(
            "Dropped a scrap of sound that was over %.2f s after the first audio, level %.0f",
            self.speech_end / BYTES_PER_SECOND,
            rms(scrap),
        )
        del self.audio[: self.speech_end]
        self.end_at = None


class Recorder:
    """Takes one question out of the audio that arrives in a queue."""

    def __init__(
        self,
        detector: SpeechDetector,
        *,
        no_speech: float = NO_SPEECH_SECONDS,
        speech_wait: float | None = None,
        total_wait: float | None = None,
        drop_scraps: bool = False,
    ) -> None:
        self._detector = detector
        self._drop_scraps = drop_scraps
        self._no_speech = no_speech
        # `None`: the guard follows the wait for speech.
        self._speech_wait = speech_wait
        self._total_wait = total_wait
        # The new wait for speech, when the recording is to start over.
        self._start_over: float | None = None

    def start_over(self, no_speech: float) -> None:
        """Forget what has been heard and record anew, waiting `no_speech` for speech.

        The recording acts on it when the next audio arrives, which may be empty.
        """
        self._start_over = no_speech

    def _take_start_over(self) -> float | None:
        """The new wait if `start_over` has been called, which this call uses up."""
        no_speech, self._start_over = self._start_over, None
        return no_speech

    def _begin(self, no_speech: float) -> _Progress:
        """A recording that has heard nothing yet and waits `no_speech` for speech."""
        self._detector.reset()
        speech_wait = self._speech_wait
        if speech_wait is None:
            speech_wait = no_speech + SPEECH_GUARD_MARGIN_SECONDS
        total_wait = self._total_wait
        if total_wait is None:
            total_wait = no_speech + MAX_SPEECH_SECONDS + TOTAL_GUARD_MARGIN_SECONDS
        # A speech that begins at the last moment is reported a little later.
        return _Progress(
            no_speech_bytes=_bytes_of(no_speech + self._detector.start_delay),
            speech_wait=speech_wait + self._detector.start_delay,
            total_wait=total_wait,
            started=time.monotonic(),
        )

    async def record(self, chunks: asyncio.Queue[bytes | None]) -> Recording:
        """Read `chunks` until the question has ended. `None` means no audio follows."""
        # A report that came after the last recording had ended is not for this one.
        self._start_over = None
        lead_bytes = _bytes_of(LEAD_SECONDS + self._detector.start_delay)
        now = self._begin(self._no_speech)

        while True:
            wait = now.total_wait if now.end_at is not None else now.speech_wait
            try:
                async with asyncio.timeout(now.started + wait - time.monotonic()):
                    chunk = await chunks.get()
            except TimeoutError:
                chunk, timed_out = None, True
            else:
                timed_out = False
            if (no_speech := self._take_start_over()) is not None:
                # What has just arrived belongs to the new start.
                now = self._begin(no_speech)
                if timed_out:
                    continue
            if chunk is None:
                # Time waited for audio that did not come is silence too.
                silent = time.monotonic() - now.last_arrival if timed_out else 0.0
                break
            now.last_arrival = time.monotonic()
            now.waiting += chunk

            while len(now.waiting) >= _CHUNK_BYTES:
                piece = bytes(now.waiting[:_CHUNK_BYTES])
                del now.waiting[:_CHUNK_BYTES]
                now.received += len(piece)
                now.audio += piece
                heard = await self._detector.hear(piece)
                if (no_speech := self._take_start_over()) is not None:
                    # Asked for while the detector was busy: this piece is old.
                    now = self._begin(no_speech)
                    break
                now.pause_bytes = now.pause_bytes + len(piece) if heard is Hearing.PAUSE else 0
                if heard is Hearing.SPEECH:
                    now.speech_end = now.received

                if now.end_at is None:
                    if heard is Hearing.SPEECH:
                        # The speech began `start_delay` before this moment.
                        began = len(now.audio) - _bytes_of(self._detector.start_delay)
                        now.end_at = max(began, 0) + _bytes_of(MAX_SPEECH_SECONDS)
                    elif now.received >= now.no_speech_bytes:
                        return Recording(b"")
                    else:
                        del now.audio[:-lead_bytes]
                elif heard is Hearing.QUIET:
                    # The end pause has passed.
                    if self._drop_scraps and now.is_scrap():
                        now.drop_scrap()
                        continue
                    silence = END_PAUSE_SECONDS
                    return Recording(bytes(now.audio[: now.end_at]), silence)
                elif len(now.audio) >= now.end_at:
                    pause = now.pause_bytes / BYTES_PER_SECOND
                    return Recording(bytes(now.audio[: now.end_at]), pause)

        if now.end_at is None:
            return Recording(b"")
        if self._drop_scraps and now.is_scrap():
            now.drop_scrap()
            return Recording(b"")
        pause = now.pause_bytes / BYTES_PER_SECOND
        return Recording(bytes(now.audio[: now.end_at]), pause + silent)
