"""Run and measure the smart agent for a suite (docs/specs/brain-evaluation.spec.md).

This is the only place that runs the brain for `homespeaker eval`. Each run gets
memory, reminders and tasks of its own in a temporary folder, a fixed clock and
fixed data. There is no service, journal, outbox, bot or trace.
"""

from __future__ import annotations

import asyncio
import re
import tempfile
import time
import unicodedata
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

import anthropic
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from pydantic import SecretStr

from homespeaker import prompts
from homespeaker.agent_evaluation import BrainPart
from homespeaker.brain import limits
from homespeaker.brain.assistant import (
    QUOTING_LIBRARIES,
    Assistant,
    keep_langsmith_off,
    make_model,
    timed_message,
)
from homespeaker.brain.messages import Incoming, Source, voice_parts, with_limit_note
from homespeaker.brain.recorder import RunRecorder
from homespeaker.brain.reminders import ReminderStore
from homespeaker.brain.tasks import ChatTasks, Task, TaskStore
from homespeaker.brain.web_addresses import WebText
from homespeaker.conversation import Exchange
from homespeaker.evaluation.cases import CaseFile
from homespeaker.evaluation.checks import AnswerCheck
from homespeaker.evaluation.interface import (
    AgentResult,
    Before,
    CallTokens,
    RunFailedError,
    StoredReminder,
    StoredTask,
    ToolCall,
    WithBefore,
)
from homespeaker.evaluation.report import Failure
from homespeaker.fixed_trams import FIXED_NOW, fixed_departures
from homespeaker.fixed_weather import fixed_weather
from homespeaker.logs import contents_hidden
from homespeaker.settings import Settings

# The chat that the reminders and tasks of a run belong to. No real chat has this name.
_CONVERSATION = "evaluation"
# What the stand-in researcher says for a case that gives no report (BEV-B8).
_NOTHING_FOUND = "I searched and found nothing about this."

SPOKEN_WORDS = 25  # what a spoken part may have at most (BRAIN-B20)
_LINK = re.compile(r"https?://|www\.", re.IGNORECASE)
# The marks a spoken part may hold beside letters, digits and white space (BEV-B24).
_SPOKEN_MARKS = frozenset(".,;:!?'’\"“”„-–—…()")  # noqa: RUF001 (these very marks)


def _seconds(part: BrainPart) -> float:
    """The time the service gives a run of this part."""
    match part:
        case BrainPart.BACKGROUND:
            return limits.TASK_SECONDS
        case BrainPart.VOICE:
            return limits.VOICE_SECONDS
        case BrainPart.CHAT | BrainPart.RESEARCHER:
            return limits.TEXT_SECONDS


def _stored_reminders(store: ReminderStore, zone: ZoneInfo) -> list[StoredReminder]:
    return [
        StoredReminder(reminder.text, reminder.due.astimezone(zone).replace(tzinfo=None))
        for reminder in store.of(_CONVERSATION)
    ]


def _stored_tasks(
    store: TaskStore, given: Sequence[int], started: Sequence[Task]
) -> list[StoredTask]:
    """The given tasks and those started in the run, with what became of each.

    A cancelled task that was running stays in the store; one that was still
    waiting is removed from it.
    """
    kept = {task.number: task for task in store.all()}
    tasks = [(kept[number], False) for number in given]
    tasks += [(task, True) for task in started]
    return [
        StoredTask(
            name=task.name,
            request=task.request,
            text=task.text,
            started_in_run=in_run,
            cancelled=task.number not in kept or kept[task.number].state == "cancelled",
        )
        for task, in_run in tasks
    ]


