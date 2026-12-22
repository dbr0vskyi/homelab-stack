"""The short memory of a conversation (`conversation-memory.spec.md`).

A conversation is held in memory only. Nothing here writes a file or logs, so that
what was said does not leave the program this way.
"""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field

MAX_EXCHANGES = 4


@dataclass(frozen=True)
class Exchange:
    """One question and the answer that was given to it."""

    # `repr=False` keeps the words out of the printed form.
    question: str = field(repr=False)
    answer: str = field(repr=False)


class Conversation:
    """The latest exchanges of one conversation, forgotten after a quiet time."""

    def __init__(
        self, quiet_seconds: float, *, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._quiet_seconds = quiet_seconds
        self._clock = clock
        # A full deque drops its oldest item when another one is appended.
        self._exchanges: deque[Exchange] = deque(maxlen=MAX_EXCHANGES)
        self._last_add = 0.0

    def add(self, exchange: Exchange) -> None:
        """Remember an exchange and start the quiet time anew."""
        self._forget_after_quiet_time()
        self._exchanges.append(exchange)
        self._last_add = self._clock()

    def exchanges(self) -> tuple[Exchange, ...]:
        """Give a copy of the remembered exchanges, the oldest first."""
        self._forget_after_quiet_time()
        return tuple(self._exchanges)

    def clear(self) -> None:
        """Forget every exchange at once."""
        self._exchanges.clear()

    def _forget_after_quiet_time(self) -> None:
        if self._clock() - self._last_add > self._quiet_seconds:
            self._exchanges.clear()
