"""What answers the messages that the bot gets.

The bot knows only `Brain`: a function that takes an `Incoming` and gives a
`Reply`. `voice_agent` is one, made of the agent that answers the speaker.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import NamedTuple

from homespeaker import agent, tracing
from homespeaker.records import AskedFrom, FailedTurn, ModelCall, ToolCall
from homespeaker.settings import Settings
from homespeaker.voice import stages

APOLOGY = "Sorry, I cannot answer that at the moment."


@dataclass(frozen=True)
class Incoming:
    """A text that somebody approved sent."""

    text: str
    # The same for all messages of one chat, and different between chats.
    conversation: str
    source: str


class Failure(NamedTuple):
    """Where a question failed, and the kind of failure: never a text that could quote it."""

    stage: str
    kind: str


@dataclass(frozen=True)
class Reply:
    """The answer. After a failure, `text` says so in words fit to send."""

    text: str
    failure: Failure | None = None
    model_calls: tuple[ModelCall, ...] = ()
    tool_calls: tuple[ToolCall, ...] = ()


# Never raises for a question that fails. It may take minutes.
type Brain = Callable[[Incoming], Awaitable[Reply]]


def voice_agent(settings: Settings) -> Brain:
    """The agent of the speaker. It answers each message on its own, with no memory."""
    client = agent.make_client(settings)
    sending: set[asyncio.Task[None]] = set()

    async def answer(message: Incoming) -> Reply:
        turn = (await stages.answer(message.text, settings=settings, client=client)).turn
        # Beside the answer: nobody should wait for Phoenix.
        trace = asyncio.create_task(
            asyncio.to_thread(
                tracing.send_trace, message.text, turn, settings, source=AskedFrom.TELEGRAM
            )
        )
        sending.add(trace)
        trace.add_done_callback(sending.discard)
        if isinstance(turn, FailedTurn):
            # Before the colon: after it may be a provider's message.
            kind = turn.failed_call.cause.split(":", 1)[0]
            return Reply(APOLOGY, Failure(stages.AGENT, kind), turn.model_calls, turn.tool_calls)
        return Reply(turn.answer, None, turn.model_calls, turn.tool_calls)

    return answer