async def _run(
    part: BrainPart,
    settings: Settings,
    question: str,
    earlier: Sequence[Exchange],
    before: Before,
    model: ChatAnthropic,
    recorder: RunRecorder,
) -> AgentResult:
    """One run of a part of the brain, apart from everything that the home has."""
    zone = ZoneInfo(settings.timezone)
    with tempfile.TemporaryDirectory(prefix="homespeaker-eval-") as temporary:
        folder = Path(temporary)
        settings = settings.model_copy(update={"data_dir": folder})
        async with AsyncSqliteSaver.from_conn_string(str(folder / "memory.sqlite")) as memory:
            reminders = ReminderStore(folder / "reminders.sqlite")
            for reminder in before.reminders:
                reminders.add(_CONVERSATION, reminder.text, reminder.due.replace(tzinfo=zone))
            tasks = TaskStore(folder / "tasks.sqlite")
            given: list[int] = []
            for name in before.tasks:
                number = tasks.add(_CONVERSATION, name, name, name)
                if number is None:
                    msg = "the case gives more tasks than a chat may have open"
                    raise ValueError(msg)
                tasks.begin(number, FIXED_NOW)  # it is running, and nothing works on it
                given.append(number)
            started: list[Task] = []

            def note_started(
                number: int, conversation: str, request: str, text: str, web: WebText
            ) -> None:
                # Read now: a task cancelled later in the run is removed from the store.
                task = tasks.get(number)
                assert task is not None  # noqa: S101 (it was added just before)
                started.append(task)

            asked: list[str] = []

            def stand_in(task: str) -> str:
                asked.append(task)
                return before.report or _NOTHING_FOUND

            assistant = Assistant(
                settings,
                model,
                reminders,
                memory,
                now=lambda: FIXED_NOW,
                departures=fixed_departures,
                weather=fixed_weather,
                research=stand_in,
            )
            begun = time.monotonic()
            deadline = asyncio.get_running_loop().time() + _seconds(part)
            spoken = None
            async with asyncio.timeout_at(deadline):
                match part:
                    case BrainPart.CHAT:
                        # The memory of a chat holds each question with its time (BRAIN-B34).
                        timed = tuple(
                            Exchange(
                                timed_message(e.question, FIXED_NOW, settings.timezone).text,
                                e.answer,
                            )
                            for e in earlier
                        )
                        chat_tasks = ChatTasks(
                            tasks,
                            _CONVERSATION,
                            now=assistant.now,
                            begin=note_started,
                            halt=lambda number: None,
                            changed=recorder.changes.append,
                        )
                        answer = await assistant.run(
                            Incoming(question, _CONVERSATION, Source.TELEGRAM, timed),
                            recorder,
                            deadline=deadline,
                            tasks=chat_tasks,
                        )
                        answer = with_limit_note(answer, recorder.answered_at_limit)
                    case BrainPart.BACKGROUND:
                        answer = await assistant.run_task(
                            question,
                            recorder,
                            deadline=deadline,
                            web=WebText(task_text=question),
                        )
                        answer = with_limit_note(answer, recorder.answered_at_limit)
                    case BrainPart.RESEARCHER:
                        today = FIXED_NOW.astimezone(zone)
                        asked.append(question)  # the researcher itself is given the task
                        answer = await assistant.run_research(
                            f"Today is {today:%A, %d %B %Y}.\n{question}",
                            recorder,
                            deadline=deadline,
                        )
                    case BrainPart.VOICE:
                        answer = await assistant.run(
                            Incoming(question, _CONVERSATION, Source.VOICE, tuple(earlier)),
                            recorder,
                            deadline=deadline,
                        )
                        spoken, answer = voice_parts(answer, recorder.answered_at_limit)
            seconds = time.monotonic() - begun
            calls = _answered(recorder)
            return AgentResult(
                answer=answer,
                spoken=spoken,
                tool_calls=[
                    ToolCall(call.name, recorder.named_arguments(call), call.output)
                    for call in recorder.all_tool_calls(time.time_ns())
                ],
                seconds=seconds,
                input_tokens=sum(call.input_tokens for call in calls),
                output_tokens=sum(call.output_tokens for call in calls),
                calls=calls,
                asked_at=FIXED_NOW.astimezone(zone),
                reminders=_stored_reminders(reminders, zone),
                tasks=_stored_tasks(tasks, given, started),
                researcher_asked=bool(asked),
            )


def _answered(recorder: RunRecorder) -> list[CallTokens]:
    """The model calls of a run that got a reply, each with what it is billed for."""
    return [
        CallTokens(
            input_tokens=call.input_tokens,
            output_tokens=call.output_tokens,
            model=call.model,
            cache_read_tokens=call.cache_read_tokens,
            cache_write_5m_tokens=call.cache_write_5m_tokens,
            cache_write_1h_tokens=call.cache_write_1h_tokens,
            web_searches=call.web_searches,
        )
        for call in recorder.model_calls
    ]


def _model_unasked(error: Exception, recorder: RunRecorder) -> bool:
    """Whether the run failed because a request got no answer of the model (EREP-B19)."""
    if isinstance(error, anthropic.APIError):
        return True
    return isinstance(error, TimeoutError) and recorder.request_waiting


@contextmanager
def answer_function(part: BrainPart, settings: Settings) -> Iterator[WithBefore]:
    """This part of the brain as the function under test.

    All runs share one event loop, as the model's HTTP client belongs to the loop
    it was first used on. The loop is closed when the `with` block ends.
    """
    keep_langsmith_off()
    with contents_hidden(*QUOTING_LIBRARIES), asyncio.Runner() as runner:

        def answer(question: str, earlier: Sequence[Exchange], before: Before) -> AgentResult:
            recorder = RunRecorder(settings)
            try:
                model = make_model(settings)
                return runner.run(_run(part, settings, question, earlier, before, model, recorder))
            except Exception as error:
                raise RunFailedError(
                    _answered(recorder), model_unasked=_model_unasked(error, recorder)
                ) from error

        yield WithBefore(answer)


