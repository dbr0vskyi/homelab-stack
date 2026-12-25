"""Hold each conversation until it ends, and read it (conversation-reading.spec.md).

A conversation is held in memory only, so a restart ends it unread (READ-B25). A
reading runs in a task of its own and holds up no question (READ-B21).
"""

from __future__ import annotations

import asyncio
import logging
import math
import threading
import time
from collections.abc import Callable, Hashable, Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import datetime

import anthropic

from homespeaker.clock import utc_now
from homespeaker.journal import Journal
from homespeaker.marked.answers import Details, Finding
from homespeaker.reading import call
from homespeaker.records import ModelCall
from homespeaker.settings import Settings
from homespeaker.unanswered.cases import WayIn

# How often a started `Readings` looks for conversations that have ended.
TICK_SECONDS = 1.0
# A longer conversation is read from its latest exchanges only (READ-B11).
MAX_EXCHANGES = 20

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ReadExchange:
    """One answered question, as it is held for the reading of its conversation."""

    # `repr=False`: what people said must not end up in a log (READ-B26).
    question: str = field(repr=False)
    answer: str = field(repr=False)
    spoken: bool
    interrupted: bool
    asked_at: datetime
    # What `keep` needs to write a finding: the speaker's answer is not kept yet, so
    # it brings its details; the chat's is kept already, so it brings its id.
    details: Details | None
    kept_id: str | None


@dataclass
class _Conversation:
    # The answered questions and the remarks that ended a talk, in the order they joined.
    exchanges: list[ReadExchange | call.Remark] = field(default_factory=list)
    # When an exchange last joined, or a turn or message last came.
    quiet_since: float = -math.inf
    # Whether an exchange joined during the turn before the latest `heard`, and
    # whether one has joined since that `heard` (a remark follows only the first).
    previous_added: bool = False
    added: bool = False


