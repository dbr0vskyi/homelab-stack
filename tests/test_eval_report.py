"""The report, the comparison and the verdict (evaluation.spec.md). All data is invented."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from homespeaker.evaluation.report import (
    Comparison,
    Failure,
    Report,
    RunResult,
    build_report,
    compare,
    passes,
    read_report,
    to_text,
    write_report,
)


def passed(seconds: float = 1.0) -> RunResult:
    return RunResult(passed=True, seconds=seconds, error=None, failures=[])


def failed(*failures: Failure, seconds: float = 1.0) -> RunResult:
    return RunResult(passed=False, seconds=seconds, error=None, failures=list(failures))


def raised(error: str = "RuntimeError: no model") -> RunResult:
    return RunResult(passed=False, seconds=None, error=error, failures=[])


def report_of(median: float | None = 1.0, **cases: bool) -> Report:
    """A report with the given cases, each passed or failed, and the given median."""
    report = build_report([(name, [passed() if ok else failed()]) for name, ok in cases.items()])
    return report.model_copy(update={"median_seconds": median})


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


# EVAL-AC22, AC 8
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
def test_times_come_from_the_runs_that_returned(
    runs: list[RunResult], median: float | None, p95: float | None
) -> None:
    report = build_report([("a", runs)])

    assert (report.median_seconds, report.p95_seconds) == (median, p95)


# EVAL-AC22, AC 8
def test_text_says_when_there_is_no_time() -> None:
    assert "no data" in to_text(build_report([("a", [raised()])]))


# EVAL-AC23, AC 8
def test_text_and_json_file_hold_the_same(tmp_path: Path) -> None:
    failure = Failure(expected="contains 'Łódź'", seen="It is noon.")
    report = build_report(
        [("first", [passed(1.234)]), ("second", [failed(failure, seconds=2.345), raised()])]
    )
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
    assert f"{data['share_passed']:.2f}" in text
    assert f"{data['median_seconds']:.2f}" in text
    assert f"{data['p95_seconds']:.2f}" in text


# EVAL-AC23, AC 8
def test_written_report_is_read_back(tmp_path: Path) -> None:
    report = build_report([("a", [passed(1.234), raised()])])
    path = tmp_path / "report.json"

    write_report(report, path)

    assert read_report(path) == report


# EVAL-AC23, AC 8
def test_file_that_is_not_a_report_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "report.json"
    path.write_text('{"cases": []}', encoding="utf-8")

    with pytest.raises(ValidationError):
        read_report(path)


# EVAL-AC24, AC 9
def test_newly_failing_holds_only_what_passed_and_now_fails() -> None:
    earlier = report_of(broke=True, stayed_bad=False, fixed=False, stayed_good=True, gone=True)
    later = report_of(broke=False, stayed_bad=False, fixed=True, stayed_good=True, new=False)

    assert compare(earlier, later).newly_failing == ["broke"]


# EVAL-AC25, AC 9
def test_newly_passing_holds_only_what_failed_and_now_passes() -> None:
    earlier = report_of(broke=True, stayed_bad=False, fixed=False, stayed_good=True, gone=False)
    later = report_of(broke=False, stayed_bad=False, fixed=True, stayed_good=True, new=True)

    assert compare(earlier, later).newly_passing == ["fixed"]


# EVAL-AC26, AC 9
@pytest.mark.parametrize(
    ("earlier", "later", "change"),
    [(2.0, 3.0, 1.0), (None, 3.0, None), (2.0, None, None)],
)
def test_change_in_median_time(
    earlier: float | None, later: float | None, change: float | None
) -> None:
    comparison = compare(report_of(earlier, a=True), report_of(later, a=True))

    assert comparison.median_change_seconds == change


# EVAL-AC24, EVAL-AC25, AC 9
def test_reports_with_no_shared_case_list_nothing() -> None:
    comparison = compare(report_of(a=True, b=False), report_of(c=False, d=True))

    assert (comparison.newly_failing, comparison.newly_passing) == ([], [])


# EVAL-AC27, AC 10
@pytest.mark.parametrize(
    ("threshold", "newly_failing", "verdict"),
    [
        (0.75, None, True),
        (0.75, [], True),
        (0.8, None, False),
        (0.5, ["a"], False),
    ],
)
def test_verdict(threshold: float, newly_failing: list[str] | None, verdict: bool) -> None:
    report = report_of(a=False, b=True, c=True, d=True)
    comparison = None
    if newly_failing is not None:
        comparison = Comparison(
            newly_failing=newly_failing, newly_passing=[], median_change_seconds=None
        )

    assert passes(report, threshold=threshold, comparison=comparison) is verdict


# EVAL-AC27, AC 10
@pytest.mark.parametrize("threshold", [-0.1, 1.1, 75])
def test_threshold_outside_0_to_1_is_refused(threshold: float) -> None:
    with pytest.raises(ValueError, match="threshold"):
        passes(report_of(a=True), threshold=threshold)
