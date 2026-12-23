"""When a case or a suite has clearly dropped (evaluation-scores.spec.md). All data is invented."""

import random
from collections.abc import Sequence
from fractions import Fraction

import pytest

from homespeaker.conversation import Exchange
from homespeaker.evaluation.cases import Case, Contains
from homespeaker.evaluation.drops import Counts, find_drops
from homespeaker.evaluation.interface import AgentResult
from homespeaker.evaluation.report import Report
from homespeaker.evaluation.runner import run_cases


def suite(cases: int, passed: int = 3, runs: int = 3) -> dict[str, tuple[int, int]]:
    """Counts of `cases` cases that all passed `passed` of `runs` runs."""
    return {f"c{number}": (passed, runs) for number in range(cases)}


def worse(base: Counts, count: int, result: tuple[int, int]) -> dict[str, tuple[int, int]]:
    """`base` with its first `count` cases at `result`."""
    return {**base, **dict.fromkeys(list(base)[:count], result)}


# SCORE-B13, SCORE-AC14, AC 15
@pytest.mark.parametrize(
    ("base", "new", "clear"),
    [
        ((3, 3), (2, 6), True),
        ((2, 3), (2, 6), True),
        ((2, 3), (3, 6), False),
        ((1, 3), (0, 6), False),
        ((3, 3), (5, 6), False),
    ],
)
def test_when_a_case_has_clearly_dropped(
    base: tuple[int, int], new: tuple[int, int], clear: bool
) -> None:
    drops = find_drops({"a": base}, {"a": new})

    [case] = drops.cases
    assert (case.case_id, case.base, case.new, case.clear) == ("a", base, new, clear)


# SCORE-B14, SCORE-AC14, AC 15
def test_a_suite_drop_of_ten_points_over_six_cases_is_clear() -> None:
    base = suite(20)

    drops = find_drops(base, worse(base, 6, (2, 3)))

    assert drops.suite is not None
    assert (drops.suite.base, drops.suite.new) == ((60, 60), (54, 60))
    assert (drops.suite.chance, drops.suite.clear) == (Fraction(1, 64), True)
    # No case on its own has clearly dropped.
    assert [case.clear for case in drops.cases] == [False] * 6
    # The same input, the same verdict: nothing is drawn by chance.
    assert find_drops(base, worse(base, 6, (2, 3))) == drops


# SCORE-B14, SCORE-AC14, AC 15
@pytest.mark.parametrize(
    ("base", "new"),
    [
        # Four worse cases and none better: the chance is 1 in 16, however big the drop.
        (suite(20), worse(suite(20), 4, (0, 3))),
        # 5 points lower, over six cases.
        (suite(40), worse(suite(40), 6, (2, 3))),
    ],
)
def test_a_suite_drop_that_is_not_clear(base: Counts, new: Counts) -> None:
    drops = find_drops(base, new)

    assert drops.suite is not None
    assert not drops.suite.clear


# SCORE-B14, SCORE-AC14, AC 15
@pytest.mark.parametrize(
    ("base", "new", "chance"),
    [
        # Four cases did worse. The fifth has the same share on twice the runs.
        (
            worse(suite(5), 1, (2, 3)),
            worse(suite(5, 3, 6), 1, (4, 6)),
            Fraction(1, 16),
        ),
        # No case's share changed: only the five that always fail ran more often.
        (
            worse(suite(10), 5, (0, 3)),
            worse(suite(10), 5, (0, 6)),
            Fraction(1),
        ),
    ],
)
def test_a_case_whose_share_is_the_same_counts_for_nothing(
    base: Counts, new: Counts, chance: Fraction
) -> None:
    drops = find_drops(base, new)

    assert drops.suite is not None
    assert (drops.suite.chance, drops.suite.clear) == (chance, False)


# SCORE-B14, SCORE-B18, AC 15
def test_cases_of_one_side_only_are_no_drop() -> None:
    drops = find_drops(suite(6), {f"new{number}": (0, 3) for number in range(6)})

    assert (drops.cases, drops.suite, drops.clear) == ([], None, False)
    assert drops.only_base == [f"c{number}" for number in range(6)]
    assert drops.only_new == [f"new{number}" for number in range(6)]


def _counts(report: Report) -> dict[str, tuple[int, int]]:
    return {c.id: (sum(run.passed for run in c.runs), len(c.runs)) for c in report.cases}


# SCORE-B22, SCORE-AC15, AC 15
def test_an_unchanged_suite_is_seldom_stopped() -> None:
    # Seeded, so the test gives the same result on every run.
    chance = random.Random(20260101)  # noqa: S311  (a simulation, no secret)
    cases = [
        Case(id=f"c{number}", question="q", runs=3, expect=[Contains(contains="yes")])
        for number in range(20)
    ]

    def answer(question: str, earlier: Sequence[Exchange]) -> AgentResult:
        said = "yes" if chance.random() < 0.95 else "no"
        return AgentResult(answer=said, tool_calls=[], seconds=1.0)

    comparisons = 500
    stopped = 0
    further = 0
    for _ in range(comparisons):
        first = run_cases(cases, answer)
        accepted = {case.id: case.share_passed for case in first.cases}
        second = run_cases(cases, answer, accepted=accepted)
        further += sum(len(case.runs) > 3 for case in second.cases)
        stopped += find_drops(_counts(first), _counts(second)).clear

    assert further > 0  # the simulation did make further runs
    assert stopped <= comparisons * 5 / 100
