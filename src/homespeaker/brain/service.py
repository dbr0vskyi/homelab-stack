"""The smart agent's service: `homespeaker brain`.

It answers requests on its socket. Each message is one run, which is a task of
its own: it waits for its turn, asks the agent within a time limit and then ends
in one place, whatever happened. What the agent says without being asked, a late
result or a due reminder, goes to the outbox, from which the Telegram bot sends it.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import signal
import sqlite3
import time
from collections import defaultdict
from collections.abc import Callable, Coroutine
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from functools import partial
from pathlib import Path
from typing import Any

from langchain_core.language_models import BaseChatModel
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.types import StateSnapshot

from homespeaker import outbox, tracing
from homespeaker.agent_evaluation import PRICES
from homespeaker.brain import limits, server
from homespeaker.brain.assistant import Assistant, keep_langsmith_off, make_model, thread_id
from homespeaker.brain.client import socket_path
from homespeaker.brain.messages import Failure, Incoming, Reply, Request, Source, failed
from homespeaker.brain.recorder import RunRecorder
from homespeaker.brain.reminders import Reminder, ReminderStore
from homespeaker.clock import utc_now
from homespeaker.journal import Journal
from homespeaker.records import AskedFrom
from homespeaker.settings import Settings

FOLDER = "brain"
STAGE = "brain"

MAX_RUNS = 3  # at the same time, over all conversations (BLIM-B11)
STOP_SECONDS = 10.0  # what a stop gives the runs under way
REMINDER_CHECK_SECONDS = 5.0

COULD_NOT_FINISH = "Sorry, I could not finish that. Please try again."
COULD_NOT_ANSWER = "Sorry, I could not answer that. Please try again."
TOO_LATE = "Sorry, I could not finish that in time."
NOT_FINISHED = "Sorry, the work was not finished: I was stopped. Please ask again."
WORKING_ON_IT = "I'm looking into it. I'll send you the answer on Telegram."
VOICE_BUSY = "I'm still working on an earlier question. Please ask again in a moment."
AT_LIMIT = "A limit was reached, so this answer may be incomplete."

logger = logging.getLogger(__name__)

# Traces have threads of their own: waiting for Phoenix in the default ones
# would hold up the journal, and with it a reply (BREC-B23).
_TRACE_THREADS = ThreadPoolExecutor(max_workers=MAX_RUNS, thread_name_prefix="trace")


class NoPrice(Exception):  # noqa: N818 (its name is the kind of the failure)
    """The model has no held price, so what a run spends could not be limited."""


@dataclass(eq=False)
class _Run:
    """One message from its arrival to its end."""

    incoming: Incoming
    terminal: bool
    recorder: RunRecorder
    started_ns: int = field(default_factory=time.time_ns)
    task: asyncio.Task[Reply] | None = None
    working: bool = False  # it has its turn and the agent may be at work
    began: bool = False  # it has had its turn
    given_up: bool = False  # nobody wants its answer: no model is to be asked
    lost: bool = False  # its caller cancelled it or went away
    stopped: bool = False  # a stop of the service cut it short
    pending: bool = False  # its caller was told that the answer will follow
    settled: bool = False  # it has decided what to do about its end

    def give_up(self) -> None:
        """Stop the work.

        A text message still waiting keeps its place, to write its note in turn.
        A voice question has no note, so it stops waiting at once.
        """
        if self.given_up:
            return
        self.given_up = True
        voice = self.incoming.source is Source.VOICE
        if self.task is not None and (self.working or (voice and not self.began)):
            self.task.cancel()

    @property
    def dropped(self) -> bool:
        """Given up before it began: there is no work of it to wait for."""
        return self.given_up and not self.began


def _with_changes(sentence: str, run: _Run) -> str:
    """A sentence about an unfinished run, then each reminder it changed on its own line."""
    return "\n".join([sentence, *run.recorder.reminder_changes])


def _carry_on() -> None:
    """Undo the cancellation just caught, so that the run still ends as every run does."""
    task = asyncio.current_task()
    assert task is not None  # noqa: S101 (this code runs in a task)
    task.uncancel()


class BrainService:
    def __init__(
        self,
        assistant: Assistant,
        *,
        text_seconds: float = limits.TEXT_SECONDS,
        voice_seconds: float = limits.VOICE_SECONDS,
    ) -> None:
        self._assistant = assistant
        self._settings = assistant.settings
        self._seconds = {Source.TELEGRAM: text_seconds, Source.VOICE: voice_seconds}
        # One message at a time in a conversation: its memory is one thread of messages.
        self._turns: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._slots = asyncio.Semaphore(MAX_RUNS)
        self._voice: _Run | None = None  # the voice question whose run has not ended
        self._stopping = False
        self._journal = Journal(self._settings)
        self._runs: set[_Run] = set()
        self._background: set[asyncio.Task[None]] = set()

    async def handle(self, request: Request) -> Reply:
        """Answer one request. Cancelling it stops the work, unless `pending` was returned."""
        incoming = request.incoming
        if incoming is None:
            return Reply(text="ready")
        if self._stopping:
            raise asyncio.CancelledError
        voice = incoming.source is Source.VOICE
        if voice and self._voice is not None and not self._voice.dropped:
            return failed(VOICE_BUSY, STAGE, "busy")
        run = _Run(incoming, request.terminal, RunRecorder(self._settings))
        task = run.task = asyncio.create_task(self._carry(run))
        self._runs.add(run)
        if voice:
            self._voice = run
        task.add_done_callback(lambda _: self._ended(run))
        try:
            await asyncio.wait([task], timeout=request.wait_seconds)
            if not task.done() and not run.settled:
                # Without an owner to write to, nobody would ever get the result (BASK-B5).
                if voice and not self._settings.telegram_accounts:
                    return await self._too_late(run, task)
                run.pending = True
                return Reply(text=WORKING_ON_IT, spoken=WORKING_ON_IT, pending=True)
            reply = await asyncio.shield(task)
        except asyncio.CancelledError:  # the caller cancelled, or its connection was lost
            run.lost = True
            run.give_up()
            raise
        if run.stopped:
            # The brain records it, so the caller gets no reply that it would record too.
            raise asyncio.CancelledError
        return reply

    async def _too_late(self, run: _Run, task: asyncio.Task[Reply]) -> Reply:
        working = run.working
        run.give_up()
        # A run that never began has no calls, and may wait long for its turn.
        if working:
            await asyncio.wait([task])
        return Reply(
            text=TOO_LATE,
            spoken=TOO_LATE,
            failure=Failure(STAGE, "TimeoutError"),
            model_calls=tuple(run.recorder.model_calls),
        )

    def _ended(self, run: _Run) -> None:
        self._runs.discard(run)
        if run is self._voice:
            self._voice = None
        assert run.task is not None  # noqa: S101 (it is this task that ended)
        if not run.task.cancelled() and (error := run.task.exception()) is not None:
            logger.warning("A run ended badly: %s", type(error).__name__)

    async def _carry(self, run: _Run) -> Reply:
        """Run one message from its turn to its end. It raises for nothing that a run does."""
        incoming = run.incoming
        if incoming.source is Source.VOICE:
            try:
                await self._slots.acquire()
            except asyncio.CancelledError:  # given up while it waited for a place
                _carry_on()
                return await self._finish(run, None, "")
            try:
                answer, kind = await self._work(run)
                return await self._finish(run, answer, kind)
            finally:
                self._slots.release()
        thread = thread_id(incoming.conversation, terminal=run.terminal)
        # The conversation first: a message that waits for it holds no slot of the three.
        async with self._turns[thread], self._slots:
            before: StateSnapshot | None = None
            try:
                before = await self._assistant.memory_before(thread)
            except Exception as error:
                logger.warning("The memory cannot be read: %s", type(error).__name__)
                answer, kind = None, type(error).__name__
            else:
                answer, kind = await self._work(run)
            # Under the conversation's lock: the next message must find the note.
            if answer is None and before is not None:
                try:
                    await self._assistant.remember_unfinished(
                        thread, before, incoming, run.recorder.reminder_changes
                    )
                except Exception as error:
                    logger.warning("The memory cannot be written: %s", type(error).__name__)
        return await self._finish(run, answer, kind)

    async def _work(self, run: _Run) -> tuple[str | None, str]:
        """Ask the agent. Return the answer, or `None` and the kind of failure, if any."""
        if run.given_up:
            return None, ""
        source = run.incoming.source
        run.began = run.working = True
        try:
            if self._settings.brain_model not in PRICES:
                raise NoPrice
            deadline = asyncio.get_running_loop().time() + self._seconds[source]
            async with asyncio.timeout_at(deadline):
                answer = await self._assistant.run(
                    run.incoming, run.recorder, deadline=deadline, terminal=run.terminal
                )
        except asyncio.CancelledError:
            _carry_on()
            run.given_up = True
            return None, ""
        except limits.LimitReached:
            return None, "limit"
        except Exception as error:
            # The type only: a message could quote what was said.
            return None, type(error).__name__
        else:
            return answer, ""
        finally:
            run.working = False  # from here on nothing cancels the run

    async def _finish(self, run: _Run, answer: str | None, kind: str) -> Reply:
        """The one place where every run ends: its reply, trace, journal entry and late message."""
        reply = self._reply(run, answer, kind)
        # From here to the first `await` nothing else runs, so the caller cannot
        # be told `pending` after this has been decided.
        run.settled = True
        pending = run.pending
        journalled = pending or run.lost or run.stopped or run.terminal
        if kind:
            logger.warning("A run failed: %s", kind)
        self._keep(self._trace(run, answer, kind or "CancelledError"))
        if journalled:
            failure = reply.failure if kind else None
            source = "Telegram" if run.incoming.source is Source.TELEGRAM else "speaker"
            await asyncio.to_thread(
                self._journal.record,
                "terminal" if run.terminal else source,
                reply.model_calls,
                failed_stage=failure.stage if failure else None,
                cause=failure.kind if failure else None,
            )
        if pending:
            cut_short = run.stopped and answer is None and not kind
            notice = _with_changes(NOT_FINISHED, run) if cut_short else reply.text
            await self._send_late(run, notice)
        return reply

    def _reply(self, run: _Run, answer: str | None, kind: str) -> Reply:
        calls = tuple(run.recorder.model_calls)
        if answer is None:
            could_not_finish = kind in ("limit", "TimeoutError", "")
            text = _with_changes(COULD_NOT_FINISH if could_not_finish else COULD_NOT_ANSWER, run)
            failure = Failure(STAGE, kind or "CancelledError")
            return Reply(text=text, spoken=text, failure=failure, model_calls=calls)
        # The code says that a limit was reached, not the model: it is added to
        # the reply alone, so the memory and the trace keep the model's words.
        at_limit = run.recorder.answered_at_limit
        note = f"\n\n{AT_LIMIT}" if at_limit else ""
        if run.incoming.source is not Source.VOICE:
            return Reply(text=answer + note, model_calls=calls)
        spoken, _, full = answer.partition("\n\n")
        text = (full.strip() or spoken) + note
        spoken = spoken.strip()
        if at_limit:
            stop = "" if spoken.endswith((".", "!", "?")) else "."
            spoken = f"{spoken}{stop} {AT_LIMIT}"
        return Reply(text=text, spoken=spoken, model_calls=calls)

    async def _send_late(self, run: _Run, text: str) -> None:
        """Send the result of a run that nobody waits for any more."""
        incoming = run.incoming
        # Nobody knows who spoke to the speaker, so its results go to the owner.
        conversation = None if incoming.source is Source.VOICE else incoming.conversation
        try:
            await asyncio.to_thread(outbox.send, self._settings, text, conversation=conversation)
        except OSError as error:
            logger.warning("A result cannot be sent: %s", type(error).__name__)

    async def _trace(self, run: _Run, answer: str | None, cause: str) -> None:
        # A question of `think` arrives as a Telegram message, so `terminal` wins.
        source = AskedFrom.TERMINAL if run.terminal else AskedFrom(run.incoming.source.value)
        failure = ""
        if answer is None:
            # A voice question given up as too late was not cancelled by anyone:
            # its caller was told of a time-out, and the trace says the same.
            too_late = run.given_up and not run.lost and not run.stopped
            kind = "TimeoutError" if too_late and cause == "CancelledError" else cause
            failure = f"{STAGE}: {kind}"
        send = partial(
            tracing.send_run_trace,
            run.incoming.text,
            self._settings,
            started_ns=run.started_ns,
            ended_ns=time.time_ns(),
            model_calls=run.recorder.all_model_calls(cause),
            tool_calls=run.recorder.all_tool_calls(),
            answer=answer,
            source=source,
            failure=failure,
            answered_at_limit=answer is not None and run.recorder.answered_at_limit,
        )
        # In a thread: sending waits for Phoenix for some seconds at worst.
        await asyncio.get_running_loop().run_in_executor(_TRACE_THREADS, send)

    async def send_due_reminders(self, now: datetime) -> None:
        for reminder in await asyncio.to_thread(self._assistant.reminders.due, now):
            await self._send_reminder(reminder)

    async def _send_reminder(self, reminder: Reminder) -> None:
        send = partial(
            outbox.send,
            self._settings,
            f"Reminder: {reminder.text}",
            conversation=reminder.conversation,
        )
        try:
            store = self._assistant.reminders
            if not await asyncio.to_thread(store.send_if_due, reminder.number, send):
                return  # cancelled since it was read
        except OSError as error:  # kept, and tried again at the next check
            logger.warning("A reminder cannot be sent yet: %s", type(error).__name__)
            return
        # In the background: the conversation may be busy for minutes. This task asks
        # for the conversation's lock before any later message does.
        self._keep(self._remember(reminder))

    async def remember_sent_reminders(self) -> None:
        """Add to memory what was sent and not yet remembered, as after a crash."""
        for reminder in await asyncio.to_thread(self._assistant.reminders.sent):
            await self._remember(reminder)

    async def _remember(self, reminder: Reminder) -> None:
        """So that "remind me again in an hour" is understood."""
        async with self._turns[thread_id(reminder.conversation)]:
            try:
                await self._assistant.remember_sent(
                    reminder.conversation, f"Reminder: {reminder.text}"
                )
            except Exception as error:  # the row stays, for the next start
                logger.warning("A reminder cannot be remembered: %s", type(error).__name__)
                return
            await asyncio.to_thread(self._assistant.reminders.delete, reminder.number)

    async def watch_reminders(self, now: Callable[[], datetime] = utc_now) -> None:
        while True:
            try:
                await self.send_due_reminders(now())
            except sqlite3.Error as error:
                logger.warning("The reminders cannot be read: %s", type(error).__name__)
            await asyncio.sleep(REMINDER_CHECK_SECONDS)

    async def close(self, grace: float = STOP_SECONDS) -> None:
        """Give the runs `grace` seconds, cut off the rest and wait for every ending."""
        self._stopping = True
        tasks = [run.task for run in self._runs if run.task is not None]
        if tasks:
            await asyncio.wait(tasks, timeout=grace)
        for run in list(self._runs):
            # One already given up is lost or answered to its caller: not the stop's to record.
            if not run.settled and not run.given_up:
                run.stopped = True
                run.give_up()
        while left := [run.task for run in self._runs if run.task is not None]:
            await asyncio.wait(left)
        while self._background:  # traces and reminders being remembered
            await asyncio.wait(self._background)

    def _keep(self, work: Coroutine[Any, Any, None]) -> None:
        task = asyncio.create_task(work)
        self._background.add(task)
        task.add_done_callback(self._forget)

    def _forget(self, task: asyncio.Task[None]) -> None:
        self._background.discard(task)
        if not task.cancelled() and (error := task.exception()) is not None:
            logger.warning("Work in the background failed: %s", type(error).__name__)


def data_folder(settings: Settings) -> Path:
    """The agent's folder, which only its user may read: it holds what people wrote."""
    folder = settings.data_dir / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    folder.chmod(0o700)
    return folder


