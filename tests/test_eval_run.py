"""Running cases against a function (evaluation.spec.md). All data is invented."""

import pytest

from homespeaker.evaluation.cases import Case, Contains, Expectation, MaxWords
from homespeaker.evaluation.interface import AgentResult
from homespeaker.evaluation.runner import run_cases


def case(case_id: str, *expect: Expectation, runs: int = 1) -> Case:
    return Case(
        id=case_id,
        question=f"question {case_id}",
        runs=runs,
        expect=list(expect) or [Contains(contains="noon")],
    )


def answered(answer: str) -> AgentResult:
    return AgentResult(answer=answer, tool_calls=[], seconds=2.0)


# EVAL-AC14, AC 5
def test_run_is_checked_against_what_the_function_returns() -> None:
    report = run_cases([case("a")], lambda question: answered("It is noon."))

    [result] = report.cases
    [run] = result.runs
    assert (result.id, result.passed, run.passed, run.seconds) == ("a", True, True, 2.0)
    assert (run.error, run.failures) == (None, [])

    # The same case, with a returned answer that breaks its expectation.
    report = run_cases([case("a")], lambda question: answered("It is night."))

    [result] = report.cases
    [run] = result.runs
    assert (result.passed, run.passed) == (False, False)
    [failure] = run.failures
    assert "It is night." in failure.seen


# EVAL-AC15, AC 7
def test_case_runs_as_often_as_it_says() -> None:
    asked: list[str] = []

    def answer(question: str) -> AgentResult:
        asked.append(question)
        return answered("noon")

    # Built without `runs`, unlike the helper's cases, to prove the default.
    without_runs = Case(id="b", question="question b", expect=[Contains(contains="noon")])

    run_cases([case("a", runs=3), without_runs], answer)

    assert asked == ["question a"] * 3 + ["question b"]


# EVAL-AC16, AC 5
def test_one_failing_expectation_fails_the_run() -> None:
    both = case("a", Contains(contains="noon"), MaxWords(max_words=2))

    report = run_cases([both], lambda question: answered("It is noon."))

    [result] = report.cases
    [run] = result.runs
    assert (result.passed, run.passed) == (False, False)
    [failure] = run.failures
    assert "max_words" in failure.expected
    assert "It is noon." in failure.seen


# EVAL-AC17, AC 7
def test_one_failed_run_of_three_fails_the_case() -> None:
    answers = iter(["noon", "night", "noon"])

    report = run_cases([case("a", runs=3)], lambda question: answered(next(answers)))

    [result] = report.cases
    assert [run.passed for run in result.runs] == [True, False, True]
    assert not result.passed
    assert result.share_passed == pytest.approx(2 / 3)


# EVAL-AC18, AC 6
def test_error_fails_its_run_and_the_other_runs_are_made() -> None:
    calls: list[str] = []

    def answer(question: str) -> AgentResult:
        calls.append(question)
        if len(calls) == 1:
            msg = "no model"
            raise RuntimeError(msg)
        return answered("noon")

    report = run_cases([case("a", runs=2), case("b")], answer)

    first, second = report.cases
    failed, made = first.runs
    assert (failed.passed, failed.error, failed.seconds) == (False, "RuntimeError: no model", None)
    assert made.passed
    assert (first.passed, second.passed) == (False, True)


# EVAL-AC30
def test_no_cases_to_run_is_refused() -> None:
    with pytest.raises(ValueError, match="no case to run"):
        run_cases([], lambda question: answered("noon"))


# EVAL-B18, AC 6: an interrupt is not a failed run
def test_keyboard_interrupt_stops_the_whole_run() -> None:
    def answer(question: str) -> AgentResult:
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        run_cases([case("a")], answer)
