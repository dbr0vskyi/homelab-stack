"""The one model call that reads a finished conversation (conversation-reading.spec.md).

As for a check, the model is made to reply with JSON of a fixed shape, which
pydantic validates. A reading is never traced (READ-B27).
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Protocol

import anthropic
from anthropic.types import Message
from pydantic import BaseModel, ConfigDict, Field
from pydantic.config import JsonDict

from homespeaker import prompts
from homespeaker.agent import MAX_TOKENS
from homespeaker.marked.answers import Finding, Reason, SignKind, Verdict
from homespeaker.settings import Settings

# How long a reading may take (READ-B23).
READING_SECONDS = 60.0


class Asked(Protocol):
    """What a reading is told of one exchange."""

    @property
    def question(self) -> str: ...
    @property
    def answer(self) -> str: ...
    @property
    def spoken(self) -> bool: ...
    @property
    def interrupted(self) -> bool: ...


@dataclass(frozen=True)
class Remark:
    """The words that ended a talk, which have no answer (READ-B32 to READ-B34)."""

    # `repr=False`: what people said must not end up in a log (READ-B26).
    words: str = field(repr=False)
    asked_at: datetime


def _one_of(words: type[StrEnum]) -> JsonDict:
    return {"enum": [word.value for word in words]}


# The words below are plain `str`, and only the schema lists what is allowed. So a
# word on no list drops its own finding (READ-B15), not the whole reply.
class _Found(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer: int
    verdict: str = Field(json_schema_extra=_one_of(Verdict))
    kind: str = Field(json_schema_extra=_one_of(SignKind))
    reasons: list[Annotated[str, Field(json_schema_extra=_one_of(Reason))]]
    sign: int


class _Reading(BaseModel):
    """What the model found. Its JSON schema is what the model is told to reply with."""

    model_config = ConfigDict(extra="forbid")

    findings: list[_Found]
    conversation: str = Field(repr=False)


def _item(number: int, exchange: Asked | Remark) -> dict[str, object]:
    """One exchange or remark as the model is given it."""
    if isinstance(exchange, Remark):
        return {"number": number, "remark": exchange.words}
    return {
        "number": number,
        "question": exchange.question,
        "answer": exchange.answer,
        "spoken": exchange.spoken,
        "interrupted": exchange.interrupted,
    }


def call(
    client: anthropic.Anthropic, settings: Settings, exchanges: Sequence[Asked | Remark]
) -> Message:
    """Ask the model to read one conversation, its exchanges and remarks in the order given.

    It blocks until the reply, and raises what the SDK raises.
    """
    numbered = [_item(number, one) for number, one in enumerate(exchanges, start=1)]
    asked = json.dumps({"exchanges": numbered}, ensure_ascii=False)
    # No retry: a second try would not fit the time limit, and a lost reading costs nothing.
    return client.with_options(timeout=READING_SECONDS, max_retries=0).messages.create(
        model=settings.llm_model,
        max_tokens=MAX_TOKENS,
        system=prompts.load("conversation-reading").text,
        output_config={"format": {"type": "json_schema", "schema": _Reading.model_json_schema()}},
        messages=[{"role": "user", "content": asked}],
    )


def findings_of(
    message: Message, exchanges: Sequence[Asked | Remark], read_at: datetime
) -> dict[int, Finding]:
    """The findings of a reply that are kept, by the number of the answer they judge.

    `exchanges` are those the call was given. Raises `ValueError` when the reply
    holds no result.
    """
    if message.stop_reason != "end_turn":  # refused or cut off
        msg = "the reading's reply is not complete"
        raise ValueError(msg)
    said = "".join(block.text for block in message.content if block.type == "text")
    reading = _Reading.model_validate_json(said)
    # For each answer, the finding with the latest sign, the first of equal ones (READ-B20).
    latest: dict[int, _Found] = {}
    for found in reading.findings:
        if not _holds(found, exchanges):
            continue
        if found.answer not in latest or found.sign > latest[found.answer].sign:
            latest[found.answer] = found
    return {
        number: Finding(
            verdict=Verdict(found.verdict),
            kind=SignKind(found.kind),
            # A `good` finding holds no reason (READ-B19).
            reasons=[
                reason
                for reason in Reason
                if found.verdict == Verdict.BAD and reason in found.reasons
            ],
            sentence=reading.conversation,
            read_at=read_at,
        )
        for number, found in latest.items()
    }


def _holds(found: _Found, exchanges: Sequence[Asked | Remark]) -> bool:
    """Whether a finding's words are on the lists and its exchanges fit (READ-B15 to READ-B18).

    A remark is never the answer of a finding, and a sign may be one (READ-B34).
    """
    given = range(1, len(exchanges) + 1)
    if (
        found.verdict not in set(Verdict)
        or found.kind not in set(SignKind)
        or not set(found.reasons) <= set(Reason)
        or found.answer not in given
        or found.sign not in given
    ):
        return False
    answered = exchanges[found.answer - 1]
    if isinstance(answered, Remark):
        return False
    if found.kind == SignKind.INTERRUPTED:
        return found.sign == found.answer and answered.interrupted
    return found.sign > found.answer
