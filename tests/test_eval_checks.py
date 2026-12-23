"""Checking one run against one expectation (evaluation.spec.md). All data is invented."""

import pytest
from pydantic import TypeAdapter, ValidationError

from homespeaker.evaluation.cases import (
    Contains,
    Expectation,
    HandedOver,
    Matches,
    MaxWords,
    NotContains,
    NotMatches,
    NoToolCall,
    ToolCallExpected,
)
from homespeaker.evaluation.checks import check, values_equal
from homespeaker.evaluation.interface import AgentResult, ToolCall

expectations: TypeAdapter[Expectation] = TypeAdapter(Expectation)


def answered(answer: str = "", *calls: ToolCall) -> AgentResult:
    return AgentResult(answer=answer, tool_calls=calls, seconds=1.0)


def weather(**arguments: object) -> ToolCall:
    return ToolCall(name="weather", arguments=arguments)


@pytest.mark.parametrize(
    "expectation",
    [
        Contains(contains="swietych"),
        ToolCallExpected(tool_call="weather", args={"day": "swietych"}),
    ],
)
# EVAL-AC5, AC 3
def test_text_matches_without_polish_marks(expectation: Expectation) -> None:
    result = answered("Dzień Wszystkich Świętych.", weather(day="Świętych"))

    assert check(expectation, result) is None


# EVAL-B4, AC 3
def test_only_polish_marks_and_case_are_disregarded() -> None:
    assert values_equal("zrodlo", "Źródło")
    assert not values_equal("cafe", "café")


@pytest.mark.parametrize(
    ("calls", "holds"),
    [
        ([weather(city="Łódź", days=2, units="metric")], True),
        ([ToolCall(name="clock", arguments={}), weather(city="Lodz", days=2)], True),
        ([weather(city="Gdynia", days=2), weather(city="Lodz", days=2)], True),
        # One expected argument is missing.
        ([weather(city="Lodz")], False),
        ([weather(days=2)], False),
        # One expected argument has another value while the other matches.
        ([weather(city="Gdynia", days=2)], False),
        ([weather(city="Lodz", days=3)], False),
        # Every expected argument must be in the same call.
        ([weather(city="Lodz"), weather(days=2)], False),
        ([weather(City="Lodz", days=2)], False),
        ([ToolCall(name="Weather", arguments={"city": "Lodz", "days": 2})], False),
        ([], False),
    ],
)
# EVAL-AC6, AC 2
def test_tool_call_needs_the_name_and_every_expected_argument(
    calls: list[ToolCall], holds: bool
) -> None:
    expectation = ToolCallExpected(tool_call="weather", args={"city": "Lodz", "days": 2})

    assert (check(expectation, answered("", *calls)) is None) is holds


@pytest.mark.parametrize(
    ("expected", "seen", "holds"),
    [
        ([1, "1"], 1, True),
        ([1, "1"], "1", True),
        ([1, "1"], 2, False),
        (1, 1, True),
        (1, "1", False),
        # A list that is itself the value is written as a nested list.
        ([["Lodz", "Gdynia"]], ["Lodz", "Gdynia"], True),
        ([["Lodz", "Gdynia"]], "Lodz", False),
    ],
)
# EVAL-AC7, AC 3
def test_argument_accepts_only_its_accepted_values(
    expected: str | int | list[str | int] | list[list[str]], seen: object, holds: bool
) -> None:
    expectation = ToolCallExpected.model_validate({"tool_call": "weather", "args": {"x": expected}})

    assert (check(expectation, answered("", weather(x=seen))) is None) is holds


@pytest.mark.parametrize(
    ("expected", "seen", "equal"),
    [
        (1, "1", False),
        (1, True, False),
        (True, 1, False),
        (True, True, True),
        (1, 1.0, True),
        (None, None, True),
        (None, "", False),
        (["Lodz", 2], ["łódź", 2], True),
        (["Lodz", "Gdynia"], ["Gdynia", "Lodz"], False),
        (["Lodz"], ["Lodz", "Gdynia"], False),
        (["Lodz"], ("Lodz",), True),
        (["a"], "a", False),
        ({"city": "Lodz"}, {"city": "Łódź"}, True),
        ({"city": "Lodz"}, {"city": "Lodz", "days": 2}, False),
        ({"city": "Lodz"}, {"City": "Lodz"}, False),
    ],
)
# EVAL-AC8, AC 3
def test_values_of_different_kinds_are_never_equal(
    expected: object, seen: object, equal: bool
) -> None:
    assert values_equal(expected, seen) is equal


# EVAL-AC9, AC 2
def test_no_tool_call_holds_only_without_a_call() -> None:
    expectation = NoToolCall(no_tool_call=True)

    assert check(expectation, answered("Noon.")) is None
    assert check(expectation, answered("Noon.", weather())) is not None


@pytest.mark.parametrize(
    ("expectation", "holds"),
    [
        (Contains(contains="rain"), True),
        (Contains(contains="snow"), False),
        (NotContains(not_contains="rain"), False),
        (NotContains(not_contains="snow"), True),
    ],
)
# EVAL-AC10, AC 2
def test_contains_looks_inside_longer_words(expectation: Expectation, holds: bool) -> None:
    assert (check(expectation, answered("Rainy all day.")) is None) is holds


