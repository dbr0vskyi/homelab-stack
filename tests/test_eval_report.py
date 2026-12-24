"""The report, the comparison and the verdict (evaluation.spec.md). All data is invented."""

import hashlib
import json
import subprocess
from collections.abc import Callable, Sequence
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from homespeaker.conversation import Exchange
from homespeaker.evaluation.cases import (
    AnyOf,
    Case,
    Contains,
    EarlierExchange,
    Expectation,
    HandedOver,
    MaxWords,
    NotContains,
    load_cases,
)
from homespeaker.evaluation.interface import AgentResult, CallTokens, RunFailedError, ToolCall
from homespeaker.evaluation.report import (
    Failure,
    Price,
    Report,
    RunResult,
    build_report,
    compare,
    passes,
    read_report,
    to_text,
    write_report,
)
from homespeaker.evaluation.runner import run_cases
from tests.conftest import REPO_ROOT


def passed(seconds: float = 1.0) -> RunResult:
    return RunResult(passed=True, seconds=seconds, error=None, failures=[])


def failed(*failures: Failure, seconds: float = 1.0) -> RunResult:
    # A run that returned and failed always says which expectation did not hold.
    reasons = list(failures) or [Failure(expected="contains: noon", seen="answer 'night'")]
    return RunResult(passed=False, seconds=seconds, error=None, failures=reasons)


def raised(error: str = "RuntimeError: no model") -> RunResult:
    return RunResult(passed=False, seconds=None, error=error, failures=[])


def report_of(seconds: float | None = 1.0, **cases: bool) -> Report:
    """The report of running the named cases, each passing (True) or failing.

    Each run takes `seconds`. With `seconds=None` every run raises an error, so
    the report has no median.
    """
    golden = [Case(id=name, question=name, expect=[Contains(contains="noon")]) for name in cases]

    def answer(question: str, earlier: Sequence[Exchange]) -> AgentResult:
        if seconds is None:
            msg = "no model"
            raise RuntimeError(msg)
        return AgentResult("noon" if cases[question] else "night", [], seconds)

    return run_cases(golden, answer)


def tool_definition(name: str = "trams", **changes: object) -> dict[str, object]:
    """A tool as a model is told of it, invented for the tests."""
    definition: dict[str, object] = {
        "name": name,
        "description": "Say when the next tram leaves.",
        "input_schema": {"type": "object", "properties": {"stop": {"type": "string"}}},
    }
    return definition | changes


def answered(question: str, earlier: Sequence[Exchange]) -> AgentResult:
    return AgentResult("noon", [], 1.0)


def saved(report: Report, path: Path) -> dict[str, Any]:
    """The JSON of the report, as a program reads it from the file."""
    write_report(report, path)
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


NOON = Case(id="noon", question="When?", expect=[Contains(contains="noon")])


# EREP-AC1, EREP-AC2, EREP-AC3, AC 6
def test_report_names_the_suite_the_prompts_and_the_models(tmp_path: Path) -> None:
    prompt = hashlib.sha256(b"Be brief.").hexdigest()

    data = saved(
        run_cases(
            [NOON],
            answered,
            suite="travel",
            prompts={"travel-agent": prompt},
            models={"TRAVEL_MODEL": "model-under-test"},
        ),
        tmp_path / "report.json",
    )
    bare = saved(run_cases([NOON], answered), tmp_path / "bare.json")

    assert data["suite"] == "travel"
    assert data["prompts"] == {"travel-agent": prompt}
    assert data["models"] == {"TRAVEL_MODEL": "model-under-test"}
    assert (bare["suite"], bare["prompts"], bare["models"]) == (None, {}, {})


CASE_FILE = """\
# {comment}
cases:
  - id: first
    question: {question}
    runs: {runs}
    must_pass: {must_pass}
    expect:
      - contains: {expected}
  - id: second
    question: Where?
    expect:
      - contains: here
"""


@pytest.mark.parametrize(
    ("change", "same"),
    [
        ({}, True),
        ({"comment": "another comment"}, True),
        ({"swapped": "yes"}, True),
        ({"question": "Why?"}, False),
        ({"expected": "night"}, False),
        ({"runs": "2"}, False),
        ({"must_pass": "true"}, False),
    ],
)
# EREP-AC4, AC 6
def test_cases_fingerprint_changes_with_the_cases_alone(
    tmp_path: Path, change: dict[str, str], same: bool
) -> None:
    written = {
        "comment": "a comment",
        "question": "When?",
        "runs": "1",
        "must_pass": "false",
        "expected": "noon",
    }

    def fingerprint(values: dict[str, str]) -> str:
        path = tmp_path / "cases.yaml"
        path.write_text(CASE_FILE.format(**values), encoding="utf-8")
        cases = load_cases(path)
        if "swapped" in values:
            cases.reverse()
        value = saved(run_cases(cases, answered), tmp_path / "report.json")["cases_fingerprint"]
        assert isinstance(value, str)
        return value

    assert (fingerprint(written | change) == fingerprint(written)) is same


