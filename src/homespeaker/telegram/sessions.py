"""The session name of each chat's conversation (agent-traces.spec.md, TRACE-B20).

A conversation's traces carry one random name, by which Phoenix groups them. The
names are held in memory only, so a restart begins new ones. Nothing here is
logged (TRACE-B13).
"""

from __future__ import annotations

import time
from collections.abc import Callable

from homespeaker import tracing


class ChatSessions:
    """Each chat's session name and when its quiet time began.

    A conversation ends once its chat has been quiet for `quiet_seconds`.
    """

    def __init__(self, quiet_seconds: float, clock: Callable[[], float] = time.monotonic) -> None:
        self._quiet_seconds = quiet_seconds
        self._clock = clock
        self._chats: dict[str, tuple[str, float]] = {}  # by chat: name, start of the quiet time

    def message(self, chat: str) -> str:
        """The session of a question: that of the running conversation, or a new one."""
        name = self._running(chat) or tracing.new_session_name()
        self._chats[chat] = (name, self._clock())
        return name

    def heard(self, chat: str) -> None:
        """A message that asks nothing: it keeps a running conversation going, and begins none."""
        if name := self._running(chat):
            self._chats[chat] = (name, self._clock())

    def joined(self, chat: str) -> None:
        """An answered question joined its conversation, as a late one may after the quiet time."""
        if chat in self._chats:
            name, _ = self._chats[chat]
            self._chats[chat] = (name, self._clock())

    def _running(self, chat: str) -> str | None:
        """The name of the chat's conversation, unless it has ended."""
        name, since = self._chats.get(chat, (None, 0.0))
        return name if self._clock() - since < self._quiet_seconds else None
