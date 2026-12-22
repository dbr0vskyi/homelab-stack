"""The smart agent's service: `homespeaker brain`.

It answers requests on its socket, one at a time for each conversation, with a
time limit for each. What the agent says without being asked, a late result or
a due reminder, goes to the outbox, from which the Telegram bot sends it.
"""

from __future__ import annotations

import asyncio
import logging
import signal
import sqlite3
from collections import defaultdict
from collections.abc import Callable, Coroutine
from datetime import datetime
from pathlib import Path
from typing import Any

from langchain_core.language_models import BaseChatModel
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from homespeaker import outbox, tracing
from homespeaker.brain import server
from homespeaker.brain.assistant import Assistant, keep_langsmith_off, make_model
from homespeaker.brain.client import socket_path
from homespeaker.brain.messages import Failure, Incoming, Reply, Request, Source, failed
from homespeaker.brain.recorder import RunRecorder
from homespeaker.brain.reminders import Reminder, ReminderStore
from homespeaker.clock import utc_now
from homespeaker.journal import Journal
from homespeaker.records import FailedModelCall, FailedTurn, TurnResult
from homespeaker.settings import Settings

FOLDER = "brain"
STAGE = "brain"

TEXT_SECONDS = 300.0
VOICE_SECONDS = 120.0
MAX_RUNS = 3  # at the same time, over all conversations
REMINDER_CHECK_SECONDS = 5.0

COULD_NOT_FINISH = "Sorry, I could not finish that. Please try again."
TOO_LATE = "Sorry, I could not finish that in time."
WORKING_ON_IT = "I'm looking into it. I'll send you the answer on Telegram."
VOICE_BUSY = "I'm still working on an earlier question. Please ask again in a moment."

logger = logging.getLogger(__name__)


