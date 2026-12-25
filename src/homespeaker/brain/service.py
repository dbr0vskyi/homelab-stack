"""The smart agent's service: `homespeaker brain`.

It answers requests on its socket. Each message is one run, which is an asyncio
task of its own: it waits for its turn, asks the agent within a time limit and
then ends in one place, whatever happened. A background task that a message
starts is a run too, with places of its own. What the agent says without being
asked, a late result, the end of a background task or a due reminder, goes to the
outbox, from which the Telegram bot sends it.
"""

from __future__ import annotations

import asyncio
import contextlib
import contextvars
import logging
import math
import signal
import sqlite3
import time
from collections import defaultdict
from collections.abc import Callable, Coroutine, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Any

import anthropic
from langchain_core.language_models import BaseChatModel
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.types import StateSnapshot

from homespeaker import agent, outbox, tracing
from homespeaker.agent_evaluation import PRICES
from homespeaker.brain import client as brain_client
from homespeaker.brain import limits, server, web_addresses
from homespeaker.brain.assistant import (
    QUOTING_LIBRARIES,
    Assistant,
    keep_langsmith_off,
    make_model,
    thread_id,
)
from homespeaker.brain.client import socket_path
from homespeaker.brain.messages import (
    NOT_REACHED,
    TASK_LEAD,
    Failure,
    Incoming,
    Reply,
    Request,
    Source,
    failed,
    voice_parts,
    with_limit_note,
)
from homespeaker.brain.recorder import RunRecorder
from homespeaker.brain.reminders import Reminder, ReminderStore
from homespeaker.brain.reply_parts import (
    earlier_given,
    earlier_was_cut,
    previous_exchange,
    sent_calls,
    with_basis,
)
from homespeaker.brain.tasks import (
    REMEMBERED_CHARS,
    REQUEST_CHARS,
    ChatTasks,
    TaskNote,
    TaskStore,
)
from homespeaker.clock import utc_now
from homespeaker.conversation import Exchange
from homespeaker.feedback import recorder as feedback_recorder
from homespeaker.journal import Journal
from homespeaker.judging import brain as brain_judging
from homespeaker.judging import waiting
from homespeaker.logs import contents_hidden
from homespeaker.marked.answers import Details, details_of
from homespeaker.records import AskedFrom, ModelCall, ToolCall
from homespeaker.settings import Settings
from homespeaker.unanswered import Notes, WayIn, note_late_result
from homespeaker.unanswered.store import new_case_id

FOLDER = "brain"
STAGE = "brain"

MAX_TEXT_RUNS = 3  # text messages at the same time, over all conversations (BLIM-B11)
MAX_VOICE_RUNS = 2  # voice questions at the same time, in places of their own (BRAIN-B23)
STOP_SECONDS = 10.0  # what a stop gives the runs under way
REMINDER_CHECK_SECONDS = 5.0
TASK_CHECK_SECONDS = 5.0  # between two tries of what is left of an ended task

COULD_NOT_FINISH = "Sorry, I could not finish that. Please try again."
COULD_NOT_ANSWER = "Sorry, I could not answer that. Please try again."
TOO_LATE = "Sorry, I could not finish that in time."
NOT_FINISHED = web_addresses.NOT_FINISHED
WORKING_ON_IT = "I'm looking into it. I'll send you the answer on Telegram."
VOICE_BUSY = "I'm still working on an earlier question. Please ask again in a moment."
TASK_FAILED = web_addresses.TASK_FAILED
CUT_FOR_MEMORY = "\n[This was too long to keep whole.]"

logger = logging.getLogger(__name__)

# Traces have threads of their own: waiting for Phoenix in the default ones
# would hold up the journal, and with it a reply (BREC-B23). One for each run
# that can be at work at the same time.
_TRACE_THREADS = ThreadPoolExecutor(
    max_workers=MAX_TEXT_RUNS + MAX_VOICE_RUNS + limits.TASKS_AT_ONCE, thread_name_prefix="trace"
)


class NoPrice(Exception):  # noqa: N818 (its name is the kind of the failure)
    """The model has no held price, so what a run spends could not be limited."""


