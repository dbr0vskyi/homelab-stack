"""Running cases against the function under test (EVAL-B13 to EVAL-B18, EVAL-B33)."""

from collections.abc import Sequence

from homespeaker.conversation import Exchange
from homespeaker.evaluation.cases import Case
from homespeaker.evaluation.checks import check
from homespeaker.evaluation.interface import AnswerFunction
from homespeaker.evaluation.report import Price, Report, RunResult, build_report


def _run(case: Case, answer: AnswerFunction) -> RunResult:
    earlier = tuple(Exchange(item.question, item.answer) for item in case.earlier)
    try:
        result = answer(case.question, earlier)
    # Any error of the function fails this run only. KeyboardInterrupt and
    # SystemExit are not subclasses of Exception, so they still stop everything.
    except Exception as error:
        message = f"{type(error).__name__}: {error}"
        return RunResult(passed=False, seconds=None, error=message, failures=[])
    checked = (check(expectation, result) for expectation in case.expect)
    failures = [failure for failure in checked if failure is not None]
    return RunResult(
        passed=not failures,
        seconds=result.seconds,
        error=None,
        failures=failures,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        calls=None if result.calls is None else list(result.calls),
    )


def run_cases(
    cases: Sequence[Case],
    answer: AnswerFunction,
    *,
    model: str | None = None,
    instructions: str | None = None,
    price: Price | None = None,
) -> Report:
    """Run the cases one after another, each as often as it says.

    `model`, `instructions` and `price` are only passed on to the report.
    """
    if not cases:
        msg = "there is no case to run"
        raise ValueError(msg)
    results = [(case.id, [_run(case, answer) for _ in range(case.runs)]) for case in cases]
    return build_report(results, model=model, instructions=instructions, price=price)