class BrainService:
    def __init__(
        self,
        assistant: Assistant,
        *,
        text_seconds: float = TEXT_SECONDS,
        voice_seconds: float = VOICE_SECONDS,
    ) -> None:
        self._assistant = assistant
        self._settings = assistant.settings
        self._seconds = {Source.TELEGRAM: text_seconds, Source.VOICE: voice_seconds}
        # One message at a time in a conversation: its memory is one thread of messages.
        self._turns: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._runs = asyncio.Semaphore(MAX_RUNS)
        self._voice_running = False
        self._journal = Journal(self._settings)
        self._background: set[asyncio.Task[None]] = set()

    async def handle(self, request: Request) -> Reply:
        """Answer one request. Cancelling it stops the work, unless `pending` was returned."""
        incoming = request.incoming
        if incoming is None:
            return Reply(text="ready")
        if incoming.source is Source.VOICE and self._voice_running:
            return failed(VOICE_BUSY, STAGE, "busy")
        run = asyncio.create_task(self._run(incoming))
        if incoming.source is Source.VOICE:
            self._voice_running = True
            run.add_done_callback(self._voice_ended)
        try:
            await asyncio.wait([run], timeout=request.wait_seconds)
        except asyncio.CancelledError:
            run.cancel()
            raise
        if run.done():
            return run.result()
        # Without an owner to write to, nobody would ever get the result (BRAIN-B6).
        if incoming.source is Source.VOICE and not self._settings.telegram_accounts:
            run.cancel()
            return failed(TOO_LATE, STAGE, "too late")
        self._keep(self._send_late(incoming, run))
        return Reply(text=WORKING_ON_IT, spoken=WORKING_ON_IT, pending=True)

    async def _run(self, incoming: Incoming) -> Reply:
        """Run the agent and never raise, except when cancelled."""
        voice = incoming.source is Source.VOICE
        recorder = RunRecorder(self._settings)
        answer: str | None = None
        kind = ""
        try:
            async with self._turns[incoming.conversation], self._runs:
                async with asyncio.timeout(self._seconds[incoming.source]):
                    answer = await self._assistant.run(incoming, recorder)
        except TimeoutError:
            kind = "TimeoutError"
        except Exception as error:
            # The type only: a message could quote what was said.
            kind = type(error).__name__
        calls = tuple(recorder.model_calls)
        self._keep(self._trace(incoming, recorder, answer, kind))
        if answer is None:
            logger.warning("A run failed: %s", kind)
            text = TOO_LATE if kind == "TimeoutError" else COULD_NOT_FINISH
            return Reply(
                text=text, spoken=text, failure=Failure(STAGE, kind), model_calls=calls
            )
        if not voice:
            return Reply(text=answer, model_calls=calls)
        spoken, _, full = answer.partition("\n\n")
        return Reply(text=full.strip() or spoken, spoken=spoken.strip(), model_calls=calls)

    def _voice_ended(self, _run: asyncio.Task[Reply]) -> None:
        self._voice_running = False

    async def _send_late(self, incoming: Incoming, run: asyncio.Task[Reply]) -> None:
        """Send the result of a run that nobody waits for any more."""
        # Nobody knows who spoke to the speaker, so its results go to the owner.
        conversation = None if incoming.source is Source.VOICE else incoming.conversation
        asked = f"You asked: {incoming.text}\n\n"
        try:
            reply = await run
        except asyncio.CancelledError:  # the service stops: an answer was promised
            outbox.send(self._settings, asked + COULD_NOT_FINISH, conversation=conversation)
            raise
        failure = reply.failure
        await asyncio.to_thread(
            self._journal.record,
            "agent",
            reply.model_calls,
            failed_stage=failure.stage if failure else None,
            cause=failure.kind if failure else None,
        )
        await asyncio.to_thread(
            outbox.send, self._settings, asked + reply.text, conversation=conversation
        )

    async def _trace(
        self, incoming: Incoming, recorder: RunRecorder, answer: str | None, kind: str
    ) -> None:
        # A trace is built from its model calls, so a run without any has none.
        if not recorder.model_calls and recorder.failed_call is None:
            return
        tools, calls = tuple(recorder.tool_calls), tuple(recorder.model_calls)
        turn: TurnResult | FailedTurn
        if answer is not None:
            seconds = (calls[-1].ended_ns - calls[0].started_ns) / 1e9
            turn = TurnResult(answer, tools, calls, seconds)
        else:
            last = calls[-1].ended_ns if calls else 0
            stopped = FailedModelCall(self._settings.brain_model, kind, last, last)
            turn = FailedTurn(recorder.failed_call or stopped, tools, calls)
        # In a thread: sending waits for Langfuse for some seconds at worst.
        await asyncio.to_thread(tracing.send_trace, incoming.text, turn, self._settings)

    async def send_due_reminders(self, now: datetime) -> None:
        for reminder in await asyncio.to_thread(self._assistant.reminders.due, now):
            await self._send_reminder(reminder)

    async def _send_reminder(self, reminder: Reminder) -> None:
        text = f"Reminder: {reminder.text}"
        conversation = reminder.conversation
        try:
            await asyncio.to_thread(outbox.send, self._settings, text, conversation=conversation)
        except OSError as error:  # kept, and tried again at the next check
            logger.warning("A reminder cannot be sent yet: %s", type(error).__name__)
            return
        # Removed only now: a crash in between repeats a reminder but never loses one.
        await asyncio.to_thread(self._assistant.reminders.remove, conversation, reminder.number)
        # So that "remind me again in an hour" is understood.
        self._keep(self._remember(conversation, text))

    async def _remember(self, conversation: str, text: str) -> None:
        async with self._turns[conversation]:
            await self._assistant.remember_sent(conversation, text)

    async def watch_reminders(self, now: Callable[[], datetime] = utc_now) -> None:
        while True:
            try:
                await self.send_due_reminders(now())
            except sqlite3.Error as error:
                logger.warning("The reminders cannot be read: %s", type(error).__name__)
            await asyncio.sleep(REMINDER_CHECK_SECONDS)

    async def close(self) -> None:
        """Give what runs in the background a moment, then stop it."""
        if self._background:
            _done, left = await asyncio.wait(self._background, timeout=10)
            for task in left:
                task.cancel()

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
    return 0
