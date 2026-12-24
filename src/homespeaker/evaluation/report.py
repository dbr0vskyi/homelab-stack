"""The report of a set of runs, its comparison and verdict (EVAL-B16, EVAL-B19 to EVAL-B27).

The models are pydantic models, and their field names are the names in the JSON file.
"""

import hashlib
import math
import statistics
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

from homespeaker.evaluation.cases import Case
from homespeaker.evaluation.interface import CallTokens


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Failure(_Model):
    """An expectation that did not hold, in words."""

    expected: str
    seen: str


# A model call with more input tokens than this, cached ones included, has a long prompt.
LONG_PROMPT_TOKENS = 100_000


@dataclass(frozen=True)
class Price:
    """What a model costs, in US dollars per million tokens."""

    input: float
    output: float
    # The prompt cache: reading from it, and writing what is kept for 5 minutes or 1 hour.
    cache_read: float = 0.0
    cache_write_5m: float = 0.0
    cache_write_1h: float = 0.0
    # The prices of a call with a long prompt, for a model that asks more for one.
    long_prompt: Price | None = None

    def for_prompt(self, input_tokens: int) -> Price:
        """The prices of one call with this many input tokens."""
        if self.long_prompt is not None and input_tokens > LONG_PROMPT_TOKENS:
            return self.long_prompt
        return self


# 10 dollars per 1,000 web searches, whatever the model. From
# https://platform.claude.com/docs/en/about-claude/pricing, read on 2026-12-22.
DOLLARS_PER_SEARCH = 0.01


class BilledTokens(Protocol):
    """The token counts of one model call that have prices of their own.

    A Protocol is met by any class with these attributes, without inheriting from
    it. They are properties here so that a frozen dataclass meets it too.
    """

    @property
    def input_tokens(self) -> int: ...
    @property
    def output_tokens(self) -> int: ...
    @property
    def cache_read_tokens(self) -> int: ...
    @property
    def cache_write_5m_tokens(self) -> int: ...
    @property
    def cache_write_1h_tokens(self) -> int: ...


def token_millionths(call: BilledTokens, price: Price) -> float:
    """What the tokens of one call cost, in millionths of a dollar."""
    # A long prompt raises the price of every token of its call, cached ones too.
    price = price.for_prompt(call.input_tokens)
    # `input_tokens` counts the cached ones too, which have prices of their own.
    uncached = (
        call.input_tokens
        - call.cache_read_tokens
        - call.cache_write_5m_tokens
        - call.cache_write_1h_tokens
    )
    return (
        uncached * price.input
        + call.output_tokens * price.output
        + call.cache_read_tokens * price.cache_read
        + call.cache_write_5m_tokens * price.cache_write_5m
        + call.cache_write_1h_tokens * price.cache_write_1h
    )


class ReportedExchange(_Model):
    """A question and its answer from before the case's question."""

    question: str
    answer: str


class ReportedToolCall(_Model):
    name: str
    arguments: dict[str, object]
    result: str | None = None  # None when the function did not give it


class Score(_Model):
    """One judgement of a run: by code here, by a model or a person when added later."""

    name: str
    annotator_kind: Literal["CODE", "LLM", "HUMAN"]
    score: float | None = Field(default=None, ge=0, le=1)  # None: cannot tell
    label: str | None = None
    explanation: str | None = None
    metadata: dict[str, str] = Field(default_factory=dict)


class RunResult(_Model):
    passed: bool
    seconds: float | None  # None when the function raised
    error: str | None
    failures: list[Failure]
    # None when the function raised or did not say.
    input_tokens: int | None = None
    output_tokens: int | None = None
    # What each model call of the run took; None when the function did not say.
    calls: list[CallTokens] | None = None
    # What the run was given and did. The defaults are for older reports.
    question: str | None = None
    earlier: list[ReportedExchange] = Field(default_factory=list)
    asked_at: datetime | None = None
    answer: str | None = None  # None also when the function raised
    spoken: str | None = None  # the part of the answer that is read aloud
    # The run failed because a request to the model got no answer of the model.
    model_unasked: bool = False
    tool_calls: list[ReportedToolCall] = Field(default_factory=list)
    scores: list[Score] = Field(default_factory=list)


class CaseResult(_Model):
    id: str
    passed: bool
    share_passed: float
    runs: list[RunResult]
    # Copied from the case (EVAL-B38).
    must_pass: bool = False
    covers: str | None = None
    judge: list[str] = Field(default_factory=list)


