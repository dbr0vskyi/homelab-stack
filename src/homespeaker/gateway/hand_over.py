"""A spoken question that the quick agent hands over to the brain (voice-hand-over.spec.md).

The agent's turn ends at its `ask_smart_agent` tool, and `reply_to` then finds
what the speaker says. The brain is asked in a task of its own, so that the turn
can cancel the question by cancelling the task. `outcome` tells the turn, once it
has ended, what both agents did.

Of the brain only its client is imported: the gateway must not load its libraries.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from homespeaker import tracing
from homespeaker.brain.client import Incoming, Reply, Source, ask
from homespeaker.hand_over_tool import ask_smart_agent
from homespeaker.records import FailedTurn, StageTime, ToolCall, TurnResult
from homespeaker.voice import stages

if TYPE_CHECKING:  # `turn.py` imports this module
    from homespeaker.gateway.turn import Turn

# Said at once for a question that is handed over. Its audio is made at start.
WORDS = "Let me check."
# How long the brain may take before it answers later, by Telegram.
WAIT_SECONDS = 12.0
# What is kept of the turn's time for making the reply's audio.
SPEAK_SECONDS = 2.0
# The brain's name for every spoken conversation.
CONVERSATION = "speaker"

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class HandOverRecord:
    """What became of a turn's hand-over, in no words of the question or the answer."""

    handed_over: bool = False
    pending: bool = False
    failed: bool = False


def _unreachable(reply: Reply) -> bool:
    # The client's own stage: the brain's service never names it.
    return reply.failure is not None and reply.failure.stage == "connection"


async def _ask_brain(turn: Turn, question: str, wait_seconds: float) -> Reply:
    """Ask the brain once, and note and log how that ended."""
    started = time.monotonic()
    ending = "cancelled"
    try:
        incoming = Incoming(question, CONVERSATION, Source.VOICE, turn.earlier)
        # Without the key the turn sends no trace, so there is none to join.
        if turn.parts.settings.phoenix_api_key is not None:
            # Chosen now, so that neither program waits for the other's trace.
            turn.trace_context = tracing.new_trace_context()
            incoming = replace(
                incoming,
                trace_context=turn.trace_context.traceparent(),
                session_name=turn.session,
            )
        reply = await ask(incoming, wait_seconds=wait_seconds)
        failed = reply.failure is not None
        turn.hand_over_record = HandOverRecord(True, reply.pending, failed)
        if reply.failure is not None and _unreachable(reply):
            logger.warning(
                "The brain cannot be reached: %s, %s", reply.failure.stage, reply.failure.kind
            )
        ending = "pending" if reply.pending else "failed" if failed else "answered"
        return reply
    finally:
        waited = time.monotonic() - started
        logger.info("A question was handed over: after %.1f s %s", waited, ending)


async def reply_to(turn: Turn, question: str) -> str | stages.Answered | None:
    """Ask the brain about a handed-over question and return what to say.

    A string is the brain's reply. When the brain cannot be reached, it is instead
    what the quick agent answered when asked again. `None` means that the turn is
    over and nothing is to be said.
    """
    turn.hand_over_record = HandOverRecord(handed_over=True)
    wait_seconds = max(0.0, min(WAIT_SECONDS, turn.seconds_left() - SPEAK_SECONDS))
    # Eager: it starts at once, so even a question cancelled at once is logged.
    turn.brain = asyncio.Task(
        _ask_brain(turn, question, wait_seconds),
        loop=asyncio.get_running_loop(),
        eager_start=True,
    )
    turn.say_first(turn.parts.let_me_check)
    # `wait`, not `await`: a cancelled question is not an error of this turn.
    await asyncio.wait([turn.brain])
    if turn.brain.cancelled() or turn.answer_closed:
        return None
    reply = turn.brain.result()
    if _unreachable(reply):
        # As without a brain: no hand-over tool and no line about it.
        turn.second = stages.answer(
            question,
            settings=turn.parts.settings,
            client=turn.parts.client,
            earlier=turn.earlier,
        )
        return await asyncio.shield(turn.second)
    # A pending reply says so in `spoken`, or else in `text`.
    spoken = (reply.spoken or reply.text) if reply.pending else reply.spoken
    logger.debug("Reply: %s", spoken)
    if reply.failure is None and spoken:
        turn.answer_is(spoken)
    return spoken


async def outcome(
    turn: Turn, answered: stages.Answered
) -> tuple[TurnResult | FailedTurn, list[StageTime], Reply | None]:
    """What the agents did in an ended turn: their calls, their times and the brain's reply.

    The reply is `None` when the brain was not asked or none arrived.
    """
    reply = None
    if turn.brain is not None:
        await asyncio.wait([turn.brain])
        if not turn.brain.cancelled() and turn.brain.exception() is None:
            reply = turn.brain.result()
    if turn.second is None:
        return answered.turn, [answered.time], reply
    second = await turn.second
    both = replace(
        second.turn,
        model_calls=(*answered.turn.model_calls, *second.turn.model_calls),
        tool_calls=(*answered.turn.tool_calls, *second.turn.tool_calls),
    )
    return both, [answered.time, second.time], reply


def given(
    done: TurnResult | FailedTurn | None, reply: Reply | None
) -> tuple[str | None, tuple[ToolCall, ...]]:
    """The answer the person was given, or `None`, and the tool calls it rests on.

    The tool that hands over returns nothing, so its call is given the brain's
    whole reply as its result: a check then sees what the spoken words rest on.
    The brain's own tool calls follow it.
    """
    if done is None:
        return None, ()
    if isinstance(done, FailedTurn):
        return None, done.tool_calls
    if not done.handed_over:
        return done.answer, done.tool_calls
    if reply is None:
        return None, done.tool_calls
    calls = tuple(
        replace(call, output=reply.text) if call.name == ask_smart_agent.__name__ else call
        for call in done.tool_calls
    )
    return reply.spoken or reply.text, (*calls, *reply.tool_calls)


def every_call_known(done: TurnResult | FailedTurn | None, reply: Reply | None) -> bool:
    """Whether the calls that `given` returns are all that were made for the answer.

    Only a handed-over question rests on calls of the brain, which its reply may
    not name, or not all of them.
    """
    if not isinstance(done, TurnResult) or not done.handed_over:
        return True
    return reply is not None and reply.every_tool_call