class Readings:
    """The conversations of one program and their readings. Use it from one event loop.

    A key names one conversation: the speaker, or one chat. `keep` writes a finding;
    it may block, so it runs in a thread.
    """

    def __init__(
        self,
        settings: Settings,
        client: anthropic.Anthropic,
        journal: Journal,
        way_in: WayIn,
        quiet_seconds: float,
        keep: Callable[[ReadExchange, Finding], None],
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._settings = settings
        self._client = client
        self._journal = journal
        self._way_in = way_in
        self._quiet_seconds = quiet_seconds
        self._keep = keep
        self._clock = clock
        self._conversations: dict[Hashable, _Conversation] = {}
        # One reading at a time, apart from the checks of answers.
        self._lock = asyncio.Lock()
        self._ticker: asyncio.Task[None] | None = None
        # All the readings still running, and those that have no reply yet.
        self._readings: set[asyncio.Task[None]] = set()
        self._waiting: set[asyncio.Task[None]] = set()
        self._closed = False

    def heard(self, key: Hashable) -> None:
        """Note a turn or message: the quiet time of its conversation starts anew.

        It does so whether or not it adds an exchange (READ-B5, READ-B6). One that
        comes after the quiet time ends the conversation first (READ-B7).
        """
        self.check()
        conversation = self._conversations.get(key)
        if conversation is not None:
            conversation.quiet_since = self._clock()
            conversation.previous_added, conversation.added = conversation.added, False

    def join(self, key: Hashable, exchange: ReadExchange) -> None:
        """Add an answered question to its conversation, or begin one with it (READ-B7)."""
        self.check()
        if not self._holding():
            return
        conversation = self._conversations.setdefault(key, _Conversation())
        conversation.exchanges.append(exchange)
        conversation.quiet_since = self._clock()
        conversation.added = True

    def say(self, key: Hashable, words: str, asked_at: datetime) -> None:
        """Add the words that ended a talk, after a turn that added an exchange (READ-B32).

        Nothing is added when the conversation is not held or the turn before added no
        exchange. A remark restarts the quiet time and never counts as an added exchange.
        """
        self.check()
        conversation = self._conversations.get(key)
        if conversation is None or not conversation.previous_added or not self._holding():
            return
        conversation.exchanges.append(call.Remark(words, asked_at))
        conversation.quiet_since = self._clock()

    def check(self) -> None:
        """End each conversation whose quiet time has passed, and read it (READ-B5, B6)."""
        now = self._clock()
        for key, conversation in list(self._conversations.items()):
            if now - conversation.quiet_since < self._quiet_seconds:
                continue
            del self._conversations[key]
            # An exchange and a remark count alike (READ-B8).
            if len(conversation.exchanges) >= 2:
                self._read_later(conversation.exchanges)

    def start(self) -> None:
        """End conversations as their time comes, until `close`."""
        self._ticker = asyncio.create_task(self._tick())

    async def close(self) -> None:
        """Drop the conversations and the readings, without waiting for a reply (READ-B22).

        A reading that is writing its findings is let finish.
        """
        self._closed = True
        self._conversations.clear()
        tasks: list[asyncio.Task[None]] = list(self._readings)
        if self._ticker is not None:
            self._ticker.cancel()
            tasks.append(self._ticker)
        for reading in self._waiting:
            reading.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    def _holding(self) -> bool:
        return self._settings.case_days > 0 and not self._closed  # READ-B28

    async def _tick(self) -> None:
        while True:
            await asyncio.sleep(TICK_SECONDS)
            self.check()

    def _read_later(self, exchanges: Sequence[ReadExchange | call.Remark]) -> None:
        # A slow question's answer may have joined after the next one's (READ-B10).
        latest = sorted(exchanges, key=lambda one: one.asked_at)[-MAX_EXCHANGES:]
        reading = asyncio.create_task(self._read(latest))
        for tasks in (self._readings, self._waiting):
            tasks.add(reading)
            reading.add_done_callback(tasks.discard)

    async def _read(self, exchanges: Sequence[ReadExchange | call.Remark]) -> None:
        reading = asyncio.current_task()
        assert reading is not None  # noqa: S101 - for mypy: this always runs in a task
        try:
            async with self._lock:
                findings = await self._ask(exchanges)
                # From here on `close` lets the reading write what it found.
                self._waiting.discard(reading)
                for number, finding in findings.items():
                    answered = exchanges[number - 1]
                    # A finding never names a remark (READ-B34); this is for mypy.
                    if isinstance(answered, ReadExchange):
                        await asyncio.to_thread(self._keep, answered, finding)
        except Exception as error:
            # The type only: the message may quote the conversation (READ-B24).
            logger.warning("A reading failed: %s", type(error).__name__)

    async def _ask(self, exchanges: Sequence[ReadExchange | call.Remark]) -> dict[int, Finding]:
        """The findings of one call, by the number of the answer that each judges.

        The call runs in a daemon thread, not with `asyncio.to_thread`: a program
        that stops would wait for the threads of `to_thread` to end.
        """
        loop = asyncio.get_running_loop()
        reply: asyncio.Future[dict[int, Finding]] = loop.create_future()

        def deliver(findings: dict[int, Finding], error: Exception | None) -> None:
            if reply.done():  # the reading timed out or was dropped
                return
            if error is None:
                reply.set_result(findings)
            else:
                reply.set_exception(error)

        def run() -> None:
            findings: dict[int, Finding] = {}
            failure = None
            try:
                findings = self._call(exchanges)
            except Exception as error:
                failure = error
            with suppress(RuntimeError):  # the program has stopped: the loop is closed
                loop.call_soon_threadsafe(deliver, findings, failure)

        threading.Thread(target=run, daemon=True).start()
        return await asyncio.wait_for(reply, call.READING_SECONDS)

    def _call(self, exchanges: Sequence[ReadExchange | call.Remark]) -> dict[int, Finding]:
        """Make the call and journal it. It blocks, so it runs in the reading's thread."""
        started = time.time_ns()
        message = call.call(self._client, self._settings, exchanges)
        # Before the reply is parsed: one without a result has cost money too.
        self._journal.record(
            self._way_in,
            [
                ModelCall(
                    model=self._settings.llm_model,
                    input_tokens=message.usage.input_tokens,
                    output_tokens=message.usage.output_tokens,
                    started_ns=started,
                    ended_ns=time.time_ns(),
                )
            ],
            reading=True,
        )
        return call.findings_of(message, exchanges, utc_now())