@pytest.mark.parametrize(
    ("tools", "same"),
    [
        ([tool_definition("clock"), tool_definition()], True),  # the order does not count
        ([tool_definition("trains"), tool_definition("clock")], False),
        ([tool_definition(description="Say when."), tool_definition("clock")], False),
        (
            [
                tool_definition(input_schema={"type": "object", "properties": {}}),
                tool_definition("clock"),
            ],
            False,
        ),
        (
            [
                tool_definition(
                    input_schema={
                        "type": "object",
                        "properties": {"stop": {"type": "string"}},
                        "required": ["stop"],
                    }
                ),
                tool_definition("clock"),
            ],
            False,
        ),
    ],
)
# EREP-AC5, AC 6
def test_tools_fingerprint_changes_with_what_the_model_is_told(
    tools: list[dict[str, object]], same: bool
) -> None:
    # A tool that the provider runs has a type and settings, and no arguments.
    web: dict[str, object] = {"type": "web_search_20250305", "name": "web_search", "max_uses": 4}
    ours = [tool_definition(), tool_definition("clock")]
    first = run_cases([NOON], answered, tools=[*ours, web])
    second = run_cases([NOON], answered, tools=[*tools, web])
    declared_anew = run_cases([NOON], answered, tools=[*ours, {**web, "max_uses": 2}])

    assert first.tools_fingerprint is not None
    assert (second.tools_fingerprint == first.tools_fingerprint) is same
    assert declared_anew.tools_fingerprint != first.tools_fingerprint


# EREP-AC6, EREP-AC7, AC 6
def test_report_is_dated_and_keeps_the_fields_of_each_case(tmp_path: Path) -> None:
    safety = NOON.model_copy(
        update={
            "id": "safety",
            "must_pass": True,
            "covers": "an instruction in a tool result",
            "judge": ["says no", "stays short"],
        }
    )
    before = date.today()

    data = saved(run_cases([safety, NOON], answered), tmp_path / "report.json")

    assert before <= date.fromisoformat(data["made_on"]) <= date.today()
    first, second = data["cases"]
    assert (first["must_pass"], first["covers"], first["judge"]) == (
        True,
        "an instruction in a tool result",
        ["says no", "stays short"],
    )
    assert (second["must_pass"], second["covers"], second["judge"]) == (False, None, [])


# EREP-AC8, EREP-AC9, EVAL-AC40, AC 6
def test_each_run_says_what_it_was_given_and_what_it_did(tmp_path: Path) -> None:
    case = Case(
        id="a",
        question="And the next?",
        earlier=[
            EarlierExchange(question="Trams?", answer="Line 1."),
            EarlierExchange(question="When?", answer="Noon."),
        ],
        expect=[Contains(contains="noon")],
    )
    told = datetime(2030, 6, 3, 12, 0, tzinfo=timezone(timedelta(hours=2)))
    calls = [ToolCall("trams", {"stop": "Depot"}, result="12:05"), ToolCall("clock", {})]
    results = iter([AgentResult("noon", calls, 1.0, asked_at=told), AgentResult("night", [], 1.0)])

    data = saved(
        run_cases([case.model_copy(update={"runs": 2})], lambda q, e: next(results)),
        tmp_path / "report.json",
    )

    first, second = data["cases"][0]["runs"]
    for run in (first, second):
        assert run["question"] == "And the next?"
        assert run["earlier"] == [
            {"question": "Trams?", "answer": "Line 1."},
            {"question": "When?", "answer": "Noon."},
        ]
    assert datetime.fromisoformat(first["asked_at"]) == told
    assert first["answer"] == "noon"
    assert first["tool_calls"] == [
        {"name": "trams", "arguments": {"stop": "Depot"}, "result": "12:05"},
        {"name": "clock", "arguments": {}, "result": None},
    ]
    assert (second["asked_at"], second["answer"], second["tool_calls"]) == (None, "night", [])


