"""What `homespeaker eval` puts between the agent and the evaluation harness.

The harness (`homespeaker.evaluation`) knows nothing about the agent: it calls a
function with a question and its earlier exchanges and checks what the function
returns. That function is made here (agent-evaluation.spec.md).
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import anthropic

from homespeaker import prompts
from homespeaker.agent import ModelCallError, default_tools, run_turn
from homespeaker.conversation import Exchange
from homespeaker.evaluation.cases import CaseFile
from homespeaker.evaluation.interface import (
    AgentResult,
    AnswerFunction,
    CallTokens,
    RunFailedError,
    ToolCall,
)
from homespeaker.evaluation.report import Comparison, Price
from homespeaker.fixed_trams import FIXED_NOW, fixed_departures
from homespeaker.fixed_weather import fixed_weather
from homespeaker.hand_over_tool import ask_smart_agent
from homespeaker.settings import Settings
from homespeaker.spoken_lines import SPOKEN_LINES
from homespeaker.tools import ToolRegistry
from homespeaker.tracing import send_trace

# All from the working directory, as `.env` is: run `eval` in the repository.
SUITES_PATH = Path("evals")
REPORT_PATH = Path("evals/reports/latest.json")  # of the latest evaluation of any suite
SUITE_REPORTS_PATH = Path("evals/reports/suites")  # the latest one of each suite

# The name a suite gives to the lines that a spoken question adds.
_SPOKEN_LINES_NAME = "spoken-lines"


class BrainPart(StrEnum):
    """The part of the smart agent that a suite of the brain runs (BEV-B1)."""

    CHAT = "chat"
    BACKGROUND = "background"
    RESEARCHER = "researcher"
    VOICE = "voice"


# The sets of prompts that make a suite one of the brain, and the part each runs.
_BRAIN_SETS = {
    frozenset({"chat-agent", "chat-tasks"}): BrainPart.CHAT,
    frozenset({"background-task"}): BrainPart.BACKGROUND,
    frozenset({"researcher"}): BrainPart.RESEARCHER,
    frozenset({"voice-research"}): BrainPart.VOICE,
}
_BRAIN_PROMPTS = frozenset[str]().union(*_BRAIN_SETS)
# The names that a suite may list under `prompts`: what an evaluation knows how to measure.
_MEASURED_PROMPTS = (
    "voice-agent",
    _SPOKEN_LINES_NAME,
    "chat-agent",
    "chat-tasks",
    "background-task",
    "researcher",
    "voice-research",
)

# US dollars per million tokens. From
# https://platform.claude.com/docs/en/about-claude/pricing, read on 2026-12-22.
# In the order of `Price`: input, output, cache read, 5-minute write, 1-hour write.
# `long_prompt` holds the prices of a call with more than 100,000 input tokens,
# for a model that asks more for one (JRN-B17).
# A model that is not listed is reported without a cost.
PRICES = {
    "claude-haiku-5-5": Price(
        0.10, 0.50, 0.01, 0.125, 0.20, long_prompt=Price(0.50, 2.50, 0.05, 0.625, 1.00)
    ),
    "claude-sonnet-5-6": Price(2.00, 10.00, 0.10, 2.50, 4.00),
    # The model judge. From the pricing page above, as recorded in
    # docs/research/claude-opus-5-6-judge-calls.rsrch.md.
    "claude-opus-5-6": Price(4.00, 20.00, 0.20, 5.00, 8.00),
}


def suite_report_path(suite: str) -> Path:
    """Where the latest report of a suite is kept."""
    return SUITE_REPORTS_PATH / f"{suite}.json"


def _fixed_tools(settings: Settings) -> ToolRegistry:
    """The agent's tools, with a fixed clock, departures and weather."""
    return default_tools(
        settings, now=lambda: FIXED_NOW, departures=fixed_departures, weather=fixed_weather
    )


def brain_part(suite: CaseFile) -> BrainPart | None:
    """Which part of the smart agent the suite runs; None for a suite of the text agent."""
    return _BRAIN_SETS.get(frozenset(suite.prompts))