class Report(_Model):
    share_passed: float
    median_seconds: float | None
    p95_seconds: float | None
    cases: list[CaseResult]
    # The defaults let a report written without the fields below be read and compared.
    model: str | None = None
    instructions_fingerprint: str | None = None  # SHA-256 of the instructions, in hex
    # Over the runs that gave their tokens; None when none did.
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_dollars: float | None = None  # None also without a price
    suite: str | None = None
    prompts: dict[str, str] = Field(default_factory=dict)  # name to fingerprint
    models: dict[str, str] = Field(default_factory=dict)  # setting to model
    cases_fingerprint: str | None = None
    tools_fingerprint: str | None = None
    made_on: date | None = None
    stopped_at_limit: bool = False


def _case_result(
    case_id: str, runs: Sequence[RunResult], case: Case | None, *, finished: bool
) -> CaseResult:
    """Sum up one case. `finished` is False when it did not get every run due to it."""
    passed = sum(run.passed for run in runs)
    return CaseResult(
        id=case_id,
        passed=finished and passed == len(runs),
        share_passed=passed / len(runs) if runs else 0.0,
        runs=list(runs),
        must_pass=False if case is None else case.must_pass,
        covers=None if case is None else case.covers,
        judge=[] if case is None else list(case.judge),
    )


def _nearest_rank_95(times: Sequence[float]) -> float:
    """The smallest time that at least 95 in 100 of the times do not exceed."""
    rank = math.ceil(95 * len(times) / 100)  # counted from 1
    return sorted(times)[rank - 1]


def _calls(run: RunResult) -> list[CallTokens]:
    """The calls of a run; none without its tokens."""
    if run.input_tokens is None or run.output_tokens is None:
        return []
    # A run that states its totals alone counts as one call of them.
    return run.calls or [CallTokens(run.input_tokens, run.output_tokens)]


def _price_of(
    call: CallTokens, price: Price | None, prices: Mapping[str, Price] | None
) -> Price | None:
    """The price of the model the call names, or `price` for one that names none."""
    if call.model is None:
        return price
    return (prices or {}).get(call.model)


def run_cost(
    run: RunResult, price: Price | None, prices: Mapping[str, Price] | None = None
) -> float:
    """What a run cost in US dollars. Of a call with no known price the searches count."""
    millionths = 0.0
    searches = 0
    # Call by call: whether a prompt is long is a matter of one call, not of the sum.
    for call in _calls(run):
        searches += call.web_searches
        if (used := _price_of(call, price, prices)) is not None:
            millionths += token_millionths(call, used)
    return millionths / 1_000_000 + searches * DOLLARS_PER_SEARCH


def _usage(
    runs: Sequence[RunResult], price: Price | None, prices: Mapping[str, Price] | None
) -> tuple[int | None, int | None, float | None]:
    """The input tokens, output tokens and cost of the runs that gave their tokens."""
    tokens_in = tokens_out = 0
    known = False
    for run in runs:
        if run.input_tokens is None or run.output_tokens is None:
            continue
        known = True
        tokens_in += run.input_tokens
        tokens_out += run.output_tokens
    if not known:
        return None, None, None
    # A cost that leaves a call out would look like the whole cost, so none is given.
    priced = all(_price_of(call, price, prices) for run in runs for call in _calls(run))
    cost = sum(run_cost(run, price, prices) for run in runs) if priced else None
    return tokens_in, tokens_out, cost