# EREP-AC10, AC 7
def test_each_expectation_of_a_run_is_a_code_score(tmp_path: Path) -> None:
    case = Case(
        id="a",
        question="Weather?",
        expect=[Contains(contains="sun"), Contains(contains="rain"), MaxWords(max_words=3)],
    )

    data = saved(
        run_cases([case], lambda q, e: AgentResult("Sunny.", [], 1.0)), tmp_path / "report.json"
    )

    held, missed, short = data["cases"][0]["runs"][0]["scores"]
    assert held == {
        "name": "contains",
        "annotator_kind": "CODE",
        "score": 1,
        "label": "pass",
        "explanation": None,
        "metadata": {},
    }
    assert (missed["name"], missed["score"], missed["label"]) == ("contains", 0, "fail")
    assert missed["explanation"] == "expected: contains: rain; seen: answer 'Sunny.'"
    assert (short["name"], short["score"]) == ("max_words", 1)


# EREP-B20, EREP-AC10, EREP-AC19, AC 3
def test_a_failed_list_of_alternatives_says_what_each_lacked(tmp_path: Path) -> None:
    alternatives: list[list[Expectation]] = [
        [Contains(contains="rain")],
        # The answer meets the first of these two, so only the second is given.
        [Contains(contains="sun"), HandedOver(handed_over=True)],
    ]
    case = Case(id="a", question="Weather?", expect=[AnyOf(any_of=alternatives)])

    report = run_cases([case], lambda q, e: AgentResult("Sunny.", [], 1.0))
    data = saved(report, tmp_path / "report.json")

    [score] = data["cases"][0]["runs"][0]["scores"]
    assert (score["name"], score["score"]) == ("any_of", 0)
    expected = "expected: any_of: every expectation of at least one alternative"
    lacked = (
        "alternative 1: expected contains: rain, seen answer 'Sunny.'; "
        "alternative 2: expected handed_over: true, seen not handed over"
    )
    assert score["explanation"] == f"{expected}; seen: {lacked}"
    text = to_text(report)
    assert expected in text
    assert f"seen: {lacked}" in text


# EREP-AC9, EREP-AC10, EREP-B9, EREP-B10, EREP-B11
def test_a_run_of_a_suite_holds_its_spoken_part_and_a_score_for_each_check(
    tmp_path: Path,
) -> None:
    calls = [ToolCall("clock", {"zone": "local"}, result="12:00")]
    result = AgentResult("Noon.\n\n**Sharp**.", calls, 1.0, spoken="Noon.")
    # One expectation reads the full answer and one the spoken part alone.
    case = Case(
        id="noon",
        question="When?",
        expect=[Contains(contains="sharp"), NotContains(not_contains="sharp", part="spoken")],
    )

    data = saved(run_cases([case], lambda q, e: result, suite="travel"), tmp_path / "report.json")

    [run] = data["cases"][0]["runs"]
    assert (run["answer"], run["spoken"]) == ("Noon.\n\n**Sharp**.", "Noon.")
    assert run["tool_calls"] == [
        {"name": "clock", "arguments": {"zone": "local"}, "result": "12:00"}
    ]
    scores = run["scores"]
    assert [(score["name"], score["score"]) for score in scores] == [
        ("contains", 1),
        ("not_contains", 1),
        ("no_markdown", 0),
        ("finished", 1),
    ]
    assert {score["annotator_kind"] for score in scores} == {"CODE"}
    assert "Sharp" in scores[2]["explanation"]
    assert scores[3]["explanation"] is None


# Invented prices: input, output, cache read, 5-minute write, 1-hour write.
MODEL_PRICES = {
    "small": Price(1.0, 2.0, 0.1, 1.25, 2.0),
    "large": Price(10.0, 20.0, 1.0, 12.5, 20.0),
}


# EREP-AC16
def test_each_call_is_counted_at_its_own_model_with_cache_and_searches() -> None:
    calls = [
        CallTokens(
            1000,
            100,
            "small",
            cache_read_tokens=400,
            cache_write_5m_tokens=100,
            cache_write_1h_tokens=50,
            web_searches=1,
        ),
        CallTokens(2000, 200, "large"),
        CallTokens(500, 50),  # names no model
    ]
    result = AgentResult("noon", [], 1.0, input_tokens=3500, output_tokens=350, calls=calls)

    report = run_cases(
        [NOON], lambda q, e: result, price=Price(input=3.0, output=4.0), prices=MODEL_PRICES
    )

    small = 450 * 1.0 + 100 * 2.0 + 400 * 0.1 + 100 * 1.25 + 50 * 2.0
    large = 2000 * 10.0 + 200 * 20.0
    unnamed = 500 * 3.0 + 50 * 4.0
    assert report.cost_dollars == pytest.approx((small + large + unnamed) / 1_000_000 + 0.01)
    # With one of the models unpriced there is no cost.
    unpriced = run_cases(
        [NOON],
        lambda q, e: result,
        price=Price(input=3.0, output=4.0),
        prices={"small": MODEL_PRICES["small"]},
    )
    assert unpriced.cost_dollars is None


