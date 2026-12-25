"""What a reply carries of the basis of its answer: the tool calls and the previous exchange.

The check of an answer is given both. Each text is masked for keys first and cut
after, so that no part of a key is left. Only the brain's service imports this
module: it loads LangChain.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import replace

import pydantic
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from homespeaker.brain.client import LINE_BYTES
from homespeaker.brain.messages import REPLY_TEXT_CHARS, Reply, reply_to_line
from homespeaker.brain.web_addresses import UNFINISHED
from homespeaker.conversation import Exchange
from homespeaker.records import ToolCall
from homespeaker.redaction import redact
from homespeaker.settings import Settings

# The time that the brain puts before a message's words (BRAIN-B34).
_TIME = re.compile(r"^\[[^\]]*\] ")

_CALL = pydantic.TypeAdapter(ToolCall)


def _masked_and_cut(text: str, settings: Settings) -> str:
    return redact(text, settings)[:REPLY_TEXT_CHARS]


def sent_calls(calls: Sequence[ToolCall], settings: Settings) -> tuple[ToolCall, ...]:
    """The tool calls as a reply holds them."""
    return tuple(
        replace(
            call,
            name=redact(call.name, settings),
            arguments={  # the recorder gives every value as text
                key: _masked_and_cut(str(value), settings) for key, value in call.arguments.items()
            },
            output=_masked_and_cut(call.output, settings),
        )
        for call in calls
    )


def previous_exchange(messages: Sequence[BaseMessage], settings: Settings) -> Exchange | None:
    """The question and answer with which a chat's memory ends, if it ends with both.

    A message that was sent without being asked for, such as a reminder, ends it
    with neither.
    """
    if not messages or not isinstance(last := messages[-1], AIMessage):
        return None
    reason = last.response_metadata.get("stop_reason")
    unfinished = reason is None and last.text.startswith(UNFINISHED)
    if reason != "end_turn" and not unfinished:
        return None
    # The last turn: a turn that was paused and continued is several replies in a row.
    turn: list[AIMessage] = []
    for message in reversed(messages):
        if not isinstance(message, AIMessage) or (turn and message.tool_calls):
            break
        turn.insert(0, message)
    answer = "".join(message.text for message in turn).strip()
    asked = next((m for m in reversed(messages[: -len(turn)]) if isinstance(m, HumanMessage)), None)
    question = _TIME.sub("", str(asked.text), count=1) if asked else ""
    if not question or not answer:
        return None
    return Exchange(_masked_and_cut(question, settings), _masked_and_cut(answer, settings))


def earlier_was_cut(messages: Sequence[BaseMessage], earlier: Exchange | None) -> bool:
    """Whether a chat's memory holds more questions than the answer is kept with.

    An answer is kept with `earlier` alone, while its model was given the whole memory.
    """
    asked = sum(isinstance(message, HumanMessage) for message in messages)
    return asked > (0 if earlier is None else 1)


def earlier_given(messages: Sequence[BaseMessage]) -> int:
    """How many earlier exchanges a chat's memory holds: the questions the person asked.

    A summary of a long chat is a `HumanMessage` too, but nobody asked it, and a
    message sent unasked, such as a reminder, has no question before it.
    """
    return sum(
        isinstance(message, HumanMessage) and "lc_source" not in message.additional_kwargs
        for message in messages
    )


def fitted(reply: Reply, limit: int) -> Reply:
    """The reply with as many of its first tool calls as fit in a line of `limit` bytes."""
    if len(reply_to_line(reply)) <= limit:
        return reply
    without = replace(reply, tool_calls=(), every_tool_call=False)
    room = limit - len(reply_to_line(without))
    kept = 0
    for call in reply.tool_calls:
        room -= len(_CALL.dump_json(call)) + 1  # and its comma
        if room < 0:
            break
        kept += 1
    return replace(without, tool_calls=reply.tool_calls[:kept])


def with_basis(
    reply: Reply, calls: Sequence[ToolCall], earlier: Exchange | None, settings: Settings
) -> Reply:
    """The reply of a run that has ended, with what its answer rests on."""
    whole = replace(
        reply,
        tool_calls=sent_calls(calls, settings),
        every_tool_call=True,
        earlier=earlier,
    )
    return fitted(whole, LINE_BYTES)
