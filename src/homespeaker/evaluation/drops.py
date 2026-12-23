"""Which drops from an earlier score are clear (evaluation-scores.spec.md, SCORE-B13, B14).

Only counting, with whole numbers and fractions: no file, no random number and no
rounding, so the same counts always give the same verdict.
"""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction

# Of each case, by id: how many runs passed and how many there were (at least 1).
type Counts = Mapping[str, tuple[int, int]]


@dataclass(frozen=True)
class CaseDrop:
    """A case that passes a smaller share of its runs than before."""

    case_id: str
    base: tuple[int, int]  # passed, runs
    new: tuple[int, int]
    clear: bool


@dataclass(frozen=True)
class SuiteDrop:
    """A smaller share of passed runs over the cases that both sides hold."""

    base: tuple[int, int]  # passed, runs
    new: tuple[int, int]
    chance: Fraction  # of falls at least this big when each case's two shares are swapped
    clear: bool


@dataclass(frozen=True)
class Drops:
    cases: list[CaseDrop]  # the clear ones and the others
    suite: SuiteDrop | None  # None when the share over the common cases is not smaller
    only_base: list[str]  # cases that one side holds and the other does not: no drop
    only_new: list[str]

    @property
    def clear(self) -> bool:
        """Whether any case, or the suite, has clearly dropped."""
        return any(case.clear for case in self.cases) or (
            self.suite is not None and self.suite.clear
        )


def _case_drop(case_id: str, base: tuple[int, int], new: tuple[int, int]) -> CaseDrop | None:
    (base_passed, base_runs), (new_passed, new_runs) = base, new
    if new_passed * base_runs >= base_passed * new_runs:
        return None
    # At least two thirds passed before, and at most one third passes now.
    clear = 3 * base_passed >= 2 * base_runs and 3 * new_passed <= new_runs
    return CaseDrop(case_id, base, new, clear)


def _total(results: Sequence[tuple[int, int]]) -> tuple[int, int]:
    return sum(passed for passed, _ in results), sum(runs for _, runs in results)


def _chance(pairs: Sequence[tuple[tuple[int, int], tuple[int, int]]]) -> Fraction:
    """The share of all ways to swap the cases' two shares that fall at least as far as seen.

    Each case counts by how far its own share fell. Swapping its two shares turns
    that fall into a rise of the same size, so a case with an unchanged share counts
    for nothing, however often it ran on each side.
    """
    falls = [Fraction(*base) - Fraction(*new) for base, new in pairs]
    # `ways` counts the choices made so far by the sum they give: a choice for one
    # case after another, far fewer different sums than the 2**n choices.
    ways: Counter[Fraction] = Counter({Fraction(0): 1})
    for fall in falls:
        after: Counter[Fraction] = Counter()
        for total, count in ways.items():
            after[total + fall] += count  # kept
            after[total - fall] += count  # swapped
        ways = after
    seen = sum(falls, Fraction(0))
    as_far = sum(count for total, count in ways.items() if total >= seen)
    return Fraction(as_far, 2 ** len(pairs))


def _suite_drop(pairs: Sequence[tuple[tuple[int, int], tuple[int, int]]]) -> SuiteDrop | None:
    if not pairs:
        return None
    base = _total([before for before, _ in pairs])
    new = _total([now for _, now in pairs])
    drop = Fraction(*base) - Fraction(*new)
    if drop <= 0:
        return None
    chance = _chance(pairs)
    # At least 10 percentage points, and a chance below 5 percent.
    clear = drop >= Fraction(1, 10) and chance < Fraction(1, 20)
    return SuiteDrop(base, new, chance, clear)


def find_drops(base: Counts, new: Counts) -> Drops:
    """Compare the counts of a new result with those of the score on the base branch."""
    common = [case_id for case_id in new if case_id in base]
    found = [_case_drop(case_id, base[case_id], new[case_id]) for case_id in common]
    return Drops(
        cases=[drop for drop in found if drop is not None],
        suite=_suite_drop([(base[case_id], new[case_id]) for case_id in common]),
        only_base=[case_id for case_id in base if case_id not in new],
        only_new=[case_id for case_id in new if case_id not in base],
    )