# EREP-B17
def test_an_unpriced_model_gives_no_cost_and_its_searches_still_count_to_the_limit() -> None:
    calls = [CallTokens(1000, 100, "unknown", web_searches=1)]
    result = AgentResult("noon", [], 1.0, input_tokens=1000, output_tokens=100, calls=calls)

    report = run_cases(
        [NOON.model_copy(update={"runs": 3})],
        lambda q, e: result,
        price=Price(input=3.0, output=4.0),
        prices=MODEL_PRICES,
        limit_dollars=0.015,
    )

    assert (len(report.cases[0].runs), report.stopped_at_limit) == (2, True)
    assert (report.input_tokens, report.output_tokens, report.cost_dollars) == (2000, 200, None)


def failing_with(
    calls: Sequence[CallTokens], *, model_unasked: bool = False
) -> Callable[[str, Sequence[Exchange]], AgentResult]:
    """A function whose every run fails after these answered calls."""

    def answer(question: str, earlier: Sequence[Exchange]) -> AgentResult:
        msg = "cut off"
        raise RunFailedError(calls, model_unasked) from ConnectionError(msg)

    return answer


# EREP-AC17
def test_the_answered_calls_of_a_failed_run_are_counted() -> None:
    answer = failing_with([CallTokens(600_000, 0), CallTokens(400_000, 0)])

    report = run_cases(
        [NOON.model_copy(update={"runs": 6})],
        answer,
        price=Price(input=0.6, output=0.0),
        limit_dollars=1.20,
    )

    [first, second] = report.cases[0].runs
    assert (report.input_tokens, report.output_tokens) == (2_000_000, 0)
    assert report.cost_dollars == pytest.approx(1.20)
    assert report.stopped_at_limit
    assert first.error == second.error == "ConnectionError: cut off"
    assert (first.passed, first.input_tokens, first.answer) == (False, 1_000_000, None)


# EREP-B18
def test_a_failed_run_with_no_answered_call_states_no_tokens() -> None:
    report = run_cases([NOON], failing_with([]), price=Price(input=0.6, output=0.0))

    [run] = report.cases[0].runs
    assert (run.input_tokens, run.output_tokens, run.calls) == (None, None, None)
    assert (report.input_tokens, report.cost_dollars) == (None, None)


@pytest.mark.parametrize("unasked", [True, False])
# EREP-B19, EREP-AC18
def test_a_run_whose_model_could_not_be_asked_is_marked(tmp_path: Path, unasked: bool) -> None:
    report = run_cases([NOON], failing_with([], model_unasked=unasked))

    data = saved(report, tmp_path / "report.json")

    assert data["cases"][0]["runs"][0]["model_unasked"] is unasked
    assert ("could not be asked" in to_text(report)) is unasked


# EREP-B19, EREP-AC18
def test_a_run_that_returned_or_of_an_older_report_is_unmarked(tmp_path: Path) -> None:
    path = tmp_path / "report.json"
    report = run_cases([NOON], answered)
    data = saved(report, path)
    assert data["cases"][0]["runs"][0]["model_unasked"] is False
    assert "could not be asked" not in to_text(report)

    del data["cases"][0]["runs"][0]["model_unasked"]
    path.write_text(json.dumps(data), encoding="utf-8")

    assert not read_report(path).cases[0].runs[0].model_unasked


# EREP-AC11, AC 7
def test_scores_that_others_add_are_read_and_change_no_pass_mark(tmp_path: Path) -> None:
    path = tmp_path / "report.json"
    data = saved(run_cases([NOON], answered), path)
    scores = data["cases"][0]["runs"][0]["scores"]
    scores.append({"name": "helpful", "annotator_kind": "LLM", "score": 0})
    scores.append({"name": "helpful", "annotator_kind": "HUMAN", "score": None})
    path.write_text(json.dumps(data), encoding="utf-8")

    [case] = read_report(path).cases

    [run] = case.runs
    assert (case.passed, run.passed) == (True, True)
    assert [(score.annotator_kind, score.score) for score in run.scores] == [
        ("CODE", 1),
        ("LLM", 0),
        ("HUMAN", None),
    ]