def unmeasured_prompt(suites: Mapping[str, CaseFile]) -> str | None:
    """A message about the first suite whose `prompts` nothing here measures.

    A mistyped name such as `spoken_lines` would otherwise ask the suite without the
    lines, and its score would still agree with the check. A set of the brain's
    prompts that is not listed would likewise run another part than it names (BEV-B2).
    """
    for suite, case_file in suites.items():
        for name in case_file.prompts:
            if name not in _MEASURED_PROMPTS:
                known = ", ".join(_MEASURED_PROMPTS)
                return f"Suite {suite}: no prompt is named {name}. The names are: {known}"
        if _BRAIN_PROMPTS.intersection(case_file.prompts) and brain_part(case_file) is None:
            sets = "; ".join(", ".join(sorted(names)) for names in _BRAIN_SETS)
            return (
                f"Suite {suite}: these prompts of the smart agent do not go together."
                f" A suite names one of these sets: {sets}"
            )
    return None


@dataclass(frozen=True)
class Measured:
    """What an evaluation of a suite measures, apart from its cases."""

    lines: tuple[str, ...]  # added to the instructions of every turn
    prompts: dict[str, str]  # name to fingerprint
    models: dict[str, str]  # setting to model
    tools: list[dict[str, Any]]  # the definitions that a turn sends to the model


def measured(suite: CaseFile, settings: Settings) -> Measured:
    """What is measured of the voice agent for this suite, with these settings."""
    fingerprints = {"voice-agent": prompts.load("voice-agent").fingerprint}
    lines: tuple[str, ...] = ()
    if _SPOKEN_LINES_NAME in suite.prompts:
        lines = SPOKEN_LINES
        # The lines are no prompt file, so their text is hashed here, as it is appended.
        appended = "".join(f"{line}\n" for line in lines)
        fingerprints[_SPOKEN_LINES_NAME] = hashlib.sha256(appended.encode()).hexdigest()
    return Measured(
        lines=lines,
        prompts=fingerprints,
        models={"SPEAKER_LLM_MODEL": settings.llm_model},
        tools=_fixed_tools(settings).with_tool(ask_smart_agent).definitions(),
    )


def answer_function(
    settings: Settings, client: anthropic.Anthropic, lines: Sequence[str] = ()
) -> AnswerFunction:
    """The agent as the function under test, with a fixed clock, departures and weather.

    `lines` are added to the instructions of every turn (AGT-B5).
    """
    tools = _fixed_tools(settings)
    asked_at = FIXED_NOW.astimezone(ZoneInfo(settings.timezone))

    def answer(question: str, earlier: Sequence[Exchange]) -> AgentResult:
        try:
            # The stand-in hands nothing over: the turn ends at its call and says so.
            # `lines` is empty, so the instructions are those of `ask`, unless the
            # caller asks for the lines of a spoken question.
            turn = run_turn(
                question,
                settings=settings,
                client=client,
                tools=tools,
                earlier=earlier,
                hand_over=ask_smart_agent,
                lines=lines,
            )
        except ModelCallError as error:
            send_trace(question, error.turn, settings, evaluation=True)
            answered = [
                CallTokens(call.input_tokens, call.output_tokens) for call in error.turn.model_calls
            ]
            raise RunFailedError(answered, model_unasked=True) from error
        send_trace(question, turn, settings, evaluation=True)
        return AgentResult(
            answer=turn.answer,
            tool_calls=[
                ToolCall(call.name, call.arguments, call.output if call.sent else None)
                for call in turn.tool_calls
            ],
            # The time of the turn only, without the time it took to send the trace.
            seconds=turn.seconds,
            input_tokens=sum(call.input_tokens for call in turn.model_calls),
            output_tokens=sum(call.output_tokens for call in turn.model_calls),
            handed_over=turn.handed_over,
            calls=[CallTokens(call.input_tokens, call.output_tokens) for call in turn.model_calls],
            asked_at=asked_at,
        )

    return answer


def comparison_to_text(comparison: Comparison, earlier_path: Path) -> str:
    """The comparison with an earlier report, for a person to read."""
    change = comparison.median_change_seconds
    lines = [
        "",
        f"Compared with {earlier_path}:",
        f"Newly failing: {', '.join(comparison.newly_failing) or 'none'}",
        f"Newly passing: {', '.join(comparison.newly_passing) or 'none'}",
        f"Change in median time: {'no data' if change is None else f'{change:+.3f} s'}",
    ]
    return "\n".join(lines) + "\n"
