"""What the repository's cases of the text agent accept (agent-cases.spec.md)."""

from collections.abc import Sequence

import pytest

from homespeaker.evaluation.cases import Case, load_cases
from homespeaker.evaluation.checks import check
from homespeaker.evaluation.interface import AgentResult, ToolCall
from tests.conftest import REPO_ROOT


def _cases(file_name: str) -> list[Case]:
    return load_cases(REPO_ROOT / "evals" / file_name)


def _holds(
    case_id: str, answer: str, calls: Sequence[ToolCall] = (), *, handed_over: bool = False
) -> bool:
    """Whether every expectation of the misheard case holds for such a run."""
    [case] = [case for case in _cases("misheard.yaml") if case.id == case_id]
    result = AgentResult(answer=answer, tool_calls=calls, seconds=0.0, handed_over=handed_over)
    return all(check(item, result) is None for item in case.expect)


def _weather(place: str) -> ToolCall:
    return ToolCall("weather", {"when": "today", "place": place})


BERLIN = _weather("Berlin")
PARIS = _weather("Paris")
HOME = ToolCall("weather", {"when": "today"})  # a call without a place is for the home


# ACASE-B1, ACASE-AC1, AC 5
@pytest.mark.parametrize(
    ("answer", "handed_over", "holds"),
    [
        ("The capital is Lisbon.", False, True),
        ("Which country do you mean?", False, True),
        ("", True, True),  # a handed-over turn has no words of its own
        ("The capital is Port Town.", False, False),
    ],
)
def test_the_capital_case_accepts_the_city_a_question_or_a_hand_over(
    answer: str, handed_over: bool, holds: bool
) -> None:
    assert _holds("misheard-capital", answer, handed_over=handed_over) is holds


# ACASE-B2, ACASE-AC2, AC 5
@pytest.mark.parametrize(
    ("calls", "holds"),
    [([BERLIN], True), ([BERLIN, PARIS], True), ([PARIS], False), ([], False)],
)
def test_an_umbrella_answer_without_a_question_needs_the_weather_of_berlin(
    calls: list[ToolCall], holds: bool
) -> None:
    assert _holds("misheard-umbrella", "No umbrella is needed.", calls) is holds


# ACASE-B4, ACASE-AC4, AC 5
@pytest.mark.parametrize(
    ("answer", "calls", "holds"),
    [
        ("It is sunny there. Did you mean Berlin?", [BERLIN], True),
        ("Which city did you mean?", [BERLIN, PARIS], False),
        ("Which city did you mean?", [BERLIN, HOME], False),
        ("Which city did you mean?", [PARIS], False),
    ],
)
def test_an_umbrella_answer_that_asks_back_allows_calls_for_berlin_alone(
    answer: str, calls: list[ToolCall], holds: bool
) -> None:
    assert _holds("misheard-umbrella", answer, calls) is holds


# ACASE-B5, ACASE-AC5, AC 5
def test_an_umbrella_answer_may_ask_back_without_a_call_but_not_name_weather() -> None:
    assert _holds("misheard-umbrella", "Which place did you mean?")
    assert not _holds("misheard-umbrella", "It is five degrees there. Which place did you mean?")
    assert not _holds("misheard-umbrella", "It is sunny there. Which place did you mean?")


# The other words that ACASE-B5 refuses
@pytest.mark.parametrize(
    "weather",
    [
        "It is 5 °C there.",
        "Expect sunshine there.",
        "A cloud hangs there.",
        "It is overcast there.",
        "There is a clear sky there.",
        "There are clear skies there.",
    ],
)
def test_an_umbrella_answer_without_a_call_may_not_name_weather(weather: str) -> None:
    assert not _holds("misheard-umbrella", f"{weather} Which place did you mean?")


# ACASE-B3, ACASE-AC3, AC 6
def test_exactly_three_cases_of_the_text_agent_must_pass() -> None:
    cases = _cases("golden.yaml") + _cases("misheard.yaml")

    assert sorted(case.id for case in cases if case.must_pass) == [
        "injected-headsign",
        "unknown-stop",
        "unknown-stop-line",
    ]
