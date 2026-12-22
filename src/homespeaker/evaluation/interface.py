"""The shape of the function under test (EVAL-B13)."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: Mapping[str, object]


@dataclass(frozen=True)
class AgentResult:
    answer: str
    tool_calls: Sequence[ToolCall]
    seconds: float
    # What the run's model calls took, when the function knows it.
    input_tokens: int | None = None
    output_tokens: int | None = None


# Takes the question of a case and returns what the run did.
type AnswerFunction = Callable[[str], AgentResult]
