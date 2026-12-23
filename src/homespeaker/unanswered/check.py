"""The one model call that judges an answered question (question-cases.spec.md).

The model is made to reply with JSON of a fixed shape ("structured output"), which
pydantic then validates. A check is never traced (CASE-B25).
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

import anthropic
from anthropic.types import Message
from pydantic import BaseModel, ConfigDict, Field, model_validator

from homespeaker.agent import MAX_TOKENS
from homespeaker.conversation import Exchange
from homespeaker.settings import Settings
from homespeaker.unanswered.cases import Ability, Cause

INSTRUCTIONS_PATH = Path(__file__).with_name("instructions.md")
# How long a check may take (CASE-B13).
CHECK_SECONDS = 30.0


class Verdict(BaseModel):
    """What the model found. Its JSON schema is what the model is told to reply with."""

    model_config = ConfigDict(extra="forbid")

    answered: bool
    # Only the causes a check may give (CASE-B11), not those found by rule.
    cause: (
        Literal[Cause.COULD_NOT_HELP, Cause.LACKED, Cause.MISUNDERSTOOD, Cause.CONTRADICTED] | None
    )
    ability: Ability | None
    explanation: str = Field(repr=False)

    @model_validator(mode="after")
    def _not_answered_says_why(self) -> Verdict:
        if not self.answered and (self.cause is None or self.ability is None):
            msg = "a question that is not answered needs a cause and an ability"
            raise ValueError(msg)
        return self


def call(
    client: anthropic.Anthropic,
    settings: Settings,
    question: str,
    answer: str,
    tool_results: Sequence[tuple[str, str]],
    earlier: Exchange | None,
    *,
    spoken: bool,
    at_limit: bool = False,
    every_tool_call: bool = True,
) -> Message:
    """Ask the model to judge one answer. `tool_results` are (tool name, result) pairs.

    Without `every_tool_call`, the answer may rest on more calls than those.

    It blocks until the reply, and raises what the SDK raises.
    """
    tools = [{"name": name, "result": result} for name, result in tool_results]
    asked: dict[str, object] = {
        "earlier": None
        if earlier is None
        else {"question": earlier.question, "answer": earlier.answer},
        "question": question,
        "spoken": spoken,
        # `null`, not `[]`: an empty list says that no tool was used.
        "tools": tools if tools or every_tool_call else None,
        "answer": answer,
    }
    if not every_tool_call:  # only then, as for `limit_reached` below
        asked["tools_incomplete"] = True
    if at_limit:  # only then, so that every other check sends the same JSON as before
        asked["limit_reached"] = True
    # No retry: a second try would not fit the time limit, and a lost check costs nothing.
    return client.with_options(timeout=CHECK_SECONDS, max_retries=0).messages.create(
        model=settings.llm_model,
        max_tokens=MAX_TOKENS,
        system=INSTRUCTIONS_PATH.read_text(encoding="utf-8"),
        output_config={"format": {"type": "json_schema", "schema": Verdict.model_json_schema()}},
        messages=[{"role": "user", "content": json.dumps(asked, ensure_ascii=False)}],
    )


def verdict_of(message: Message) -> Verdict:
    """The verdict of a reply. Raises `ValueError` when the reply holds none."""
    if message.stop_reason != "end_turn":  # refused or cut off
        msg = "the check's reply is not complete"
        raise ValueError(msg)
    said = "".join(block.text for block in message.content if block.type == "text")
    return Verdict.model_validate_json(said)
