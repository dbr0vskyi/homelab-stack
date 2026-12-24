"""Running cases against a function (evaluation.spec.md). All data is invented."""

from collections.abc import Sequence
from dataclasses import replace

import pytest

from homespeaker.conversation import Exchange
from homespeaker.evaluation.cases import Case, Contains, EarlierExchange, Expectation, MaxWords
from homespeaker.evaluation.checks import AnswerCheck
from homespeaker.evaluation.interface import AgentResult, AnswerFunction
from homespeaker.evaluation.report import Failure, Price, RunResult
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
    report = run_cases([case("a")], lambda question, earlier: answered("It is noon."))

    [result] = report.cases
    [run] = result.runs
    assert (result.id, result.passed, run.passed, run.seconds) == ("a", True, True, 2.0)
    assert (run.error, run.failures) == (None, [])

    # The same case, with a returned answer that breaks its expectation.
    report = run_cases([case("a")], lambda question, earlier: answered("It is night."))

    [result] = report.cases
    [run] = result.runs
    assert (result.passed, run.passed) == (False, False)
    [failure] = run.failures
    assert "It is night." in failure.seen


# EVAL-AC15, AC 7
def test_case_runs_as_often_as_it_says() -> None:
    asked: list[str] = []

    def answer(question: str, earlier: Sequence[Exchange]) -> AgentResult:
        asked.append(question)
        return answered("noon")

    # Built without `runs`, unlike the helper's cases, to prove the default.
    without_runs = Case(id="b", question="question b", expect=[Contains(contains="noon")])

    run_cases([case("a", runs=3), without_runs], answer)

    assert asked == ["question a"] * 3 + ["question b"]


# EVAL-AC16, AC 5
def test_one_failing_expectation_fails_the_run() -> None:
    both = case("a", Contains(contains="noon"), MaxWords(max_words=2))

    report = run_cases([both], lambda question, earlier: answered("It is noon."))

    [result] = report.cases
    [run] = result.runs
    assert (result.passed, run.passed) == (False, False)
    [failure] = run.failures
    assert "max_words" in failure.expected
    assert "It is noon." in failure.seen


# EVAL-AC17, AC 7
def test_one_failed_run_of_three_fails_the_case() -> None:
    answers = iter(["noon", "night", "noon"])

    report = run_cases([case("a", runs=3)], lambda question, earlier: answered(next(answers)))

    [result] = report.cases
    assert [run.passed for run in result.runs] == [True, False, True]
    assert not result.passed
    assert result.share_passed == pytest.approx(2 / 3)


# EVAL-AC18, AC 6
def test_error_fails_its_run_and_the_other_runs_are_made() -> None:
    calls: list[str] = []

    def answer(question: str, earlier: Sequence[Exchange]) -> AgentResult:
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
        run_cases([], lambda question, earlier: answered("noon"))


# EVAL-AC34, AC 9
def test_function_receives_the_earlier_exchanges_of_its_case() -> None:
    received: list[tuple[str, Sequence[Exchange]]] = []

    def answer(question: str, earlier: Sequence[Exchange]) -> AgentResult:
        received.append((question, earlier))
        return answered("noon")

    earlier = [
        EarlierExchange(question="Say one.", answer="One."),
        EarlierExchange(question="Say two.", answer="Two."),
    ]
    with_earlier = case("a", runs=2).model_copy(update={"earlier": earlier})

    run_cases([with_earlier, case("b")], answer)

    given = (Exchange("Say one.", "One."), Exchange("Say two.", "Two."))
    assert received == [("question a", given)] * 2 + [("question b", ())]


def scripted(*answers: str, asked: list[str] | None = None) -> AnswerFunction:
    """A function that gives these answers in turn, each run costing $0.60 at PRICE."""
    remaining = iter(answers)

    def answer(question: str, earlier: Sequence[Exchange]) -> AgentResult:
        if asked is not None:
            asked.append(question)
        return AgentResult(next(remaining), [], 1.0, input_tokens=1_000_000, output_tokens=0)

    return answer


PRICE = Price(input=0.6, output=0.0)


