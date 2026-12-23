"""The rules of talking on without the wake word (follow-up-turn.spec.md).

Which answer is the word of silence, which words end a conversation, and when
the device is asked to listen again.
"""

from __future__ import annotations

import logging
import re

from aioesphomeapi import UserService

from homespeaker.gateway.device import DeviceClient
from homespeaker.settings import Settings

# The phrase the device starts a follow-up turn with, as `say` is one of its phrases.
FOLLOW_UP_PHRASE = "follow-up"

# The word alone, in any case, or in capitals anywhere in the answer (FUP-B8).
_ONLY_SILENT = re.compile(r"[\W_]*silent[\W_]*", re.IGNORECASE)
_SILENT_WORD = re.compile(r"\bSILENT\b")

# Words of ending, without apostrophes and hyphens, which the transcript loses too.
_ENDINGS = re.compile(
    r"(?:(?:stop|thanks|thank you|thats all|thats it|no thanks|never ?mind|goodbye|okay|ok) )+"
)
# The two spellings of a word that may stand beside the others but ends nothing by itself.
_OKAY = {"okay", "ok"}
_DROPPED = re.compile(r"['\u2019-]")
_PUNCTUATION = re.compile(r"[^\w\s]")

logger = logging.getLogger(__name__)


def is_silence(answer: str) -> bool:
    """Whether the answer is the word of silence, which is never spoken."""
    return bool(_ONLY_SILENT.fullmatch(answer) or _SILENT_WORD.search(answer))


def is_ending(transcript: str) -> bool:
    """Whether the transcript holds only words of ending (FUP-B7)."""
    words = _PUNCTUATION.sub(" ", _DROPPED.sub("", transcript.casefold())).split()
    # An "okay" alone, or repeated, says nothing about ending.
    return not set(words) <= _OKAY and bool(_ENDINGS.fullmatch("".join(f"{w} " for w in words)))


class FollowUps:
    """What is remembered from turn to turn about listening again."""

    def __init__(self, device: DeviceClient, settings: Settings) -> None:
        self._device = device
        self._settings = settings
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
        self._asked = True
        try:
            await self._device.execute_service(
                self.listen, {"pause_ms": settings.follow_up_pause_ms}
            )
        except Exception as error:
            self._asked = False
            logger.warning("Cannot ask the speaker to listen again: %s", type(error).__name__)
