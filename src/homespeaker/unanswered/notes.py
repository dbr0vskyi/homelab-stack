"""Note each question the home is told about (question-cases.spec.md).

A question that failed or was not delivered is a case by rule. Any other answered
question gets one check by the model, apart from the question's own handling.
"""

from __future__ import annotations

import asyncio
import logging
import threading
import time
from collections.abc import Callable, Sequence
from contextlib import suppress
from dataclasses import dataclass, field

import anthropic

from homespeaker.agent import COULD_NOT_FINISH
from homespeaker.conversation import Exchange
from homespeaker.journal import Journal
from homespeaker.records import ModelCall, ToolCall
from homespeaker.settings import Settings
from homespeaker.unanswered import check
from homespeaker.unanswered.cases import Ability, Cause, WayIn
from homespeaker.unanswered.store import CaseStore

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Question:
    """What a program knows about one question once it is done with it."""

    way_in: WayIn
    # `repr=False`: what people said must not end up in a log (CASE-B24).
    question: str | None = field(repr=False)
    answer: str | None = field(repr=False)
    tool_calls: tuple[ToolCall, ...] = field(default=(), repr=False)
    earlier: Exchange | None = field(default=None, repr=False)
    failure: tuple[str, str] | None = None  # the stage and kind of a failed question
    undelivered: str | None = None  # the type of Telegram's error
    sent: bool = True  # the whole answer reached the person
    pending: bool = False  # the answer comes later
    at_limit: bool = False  # the run stopped at a limit and answered all the same
    case_id: str | None = None  # the id of its case, chosen in advance
    every_tool_call: bool = True  # `tool_calls` holds all that were made
    # Run in a thread once a case of an answer that arrived has been kept.
    on_case: Callable[[], None] | None = field(default=None, repr=False, compare=False)