async def run(settings: Settings, model: BaseChatModel | None = None) -> int:
    """Run the agent until SIGTERM or SIGINT, and return the exit code."""
    keep_langsmith_off()
    # At DEBUG it logs every query with its values: what was said and remembered.
    logging.getLogger("aiosqlite").setLevel(max(logging.INFO, logging.getLogger().level))
    folder = data_folder(settings)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for number in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(number, stop.set)
    async with AsyncSqliteSaver.from_conn_string(str(folder / "memory.sqlite")) as memory:
        await memory.setup()
        assistant = Assistant(
            settings,
            model or make_model(settings),
            ReminderStore(folder / "reminders.sqlite"),
            memory,
        )
        service = BrainService(assistant)
        # Before the socket opens, so that no message finds its reminder missing.
        await service.remember_sent_reminders()
        path = socket_path()
        try:
            listening = await server.serve(service.handle, path)
        except server.AlreadyRunningError:
            logger.error("The agent is already running on this computer")
            return 1
        reminders = asyncio.create_task(service.watch_reminders())
        logger.info("The agent is ready")
        try:
            await stop.wait()
        finally:
            listening.close()
            path.unlink(missing_ok=True)
            reminders.cancel()
            await service.close()
            # The callers that waited get their replies, or see the connection close.
            with contextlib.suppress(TimeoutError):
                async with asyncio.timeout(5):
                    await listening.wait_closed()
    return 0
