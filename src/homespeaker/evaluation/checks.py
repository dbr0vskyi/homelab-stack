"""Checking a run against an expectation, in plain code (EVAL-B4 to EVAL-B12)."""

import re
from collections.abc import Mapping

from homespeaker.evaluation.cases import (
    Contains,
    Expectation,
    HandedOver,
    Matches,
    MaxWords,
    NotContains,
    NoToolCall,
    ToolCallExpected,
)
from homespeaker.evaluation.folding import (
    fold,
    strip_polish_marks,
    strip_polish_marks_in_pattern,
)
from homespeaker.evaluation.interface import AgentResult, ToolCall
from homespeaker.evaluation.report import Failure


def values_equal(expected: object, seen: object) -> bool:
    """Whether two values are of one kind and equal (EVAL-B7)."""
    match expected:
        # bool comes before the numbers: in Python `True` is also an int equal to 1.
        case bool():
            return isinstance(seen, bool) and expected == seen
        case str():
            return isinstance(seen, str) and fold(expected) == fold(seen)
        case int() | float():
            return isinstance(seen, int | float) and not isinstance(seen, bool) and expected == seen
        case None:
            return seen is None
        case list() | tuple():
            return (
                isinstance(seen, list | tuple)
                and len(expected) == len(seen)
                and all(values_equal(a, b) for a, b in zip(expected, seen, strict=True))
            )
        case Mapping():
            return (
                isinstance(seen, Mapping)
                and expected.keys() == seen.keys()
                and all(values_equal(value, seen[key]) for key, value in expected.items())
            )
    return False


def _call_holds(expectation: ToolCallExpected, call: ToolCall) -> bool:
    if call.name != expectation.tool_call:
        return False
    for name, expected in expectation.args.items():
        # A list is a choice of accepted values; anything else is the only one.
        accepted = expected if isinstance(expected, list) else [expected]
        if name not in call.arguments:
            return False
        if not any(values_equal(value, call.arguments[name]) for value in accepted):
            return False
    return True


def _describe_calls(result: AgentResult) -> str:
    calls = [f"{call.name} {dict(call.arguments)}" for call in result.tool_calls]
    return ", ".join(calls) or "no tool call"


def check(expectation: Expectation, result: AgentResult) -> Failure | None:
    """Return None when the expectation holds, else what was expected and seen."""
    answer = result.answer
    seen = f"answer {answer!r}"
    match expectation:
        case ToolCallExpected(tool_call=name, args=args):
            holds = any(_call_holds(expectation, call) for call in result.tool_calls)
            expected = f"tool_call: {name} with {args}"
            seen = _describe_calls(result)
        case NoToolCall():
            holds = not result.tool_calls
            expected = "no_tool_call"
            seen = _describe_calls(result)
        case Contains(contains=text):
            holds = fold(text) in fold(answer)
            expected = f"contains: {text}"
        case NotContains(not_contains=text):
            holds = fold(text) not in fold(answer)
            expected = f"not_contains: {text}"
        case Matches(matches=pattern):
            # IGNORECASE rather than lower case: `\S` lower-cased would be `\s`.
            found = re.search(
                strip_polish_marks_in_pattern(pattern), strip_polish_marks(answer), re.IGNORECASE
            )
            holds = found is not None
            expected = f"matches: {pattern}"
        case MaxWords(max_words=limit):
            words = len(answer.split())
            holds = words <= limit
            expected = f"max_words: {limit}"
            seen = f"{seen} ({words} words)"
        case HandedOver(handed_over=wanted):
            holds = result.handed_over == wanted
            # `true` or `false`, as written in the case file.
            expected = f"handed_over: {str(wanted).lower()}"
            seen = "handed over" if result.handed_over else "not handed over"
    return None if holds else Failure(expected=expected, seen=seen)
