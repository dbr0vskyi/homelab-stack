"""What goes to the smart agent and what comes back.

One request and one reply travel as a line of JSON each. Pydantic turns the
dataclasses below into JSON and checks what arrives.
"""

from __future__ import annotations

from dataclasses import field
from enum import StrEnum
from typing import Annotated

import pydantic
from pydantic.dataclasses import dataclass

from homespeaker.conversation import Exchange
from homespeaker.records import ModelCall, ToolCall

NOT_REACHED = "Sorry, I can't be reached at the moment. Please try again in a minute."
AT_LIMIT = "A limit was reached, so this answer may be incomplete."
# What a message about a background task starts with.
TASK_LEAD = "Your request: "
# What a chat gets later when the run of a pending question ended without an answer.
COULD_NOT_FINISH = "Sorry, I could not finish that. Please try again."
COULD_NOT_ANSWER = "Sorry, I could not answer that. Please try again."
NOT_FINISHED = "Sorry, the work was not finished: I was stopped. Please ask again."

# The most of an argument, a result or a text of the memory that a reply holds.
REPLY_TEXT_CHARS = 2000


def with_limit_note(answer: str, at_limit: bool) -> str:
    """An answer as it is sent in text: it says so where a limit was reached (BLIM-B25)."""
    return f"{answer}\n\n{AT_LIMIT}" if at_limit else answer


def voice_parts(answer: str, at_limit: bool) -> tuple[str, str]:
    """The spoken part of a voice answer and the text of its reply.

    What stands before the first empty line is spoken, what follows it is the
    text. An answer without one is both.
    """
    spoken, _, full = answer.partition("\n\n")
    text = with_limit_note(full.strip() or spoken, at_limit)
    spoken = spoken.strip()
    if at_limit:
        stop = "" if spoken.endswith((".", "!", "?")) else "."
        spoken = f"{spoken}{stop} {AT_LIMIT}"
    return spoken, text


class Source(StrEnum):
    """Where a message comes from. It decides what the agent may do (BRAIN-B8)."""

    VOICE = "voice"
    TELEGRAM = "telegram"


def _text_or_nothing(value: object) -> str | None:
    """Leave out a value that is not text, so that it never makes a request unreadable."""
    return value if isinstance(value, str) else None


# Only the kind of the value is checked here; its form is checked where it is used.
_OptionalText = Annotated[str | None, pydantic.BeforeValidator(_text_or_nothing)]


@dataclass(frozen=True)
class Incoming:
    """A message for the agent."""

    text: str
    # A stable name of the chat. What was said is remembered under it, for text only.
    conversation: str
    source: Source
    # For voice, which the agent does not remember: what was said just before.
    earlier: tuple[Exchange, ...] = ()
    # Where the caller's trace is, and the session of its spoken conversation
    # (TRACE-B6, TRACE-B10). Only the run's trace reads them.
    trace_context: _OptionalText = field(default=None, repr=False)
    session_name: _OptionalText = field(default=None, repr=False)


@dataclass(frozen=True)
class Failure:
    """Where a run failed and what kind of failure it was, never an error's own text."""

    stage: str
    kind: str


@dataclass(frozen=True)
class Reply:
    """What the agent has to say. `text` can always be shown to the person."""

    text: str
    # For voice: at most a few words that can be read aloud. Empty for text.
    spoken: str = ""
    # The work goes on, and its result is sent through Telegram.
    pending: bool = False
    failure: Failure | None = None
    model_calls: tuple[ModelCall, ...] = ()
    # The tools of the run, their texts cut. `repr=False` keeps the words out of
    # the printed form.
    tool_calls: tuple[ToolCall, ...] = field(default=(), repr=False)
    # Whether `tool_calls` holds every one. Not said means that it may not.
    every_tool_call: bool = False
    # For text: the question and answer that the chat's memory ended with.
    earlier: Exchange | None = field(default=None, repr=False)


@dataclass(frozen=True)
class Request:
    """One line sent to the agent's socket."""

    # `None` asks only whether the agent is ready.
    incoming: Incoming | None = None
    wait_seconds: float | None = None
    # From `homespeaker think`, whose conversation has no reminders.
    terminal: bool = False


_REQUEST = pydantic.TypeAdapter(Request)
_REPLY = pydantic.TypeAdapter(Reply)


def request_to_line(request: Request) -> bytes:
    return _REQUEST.dump_json(request) + b"\n"


def request_from_line(line: bytes) -> Request:
    return _REQUEST.validate_json(line)


def reply_to_line(reply: Reply) -> bytes:
    return _REPLY.dump_json(reply) + b"\n"


def reply_from_line(line: bytes) -> Reply:
    return _REPLY.validate_json(line)


def failed(text: str, stage: str, kind: str) -> Reply:
    """A reply that only says that something went wrong. Voice says the same words."""
    return Reply(text=text, spoken=text, failure=Failure(stage, kind))