class _OfflineModel(ChatAnthropic):
    """A model that answers at once and sends nothing, to see what it would be sent."""

    async def _agenerate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: object = None,
        **kwargs: Any,  # noqa: ANN401 (as LangChain declares it)
    ) -> ChatResult:
        reply = AIMessage("Noted.", response_metadata={"stop_reason": "end_turn"})
        return ChatResult(generations=[ChatGeneration(message=reply)])


class _Noting(RunRecorder):
    """Keeps the instructions and the tools of the first request of a run."""

    def __init__(self, settings: Settings) -> None:
        super().__init__(settings)
        self.first: tuple[str, list[dict[str, Any]]] | None = None

    def on_chat_model_start(
        self,
        serialized: dict[str, Any],
        messages: list[list[BaseMessage]],
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        metadata: dict[str, Any] | None = None,
        **kwargs: Any,  # noqa: ANN401 (LangChain passes what it likes)
    ) -> None:
        super().on_chat_model_start(
            serialized,
            messages,
            run_id=run_id,
            parent_run_id=parent_run_id,
            metadata=metadata,
            **kwargs,
        )
        if self.first is None:
            system = messages[0][0]  # every agent of the brain has a system message
            tools = kwargs["invocation_params"]["tools"]
            self.first = (str(system.text), [_definition(tool) for tool in tools])


def _definition(tool: dict[str, Any]) -> dict[str, Any]:
    """What the model is told of a tool (EREP-B5).

    Of a tool that the Claude API runs that is its whole declaration. A mark for
    the prompt cache is told to the API and not to the model.
    """
    if "input_schema" in tool:
        return {key: tool[key] for key in ("name", "description", "input_schema")}
    return {key: value for key, value in tool.items() if key != "cache_control"}


@dataclass(frozen=True)
class Measured:
    """What an evaluation of a suite of the brain measures, apart from its cases."""

    instructions: str
    prompts: dict[str, str]  # name to fingerprint
    models: dict[str, str]  # setting to model
    tools: list[dict[str, Any]]


def measured(part: BrainPart, suite: CaseFile, settings: Settings) -> Measured:
    """What is measured of this part for the suite, read off one run that sends nothing.

    No key is needed. Raises `OSError` or `UnicodeDecodeError` for a prompt that
    cannot be read.
    """
    keep_langsmith_off()
    if settings.anthropic_api_key is None:
        settings = settings.model_copy(update={"anthropic_api_key": SecretStr("offline")})
    recorder = _Noting(settings)
    model = make_model(settings, _OfflineModel)
    asyncio.run(_run(part, settings, "Hello.", (), Before(), model, recorder))
    assert recorder.first is not None  # noqa: S101 (a run sends at least one request)
    instructions, tools = recorder.first
    if part is BrainPart.RESEARCHER:
        models = {"SPEAKER_RESEARCHER_MODEL": settings.researcher_model}
    else:
        models = {"SPEAKER_BRAIN_MODEL": settings.brain_model}
    return Measured(
        instructions=instructions,
        prompts={name: prompts.load(name).fingerprint for name in suite.prompts},
        models=models,
        tools=tools,
    )


def _spoken_check(name: str, expected: str, holds: Callable[[str], bool]) -> AnswerCheck:
    """A check of the spoken part, which every run of a voice question has."""

    def check(result: AgentResult) -> Failure | None:
        if result.spoken is None or holds(unicodedata.normalize("NFC", result.spoken)):
            return None
        return Failure(expected=f"{name}: {expected}", seen=f"spoken {result.spoken!r}")

    return AnswerCheck(name, check)


def _is_plain(text: str) -> bool:
    """No link, and no character that could not be read aloud as it stands."""
    if _LINK.search(text):
        return False
    # A dot between a letter or digit and two letters, as in `example.org`.
    for index in range(1, len(text) - 2):
        before, dot, after = text[index - 1], text[index], text[index + 1 : index + 3]
        if dot == "." and (before.isalpha() or before.isdecimal()) and after.isalpha():
            return False
    return all(
        sign.isalpha() or sign.isdecimal() or sign.isspace() or sign in _SPOKEN_MARKS
        for sign in text
    )


_SPOKEN_CHECKS = (
    _spoken_check(
        "spoken_length",
        f"at most {SPOKEN_WORDS} words",
        lambda text: len(text.split()) <= SPOKEN_WORDS,
    ),
    _spoken_check("spoken_plain", "no link and no symbol", _is_plain),
)


def answer_checks(part: BrainPart) -> Sequence[AnswerCheck]:
    """The checks of every answer of this part, beside those of every suite."""
    return _SPOKEN_CHECKS if part is BrainPart.VOICE else ()
