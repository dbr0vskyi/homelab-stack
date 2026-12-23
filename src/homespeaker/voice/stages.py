"""The three stages of a spoken question, each with the time it took (TURN-B21).

The gateway and `voice-check` share these. Nothing here sends a trace: the
caller gives the times to `tracing.send_trace`.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator, Callable, Sequence
from typing import NamedTuple

import anthropic

from homespeaker.agent import ModelCallError, default_tools, run_turn
from homespeaker.conversation import Exchange
from homespeaker.records import FailedModelCall, FailedTurn, StageTime, TurnResult
from homespeaker.settings import Settings
from homespeaker.voice.speech_to_text import Transcriber
from homespeaker.voice.text_to_speech import Synthesizer

SPEECH_TO_TEXT = "speech-to-text"
AGENT = "agent"
TEXT_TO_SPEECH = "text-to-speech"


class Answered(NamedTuple):
    """What the agent did with a question, and how long it took."""

    turn: TurnResult | FailedTurn
    time: StageTime


async def transcribe(transcriber: Transcriber, pcm: bytes) -> tuple[str, StageTime]:
    """The words of the recording, "" when there are none."""
    started = time.time_ns()
    transcript = await transcriber.transcribe(pcm)
    return transcript, StageTime(SPEECH_TO_TEXT, started, time.time_ns())


def answer(
    question: str,
    *,
    settings: Settings,
    client: anthropic.Anthropic,
    earlier: Sequence[Exchange] = (),
    hand_over: Callable[..., object] | None = None,
    lines: Sequence[str] = (),
    follow_up: bool = False,
    on_tool_call: Callable[[], None] | None = None,
) -> asyncio.Task[Answered]:
    """Ask the agent in a task of its own, which never raises for a failed turn.

    A caller that may be cancelled awaits `asyncio.shield(task)` and keeps the
    task: the agent then goes on, and its outcome can still be traced.
    `hand_over`, `lines`, `follow_up` and `on_tool_call` are those of `run_turn`;
    the last is called from the agent's thread.
    """
    return asyncio.create_task(
        _answer(question, settings, client, earlier, hand_over, lines, follow_up, on_tool_call)
    )


async def _answer(
    question: str,
    settings: Settings,
    client: anthropic.Anthropic,
    earlier: Sequence[Exchange],
    hand_over: Callable[..., object] | None,
    lines: Sequence[str],
    follow_up: bool,
    on_tool_call: Callable[[], None] | None,
) -> Answered:
    started = time.time_ns()
    turn: TurnResult | FailedTurn
    try:
        # In a thread: the agent blocks, and audio has to keep moving meanwhile.
        turn = await asyncio.to_thread(
            run_turn,
            question,
            settings=settings,
            client=client,
            tools=default_tools(settings),
            earlier=earlier,
            hand_over=hand_over,
            lines=lines,
            follow_up=follow_up,
            on_tool_call=on_tool_call,
        )
    except ModelCallError as error:
        turn = error.turn
    except Exception as error:
        # Only the type: the message could quote the question (TURN-B20).
        failed = FailedModelCall(
            model=settings.llm_model,
            cause=type(error).__name__,
            started_ns=started,
            ended_ns=time.time_ns(),
        )
        turn = FailedTurn(failed_call=failed, tool_calls=(), model_calls=())
    return Answered(turn, StageTime(AGENT, started, time.time_ns()))


async def speak(
    synthesizer: Synthesizer, text: str, *, times: list[StageTime]
) -> AsyncIterator[bytes]:
    """The audio of `text`, one piece per sentence.

    The stage's time is added to `times` when the speaking ends, also when it
    fails or is stopped. It counts only the making of the audio, not what the
    caller does with a piece, such as sending it at the pace it plays.
    """
    pieces = aiter(synthesizer.speak(text))
    started = time.time_ns()
    spent = 0
    try:
        while True:
            asked = time.time_ns()
            try:
                piece = await anext(pieces)
            except StopAsyncIteration:
                return
            finally:
                spent += time.time_ns() - asked
            yield piece
    finally:
        times.append(StageTime(TEXT_TO_SPEECH, started, started + spent))
