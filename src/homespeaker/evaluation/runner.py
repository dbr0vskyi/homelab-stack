"""Running cases against the function under test (EVAL-B13 to EVAL-B18, EVAL-B33)."""

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any

from homespeaker.conversation import Exchange
from homespeaker.evaluation.cases import Case, Expectation, kind_of
from homespeaker.evaluation.checks import check
from homespeaker.evaluation.fingerprints import cases_fingerprint, tools_fingerprint
from homespeaker.evaluation.interface import (
    AnswerFunction,
    Before,
    StoredReminder,
    WithBefore,
)
from homespeaker.evaluation.report import (
    Failure,
    Price,
    Report,
    ReportedExchange,
    ReportedToolCall,
    RunResult,
    Score,
    build_report,
    run_cost,
)

# How many more runs a case gets that did worse than its accepted share (EVAL-B39).
FURTHER_RUNS = 3


def _score(expectation: Expectation, failure: Failure | None) -> Score:
    """The score of one expectation: `failure` is None when it held."""
    explanation = None
    if failure is not None:
        explanation = f"expected: {failure.expected}; seen: {failure.seen}"
    return Score(
        name=kind_of(expectation),
        annotator_kind="CODE",
        score=1 if failure is None else 0,
        label="pass" if failure is None else "fail",
        explanation=explanation,
    )


def _before(case: Case) -> Before:
    """What the case says exists before each of its runs (EVST-B2)."""
    return Before(
        reminders=tuple(
            StoredReminder(item.text, datetime.fromisoformat(item.due)) for item in case.reminders
        ),
        tasks=tuple(task.name for task in case.tasks),
        report=case.report,
    )


def _run(case: Case, answer: AnswerFunction | WithBefore) -> RunResult:
    earlier = tuple(Exchange(item.question, item.answer) for item in case.earlier)
    reported = [ReportedExchange(question=e.question, answer=e.answer) for e in case.earlier]
    try:
        if isinstance(answer, WithBefore):
            result = answer.answer(case.question, earlier, _before(case))
        else:
            result = answer(case.question, earlier)
    # Any error of the function fails this run only. KeyboardInterrupt and
    # SystemExit are not subclasses of Exception, so they still stop everything.
    except Exception as error:
        message = f"{type(error).__name__}: {error}"
        return RunResult(
            passed=False,
            seconds=None,
            error=message,
            failures=[],
            question=case.question,
            earlier=reported,
        )
    checked = [(expectation, check(expectation, result)) for expectation in case.expect]
    failures = [failure for _, failure in checked if failure is not None]
    return RunResult(
        passed=not failures,
        seconds=result.seconds,
        error=None,
        failures=failures,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        calls=None if result.calls is None else list(result.calls),
        question=case.question,
        earlier=reported,
        asked_at=result.asked_at,
        answer=result.answer,
        tool_calls=[
            ReportedToolCall(name=call.name, arguments=dict(call.arguments), result=call.result)
            for call in result.tool_calls
        ],
        scores=[_score(expectation, failure) for expectation, failure in checked],
    )


def run_cases(
    cases: Sequence[Case],
    answer: AnswerFunction | WithBefore,
    *,
    model: str | None = None,
    instructions: str | None = None,
    price: Price | None = None,
    suite: str | None = None,
    prompts: Mapping[str, str] | None = None,
    models: Mapping[str, str] | None = None,
    tools: Sequence[Mapping[str, Any]] | None = None,
    accepted: Mapping[str, float] | None = None,
    limit_dollars: float | None = None,
) -> Report:
    """Run the cases one after another, each as often as it says.

    A case whose share of passed runs is then below the one `accepted` holds for
    its id gets further runs. Once the runs made have cost `limit_dollars`, as
    `price` counts them, no run starts any more. `tools` are the definitions of
    the tools the function offers its model; the report holds their fingerprint.
    The other arguments after `answer` are only passed on to the report.
    """
    if not cases:
        msg = "there is no case to run"
        raise ValueError(msg)
    results: list[tuple[str, list[RunResult]]] = []
    unfinished: list[str] = []
    spent = 0.0
    for case in cases:
        runs: list[RunResult] = []
        due = case.runs
        while len(runs) < due:
            # The margin keeps a sum of floats from falling just short of the limit.
            if limit_dollars is not None and spent >= limit_dollars - 1e-9:
                unfinished.append(case.id)
                break
            run = _run(case, answer)
            runs.append(run)
            spent += run_cost(run, price)
            # Only once, when the case's own runs are made: did it do worse than accepted?
            if (
                len(runs) == case.runs
                and accepted is not None
                and case.id in accepted
                and sum(made.passed for made in runs) / len(runs) < accepted[case.id]
            ):
                due += FURTHER_RUNS
        results.append((case.id, runs))
    return build_report(
        results,
        model=model,
        instructions=instructions,
        price=price,
        case_fields=cases,
        suite=suite,
        prompts=prompts,
        models=models,
        cases_fingerprint=cases_fingerprint(cases),
        tools_fingerprint=None if tools is None else tools_fingerprint(tools),
        unfinished=unfinished,
        stopped_at_limit=bool(unfinished),
    )
