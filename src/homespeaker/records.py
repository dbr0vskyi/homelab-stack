"""What a turn of the agent did (AGT-B14).

Each turn builds its own records, so two turns share no state. The `*_ns`
fields are clock times in nanoseconds, as `time.time_ns()` returns them.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelCall:
    """One request to the model and what it cost."""

    model: str
    input_tokens: int
    output_tokens: int
    started_ns: int
    ended_ns: int


@dataclass(frozen=True)
class ToolCall:
    """One tool the model asked for and what came of it."""

    name: str
    arguments: dict[str, object]
    output: str
    failed: bool
    started_ns: int
    ended_ns: int


@dataclass(frozen=True)
class TurnResult:
    """The answer to one question, and how it was reached."""

    answer: str
    tool_calls: tuple[ToolCall, ...]
    model_calls: tuple[ModelCall, ...]
    seconds: float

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
