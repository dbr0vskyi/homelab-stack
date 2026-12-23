"""Answer one question with the Claude model and the tools (text-agent.spec.md).

A turn is a short loop: call the model, and while it asks for tools, run them
and call it again with their results. `run_turn` is what a program calls. It
sends nothing to Phoenix: the program calls `tracing.send_trace` with what the
turn returned, once the user has the answer (AGT-B23).
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import datetime
from typing import cast

import anthropic
from anthropic.types import Message, MessageParam, ToolParam, ToolResultBlockParam

from homespeaker import prompts
from homespeaker.clock import current_date_and_time_tool, utc_now
from homespeaker.conversation import Exchange
from homespeaker.hand_over_tool import INSTRUCTION_LINE
from homespeaker.records import (
    Carried,
    FailedModelCall,
    FailedTurn,
    ModelCall,
    ToolCall,
    TurnResult,
)
from homespeaker.redaction import redact
from homespeaker.settings import Settings
from homespeaker.spoken_lines import SPEECH_RECOGNITION_LINE
from homespeaker.tools import ToolRegistry
from homespeaker.trams.board import DepartureBoard, next_departures
from homespeaker.trams.tool import tram_departures_tool
from homespeaker.weather.forecast import WeatherSource, open_meteo_weather
from homespeaker.weather.tool import weather_tool

# The model's thinking counts too: for a long departure board alone it took up to 865.
MAX_TOKENS = 4096
# AGT-B21: the longest silence from the API, not the longest reply. One number
# limits each step apart: connecting, sending, and every wait for more bytes.
TRY_TIMEOUT_SECONDS = 15.0
MAX_RETRIES = 1  # AGT-B22: one retry gets over a short network fault
MAX_TOOL_ROUNDS = 5  # AGT-B13
MAX_ERROR_LENGTH = 200
COULD_NOT_FINISH = "Sorry, I could not finish that."
# AGT-B60: added after the instructions for a message heard without the wake word.
# This wording was tried with the real model, so change it only with a new try.
FOLLOW_UP_INSTRUCTIONS = (
    "The last message was heard without the wake word, right after your last answer. "
    "It may be meant for you, or it may be a television, a radio or people talking to "
    "each other.\n"
    "Answer it when it goes on from your last answer, or when it asks for something you "
    "can give: a fact, an idea, an opinion or what a tool finds. A question or request "
    "about this home or the people in it, which you cannot see or touch, was said to "
    "somebody else. So was a question about what the listener saw, did or plans to do. "
    "When it is not meant for you, or you cannot tell, write only the word SILENT and "
    "call no tool.\n"
)
# The names a trace gives the lines that a caller adds (TRACE-B15).
_LINE_NAMES = {
    SPEECH_RECOGNITION_LINE: prompts.SPEECH_RECOGNITION,
    INSTRUCTION_LINE: prompts.HAND_OVER,
}


class ModelCallError(Exception):
    """A call to the model failed. The message is one line that holds no key.

    `turn` is what the turn did until then, so that a caller can still trace it.
    """

    def __init__(self, turn: FailedTurn) -> None:
        super().__init__(turn.failed_call.cause)
        self.turn = turn


def make_client(settings: Settings) -> anthropic.Anthropic:
    """Build the Claude API client, with limits short enough for someone who waits.

    The SDK's own limits are 10 minutes and two retries.
    """
    key = settings.anthropic_api_key
    return anthropic.Anthropic(
        api_key=key.get_secret_value() if key else None,
        timeout=TRY_TIMEOUT_SECONDS,
        max_retries=MAX_RETRIES,
    )


def default_tools(
    settings: Settings,
    *,
    now: Callable[[], datetime] = utc_now,
    departures: Callable[[str, str | None], DepartureBoard] = next_departures,
    weather: WeatherSource | None = None,
) -> ToolRegistry:
    """The tools the agent is given. An evaluation passes its own clock, departures and weather."""
    if weather is None:
        weather = open_meteo_weather(settings)
    return ToolRegistry(
        [
            current_date_and_time_tool(settings.timezone, now),
            tram_departures_tool(departures),
            weather_tool(weather, settings.timezone, now),
        ]
    )


def read_instructions(lines: Sequence[str] = ()) -> str:
    """The voice agent's prompt, followed by each of `lines` on a line of its own (AGT-B5)."""
    instructions, _ = _instructions(lines)
    return instructions


def _instructions(lines: Sequence[str]) -> tuple[str, list[Carried]]:
    """The instructions, and what they hold, in their order, for the trace.

    The prompt is read on every call, so an edit takes effect without a restart.
    """
    prompt = prompts.load("voice-agent")
    carried = [prompt.carried]
    carried += [
        prompts.added_line(_LINE_NAMES[line], line) for line in lines if line in _LINE_NAMES
    ]
    return prompt.text + "".join(f"{line}\n" for line in lines), carried