@dataclass(eq=False)
class _Run:
    """One message from its arrival to its end, or one background task."""

    incoming: Incoming  # of a background task: its task text, under its chat
    terminal: bool
    recorder: RunRecorder
    number: int | None = None  # of a background task; a message has none
    earlier: Exchange | None = None  # of a text message: what its chat's memory ended with
    earlier_cut: bool = False  # of a text message: its chat's memory held more than that
    earlier_given: int = 0  # of a text message: the exchanges its chat's memory held
    # The place in a trace drawn for the run, where its caller named none, and the
    # id of the trace that holds it. Both are none where nothing is traced.
    context: tracing.TraceContext | None = None
    trace_id: str | None = None
    # What a background task took over from its chat. Closed where nothing was
    # read, and `repr=False`: the person's hosts must not end up in a log.
    web: web_addresses.WebText = field(default_factory=web_addresses.WebText, repr=False)
    begun: datetime | None = None  # of a background task: when its turn came
    started_ns: int = field(default_factory=time.time_ns)
    task: asyncio.Task[Any] | None = None  # the asyncio task that carries the run
    working: bool = False  # it has its turn and the agent may be at work
    began: bool = False  # it has had its turn
    given_up: bool = False  # nobody wants its answer: no model is to be asked
    lost: bool = False  # its caller cancelled it or went away
    left_to_caller: bool = False  # its client gave up, so the caller journals it
    stopped: bool = False  # a stop of the service cut it short
    cancelled: bool = False  # a background task that its chat cancelled
    pending: bool = False  # its caller was told that the answer will follow
    settled: bool = False  # it has decided what to do about its end

    def give_up(self) -> None:
        """Stop the work.

        A run at work is cancelled, and so is a background task that has not
        begun. A text message still waiting keeps its place, to write its note in
        turn, and a run not yet at work asks no model.
        """
        if self.given_up:
            return
        self.given_up = True
        waiting_task = self.number is not None and not self.began
        if self.task is not None and (self.working or waiting_task):
            self.task.cancel()

    @property
    def dropped(self) -> bool:
        """Given up before it began: there is no work of it to wait for."""
        return self.given_up and not self.began

    @property
    def traced(self) -> str:
        """The question of the run's trace, which tells a task from the message (BREC-B11)."""
        text = self.incoming.text
        return text if self.number is None else f"Background task: {text}"


@dataclass(eq=False)
class _Ending:
    """What is still to be done for a background task whose run is over.

    It is held in memory until all of it is done. The store keeps a copy for a
    restart, where the store takes one.
    """

    number: int
    conversation: str
    message: str | None  # none for a cancelled task, which sends nothing
    failed: str | None  # the kind of failure, where it ended with one
    calls: list[ModelCall]
    request: str
    answered: bool = False  # the message holds the task's answer, which can be marked
    begun: datetime | None = None  # when its turn came, by which its journal entry is found
    trace_id: str | None = None  # of the trace of its run
    kept: bool = False  # the store has the end
    journalled: bool = False  # the entry is written, or none is due
    sent: bool = False  # the message is in the outbox
    remembered: bool = False  # and in the chat's memory
    note: TaskNote | None = None  # what is to be noted about it, until that has begun
    # Kept in memory alone: after a restart they are not known (CASE-B35).
    tools: tuple[ToolCall, ...] | None = None
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)  # one try at a time
    warned: set[str] = field(default_factory=set)  # the steps that have said they failed

    @property
    def memory_id(self) -> str:
        """The id of the message in the chat's memory, the same also after a restart.

        A start that does not know of a kept answer says that the work was not
        finished. That notice has an id of its own, so it does not replace the answer.
        """
        turn = self.begun.isoformat() if self.begun else self.request
        unfinished = self.message == _task_message(self.request, NOT_FINISHED)
        return f"task-{self.number}-{turn}" + ("-unfinished" if unfinished else "")


def _warn_once(ending: _Ending, words: str, error: Exception) -> None:
    """Say once for a task that a step failed, by the error's type only."""
    if words not in ending.warned:
        ending.warned.add(words)
        logger.warning("%s: %s", words, type(error).__name__)


def _with_changes(sentence: str, run: _Run) -> str:
    """A sentence about an unfinished run, then each thing it changed on its own line."""
    return "\n".join([sentence, *run.recorder.changes])


def _request_line(request: str) -> str:
    """A task's request as one short line, which is also the question of its case."""
    return " ".join(request.split())[:REQUEST_CHARS]