# EVAL-AC41, AC 18
def test_case_that_did_worse_than_accepted_gets_three_more_runs() -> None:
    asked: list[str] = []
    answers = ["noon", "night", "noon", "noon", "noon", "night", "noon"]

    report = run_cases(
        [case("a", runs=3), case("b")],
        scripted(*answers, asked=asked),
        accepted={"a": 1.0},
    )

    first, second = report.cases
    # The further runs are made before the next case, and all six count.
    assert asked == ["question a"] * 6 + ["question b"]
    assert [run.passed for run in first.runs] == [True, False, True, True, True, False]
    assert (first.passed, second.passed) == (False, True)
    assert first.share_passed == pytest.approx(4 / 6)


# EVAL-AC41, AC 18
@pytest.mark.parametrize("accepted", [{"a": 2 / 3}, {"a": 1 / 3}, {"other": 1.0}, None])
def test_case_that_did_not_do_worse_gets_no_further_run(
    accepted: dict[str, float] | None,
) -> None:
    report = run_cases([case("a", runs=3)], scripted("noon", "night", "noon"), accepted=accepted)

    [result] = report.cases
    assert len(result.runs) == 3


# EVAL-AC42, EVAL-AC43, AC 9
@pytest.mark.parametrize(("limit", "made"), [(1.20, 2), (1.21, 3), (0.0, 0), (-1.0, 0)])
def test_no_run_starts_once_the_cost_has_reached_the_limit(limit: float, made: int) -> None:
    asked: list[str] = []

    report = run_cases(
        [case("a", runs=3), case("b", runs=3)],
        scripted(*["noon"] * 6, asked=asked),
        price=PRICE,
        limit_dollars=limit,
    )

    first, second = report.cases
    assert len(asked) == made
    assert (len(first.runs), len(second.runs)) == (made, 0)
    # Every run made passed, but the cases did not get the runs due to them.
    assert (first.passed, second.passed) == (made == 3, False)
    assert (second.share_passed, report.share_passed) == (0, 0.5 if made == 3 else 0)
    assert report.stopped_at_limit


# EVAL-AC43, AC 9, AC 18
def test_case_stopped_during_its_further_runs_did_not_pass() -> None:
    report = run_cases(
        [case("a", runs=3)],
        scripted("noon", "night", "noon", "noon"),
        price=PRICE,
        limit_dollars=2.40,
        accepted={"a": 1.0},
    )

    [result] = report.cases
    assert (len(result.runs), result.passed, report.stopped_at_limit) == (4, False, True)


# EVAL-AC42, AC 9
def test_run_that_reaches_the_limit_with_no_run_left_due_is_no_stop() -> None:
    report = run_cases(
        [case("a", runs=2)], scripted("noon", "noon"), price=PRICE, limit_dollars=1.20
    )

    [result] = report.cases
    assert (len(result.runs), result.passed, report.stopped_at_limit) == (2, True, False)


# EVAL-AC42, AC 9
def test_runs_that_state_no_tokens_count_nothing() -> None:
    def broken(question: str, earlier: Sequence[Exchange]) -> AgentResult:
        msg = "no model"
        raise RuntimeError(msg)

    report = run_cases([case("a", runs=5)], broken, price=PRICE, limit_dollars=0.60)

    [result] = report.cases
    assert (len(result.runs), report.stopped_at_limit) == (5, False)


def of_suite(result: AgentResult, checks: Sequence[AnswerCheck] = ()) -> RunResult:
    """One run of a case that expects `noon`, in a case file that names a suite."""
    report = run_cases([case("a")], lambda question, earlier: result, suite="travel", checks=checks)
    [run] = report.cases[0].runs
    return run


