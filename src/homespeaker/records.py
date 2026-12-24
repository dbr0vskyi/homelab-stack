"""What a turn of the agent did (AGT-B14, AGT-B26).

Each turn builds its own records, so two turns share no state. The `*_ns`
fields are clock times in nanoseconds, as `time.time_ns()` returns them.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum


class AskedFrom(StrEnum):
    """Where a question came from, as its trace says it."""

    VOICE = "voice"
    TELEGRAM = "telegram"
    TERMINAL = "terminal"
    EVALUATION = "evaluation"


class CallKind(StrEnum):
    """What a request to the model was for. The value is its entry's name in a trace."""

    ORDINARY = "model-call"
    SUMMARY = "summary-call"  # shortens a long conversation
    CLOSING = "closing-call"  # the limits are reached: answer without tools


@dataclass(frozen=True)
class Carried:
    """A prompt, or a line that code adds, that a request to the model carried."""

    name: str
    version: str
    added_line: bool = False


@dataclass(frozen=True)
class ModelCall:
    """One request to the model and what it cost."""

    model: str
    input_tokens: int  # all of them, the cached ones below included
    output_tokens: int
    started_ns: int
    ended_ns: int
    # The other numbers that are billed, each at a price of its own.
    cache_read_tokens: int = 0
    cache_write_5m_tokens: int = 0  # written to the cache, to be kept for 5 minutes
    cache_write_1h_tokens: int = 0  # written to the cache, to be kept for 1 hour
    web_searches: int = 0
    kind: CallKind = CallKind.ORDINARY
    task_id: str = ""  # the `call_id` of the research task that asked, "" for none
    carried: tuple[Carried, ...] = ()  # the prompts and added lines of the request, in order


@dataclass(frozen=True)
class FailedModelCall:
    """One request to the model that got no reply. The cause is one line that holds no key."""

    model: str
    cause: str
    started_ns: int
    ended_ns: int
    kind: CallKind = CallKind.ORDINARY
    task_id: str = ""
    carried: tuple[Carried, ...] = ()


def prompts_of(calls: Sequence[ModelCall | FailedModelCall]) -> dict[str, str]:
    """Each prompt that a request carried, with its version or versions (TRACE-B19)."""
    versions: dict[str, list[str]] = {}
    for call in calls:
        for item in call.carried:
            if item.added_line:  # a line that code adds is no prompt
                continue
            held = versions.setdefault(item.name, [])
            if item.version not in held:
                held.append(item.version)
    return {name: ",".join(held) for name, held in versions.items()}


@dataclass(frozen=True)
class ToolCall:
    """One tool the model asked for and what came of it."""

    name: str
    arguments: dict[str, object]
    output: str
    failed: bool
    started_ns: int
    ended_ns: int
    call_id: str = ""
    task_id: str = ""  # the `call_id` of the research task it lies below, "" for none
    # False when no model call held the output: the turn ended before one could.
    sent: bool = True


@dataclass(frozen=True)
class StageTime:
    """How long a stage of the calling program's own took (AGT-B37)."""

    name: str
    started_ns: int
    ended_ns: int


@dataclass(frozen=True)
class TurnResult:
    """The answer to one question, and how it was reached."""

    answer: str
    tool_calls: tuple[ToolCall, ...]
    model_calls: tuple[ModelCall, ...]
    seconds: float
    # AGT-B55: the turn ended at a hand-over tool, so there is no answer.
    handed_over: bool = False

    @property
    def input_tokens(self) -> int:
        """Tokens sent to the model, over all its calls."""
        return sum(call.input_tokens for call in self.model_calls)

    @property
    def output_tokens(self) -> int:
        """Tokens the model wrote, over all its calls."""
        return sum(call.output_tokens for call in self.model_calls)

    @property
    def total_tokens(self) -> int:
        """Input and output tokens together."""
        return self.input_tokens + self.output_tokens


@dataclass(frozen=True)
class FailedTurn:
    """A turn that ended in a failed model call, with the calls made before it.

    A type of its own, so that no caller can mistake it for a turn with an answer.
    """

    failed_call: FailedModelCall
    tool_calls: tuple[ToolCall, ...]
    model_calls: tuple[ModelCall, ...]
