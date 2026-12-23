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


# Takes the question of a case and its earlier exchanges, the oldest first, and
# returns what the run did.
type AnswerFunction = Callable[[str, Sequence[Exchange]], AgentResult]