def run_turn(
    question: str,
    *,
    settings: Settings,
    client: anthropic.Anthropic,
    tools: ToolRegistry,
    earlier: Sequence[Exchange] = (),
    hand_over: Callable[..., object] | None = None,
    lines: Sequence[str] = (),
    follow_up: bool = False,
    on_tool_call: Callable[[], None] | None = None,
) -> TurnResult:
    """Answer the question and return the answer with what was done to reach it.

    `earlier` are the latest exchanges before this question, oldest first. The
    model is sent each of them before the question (AGT-B40). `follow_up` says
    that the question was heard without the wake word (AGT-B60). `on_tool_call`
    is called just before each tool runs, so that the caller knows of it even
    while the turn still goes on.

    `hand_over` is one more tool, for this turn only (AGT-B53). Once it has run
    without failing, the turn ends with no answer and is marked as handed over
    (AGT-B54). `lines` are added to the instructions of this turn, each on a
    line of its own (AGT-B5).

    Raises `ModelCallError` when a model call fails.
    """
    started = time.monotonic()
    instructions, carried = _instructions(lines)
    if follow_up:
        instructions += FOLLOW_UP_INSTRUCTIONS
        carried.append(prompts.added_line(prompts.FOLLOW_UP, FOLLOW_UP_INSTRUCTIONS))
    if hand_over:
        tools = tools.with_tool(hand_over)
    handed_over = False
    messages: list[MessageParam] = []
    for exchange in earlier:
        messages.append({"role": "user", "content": exchange.question})
        messages.append({"role": "assistant", "content": exchange.answer})
    messages.append({"role": "user", "content": question})
    model_calls: list[ModelCall] = []
    tool_calls: list[ToolCall] = []
    rounds = 0

    while True:
        called = _call_model(client, settings, instructions, tuple(carried), messages, tools)
        if isinstance(called, FailedModelCall):
            raise ModelCallError(
                FailedTurn(
                    failed_call=called,
                    tool_calls=tuple(tool_calls),
                    model_calls=tuple(model_calls),
                )
            )
        reply, model_call = called
        model_calls.append(model_call)
        if reply.stop_reason == "end_turn":
            said = "".join(block.text for block in reply.content if block.type == "text")
            # A reply without words is no answer: never read out a blank line.
            answer = said.strip() or COULD_NOT_FINISH
            break
        # Any other reason but a tool request means the reply was refused or cut
        # off, so neither its words nor its tool requests are complete.
        if reply.stop_reason != "tool_use" or rounds == MAX_TOOL_ROUNDS:
            answer = COULD_NOT_FINISH
            break
        rounds += 1

        results: list[ToolResultBlockParam] = []
        first_of_reply = len(tool_calls)
        for block in reply.content:
            if block.type != "tool_use":
                continue
            if on_tool_call:
                on_tool_call()
            call_started = time.time_ns()
            output, failed = tools.run(block.name, block.input)
            call_ended = time.time_ns()
            if failed:
                # Redact before cutting, so that no half of a key survives the cut.
                output = redact(output, settings)[:MAX_ERROR_LENGTH]
            results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    # The model gets a tool's value as it is; only the record is redacted.
                    "content": output,
                    "is_error": failed,
                }
            )
            tool_calls.append(
                ToolCall(
                    name=block.name,
                    arguments={k: _redact_value(v, settings) for k, v in block.input.items()},
                    output=redact(output, settings),
                    failed=failed,
                    started_ns=call_started,
                    ended_ns=call_ended,
                )
            )
            if hand_over and block.name == hand_over.__name__ and not failed:
                handed_over = True
        # Only now, so that every other call of this reply has run too.
        if handed_over:
            # The turn ends here, so no model call gets the results of this reply.
            tool_calls[first_of_reply:] = [
                replace(call, sent=False) for call in tool_calls[first_of_reply:]
            ]
            answer = ""
            break
        messages.append({"role": "assistant", "content": reply.content})
        messages.append({"role": "user", "content": results})

    return TurnResult(
        answer=redact(answer, settings),
        tool_calls=tuple(tool_calls),
        model_calls=tuple(model_calls),
        seconds=time.monotonic() - started,
        handed_over=handed_over,
    )


def _call_model(
    client: anthropic.Anthropic,
    settings: Settings,
    instructions: str,
    carried: tuple[Carried, ...],
    messages: list[MessageParam],
    tools: ToolRegistry,
) -> tuple[Message, ModelCall] | FailedModelCall:
    """Make one model call and return the reply with its record, or the record of the failure."""
    started = time.time_ns()
    try:
        reply = client.messages.create(
            model=settings.llm_model,
            max_tokens=MAX_TOKENS,
            system=instructions,
            tools=cast(list[ToolParam], tools.definitions()),
            messages=messages,
        )
    except Exception as error:
        # Returned, not raised: an exception raised here would carry the original
        # error, which may hold a key, into tracebacks.
        return FailedModelCall(
            model=settings.llm_model,
            cause=" ".join(redact(_cause(error), settings).split()),
            started_ns=started,
            ended_ns=time.time_ns(),
            carried=carried,
        )
    record = ModelCall(
        model=settings.llm_model,
        input_tokens=reply.usage.input_tokens,
        output_tokens=reply.usage.output_tokens,
        started_ns=started,
        ended_ns=time.time_ns(),
        carried=carried,
    )
    return reply, record


def _cause(error: Exception) -> str:
    """Say why a model call failed."""
    # The first two are checked first: each is a narrower kind of the SDK's errors.
    if isinstance(error, anthropic.AuthenticationError):
        return "the Claude API rejected the key"
    if isinstance(error, anthropic.APIConnectionError):  # time limits included
        return "the Claude API cannot be reached"
    if isinstance(error, anthropic.APIStatusError):
        return f"the Claude API answered {error.status_code}: {error.message}"
    return f"{type(error).__name__}: {error}"


def _redact_value(value: object, settings: Settings) -> object:
    """Redact every string of a tool argument, nested ones too."""
    if isinstance(value, str):
        return redact(value, settings)
    if isinstance(value, list):
        return [_redact_value(item, settings) for item in value]
    if isinstance(value, dict):
        return {key: _redact_value(item, settings) for key, item in value.items()}
    return value