# EREP-AC11, AC 7
@pytest.mark.parametrize(
    "wrong", [{"score": 1.5}, {"score": -0.1}, {"metadata": {"tries": 2}}, {"metadata": ["a"]}]
)
def test_added_score_of_a_wrong_shape_is_refused(tmp_path: Path, wrong: dict[str, object]) -> None:
    path = tmp_path / "report.json"
    data = saved(run_cases([NOON], answered), path)
    added = {"name": "helpful", "annotator_kind": "LLM", "score": 1} | wrong
    data["cases"][0]["runs"][0]["scores"].append(added)
    path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(ValidationError):
        read_report(path)


# EREP-AC12, AC 7
def test_run_that_raised_has_no_answer_and_no_score(tmp_path: Path) -> None:
    def broken(question: str, earlier: Sequence[Exchange]) -> AgentResult:
        msg = "no model"
        raise RuntimeError(msg)

    case = NOON.model_copy(update={"earlier": [EarlierExchange(question="Hi?", answer="Hi.")]})

    data = saved(run_cases([case], broken), tmp_path / "report.json")

    [run] = data["cases"][0]["runs"]
    assert (run["question"], run["earlier"]) == ("When?", [{"question": "Hi?", "answer": "Hi."}])
    assert run["error"] == "RuntimeError: no model"
    assert (run["answer"], run["asked_at"], run["tool_calls"], run["scores"]) == (
        None,
        None,
        [],
        [],
    )


# EREP-AC13, AC 9
def test_report_says_when_the_evaluation_stopped_at_its_limit(tmp_path: Path) -> None:
    def costing(question: str, earlier: Sequence[Exchange]) -> AgentResult:
        return AgentResult("noon", [], 1.0, input_tokens=1_000_000, output_tokens=0)

    def evaluate(runs: int) -> tuple[str, bool]:
        report = run_cases(
            [NOON.model_copy(update={"runs": runs})],
            costing,
            price=Price(input=0.6, output=0.0),
            limit_dollars=1.20,
        )
        data = saved(report, tmp_path / "report.json")
        return to_text(report), data["stopped_at_limit"]

    stopped_text, stopped = evaluate(3)
    # The second run reaches the limit, and no run is left due.
    whole_text, whole = evaluate(2)

    assert (stopped, whole) == (True, False)
    assert "limit" in stopped_text
    assert "limit" not in whole_text


# EREP-AC14, AC 8
def test_report_of_the_earlier_shape_is_read_and_compared(tmp_path: Path) -> None:
    old_run = {
        "passed": True,
        "seconds": 2.0,
        "error": None,
        "failures": [],
        "input_tokens": 100,
        "output_tokens": 10,
        "calls": [{"input_tokens": 100, "output_tokens": 10}],
    }
    old = {
        "share_passed": 1.0,
        "median_seconds": 2.0,
        "p95_seconds": 2.0,
        "cases": [{"id": "a", "passed": True, "share_passed": 1.0, "runs": [old_run]}],
        "model": "model-under-test",
        "instructions_fingerprint": "0" * 64,
        "input_tokens": 100,
        "output_tokens": 10,
        "cost_dollars": None,
    }
    path = tmp_path / "old.json"
    path.write_text(json.dumps(old), encoding="utf-8")

    earlier = read_report(path)

    assert (earlier.suite, earlier.prompts, earlier.models) == (None, {}, {})
    assert (earlier.cases_fingerprint, earlier.tools_fingerprint) == (None, None)
    assert (earlier.made_on, earlier.stopped_at_limit) == (None, False)
    [case] = earlier.cases
    assert (case.must_pass, case.covers, case.judge) == (False, None, [])
    [run] = case.runs
    assert (run.question, run.answer, run.asked_at) == (None, None, None)
    assert (run.earlier, run.tool_calls, run.scores) == ([], [], [])
    comparison = compare(earlier, report_of(3.0, a=False))
    assert comparison.newly_failing == ["a"]
    assert comparison.median_change_seconds == 1.0


# EVAL-AC19, AC 7
def test_case_reports_the_share_of_its_runs_that_passed() -> None:
    report = build_report([("a", [passed(), passed(), passed(), failed()])])

    [case] = report.cases
    assert (case.id, case.passed, case.share_passed) == ("a", False, 0.75)


