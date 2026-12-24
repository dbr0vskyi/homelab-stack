"""One call of the model judge: one answer, one quality (model-judge.spec.md).

The judge is a second model that scores what code cannot check. Each quality has a
prompt of its own, the rubric, which goes as the system text. The run goes apart
from it, as JSON in the one user message, so that nothing an answer or a tool
result says stands among the instructions.

The model is made to reply with JSON of a fixed shape ("structured output"), which
pydantic then validates, as `unanswered/check.py` does. A call is made once and is
never traced or written to the journal.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal, get_args

import anthropic
from anthropic.types import Message, Usage
from pydantic import BaseModel, ConfigDict, ValidationError

from homespeaker import prompts
from homespeaker.conversation import Exchange
from homespeaker.evaluation.interface import CallTokens, ToolCall
from homespeaker.evaluation.report import Score

# `Literal` types are plain strings at run time, so they go into JSON as they are.
Quality = Literal["helpful", "grounded", "tone"]
QUALITIES: tuple[Quality, ...] = get_args(Quality)
Verdict = Literal["pass", "fail", "unknown"]
# Why a call gave no verdict: no reply, a refusal, the token limit or anything else.
ErrorKind = Literal["failed", "refused", "cut_off", "invalid"]

# The thinking of the model counts towards this limit too.
MAX_TOKENS = 8000
CALL_SECONDS = 120.0

# What a verdict is as a number. `unknown` has none: it is neither a pass nor a fail.
NUMBERS: dict[Verdict, float | None] = {"pass": 1.0, "fail": 0.0, "unknown": None}


class Judgement(BaseModel):
    """The shape of a reply. Its JSON schema is what the model is told to reply with.

    The order of the fields is the order the model writes them in: it says what
    decides the answer first, and only then the verdict.
    """

    model_config = ConfigDict(extra="forbid")

    explanation: str
    verdict: Verdict


@dataclass(frozen=True)
class ToJudge:
    """One answer and what a verdict on it may rest on. `None` means not known."""

    # `repr=False` keeps the words out of the printed form.
    question: str | None = field(repr=False)
    answer: str = field(repr=False)
    spoken: bool | None
    earlier: Sequence[Exchange] | None = field(default=None, repr=False)
    asked_at: datetime | None = None
    # An empty list is not `None`: it says that no tool was called.
    tool_calls: Sequence[ToolCall] | None = field(default=None, repr=False)
    notes: Sequence[str] = field(default=(), repr=False)


@dataclass(frozen=True)
class Outcome:
    """What one call gave: either a verdict or the kind of its failure."""

    quality: Quality
    model: str
    prompt_version: str
    verdict: Verdict | None
    explanation: str | None = field(repr=False)
    error: ErrorKind | None
    tokens: CallTokens | None  # None when no message came


def load_prompts() -> dict[Quality, prompts.Prompt]:
    """The rubric of each quality, as its file has it now.

    A command loads all three before its first call, so that a prompt that cannot
    be read (`OSError`) costs nothing.
    """
    return {quality: prompts.load(f"judge-{quality}") for quality in QUALITIES}


def ask(
    client: anthropic.Anthropic,
    model: str,
    quality: Quality,
    prompt: prompts.Prompt,
    what: ToJudge,
) -> Outcome:
    """Ask the model about one quality of one answer. It blocks until the reply.

    A failure of the API is not raised but returned, so that the caller goes on
    with its other calls.
    """

    def failed(error: ErrorKind, tokens: CallTokens | None = None) -> Outcome:
        return Outcome(quality, model, prompt.version, None, None, error, tokens)

    try:
        # No retry: a command says which calls failed and is simply run again.
        message = client.with_options(timeout=CALL_SECONDS, max_retries=0).messages.create(
            model=model,
            max_tokens=MAX_TOKENS,
            system=prompt.text,
            output_config={
                "format": {"type": "json_schema", "schema": Judgement.model_json_schema()}
            },
            messages=[{"role": "user", "content": _data(quality, what)}],
        )
    except anthropic.AnthropicError:
        return failed("failed")
    except json.JSONDecodeError, UnicodeDecodeError:  # either of the two
        # A reply came that calls itself JSON and cannot be read as it.
        return failed("invalid")
    tokens = _tokens(message)
    if tokens is None:
        return failed("invalid")
    # The stop reason comes first: a reply that did not finish is not read at all.
    if message.stop_reason == "refusal":
        return failed("refused", tokens)
    if message.stop_reason == "max_tokens":
        return failed("cut_off", tokens)
    if message.stop_reason != "end_turn":
        return failed("invalid", tokens)
    try:
        judgement = _judgement(message)
    except ValidationError:
        return failed("invalid", tokens)
    return Outcome(
        quality, model, prompt.version, judgement.verdict, judgement.explanation, None, tokens
    )


def score_of(outcome: Outcome) -> Score:
    """The outcome as a score of a report. A failed call has the label `error`."""
    metadata = {"model": outcome.model, "prompt_version": outcome.prompt_version}
    if outcome.error is not None:
        metadata["error"] = outcome.error
    return Score(
        name=outcome.quality,
        annotator_kind="LLM",
        score=None if outcome.verdict is None else NUMBERS[outcome.verdict],
        label="error" if outcome.verdict is None else outcome.verdict,
        explanation=outcome.explanation,
        metadata=metadata,
    )


def _data(quality: Quality, what: ToJudge) -> str:
    """The user message: only what the verdict on this quality may rest on."""
    data: dict[str, object] = {
        "question": what.question,
        "earlier": None
        if what.earlier is None
        else [{"question": one.question, "answer": one.answer} for one in what.earlier],
        "asked_at": None if what.asked_at is None else what.asked_at.isoformat(),
        "spoken": what.spoken,
        "answer": what.answer,
    }
    if quality == "grounded":
        data["tool_calls"] = (
            None
            if what.tool_calls is None
            else [
                {
                    "name": call.name,
                    "arguments": dict(call.arguments),
                    "result": call.result,
                    # Said in words too, so that `null` is not read as "nothing found".
                    "result_known": call.result is not None,
                }
                for call in what.tool_calls
            ]
        )
    if quality == "helpful":
        data["notes"] = list(what.notes)
    return json.dumps(data, ensure_ascii=False)


def _tokens(reply: object) -> CallTokens | None:
    """The token counts of what the SDK returned, or `None` where it is no message.

    The SDK does not check what it received. From a proxy that answers 200 with
    something of its own it hands over a `str`, or a `Message` with parts
    missing. So `reply` is typed `object`, whatever the SDK's types promise, and
    the pattern matches only a message that states both counts.
    """
    match reply:
        case Message(usage=Usage(input_tokens=int(read), output_tokens=int(written))):
            return CallTokens(read, written)
    return None


def _judgement(message: Message) -> Judgement:
    """The reply's text read as a `Judgement`. Raises `ValidationError` if it is none."""
    # Blocks of other types, such as the model's thinking, are not part of the reply.
    said = "".join(block.text for block in message.content or [] if block.type == "text")
    return Judgement.model_validate_json(said)
