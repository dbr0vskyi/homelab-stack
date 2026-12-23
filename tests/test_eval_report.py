"""The report, the comparison and the verdict (evaluation.spec.md). All data is invented."""

import hashlib
import json
from collections.abc import Sequence
from pathlib import Path

import pytest
from pydantic import ValidationError

from homespeaker.conversation import Exchange
from homespeaker.evaluation.cases import Case, Contains
from homespeaker.evaluation.interface import AgentResult, CallTokens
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