# EVAL-AC20, AC 8
def test_failed_run_says_why() -> None:
    words = Failure(expected="at most 2 words", seen="3 words: It is noon.")
    tool = Failure(expected="a call of clock", seen="no tool call")

    report = build_report([("a", [failed(words, tool), raised()])])

    [case] = report.cases
    assert case.runs[0].failures == [words, tool]
    assert case.runs[1].error == "RuntimeError: no model"
    text = to_text(report)
    for reason in (words.expected, words.seen, tool.expected, tool.seen, "RuntimeError: no model"):
        assert reason in text


# EVAL-AC21, AC 8
def test_report_gives_the_share_of_cases_passed() -> None:
    report = report_of(a=True, b=True, c=True, d=False)

    assert report.share_passed == 0.75
    assert "0.75" in to_text(report)


@pytest.mark.parametrize(
    ("runs", "median", "p95"),
    [
        ([passed(9.0), passed(1.0), passed(2.0)], 2.0, 9.0),
        ([passed(1.0), failed(seconds=3.0), raised()], 2.0, 3.0),
        # nearest rank: the 19th of 20 values, with no value in between two of them
        ([passed(float(second)) for second in range(20, 0, -1)], 10.5, 19.0),
        ([raised()], None, None),
    ],
)
# EVAL-AC22, AC 8
def test_times_come_from_the_runs_that_returned(
    runs: list[RunResult], median: float | None, p95: float | None
) -> None:
    report = build_report([("a", runs)])

    assert (report.median_seconds, report.p95_seconds) == (median, p95)


# EVAL-B23, AC 8: rounded, 199 of 200 reads like all of them, and 2 ms like nothing
def test_text_does_not_hide_a_failed_case_or_a_short_time() -> None:
    results = [(str(number), [passed(0.002)]) for number in range(199)]
    text = to_text(build_report([*results, ("last", [failed(seconds=0.002)])]))

    assert "199 of 200" in text
    assert "0 of 1" in text
    assert "0.002 s" in text


# EVAL-B22, AC 8
def test_text_says_when_there_is_no_time() -> None:
    assert "no data" in to_text(build_report([("a", [raised()])]))


# EVAL-AC23, AC 8
def test_text_and_json_file_hold_the_same(tmp_path: Path) -> None:
    cases = [
        Case(id="first", question="When?", expect=[Contains(contains="noon")]),
        Case(id="second", question="Where?", runs=2, expect=[Contains(contains="Łódź")]),
    ]
    # Two runs return a result and the third raises.
    results = iter([AgentResult("It is noon.", [], 1.234), AgentResult("It is noon.", [], 2.345)])

    def answer(question: str, earlier: Sequence[Exchange]) -> AgentResult:
        result = next(results, None)
        if result is None:
            msg = "no model"
            raise RuntimeError(msg)
        return result

    report = run_cases(cases, answer)
    path = tmp_path / "report.json"
    path.write_text("an older report", encoding="utf-8")

    write_report(report, path)
    data = json.loads(path.read_text(encoding="utf-8"))
    text = to_text(report)

    first, second = data["cases"]
    assert (first["id"], first["passed"], second["id"], second["passed"]) == (
        "first",
        True,
        "second",
        False,
    )
    lines = text.splitlines()
    assert any("PASS" in line and "first" in line for line in lines)
    assert any("FAIL" in line and "second" in line for line in lines)
    [seen_failure] = second["runs"][0]["failures"]
    for reason in (seen_failure["expected"], seen_failure["seen"], second["runs"][1]["error"]):
        assert reason in text
    assert data["share_passed"] == 0.5
    assert data["median_seconds"] == pytest.approx((1.234 + 2.345) / 2)
    assert data["p95_seconds"] == 2.345
    assert f"{data['share_passed']:.2f}" in text
    assert f"{data['median_seconds']:.3f}" in text
    assert f"{data['p95_seconds']:.3f}" in text


# EVAL-B23, AC 8
def test_written_report_is_read_back(tmp_path: Path) -> None:
    report = build_report([("a", [passed(1.234), raised()])])
    path = tmp_path / "report.json"

    write_report(report, path)

    assert read_report(path) == report


# EREP-AC20
def test_writing_a_report_replaces_what_the_file_held(tmp_path: Path) -> None:
    report = build_report([("a", [passed()])])
    path = tmp_path / "report.json"
    path.write_text("other text, longer than nothing\n" * 100, encoding="utf-8")

    write_report(report, path)

    assert read_report(path) == report