def build_report(
    results: Sequence[tuple[str, Sequence[RunResult]]],
    *,
    model: str | None = None,
    instructions: str | None = None,
    price: Price | None = None,
    prices: Mapping[str, Price] | None = None,
    case_fields: Sequence[Case] = (),
    suite: str | None = None,
    prompts: Mapping[str, str] | None = None,
    models: Mapping[str, str] | None = None,
    cases_fingerprint: str | None = None,
    tools_fingerprint: str | None = None,
    unfinished: Collection[str] = (),
    stopped_at_limit: bool = False,
) -> Report:
    """Sum up the runs of each case, given as pairs of a case id and its runs.

    `model`, `instructions`, `suite`, `prompts`, `models` and the fingerprints say
    what was measured. The report holds a fingerprint of the instructions, not
    their text. `price` and `prices`, by model name, turn tokens into cost.
    `case_fields` are the cases whose own fields are copied into their results.
    `unfinished` are the ids of the cases that did not get every run due to them:
    they did not pass. The report is dated today.
    """
    fingerprint = None
    if instructions is not None:
        fingerprint = hashlib.sha256(instructions.encode()).hexdigest()
    by_id = {case.id: case for case in case_fields}
    cases = [
        _case_result(case_id, runs, by_id.get(case_id), finished=case_id not in unfinished)
        for case_id, runs in results
    ]
    times = [run.seconds for case in cases for run in case.runs if run.seconds is not None]
    every_run = [run for case in cases for run in case.runs]
    tokens_in, tokens_out, cost = _usage(every_run, price, prices)
    return Report(
        share_passed=sum(case.passed for case in cases) / len(cases),
        median_seconds=statistics.median(times) if times else None,
        p95_seconds=_nearest_rank_95(times) if times else None,
        cases=cases,
        model=model,
        instructions_fingerprint=fingerprint,
        input_tokens=tokens_in,
        output_tokens=tokens_out,
        cost_dollars=cost,
        suite=suite,
        prompts=dict(prompts or {}),
        models=dict(models or {}),
        cases_fingerprint=cases_fingerprint,
        tools_fingerprint=tools_fingerprint,
        made_on=date.today(),
        stopped_at_limit=stopped_at_limit,
    )


def _seconds(value: float | None) -> str:
    return "no data" if value is None else f"{value:.3f} s"


def _share(share: float, passed: list[bool]) -> str:
    """The share with the counts behind it: rounded alone, 199 of 200 can read as all."""
    return f"{share:.2f}, {sum(passed)} of {len(passed)}"


def _tokens(report: Report) -> str:
    if report.input_tokens is None or report.output_tokens is None:
        return "no data"
    cost = "price not known" if report.cost_dollars is None else f"${report.cost_dollars:.4f}"
    return f"{report.input_tokens} in, {report.output_tokens} out ({cost})"


def to_text(report: Report) -> str:
    """The report for a person to read."""
    lines = [
        f"Share of cases passed: {_share(report.share_passed, [c.passed for c in report.cases])}",
        f"Median time: {_seconds(report.median_seconds)}",
        f"95th percentile: {_seconds(report.p95_seconds)}",
        f"Tokens: {_tokens(report)}",
        "",
    ]
    if report.stopped_at_limit:
        lines.insert(0, "Stopped at the cost limit: not every run that was due was made.")
    for case in report.cases:
        verdict = "PASS" if case.passed else "FAIL"
        share = _share(case.share_passed, [run.passed for run in case.runs])
        lines.append(f"{verdict} {case.id} (share of runs passed: {share})")
        for number, run in enumerate(case.runs, start=1):
            if run.error is not None:
                lines.append(f"  run {number}: error: {run.error}")
            if run.model_unasked:
                lines.append(f"  run {number}: the model could not be asked")
            for failure in run.failures:
                lines.append(f"  run {number}: expected: {failure.expected}")
                lines.append(f"    seen: {failure.seen}")
    return "\n".join(lines) + "\n"


def write_report(report: Report, path: Path) -> None:
    """Write the report as a JSON file, over any file that is already there."""
    path.write_text(report.model_dump_json(indent=2), encoding="utf-8")


def read_report(path: Path) -> Report:
    """Read a JSON report back. A file that is not a report raises ValidationError."""
    return Report.model_validate_json(path.read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Comparison:
    """What changed from an earlier report to a later one."""

    newly_failing: list[str]
    newly_passing: list[str]
    median_change_seconds: float | None  # None when either report has no median


def compare(earlier: Report, later: Report) -> Comparison:
    """Compare two reports, matching cases by id, in the order of the later report."""
    before = {case.id: case.passed for case in earlier.cases}
    change = None
    if earlier.median_seconds is not None and later.median_seconds is not None:
        change = later.median_seconds - earlier.median_seconds
    return Comparison(
        # `is True` and `is False`: a case the earlier report lacks gives None.
        newly_failing=[c.id for c in later.cases if before.get(c.id) is True and not c.passed],
        newly_passing=[c.id for c in later.cases if before.get(c.id) is False and c.passed],
        median_change_seconds=change,
    )


def passes(report: Report, *, threshold: float, comparison: Comparison | None = None) -> bool:
    """The verdict: enough cases passed, and no case newly fails."""
    if not 0 <= threshold <= 1:
        msg = f"threshold must be from 0 to 1, not {threshold}"
        raise ValueError(msg)
    if comparison is not None and comparison.newly_failing:
        return False
    return report.share_passed >= threshold