@pytest.mark.parametrize(
    ("pattern", "answer", "holds"),
    [
        (r"\d+", "It is 5 degrees.", True),
        (r"\d+", "It is warm.", False),
        ("^warm", "Warm today.", True),
        ("^warm", "Very warm today.", False),
        (r"\S", "   ", False),
        ("zrodlo", "ŹRÓDŁO", True),
        ("Źródło", "zrodlo", True),
        # A Polish letter written as a regular expression escape is that letter too.
        (r"z\u0142oty", "złoty", True),
        (r"kr\xf3l", "Król", True),
        (r"kr\363l", "krol", True),
        (r"\U00000141\N{LATIN SMALL LETTER O WITH ACUTE}d[\u017a]", "Łódź", True),
        (r"\świat", "Świat", True),
        # An escaped backslash and then text, and an escape of a letter that is not Polish.
        (r"z\\u0142", "zl", False),
        (r"z\\u0142", r"z\u0142", True),
        (r"caf\u00e9", "cafe", False),
    ],
)
# EVAL-AC11, AC 2; AC 3 for the Polish letters
def test_pattern_matches_somewhere_in_the_answer(pattern: str, answer: str, holds: bool) -> None:
    assert (check(Matches(matches=pattern), answered(answer)) is None) is holds


@pytest.mark.parametrize(
    ("answer", "holds"),
    [("In five minutes.", True), ("In five more minutes.", False)],
)
# EVAL-AC13, AC 2
def test_max_words_counts_words_split_on_white_space(answer: str, holds: bool) -> None:
    assert (check(MaxWords(max_words=3), answered(answer)) is None) is holds


@pytest.mark.parametrize("wanted", [True, False])
@pytest.mark.parametrize("handed_over", [True, False])
# EVAL-AC35, AC 11
def test_handed_over_holds_only_for_a_run_that_went_that_way(
    wanted: bool, handed_over: bool
) -> None:
    result = AgentResult(answer="", tool_calls=[], seconds=1.0, handed_over=handed_over)

    failure = check(HandedOver(handed_over=wanted), result)

    if wanted == handed_over:
        assert failure is None
    else:
        assert failure is not None
        assert failure.expected == f"handed_over: {'true' if wanted else 'false'}"
        assert failure.seen == ("handed over" if handed_over else "not handed over")


@pytest.mark.parametrize(
    ("pattern", "answer", "holds"),
    [
        (r"\d+ km", "It is 5 km away.", False),
        (r"\d+ km", "I do not know how far it is.", True),
        ("zrodlo", "ŹRÓDŁO", False),
    ],
)
# EVAL-AC45, AC 8
def test_not_matches_holds_only_where_the_pattern_is_nowhere(
    pattern: str, answer: str, holds: bool
) -> None:
    expectation = NotMatches(not_matches=pattern)

    assert (check(expectation, answered(answer)) is None) is holds


# EVAL-AC45, AC 8
def test_not_matches_refuses_a_pattern_that_does_not_compile() -> None:
    with pytest.raises(ValidationError, match="regular expression"):
        NotMatches(not_matches="(")


# The answer and the spoken part differ in every respect an expectation can read.
BOTH = AgentResult(answer="Snow all day, I am afraid.", spoken="Rain.", tool_calls=[], seconds=1.0)


@pytest.mark.parametrize(
    ("item", "of_spoken", "of_answer"),
    [
        ({"contains": "rain"}, True, False),
        ({"not_contains": "rain"}, False, True),
        ({"matches": "^rain"}, True, False),
        ({"not_matches": "snow"}, True, False),
        ({"max_words": 1}, True, False),
    ],
)
# EVAL-AC46, AC 8
def test_part_spoken_reads_the_spoken_part_alone(
    item: dict[str, object], of_spoken: bool, of_answer: bool
) -> None:
    spoken = expectations.validate_python(item | {"part": "spoken"})
    whole = expectations.validate_python(item)
    silent = AgentResult(answer="Rain.", tool_calls=[], seconds=1.0)

    assert (check(spoken, BOTH) is None) is of_spoken
    assert (check(whole, BOTH) is None) is of_answer
    assert check(spoken, silent) is not None


@pytest.mark.parametrize(
    ("expectation", "result", "expected", "seen"),
    [
        (Contains(contains="snow"), answered("Rain."), ["contains", "snow"], ["Rain."]),
        (NotContains(not_contains="rain"), answered("Rain."), ["not_contains", "rain"], ["Rain."]),
        (Matches(matches=r"\d"), answered("Rain."), ["matches", r"\d"], ["Rain."]),
        (MaxWords(max_words=1), answered("Rain today."), ["max_words", "1"], ["Rain today.", "2"]),
        (
            ToolCallExpected(tool_call="weather", args={"city": "Lodz"}),
            answered("", weather(city="Gdynia")),
            ["weather", "city", "Lodz"],
            ["weather", "city", "Gdynia"],
        ),
        (ToolCallExpected(tool_call="clock"), answered(""), ["clock"], ["no tool call"]),
        (NoToolCall(no_tool_call=True), answered("", weather()), ["no_tool_call"], ["weather"]),
    ],
)
# EVAL-B20, AC 5
def test_failure_says_what_was_expected_and_seen(
    expectation: Expectation, result: AgentResult, expected: list[str], seen: list[str]
) -> None:
    failure = check(expectation, result)

    assert failure is not None
    for part in expected:
        assert part in failure.expected
    for part in seen:
        assert part in failure.seen
