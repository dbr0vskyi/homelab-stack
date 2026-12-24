"""The shape of the function under test (EVAL-B13)."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime

from homespeaker.conversation import Exchange


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: Mapping[str, object]
    # All that the model saw of the call's result; None when the function does not know.
    result: str | None = None


@dataclass(frozen=True)
class CallTokens:
    """What one model call took."""

    input_tokens: int
    output_tokens: int
    # None: the price of the evaluation's stated model is that of this call.
    model: str | None = None
    # The cached tokens are counted in `input_tokens` too.
    cache_read_tokens: int = 0
    cache_write_5m_tokens: int = 0
    cache_write_1h_tokens: int = 0
    web_searches: int = 0


class RunFailedError(Exception):
    """A run that failed after model calls that the function knows of (EREP-B18, EREP-B19).

    Raise it `from` the real error, which is the one the report names.
    """

    def __init__(self, calls: Sequence[CallTokens], model_unasked: bool) -> None:
        super().__init__("the run failed")
        self.calls = tuple(calls)  # the answered ones
        self.model_unasked = model_unasked


@dataclass(frozen=True)
class StoredReminder:
    text: str
    # The local date and time it is due.
    due: datetime


@dataclass(frozen=True)
class StoredTask:
    name: str
    # The words it was started for, and the task text it was given.
    request: str
    text: str
    started_in_run: bool
    cancelled: bool


@dataclass(frozen=True)
class Before:
    """What exists before a run (EVST-B2)."""

    reminders: Sequence[StoredReminder] = ()
    # The names of the background tasks that are running.
    tasks: Sequence[str] = ()
    # What a stand-in researcher says.
    report: str | None = None


@dataclass(frozen=True)
class AgentResult:
    answer: str
    tool_calls: Sequence[ToolCall]
    seconds: float
    # What the run's model calls took, when the function knows it.
    input_tokens: int | None = None
    output_tokens: int | None = None
    # Whether the run handed its question over to another agent.
    handed_over: bool = False
    # The same tokens call by call, when the function knows them.
    calls: Sequence[CallTokens] | None = None
    # The local date and time the agent was told, when the function says it.
    asked_at: datetime | None = None
    # The part of the answer that is read aloud.
    spoken: str | None = None
    # What is stored after the run and whether the researcher got a task; None
    # means that the function says nothing of it (EVST-B10).
    reminders: Sequence[StoredReminder] | None = None
    tasks: Sequence[StoredTask] | None = None
    researcher_asked: bool | None = None


# Takes the question of a case and its earlier exchanges, the oldest first, and
# returns what the run did.
type AnswerFunction = Callable[[str, Sequence[Exchange]], AgentResult]


@dataclass(frozen=True)
class WithBefore:
    """A function under test that is also given what exists before its run."""

    answer: Callable[[str, Sequence[Exchange], Before], AgentResult]