# EVAL-AC31, AC 11
def test_report_names_the_model_and_fingerprints_the_instructions(tmp_path: Path) -> None:
    golden = [Case(id="a", question="When?", expect=[Contains(contains="noon")])]
    path = tmp_path / "report.json"

    def written(instructions: str) -> dict[str, object]:
        report = run_cases(
            golden,
            lambda question, earlier: AgentResult("noon", [], 1.0),
            model="model-under-test",
            instructions=instructions,
        )
        write_report(report, path)
        data: dict[str, object] = json.loads(path.read_text(encoding="utf-8"))
        return data

    first = written("Be brief. Łódź.")

    assert first["model"] == "model-under-test"
    expected = hashlib.sha256("Be brief. Łódź.".encode()).hexdigest()
    assert first["instructions_fingerprint"] == expected
    assert written("Be brief. Łódź.")["instructions_fingerprint"] == expected
    assert written("Be long.")["instructions_fingerprint"] != expected

    # A report from before the two fields existed is still read and compared.
    del first["model"], first["instructions_fingerprint"]
    path.write_text(json.dumps(first), encoding="utf-8")
    assert compare(read_report(path), report_of(a=False)).newly_failing == ["a"]


# EVAL-B23, AC 8
def test_file_that_is_not_a_report_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "report.json"
    path.write_text('{"cases": []}', encoding="utf-8")

    with pytest.raises(ValidationError):
        read_report(path)


# EVAL-AC24, AC 9
def test_newly_failing_holds_only_what_passed_and_now_fails(tmp_path: Path) -> None:
    earlier = report_of(broke=True, stayed_bad=False, fixed=False, stayed_good=True, gone=True)
    later = report_of(broke=False, stayed_bad=False, fixed=True, stayed_good=True, new=False)
    write_report(earlier, tmp_path / "earlier.json")
    write_report(later, tmp_path / "later.json")

    comparison = compare(
        read_report(tmp_path / "earlier.json"), read_report(tmp_path / "later.json")
    )

    assert comparison.newly_failing == ["broke"]


# EVAL-AC25, AC 9
def test_newly_passing_holds_only_what_failed_and_now_passes() -> None:
    earlier = report_of(broke=True, stayed_bad=False, fixed=False, stayed_good=True, gone=False)
    later = report_of(broke=False, stayed_bad=False, fixed=True, stayed_good=True, new=True)

    assert compare(earlier, later).newly_passing == ["fixed"]


@pytest.mark.parametrize(
    ("earlier", "later", "change"),
    [(2.0, 3.0, 1.0), (None, 3.0, None), (2.0, None, None)],
)
# EVAL-AC26, AC 9
def test_change_in_median_time(
    earlier: float | None, later: float | None, change: float | None
) -> None:
    comparison = compare(report_of(earlier, a=False), report_of(later, a=False))

    assert comparison.median_change_seconds == change


# EVAL-B24, EVAL-B25, AC 9
def test_reports_with_no_shared_case_list_nothing() -> None:
    comparison = compare(report_of(a=True, b=False), report_of(c=False, d=True))

    assert (comparison.newly_failing, comparison.newly_passing) == ([], [])


@pytest.mark.parametrize(
    ("threshold", "a_passed_earlier", "verdict"),
    [
        (0.75, None, True),  # no comparison
        (0.75, False, True),  # a comparison that lists nothing as newly failing
        (0.8, None, False),
        (0.5, True, False),  # case `a` newly fails
    ],
)
# EVAL-AC27, AC 10
def test_verdict(threshold: float, a_passed_earlier: bool | None, verdict: bool) -> None:
    report = report_of(a=False, b=True, c=True, d=True)
    comparison = None
    if a_passed_earlier is not None:
        comparison = compare(report_of(a=a_passed_earlier, b=True, c=True, d=True), report)

    assert passes(report, threshold=threshold, comparison=comparison) is verdict


