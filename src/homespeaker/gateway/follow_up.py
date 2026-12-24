"""The rules of talking on without the wake word (follow-up-turn.spec.md).

Which answer is the word of silence, and when the device is asked to listen
again. The words that end a conversation are in `voice/words.py`.
"""

from __future__ import annotations

import logging
import re
import time
from collections.abc import Callable

from aioesphomeapi import UserService

from homespeaker.gateway.device import DeviceClient
from homespeaker.settings import Settings

# The phrase the device starts a follow-up turn with, as `say` is one of its phrases.
FOLLOW_UP_PHRASE = "follow-up"

# The word alone, in any case, or in capitals anywhere in the answer (FUP-B8).
_ONLY_SILENT = re.compile(r"[\W_]*silent[\W_]*", re.IGNORECASE)
_SILENT_WORD = re.compile(r"\bSILENT\b")
# How long after a request to listen the gateway still waits for the turn. A muted
# device starts none and says nothing of it.
LISTEN_SECONDS = 10.0

logger = logging.getLogger(__name__)


def is_silence(answer: str) -> bool:
    """Whether the answer is the word of silence, which is never spoken."""
    return bool(_ONLY_SILENT.fullmatch(answer) or _SILENT_WORD.search(answer))


class FollowUps:
    """What is remembered from turn to turn about listening again."""

    def __init__(
        self,
        device: DeviceClient,
        settings: Settings,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._device = device
        self._settings = settings
        self._clock = clock
        self._asked_at = 0.0  # when `_asked` was last set
        # The device's `listen` action, `None` when it has none.
        self.listen: UserService | None = None
        self._answered = 0  # follow-up turns answered since the last wake word
        self._asked = False  # a follow-up turn is expected

    def wake_word(self) -> None:
        """A turn of the wake word: the count of follow-up turns starts anew."""
        self._answered = 0

    def take_asked(self) -> bool:
        """Whether a follow-up turn was asked for. From now on none is."""
        asked, self._asked = self._asked, False
        return asked

    @property
    def listening(self) -> bool:
        """Whether a follow-up turn that was asked for may still start."""
        return self._asked and self._clock() - self._asked_at < LISTEN_SECONDS

    async def ask(self, *, follow_up: bool) -> None:
        """After a whole answer, ask the device to listen again if the rules let it."""
        if follow_up:
            self._answered += 1
        settings = self._settings
        if (
            self.listen is None
            or settings.follow_up_seconds == 0
            or self._answered >= settings.follow_up_turns
        ):
            return
        # Before the call: the device may start its turn while it is still under way.
        self._asked, self._asked_at = True, self._clock()
        try:
            await self._device.execute_service(
                self.listen, {"pause_ms": settings.follow_up_pause_ms}
            )
        except Exception as error:
            self._asked = False
            logger.warning("Cannot ask the speaker to listen again: %s", type(error).__name__)
