"""The report of a set of runs (EVAL-B16, EVAL-B19, EVAL-B21, EVAL-B22).

The models are pydantic models, and their field names are the names in the JSON file.
"""

import math
import statistics
from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Failure(_Model):
    """An expectation that did not hold, in words."""

    expected: str
    seen: str


class RunResult(_Model):
    passed: bool
    seconds: float | None  # None when the function raised
    error: str | None
    failures: list[Failure]


class CaseResult(_Model):
    id: str
    passed: bool
    share_passed: float
    runs: list[RunResult]


class Report(_Model):
    share_passed: float
    median_seconds: float | None
    p95_seconds: float | None
    cases: list[CaseResult]


def _case_result(case_id: str, runs: Sequence[RunResult]) -> CaseResult:
    passed = sum(run.passed for run in runs)
    return CaseResult(
        id=case_id,
        passed=passed == len(runs),
        share_passed=passed / len(runs),
        runs=list(runs),
    )


def _nearest_rank_95(times: Sequence[float]) -> float:
    """The smallest time that at least 95 in 100 of the times do not exceed."""
    rank = math.ceil(95 * len(times) / 100)  # counted from 1
    return sorted(times)[rank - 1]


def build_report(results: Sequence[tuple[str, Sequence[RunResult]]]) -> Report:
    """Sum up the runs of each case, given as pairs of a case id and its runs."""
    cases = [_case_result(case_id, runs) for case_id, runs in results]
    times = [run.seconds for case in cases for run in case.runs if run.seconds is not None]
    return Report(
        share_passed=sum(case.passed for case in cases) / len(cases),
        median_seconds=statistics.median(times) if times else None,
        p95_seconds=_nearest_rank_95(times) if times else None,
        cases=cases,
    )