class Notes:
    """Keeps the cases of one program. Use it from one event loop."""

    def __init__(self, settings: Settings, client: anthropic.Anthropic, journal: Journal) -> None:
        self._settings = settings
        self._client = client
        self._journal = journal
        self._store = CaseStore(settings)
        # One check at a time, in the order they were asked for (CASE-B15).
        self._lock = asyncio.Lock()
        # The checks without a verdict yet, and all the tasks still running.
        self._unfinished: dict[asyncio.Task[None], Question] = {}
        self._tasks: set[asyncio.Task[None]] = set()
        # The checks of late results, and whether `close` has been called.
        self._late: set[asyncio.Task[check.Verdict | None]] = set()
        self._closed = False

    async def note(self, question: Question) -> None:
        """Note one question. It does not wait for a check (CASE-B14)."""
        if question.pending:
            self._line("pending", question)
            return
        rule = _by_rule(question)
        if rule is not None:
            await self._keep_by_rule(question, *rule)
            self._line("no", question, rule[0])
        elif self._checkable(question):
            self.check_later(question)
        else:
            self._line("unchecked", question)

    async def note_message(self, kind: str) -> None:
        """Note a message of the bot that is not text: its kind and nothing else (CASE-B5)."""
        if self._settings.case_days > 0:
            await asyncio.to_thread(
                self._store.add,
                way_in=WayIn.TELEGRAM,
                cause=Cause.NOT_TEXT,
                ability=Ability.READING,
                message_kind=kind,
            )
        self._line("no", None, Cause.NOT_TEXT)

    async def note_late(self, question: Question) -> None:
        """Note a question answered later. It waits for the check and writes no line."""
        if question.pending:
            return
        # A result noted before a crash may be noted again: it has its case already.
        if question.case_id is not None and await asyncio.to_thread(
            self._store.has, question.case_id
        ):
            return
        rule = _by_rule(question)
        if rule is not None:
            await self._keep_by_rule(question, *rule)
        elif self._checkable(question) and not self._closed:
            # A task of its own, so that `close` can drop the check and this method
            # still returns normally.
            task = asyncio.create_task(self._check_late(question))
            self._late.add(task)
            task.add_done_callback(self._late.discard)
            try:
                await asyncio.wait([task])
            finally:
                task.cancel()  # for a cancelled caller; a task that is done ignores it
            if not task.cancelled():
                verdict = task.result()
                if verdict is not None:
                    await self._keep_verdict(question, verdict)

    def check_later(self, question: Question) -> None:
        """Check the question in a task of its own, after the checks before it."""
        task = asyncio.create_task(self._check_in_turn(question))
        self._unfinished[task] = question
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def close(self) -> None:
        """Drop the checks under way and waiting, without waiting for a verdict (CASE-B16)."""
        self._closed = True
        for late in self._late:
            late.cancel()
        for task, question in list(self._unfinished.items()):
            task.cancel()
            # A task cancelled before its first step runs none of its code, so the
            # line is written here.
            self._line("unchecked", question)
        self._unfinished.clear()
        await asyncio.gather(*self._tasks, return_exceptions=True)

    async def _check_in_turn(self, question: Question) -> None:
        task = asyncio.current_task()
        assert task is not None  # noqa: S101 - for mypy: this always runs in a task
        async with self._lock:
            verdict = await self._check(question)
        # From here on `close` lets the task finish its case and its line.
        self._unfinished.pop(task, None)
        if verdict is None:
            self._line("unchecked", question)
        elif verdict.answered:
            self._line("yes", question)
        else:
            await self._keep_verdict(question, verdict)
            self._line("no", question, verdict.cause)

    async def _check_late(self, question: Question) -> check.Verdict | None:
        async with self._lock:
            return await self._check(question)

    async def _check(self, question: Question) -> check.Verdict | None:
        """The verdict of one check, or `None` when it fails or takes too long.

        The call runs in a daemon thread, not with `asyncio.to_thread`: a program
        that stops would wait for the threads of `to_thread` to end.
        """
        loop = asyncio.get_running_loop()
        reply: asyncio.Future[check.Verdict] = loop.create_future()

        def deliver(verdict: check.Verdict | None, error: Exception | None) -> None:
            if reply.done():  # the check timed out or was dropped
                return
            if verdict is not None:
                reply.set_result(verdict)
            elif error is not None:
                reply.set_exception(error)

        def run() -> None:
            verdict, failure = None, None
            try:
                verdict = self._ask(question)
            except Exception as error:
                failure = error
            with suppress(RuntimeError):  # the program has stopped: the loop is closed
                loop.call_soon_threadsafe(deliver, verdict, failure)

        threading.Thread(target=run, daemon=True).start()
        try:
            return await asyncio.wait_for(reply, check.CHECK_SECONDS)
        except Exception as error:
            # The type only: the message may quote the question (CASE-B26).
            logger.warning("A check failed: %s", type(error).__name__)
            return None

    def _ask(self, question: Question) -> check.Verdict:
        """Make the call and journal it. It blocks, so it runs in the check's thread."""
        assert question.question is not None  # noqa: S101 - `_checkable` saw to it
        assert question.answer is not None  # noqa: S101
        started = time.time_ns()
        message = check.call(
            self._client,
            self._settings,
            question.question,
            question.answer,
            [(tool.name, tool.output) for tool in question.tool_calls],
            question.earlier,
            spoken=question.way_in is WayIn.SPEAKER,
            at_limit=question.at_limit,
            every_tool_call=question.every_tool_call,
        )
        # Before the verdict is read: a reply that holds none has cost money too.
        self._journal.record(
            question.way_in,
            [
                ModelCall(
                    model=self._settings.llm_model,
                    input_tokens=message.usage.input_tokens,
                    output_tokens=message.usage.output_tokens,
                    started_ns=started,
                    ended_ns=time.time_ns(),
                )
            ],
            check=True,
        )
        return check.verdict_of(message)

    def _checkable(self, question: Question) -> bool:
        return (
            self._settings.case_days > 0
            and question.sent
            and bool(question.question)
            and bool(question.answer)
        )

    async def _keep_by_rule(self, question: Question, cause: Cause, stage: str, kind: str) -> None:
        if self._settings.case_days > 0:
            await asyncio.to_thread(
                self._store.add,
                way_in=question.way_in,
                cause=cause,
                question=question.question,
                answer=question.answer,
                stage=stage,
                kind=kind,
                case_id=question.case_id,
            )
            if cause is not Cause.NOT_DELIVERED:
                await self._tell_of_case(question)

    async def _keep_verdict(self, question: Question, verdict: check.Verdict) -> None:
        if verdict.answered or verdict.cause is None:
            return
        await asyncio.to_thread(
            self._store.add,
            way_in=question.way_in,
            cause=verdict.cause,
            question=question.question,
            answer=question.answer,
            ability=verdict.ability,
            explanation=verdict.explanation,
            case_id=question.case_id,
        )
        await self._tell_of_case(question)

    async def _tell_of_case(self, question: Question) -> None:
        if question.on_case is not None:
            await asyncio.to_thread(question.on_case)

    def _line(self, answered: str, question: Question | None, cause: Cause | None = None) -> None:
        """The one line of a question (CASE-B22): no word anybody said."""
        calls: Sequence[ToolCall] = question.tool_calls if question else ()
        # A message that is not text has no question, and no tool ran for it.
        nothing = "unknown" if question and not question.every_tool_call else "none"
        names = ", ".join(dict.fromkeys(call.name for call in calls)) or nothing
        why = f" ({cause})" if cause else ""
        logger.info("Question answered: %s%s; tools: %s", answered, why, names)


def _by_rule(question: Question) -> tuple[Cause, str, str] | None:
    """The cause, stage and kind of a case that needs no model to be found."""
    if question.failure is not None:
        stage, kind = question.failure
        cause = Cause.OUT_OF_TIME if stage == "the deadline" else Cause.FAILED
        return cause, stage, kind
    if question.undelivered is not None:
        return Cause.NOT_DELIVERED, "sending the answer", question.undelivered
    if question.sent and question.answer == COULD_NOT_FINISH:
        return Cause.UNFINISHED, "agent", "unfinished answer"
    return None


async def note_late_result(
    notes: Notes,
    *,
    way_in: WayIn,
    question: str | None,
    answer: str | None,
    tool_calls: tuple[ToolCall, ...] = (),
    earlier: Exchange | None = None,
    failure: tuple[str, str] | None = None,
    at_limit: bool = False,
    case_id: str | None = None,
    every_tool_call: bool = True,
    on_case: Callable[[], None] | None = None,
) -> None:
    """Note the result of a question that was `pending` when it was asked (CASE-B20).

    The answer counts as given to the person.
    """
    await notes.note_late(
        Question(
            way_in=way_in,
            question=question,
            answer=answer,
            tool_calls=tool_calls,
            earlier=earlier,
            failure=failure,
            at_limit=at_limit,
            case_id=case_id,
            every_tool_call=every_tool_call,
            on_case=on_case,
        )
    )
