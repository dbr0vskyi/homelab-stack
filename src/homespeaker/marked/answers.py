"""What a kept answer holds (marked-answers.spec.md).

Where a run in a report holds the same thing, the name and the kind of value are
the report's (MARK-B17). `repr=False` keeps the words and the chat out of the
printed form, so that they do not end up in a log.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from enum import StrEnum

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from homespeaker.brain.messages import REPLY_TEXT_CHARS
from homespeaker.conversation import Exchange
from homespeaker.evaluation.report import ReportedExchange, ReportedToolCall
from homespeaker.records import ModelCall, ToolCall, prompts_of
from homespeaker.unanswered.cases import WayIn

# One under what a reply holds: a result that a reply cut is then always over it,
# and so is said to be cut.
KEPT_RESULT_CHARS = REPLY_TEXT_CHARS - 1


class Verdict(StrEnum):
    """How a person marked an answer."""

    GOOD = "good"
    BAD = "bad"


class Signal(StrEnum):
    """What kind of signal made a mark."""

    BUTTON = "button"


class Reason(StrEnum):
    """Why an answer is bad. A mark keeps them in this order."""

    WRONG_FACTS = "wrong_facts"
    NOT_HELPFUL = "not_helpful"
    WRONG_TONE = "wrong_tone"
    TOO_LONG = "too_long"


class KeptToolCall(ReportedToolCall):
    """A tool call of an answer, as a report names it."""

    result_cut: bool


class Details(BaseModel):
    """What is kept of a question and of its answer, but for the answer's text."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    asked_at: AwareDatetime
    way_in: WayIn
    question: str = Field(repr=False)
    earlier: list[ReportedExchange] = Field(default_factory=list, repr=False)
    spoken: str | None = Field(default=None, repr=False)
    # `None`: the calls are not all known.
    tool_calls: list[KeptToolCall] | None = Field(repr=False)
    prompts: dict[str, str]
    models: list[str]


class KeptAnswer(Details):
    """An answer that the store holds, with its mark when it has one."""

    id: str
    answer: str = Field(repr=False)
    chat: str = Field(repr=False)
    kept_at: AwareDatetime
    taken_back_at: AwareDatetime | None = None
    verdict: Verdict | None = None
    marked_at: AwareDatetime | None = None
    signal: Signal | None = None
    reasons: list[Reason] = Field(default_factory=list)

    def shown(self) -> dict[str, object]:
        """The answer as JSON values, without what only the store needs."""
        return self.model_dump(mode="json", exclude={"chat", "kept_at", "taken_back_at"})


def details_of(
    *,
    asked_at: datetime,
    way_in: WayIn,
    question: str,
    earlier: Sequence[Exchange],
    tool_calls: Sequence[ToolCall] | None,
    model_calls: Sequence[ModelCall],
) -> Details:
    """The details of an answer. `tool_calls` come in the form that a reply holds."""
    return Details(
        asked_at=asked_at,
        way_in=way_in,
        question=question,
        earlier=[
            ReportedExchange(question=exchange.question, answer=exchange.answer)
            for exchange in earlier
        ],
        spoken=None,  # nothing of a sent answer was read aloud
        tool_calls=None if tool_calls is None else [_kept_call(call) for call in tool_calls],
        prompts=prompts_of(model_calls),
        models=list(dict.fromkeys(call.model for call in model_calls)),  # each once, in order
    )


def _kept_call(call: ToolCall) -> KeptToolCall:
    return KeptToolCall(
        name=call.name,
        arguments=call.arguments,
        result=call.output[:KEPT_RESULT_CHARS],
        result_cut=len(call.output) > KEPT_RESULT_CHARS,
    )
