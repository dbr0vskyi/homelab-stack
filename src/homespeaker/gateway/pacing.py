"""Send audio no faster than the device can take it (TURN-B11).

The device holds 16 KiB of answer audio and drops what does not fit. The sender
keeps count of what has not been played yet and stays within half of that, so
that audio that is delayed on the network and arrives late in a bunch still fits.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable

from homespeaker.voice.audio import BYTES_PER_SECOND

CHUNK_BYTES = 1024
MAX_UNPLAYED_BYTES = 8192


class Pacer:
    """Paces the audio of one turn, from one piece to the next."""

    def __init__(
        self,
        send: Callable[[bytes], None],
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._send = send
        self._clock = clock
        self._sleep = sleep
        # The moment the device will have played everything sent so far.
        self._played_at = 0.0

    async def send(self, audio: bytes, *, allowed: Callable[[], bool] = lambda: True) -> None:
        """Send `audio` in chunks. Stops as soon as `allowed` says no."""
        for start in range(0, len(audio), CHUNK_BYTES):
            chunk = audio[start : start + CHUNK_BYTES]
            while allowed():
                unplayed = max(self._played_at - self._clock(), 0.0) * BYTES_PER_SECOND
                excess = unplayed + len(chunk) - MAX_UNPLAYED_BYTES
                if excess < 0.5:  # less than half a byte is rounding
                    break
                await self._sleep(excess / BYTES_PER_SECOND)
            # Asked again with no wait before sending: the turn may have ended.
            if not allowed():
                return
            self._send(chunk)
            now = self._clock()
            self._played_at = max(self._played_at, now) + len(chunk) / BYTES_PER_SECOND