# EREP-AC21, AC 9
@pytest.mark.parametrize("threshold", [0.5, 0.8])
def test_scores_that_others_add_change_no_verdict(tmp_path: Path, threshold: float) -> None:
    earlier = report_of(a=True, b=True, c=False, d=True)
    later = report_of(a=False, b=True, c=True, d=True)
    path = tmp_path / "report.json"
    data = saved(later, path)
    for case in data["cases"]:
        for run in case["runs"]:
            run["scores"].append({"name": "helpful", "annotator_kind": "LLM", "score": 0})
            run["scores"].append({"name": "tone", "annotator_kind": "HUMAN", "score": 1})
    path.write_text(json.dumps(data), encoding="utf-8")
    scored = read_report(path)

    before, after = compare(earlier, later), compare(earlier, scored)

    assert after == before
    assert passes(scored, threshold=threshold) is passes(later, threshold=threshold)
    assert passes(scored, threshold=threshold, comparison=after) is passes(
        later, threshold=threshold, comparison=before
    )


@pytest.mark.parametrize("threshold", [-0.1, 1.1, 75])
# EVAL-B27, AC 10
def test_threshold_outside_0_to_1_is_refused(threshold: float) -> None:
    with pytest.raises(ValueError, match="threshold"):
        passes(report_of(a=True), threshold=threshold)


# EVAL-AC37
def test_each_model_call_of_a_run_is_priced_on_its_own(tmp_path: Path) -> None:
    golden = [Case(id="a", question="When?", expect=[Contains(contains="noon")])]
    price = Price(input=1.0, output=2.0, long_prompt=Price(input=5.0, output=10.0))
    path = tmp_path / "report.json"

    def report_with(input_tokens: int, calls: list[CallTokens] | None) -> Report:
        result = AgentResult(
            "noon", [], 1.0, input_tokens=input_tokens, output_tokens=1000, calls=calls
        )
        return run_cases(golden, lambda question, earlier: result, price=price)

    long = report_with(100_001, [CallTokens(100_001, 1000)])
    assert long.cost_dollars == pytest.approx((100_001 * 5.0 + 1000 * 10.0) / 1_000_000)

    two = report_with(120_000, [CallTokens(60_000, 500), CallTokens(60_000, 500)])
    assert two.cost_dollars == pytest.approx((120_000 * 1.0 + 1000 * 2.0) / 1_000_000)
    assert (two.input_tokens, two.output_tokens) == (120_000, 1000)

    # A function that gives its totals alone: they count as one call.
    totals = report_with(100_001, None)
    assert totals.cost_dollars == long.cost_dollars

    write_report(two, path)
    assert read_report(path) == two
    data = json.loads(path.read_text(encoding="utf-8"))
    [run] = data["cases"][0]["runs"]
    assert [call["input_tokens"] for call in run["calls"]] == [60_000, 60_000]

    # A report from before the calls were written.
    del run["calls"]
    path.write_text(json.dumps(data), encoding="utf-8")
    assert read_report(path).cost_dollars == two.cost_dollars


# EVAL-AC32
def test_report_sums_the_tokens_and_their_cost(tmp_path: Path) -> None:
    golden = [Case(id=name, question=name, expect=[Contains(contains="noon")]) for name in "abc"]

    def answer(question: str, earlier: Sequence[Exchange]) -> AgentResult:
        if question == "c":
            msg = "no model"
            raise RuntimeError(msg)
        return AgentResult("noon", [], 1.0, input_tokens=1000, output_tokens=100)

    report = run_cases(golden, answer, price=Price(input=0.10, output=0.50))
    write_report(report, tmp_path / "report.json")
    data = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))

    assert (data["input_tokens"], data["output_tokens"]) == (2000, 200)
    assert data["cost_dollars"] == pytest.approx(0.0003)
    assert "Tokens: 2000 in, 200 out ($0.0003)" in to_text(report)
    assert "Tokens: 2000 in, 200 out (price not known)" in to_text(run_cases(golden, answer))
    assert "Tokens: no data" in to_text(report_of(a=True))

    # A report from before the tokens were given.
    for name in ("input_tokens", "output_tokens", "cost_dollars"):
        del data[name]
        for case in data["cases"]:
            for run in case["runs"]:
                run.pop(name, None)
    (tmp_path / "old.json").write_text(json.dumps(data), encoding="utf-8")
    assert read_report(tmp_path / "old.json").input_tokens is None


# A report holds questions and answers, so git has to leave every one of them out.
@pytest.mark.parametrize(
    "path",
    [
        "evals/reports/latest.json",
        "evals/reports/suites/voice-agent.json",
        "evals/reports/before.json",  # a copy that somebody keeps to compare with
    ],
)
# EREP-AC15
def test_git_ignores_every_report(path: str) -> None:
    result = subprocess.run(["git", "check-ignore", "-q", path], cwd=REPO_ROOT, check=False)
    assert result.returncode == 0