def _task_message(request: str, body: str) -> str:
    """What a chat gets about a background task: its request, then what became of it."""
    return f"{TASK_LEAD}{_request_line(request)}\n\n{body}"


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
        task_seconds: float = limits.TASK_SECONDS,
        client: anthropic.Anthropic | None = None,  # of the checks of late results
    ) -> None:
        self._assistant = assistant
        self._settings = assistant.settings
        self._seconds = {Source.TELEGRAM: text_seconds, Source.VOICE: voice_seconds}
        self._task_seconds = task_seconds
        self._store = TaskStore(data_folder(self._settings) / "tasks.sqlite")
        # It hands out its places in the order asked, which is the order started (BLIM-B33).
        self._task_places = asyncio.Semaphore(limits.TASKS_AT_ONCE)
        self._task_runs: dict[int, _Run] = {}  # by the task's number
        self._endings: dict[int, _Ending] = {}  # what is left of ended tasks, by number
        # One message at a time in a conversation: its memory is one thread of messages.
        self._turns: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._slots = asyncio.Semaphore(MAX_TEXT_RUNS)
        self._stopping = False
        self._journal = Journal(self._settings)
        client = client or agent.make_client(self._settings)
        self._notes = Notes(self._settings, client, self._journal)
        self._noting: set[int] = set()  # the tasks whose note is being worked on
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
        if voice and self._voice_runs() >= MAX_VOICE_RUNS:
            return failed(VOICE_BUSY, STAGE, "busy")
        run = _Run(incoming, request.terminal, RunRecorder(self._settings))
        self._place_in_trace(run)
        task = asyncio.create_task(self._carry(run))
        run.task = task
        self._runs.add(run)
        task.add_done_callback(lambda _: self._ended(run))
        # When the caller's client has given up for certain (BASK-B23).
        loop = asyncio.get_running_loop()
        wait = request.wait_seconds
        given_up_at = math.inf if wait is None else loop.time() + wait + brain_client.MARGIN_SECONDS
        try:
            await asyncio.wait([task], timeout=wait)
            # A client that has given up is not told `pending`. After a stall its byte
            # already waits, and cancels this handler as at any other time (BREC-B39).
            if not task.done() and not run.settled and loop.time() < given_up_at:
                # Without an owner to write to, nobody would ever get the result (BASK-B5).
                if voice and not self._settings.telegram_accounts:
                    return await self._too_late(run, task)
                run.pending = True
                return Reply(text=WORKING_ON_IT, spoken=WORKING_ON_IT, pending=True)
            return await asyncio.shield(task)
        # The caller cancelled, gave up, or its connection was lost.
        except asyncio.CancelledError as error:
            run.lost = True
            run.left_to_caller = server.CLIENT_GAVE_UP in error.args
            run.give_up()
            raise

    def _place_in_trace(self, run: _Run) -> None:
        """Choose at the start of a run which trace will hold it.

        So its answer can name the trace before the trace is sent.
        """
        if self._settings.phoenix_api_key is None:
            return
        place = tracing.read_trace_context(run.incoming.trace_context)
        if place is None:
            place = run.context = tracing.new_trace_context()
        run.trace_id = f"{place.trace_id:032x}"

    async def _too_late(self, run: _Run, task: asyncio.Task[Reply]) -> Reply:
        working = run.working
        run.give_up()
        # A run that never began has no calls, so there is nothing to wait for.
        if working:
            await asyncio.wait([task])
        reply = Reply(
            text=TOO_LATE,
            spoken=TOO_LATE,
            failure=Failure(STAGE, "TimeoutError"),
            model_calls=tuple(run.recorder.model_calls),
        )
        calls = run.recorder.all_tool_calls(time.time_ns())
        return with_basis(reply, calls, None, self._settings)

    def _voice_runs(self) -> int:
        """How many voice questions have a run that still counts."""
        return sum(run.incoming.source is Source.VOICE and not run.dropped for run in self._runs)

    def _ended(self, run: _Run) -> None:
        self._runs.discard(run)
        assert run.task is not None  # noqa: S101 (it is this task that ended)
        if not run.task.cancelled() and (error := run.task.exception()) is not None:
            logger.warning("A run ended badly: %s", type(error).__name__)

    async def _carry(self, run: _Run) -> Reply:
        """Run one message from its turn to its end. It raises for nothing that a run does."""
        incoming = run.incoming
        if incoming.source is Source.VOICE:  # it waits for no place
            answer, kind = await self._work(run)
            return await self._finish(run, answer, kind)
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
                # Before the run adds its own message to the memory.
                messages = before.values.get("messages", [])
                run.earlier = previous_exchange(messages, self._settings)
                run.earlier_cut = earlier_was_cut(messages, run.earlier)
                run.earlier_given = earlier_given(messages)
                answer, kind = await self._work(run)
            # Under the conversation's lock: the next message must find the note.
            if answer is None and before is not None:
                try:
                    await self._assistant.remember_unfinished(
                        thread, before, incoming, run.recorder.changes
                    )
                except Exception as error:
                    logger.warning("The memory cannot be written: %s", type(error).__name__)
        return await self._finish(run, answer, kind)

    async def _work(self, run: _Run) -> tuple[str | None, str]:
        """Ask the agent. Return the answer, or `None` and the kind of failure, if any."""
        if run.given_up:
            return None, ""
        source = run.incoming.source
        seconds = self._seconds[source] if run.number is None else self._task_seconds
        run.began = run.working = True
        try:
            models = (self._settings.brain_model, self._settings.researcher_model)
            if any(model not in PRICES for model in models):
                raise NoPrice
            deadline = asyncio.get_running_loop().time() + seconds
            async with asyncio.timeout_at(deadline):
                if run.number is None:
                    answer = await self._assistant.run(
                        run.incoming,
                        run.recorder,
                        deadline=deadline,
                        terminal=run.terminal,
                        tasks=self._chat_tasks(run),
                    )
                else:
                    answer = await self._assistant.run_task(
                        run.incoming.text, run.recorder, deadline=deadline, web=run.web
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
            # A write that a cancel did not stop: its line is in the reply and the note.
            if run.recorder.writes:
                await asyncio.wait(run.recorder.writes)

    def _chat_tasks(self, run: _Run) -> ChatTasks | None:
        """The background tasks as a message's model gets them: for a chat message only."""
        if run.incoming.source is not Source.TELEGRAM or run.terminal:
            return None
        return ChatTasks(
            self._store,
            run.incoming.conversation,
            now=self._assistant.now,
            begin=self._begin_task,
            halt=self._halt_task,
            changed=run.recorder.changes.append,
        )

    def _begin_task(
        self,
        number: int,
        conversation: str,
        request: str,
        text: str,
        web: web_addresses.WebText,
    ) -> None:
        """Start the run of a task that was just added to the store.

        It reads nothing from the store, so that no added task is left without a run.
        """
        incoming = Incoming(text, conversation, Source.TELEGRAM)
        recorder = RunRecorder(self._settings)
        recorder.on_call = partial(self._keep_call, number)
        run = _Run(incoming, terminal=False, recorder=recorder, number=number, web=web)
        self._place_in_trace(run)
        # An empty context: no callback or limit of the starting message reaches the task.
        run.task = asyncio.create_task(
            self._carry_task(run, number, request), context=contextvars.Context()
        )
        self._task_runs[number] = run
        run.task.add_done_callback(lambda _: self._task_ended(number))

    def _keep_call(self, number: int, call: ModelCall) -> None:
        """Keep a task's model call for a restart. The run goes on where the store fails."""
        try:
            self._store.add_call(number, call)
        except sqlite3.Error as error:
            logger.warning("A model call cannot be kept: %s", type(error).__name__)

    def _halt_task(self, number: int) -> None:
        if run := self._task_runs.get(number):
            run.cancelled = True
            run.give_up()

    def _task_ended(self, number: int) -> None:
        task = self._task_runs.pop(number).task
        assert task is not None  # noqa: S101 (it is this task that ended)
        if not task.cancelled() and (error := task.exception()) is not None:
            logger.warning("A background task ended badly: %s", type(error).__name__)

    async def _carry_task(self, run: _Run, number: int, request: str) -> None:
        """Run one background task from its place to its end."""
        ending: _Ending | None
        try:
            async with self._task_places:
                if self._stopping:  # no task begins once a stop is asked (BLIM-B34)
                    await asyncio.Event().wait()  # until `close` cuts it
                now = self._assistant.now()
                # Made as the kept tasks make it from their seconds, so that a start
                # of the service finds the task's journal entry by the very same time.
                run.begun = datetime.fromtimestamp(now.timestamp(), UTC)
                try:
                    waiting = self._store.begin(number, now, run.trace_id)
                except sqlite3.Error as error:  # it cannot begin, so it has failed
                    ending = self._end_task(run, number, request, None, type(error).__name__)
                else:
                    if not waiting:
                        return  # cancelled while it waited
                    answer, kind = await self._work(run)
                    ending = self._end_task(run, number, request, answer, kind)
        except asyncio.CancelledError:  # cancelled or stopped before it began
            _carry_on()
            ending = self._end_task(run, number, request, None, "")
        # Without the place: the chat may be busy for minutes, and another task can begin.
        if ending is not None:
            await self._settle(ending)

    def _end_task(
        self, run: _Run, number: int, request: str, answer: str | None, kind: str
    ) -> _Ending | None:
        """Note how a task ended and what is left to do about it.

        `None` for a task cancelled before it began: nothing is left of it.
        """
        run.settled = True
        if run.cancelled and not run.began:
            return None
        self._store.run_over(number)
        # A task that could not begin has a kind: it is recorded as a failed one.
        recorded = run.began or bool(kind)
        if kind:
            logger.warning("A background task failed: %s", kind)
        if recorded:
            self._keep(self._trace(run, answer, kind or "CancelledError"))
        message = note = None
        if not run.cancelled:
            if answer is None:
                body = TASK_FAILED if kind else NOT_FINISHED  # without a kind it was stopped
            else:
                body = with_limit_note(answer, run.recorder.answered_at_limit)
            message = _task_message(request, body)
            # Work that was cut short has neither, and is no question to note (CASE-B32).
            if self._settings.case_days > 0 and (answer is not None or kind):
                note = TaskNote(
                    case_id=new_case_id(utc_now()),
                    question=_request_line(request),
                    answer=None if kind else body,
                    failed=kind or None,
                    at_limit=run.recorder.answered_at_limit,
                    began=run.begun,
                )
        ending = _Ending(
            number,
            run.incoming.conversation,
            message,
            failed=None if run.cancelled else kind or None,
            calls=list(run.recorder.model_calls),
            request=request,
            answered=answer is not None and not run.cancelled,
            begun=run.begun,
            trace_id=run.trace_id,
            kept=run.cancelled,  # the cancel has already changed the store
            journalled=not recorded,
            note=note,
            tools=tuple(run.recorder.all_tool_calls(time.time_ns())),
        )
        self._endings[number] = ending
        self._write_kept(ending)
        return ending

    def _write_kept(self, ending: _Ending) -> None:
        """Bring the store up to what is done. Where it fails, a later call goes on."""
        try:
            if not ending.kept and ending.message is not None:
                if not self._store.end(
                    ending.number,
                    ending.message,
                    ending.failed,
                    started=ending.begun,
                    note=ending.note,
                ):
                    ending.note = None  # it was no longer open: a cancelled task has none
                ending.kept = True
            if ending.kept and ending.journalled:
                self._note_ending(ending)
            # No mark is written before the end is: a failure above leaves these out.
            if ending.journalled:
                self._store.mark_journalled(ending.number)
            if ending.sent:
                self._store.mark_sent(ending.number)
        except sqlite3.Error as error:
            _warn_once(ending, "The kept tasks cannot be written", error)

    async def recover_tasks(self) -> None:
        """Finish what a stop or a crash left of the kept tasks. None is begun again."""
        for task in self._store.all():
            message, kept = task.message, True
            unfinished = _task_message(task.request, NOT_FINISHED)
            if task.state in ("waiting", "running"):
                message, kept = unfinished, False
            # A task that could not begin may have no start, but it has the kind of its failure.
            due = task.started is not None or task.failed is not None
            ending = _Ending(
                task.number,
                task.conversation,
                message,
                task.failed,
                calls=self._store.calls(task.number),
                request=task.request,
                # A kept end with no failure holds an answer, unless a stop cut the work.
                answered=kept and task.failed is None and message != unfinished,
                begun=task.started,
                trace_id=task.trace_id,
                kept=kept,
                journalled=task.journalled or not due,
                sent=task.sent,
            )
            self._store.run_over(task.number)
            self._endings[task.number] = ending
            await self._settle(ending)
        # A note outlives its task's row: a crash may have cut its check off (CASE-B34).
        for number in self._store.noted():
            if (note := self._store.note_of(number)) is not None:
                self._note_task(number, note, None)

    def _note_ending(self, ending: _Ending) -> None:
        """Note an ended task, once."""
        if ending.note is not None:
            self._note_task(ending.number, ending.note, ending.tools)
            ending.note = None

    def _note_task(self, number: int, note: TaskNote, tools: tuple[ToolCall, ...] | None) -> None:
        """Note a task in the background, unless that is under way already."""
        if number not in self._noting:
            self._noting.add(number)
            self._keep(self._note_held(number, note, tools))

    async def _note_held(
        self, number: int, note: TaskNote, tools: tuple[ToolCall, ...] | None
    ) -> None:
        try:
            await note_late_result(
                self._notes,
                way_in=WayIn.TELEGRAM,
                question=note.question,
                answer=note.answer,
                tool_calls=tools or (),
                failure=None if note.failed is None else (STAGE, note.failed),
                at_limit=note.at_limit,
                case_id=note.case_id,
                every_tool_call=tools is not None,
                on_case=None
                if note.began is None
                else partial(waiting.mark_case, self._settings, note.began, WayIn.TELEGRAM),
            )
            # Not in a `finally`: a kill or a cancel must leave the note for the next start.
            self._store.delete_note(number)
        except sqlite3.Error as error:  # the next start finds it, and its case has its id
            logger.warning("A kept note cannot be removed: %s", type(error).__name__)
        finally:
            self._noting.discard(number)

    async def _settle(self, ending: _Ending) -> None:
        """Do what is left to do for a task that has ended: record, send and remember it.

        A step that is done is not done again, so a later call goes on from where
        one failed. Nothing is read from the store, which may be the thing that fails.
        """
        async with ending.lock:
            if self._endings.get(ending.number) is not ending:
                return  # an earlier call has done it all
            self._write_kept(ending)
            if not ending.journalled:
                # It does not raise. A failure stops no other step. The entry does
                # not wait for the store: should the store not take the mark, the
                # next start gives the same time, and no second entry is added.
                record = partial(
                    self._journal.record,
                    "Telegram",
                    ending.calls,
                    failed_stage=STAGE if ending.failed else None,
                    cause=ending.failed,
                    task_began=ending.begun,
                )
                ending.journalled = await asyncio.to_thread(record)
                self._write_kept(ending)
            if ending.message is not None:  # a cancelled task sends and remembers nothing
                if not ending.sent:
                    send = partial(
                        outbox.send,
                        self._settings,
                        ending.message,
                        conversation=ending.conversation,
                        details=self._task_details(ending),
                    )
                    try:
                        await asyncio.to_thread(send)
                    except OSError as error:
                        _warn_once(ending, "A result cannot be sent", error)
                        return
                    ending.sent = True
                    self._write_kept(ending)
                if not ending.remembered:
                    text = ending.message
                    if len(text) > REMEMBERED_CHARS:
                        text = text[:REMEMBERED_CHARS] + CUT_FOR_MEMORY
                    async with self._turns[thread_id(ending.conversation)]:
                        try:
                            await self._assistant.remember_sent(
                                ending.conversation, text, message_id=ending.memory_id
                            )
                        except Exception as error:
                            _warn_once(ending, "A result cannot be remembered", error)
                            return
                    ending.remembered = True
            if ending.journalled:
                try:
                    self._store.delete(ending.number)
                except sqlite3.Error as error:  # the end may be unwritten: it is tried again
                    _warn_once(ending, "The kept tasks cannot be written", error)
                else:
                    del self._endings[ending.number]  # only once the row is gone
                    self._note_ending(ending)  # where the store never took the end

    def _task_details(self, ending: _Ending) -> Details | None:
        """What is left with a task's answer, so that it can be marked (BTASK-B32)."""
        if not ending.answered or ending.begun is None or self._settings.case_days == 0:
            return None
        tools = ending.tools
        return details_of(
            asked_at=ending.begun,
            way_in=WayIn.TELEGRAM,
            question=ending.request,
            earlier=(),
            tool_calls=None if tools is None else sent_calls(tools, self._settings),
            model_calls=ending.calls,
            trace_id=ending.trace_id,
        )

    def settle_ended_tasks(self) -> None:
        """Try again, in the background, what is left of each ended task."""
        for ending in self._endings.values():
            if not ending.lock.locked():  # one that waits for a busy chat delays no other
                self._keep(self._settle(ending))

    async def watch_tasks(self) -> None:
        while True:
            await asyncio.sleep(TASK_CHECK_SECONDS)
            self.settle_ended_tasks()

    async def _finish(self, run: _Run, answer: str | None, kind: str) -> Reply:
        """The one place where every run ends: its reply, trace, journal entry and late message."""
        calls = run.recorder.all_tool_calls(time.time_ns())
        reply = self._reply(run, answer, kind)
        if answer is not None:  # before `with_basis`, which fits the whole into a line
            reply = replace(reply, trace_id=run.trace_id, earlier_cut=run.earlier_cut)
        reply = with_basis(reply, calls, run.earlier, self._settings)
        # From here to the first `await` nothing else runs, so the caller cannot
        # be told `pending` after this has been decided.
        run.settled = True
        pending = run.pending
        # A waiting caller records its own question; `think` leaves that to the brain.
        journalled = pending or run.terminal or (run.lost and not run.left_to_caller)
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
        # A reply that was waited for is noted by the one who waited (CASE-B33). Work
        # that was cut short has neither an answer nor a kind of failure (CASE-B32).
        details = None  # of a late answer alone: a notice cannot be marked (BASK-B25)
        if pending and answer is not None and self._settings.case_days > 0:
            details = self._late_details(run, calls)
        if pending and not run.terminal and (answer is not None or kind):
            self._note_run(run, reply, kind, details)
        if pending:
            cut_short = run.stopped and answer is None and not kind
            notice = _with_changes(NOT_FINISHED, run) if cut_short else reply.text
            await self._send_late(run, notice, details)
        return reply

    def _late_details(self, run: _Run, calls: Sequence[ToolCall]) -> Details:
        """What is left with a late answer, so that it can be marked."""
        voice = run.incoming.source is Source.VOICE
        # A spoken question brings its exchanges; a written one has the chat's memory.
        earlier = run.incoming.earlier if voice else (run.earlier,) if run.earlier else ()
        return details_of(
            asked_at=datetime.fromtimestamp(run.started_ns / 1e9, UTC),
            way_in=WayIn.SPEAKER if voice else WayIn.TELEGRAM,
            question=run.incoming.text,
            earlier=earlier,
            # All of them: the outbox has no line that they must fit in.
            tool_calls=sent_calls(calls, self._settings),
            model_calls=run.recorder.model_calls,
            trace_id=run.trace_id,
            earlier_cut=run.earlier_cut,
        )

    def _note_run(self, run: _Run, reply: Reply, kind: str, details: Details | None) -> None:
        """Note a late result in the background, so that its check holds nothing up."""
        voice = run.incoming.source is Source.VOICE
        # A spoken question brings its exchanges; a written one has the chat's memory.
        spoken_earlier = run.incoming.earlier[-1] if run.incoming.earlier else None
        self._keep(
            note_late_result(
                self._notes,
                way_in=WayIn.SPEAKER if voice else WayIn.TELEGRAM,
                question=run.incoming.text,
                answer=None if kind else reply.text,
                tool_calls=tuple(run.recorder.all_tool_calls(time.time_ns())),
                earlier=spoken_earlier if voice else run.earlier,
                failure=(STAGE, kind) if kind else None,
                at_limit=run.recorder.answered_at_limit,
                every_tool_call=True,
                # The bot sends the answer, so a case of it is marked for the bot.
                on_case=None
                if details is None
                else partial(waiting.mark_case, self._settings, details.asked_at, details.way_in),
            )
        )

    def _reply(self, run: _Run, answer: str | None, kind: str) -> Reply:
        calls = tuple(run.recorder.model_calls)
        if answer is None:
            # A stop cut a spoken question short: to its caller the brain went away,
            # so the gateway asks the quick agent. A run that failed has a `kind`.
            if run.stopped and not kind and run.incoming.source is Source.VOICE:
                failure = Failure("connection", "CancelledError")
                return Reply(NOT_REACHED, NOT_REACHED, failure=failure, model_calls=calls)
            could_not_finish = kind in ("limit", "TimeoutError", "")
            text = _with_changes(COULD_NOT_FINISH if could_not_finish else COULD_NOT_ANSWER, run)
            failure = Failure(STAGE, kind or "CancelledError")
            return Reply(text=text, spoken=text, failure=failure, model_calls=calls)
        # The code says that a limit was reached, not the model: it is added to
        # the reply alone, so the memory and the trace keep the model's words.
        at_limit = run.recorder.answered_at_limit
        if run.incoming.source is not Source.VOICE:
            return Reply(text=with_limit_note(answer, at_limit), model_calls=calls)
        spoken, text = voice_parts(answer, at_limit)
        return Reply(text=text, spoken=spoken, model_calls=calls)

    async def _send_late(self, run: _Run, text: str, details: Details | None) -> None:
        """Send the result of a run that nobody waits for any more."""
        incoming = run.incoming
        # Nobody knows who spoke to the speaker, so its results go to the owner.
        conversation = None if incoming.source is Source.VOICE else incoming.conversation
        send = partial(
            outbox.send, self._settings, text, conversation=conversation, details=details
        )
        try:
            await asyncio.to_thread(send)
        except OSError as error:
            logger.warning("A result cannot be sent: %s", type(error).__name__)

    async def _trace(self, run: _Run, answer: str | None, cause: str) -> None:
        # A question of `think` arrives as a Telegram message, so `terminal` wins.
        source = AskedFrom.TERMINAL if run.terminal else AskedFrom(run.incoming.source.value)
        failure = ""
        if answer is None:
            # A voice question given up as too late was not cancelled by anyone:
            # its caller was told of a time-out, and the trace says the same. A
            # background task is given up only when its chat or a stop cancels it.
            message = run.number is None
            too_late = message and run.given_up and not run.lost and not run.stopped
            kind = "TimeoutError" if too_late and cause == "CancelledError" else cause
            failure = f"{STAGE}: {kind}"
        ended_ns = time.time_ns()
        # The exchanges the assistant was given: a spoken question brings its own,
        # a written one is given the memory of its chat, so every question in it counts.
        # A summary of a long chat is no exchange.
        if run.incoming.source is Source.VOICE:
            earlier_exchanges = len(run.incoming.earlier)
        else:
            earlier_exchanges = run.earlier_given
        send = partial(
            tracing.send_run_trace,
            run.traced,
            self._settings,
            started_ns=run.started_ns,
            ended_ns=ended_ns,
            model_calls=run.recorder.all_model_calls(cause, ended_ns),
            tool_calls=run.recorder.all_tool_calls(ended_ns),
            answer=answer,
            source=source,
            failure=failure,
            answered_at_limit=answer is not None and run.recorder.answered_at_limit,
            # What the caller sent is checked here; an unusable value is left out.
            below=tracing.read_trace_context(run.incoming.trace_context),
            session=tracing.read_session_name(run.incoming.session_name),
            context=run.context,
            earlier_exchanges=earlier_exchanges,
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
        # First, so that no check is waited for: they are dropped for good (CASE-B16).
        await self._notes.close()
        tasks = [run.task for run in self._all_runs() if run.task is not None]
        if tasks:
            await asyncio.wait(tasks, timeout=grace)
        # Repeated, because a run that was still ending may have started a task.
        while True:
            # So that every task run has taken its first step and ends through its
            # own code: one cancelled before that step would run none of it.
            await asyncio.sleep(0)
            runs = self._all_runs()
            if not runs:
                break
            for run in runs:
                # One already given up is lost or answered to its caller: not the stop's to record.
                if not run.settled and not run.given_up:
                    run.stopped = True
                    run.give_up()
            await asyncio.wait([run.task for run in runs if run.task is not None])
        await self._finish_background()
        # What a failing disk left of ended tasks is tried once more, whatever it gives.
        for ending in list(self._endings.values()):
            await self._settle(ending)
        await self._finish_background()

    async def _finish_background(self) -> None:
        while self._background:  # traces, reminders being remembered and ended tasks
            await asyncio.wait(self._background)

    def _all_runs(self) -> list[_Run]:
        """The runs of messages and of background tasks that have not ended."""
        return [*self._runs, *self._task_runs.values()]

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
    with contents_hidden(*QUOTING_LIBRARIES):
        return await _serve(settings, model)


async def _serve(settings: Settings, model: BaseChatModel | None) -> int:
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
        path = socket_path()
        try:
            # First, so that a second brain takes over nothing of the one that runs.
            await server.ensure_free(path)
            service = BrainService(assistant)  # only now: it opens the file of tasks
            # Before the socket opens, so that no message finds in its memory a
            # reminder or the result of a task missing.
            await service.recover_tasks()
            await service.remember_sent_reminders()
            listening = await server.serve(service.handle, path)
        except server.AlreadyRunningError:
            logger.error("The agent is already running on this computer")
            return 1
        reminders = asyncio.create_task(service.watch_reminders())
        tasks = asyncio.create_task(service.watch_tasks())
        logger.info("The agent is ready")
        try:
            # In threads of their own, so that no reply and no stop waits for Phoenix
            # or for the judge.
            judged = brain_judging.judging(settings, agent.make_client(settings))
            with feedback_recorder.recording(settings), judged:
                await stop.wait()
        finally:
            listening.close()
            path.unlink(missing_ok=True)
            reminders.cancel()
            tasks.cancel()
            await service.close()
            # The callers that waited get their replies, or see the connection close.
            with contextlib.suppress(TimeoutError):
                async with asyncio.timeout(5):
                    await listening.wait_closed()
    return 0