@pytest.mark.parametrize(
    ("answer", "spoken", "failed"),
    [
        ("It is **noon**.", None, "no_markdown"),
        ("It is `noon`.", None, "no_markdown"),
        ("See [noon](https://noon.example).", None, "no_markdown"),
        ("  ## Today\nnoon", None, "no_markdown"),
        ("The page, #### Today noon", None, "no_markdown"),
        ("As said:\n> noon", None, "no_markdown"),
        ("| noon |", None, "no_markdown"),
        ("noon", "*noon*", "no_markdown"),
        ("It is _noon_.", None, "no_markdown"),
        ("It is __very noon__.", None, "no_markdown"),
        ("Times:\n* noon", None, "no_markdown"),
        ("```\nnoon", None, "no_markdown"),
        ("noon", "## noon", "no_markdown"),
        ("- noon\n- number #4 in line", "noon", None),
        ("noon, but I Could Not Finish that.", None, "finished"),
        ("noon", "This message was not finished.", "finished"),
    ],
)
# EVAL-AC47, EVAL-AC48, AC 9
def test_every_answer_of_a_suite_is_checked(
    answer: str, spoken: str | None, failed: str | None
) -> None:
    run = of_suite(replace(answered(answer), spoken=spoken))

    # The case's own expectation holds in every one.
    scores = {score.name: score.score for score in run.scores}
    assert scores["contains"] == 1
    assert [name for name, score in scores.items() if score == 0] == ([failed] if failed else [])
    assert {"no_markdown", "finished"} <= scores.keys()
    assert run.passed is (failed is None)
    assert len(run.failures) == (0 if failed is None else 1)
    # In a file that names no suite neither check is made.
    result = replace(answered(answer), spoken=spoken)
    [bare] = run_cases([case("a")], lambda question, earlier: result).cases[0].runs
    assert bare.passed
    assert [score.name for score in bare.scores] == ["contains"]


@pytest.mark.parametrize(
    ("answer", "holds"),
    [
        ("5 * 6", True),
        ("2*3*4", True),
        ("(2+3)*(4+5)*(1+1)", True),
        ("(a+b)*c*(d+e)", True),
        ("[3+4]*[5+6]*[7]", True),
        ("{a}*{b}*{c}", True),
        ('"*.py" or "*.txt"', True),
        ("`*.py` or `*.txt`", True),
        ("home/*/logs/*.txt", True),
        ("*.py and src/*", True),
        ("a * alone", True),
        ("a ` alone", True),
        ("**word*", True),
        ("#home", True),
        ("- an item", True),
        ("https://example.org/a_b/_c_", True),
        ("https://example.org/s?q=*new*", True),
        ("www.example.org/_a_", True),
        ("example.org/s?q=*new*", True),
        ("max_words", True),
        ("__main__", True),
        ("*split\nover lines*", True),
        ("src/**/*.py and lib/**/*.md", True),
        ("5 *-3", True),
        ("**rain**", False),
        ("**-5 °C**", False),
        ("**\u22125 °C**", False),
        ("**+20%**", False),
        ("**#1**", False),
        ("**C++**", False),
        ("**open**/**closed**", False),
        ("*rain*", False),
        ("***rain***", False),
        ("`rain`", False),
        ("**_x_**", False),
        ("__very soon__", False),
        ("_soon_", False),
        ("**https://example.org/page**", False),
        ("_example.org/page_", False),
        ("**https://example.org/**", False),
        ("**https://example.org/page**—open daily", False),
        ("(**free**)", False),
        ("**open**", False),
        ("(*open*)", False),
        ('"**open**"', False),
        ("**open:** 10", False),
        ("**(open)**", False),
        ("**https://example.org/page** now", False),
        ("**https://example.org/page**.", False),
        ("**https://example.org/page**\u2013now", False),
    ],
)
# EVAL-AC53, AC 6
def test_no_markdown_fails_for_formatting_only(answer: str, holds: bool) -> None:
    run = of_suite(answered(answer))

    scores = {score.name: score.score for score in run.scores}
    assert scores["no_markdown"] == int(holds)


# EVAL-B15
def test_a_check_that_the_caller_adds_is_made_on_every_answer() -> None:
    def short(result: AgentResult) -> Failure | None:
        if len(result.answer) <= 4:
            return None
        return Failure(expected="at most 4 letters", seen=result.answer)

    held = of_suite(answered("noon"), [AnswerCheck("short", short)])
    missed = of_suite(answered("It is noon."), [AnswerCheck("short", short)])

    assert held.passed
    assert not missed.passed
    assert missed.failures == [Failure(expected="at most 4 letters", seen="It is noon.")]
    assert [(score.name, score.score) for score in missed.scores][-1] == ("short", 0)


# EVAL-B18, AC 6: an interrupt is not a failed run
def test_keyboard_interrupt_stops_the_whole_run() -> None:
    def answer(question: str, earlier: Sequence[Exchange]) -> AgentResult:
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        run_cases([case("a")], answer)
