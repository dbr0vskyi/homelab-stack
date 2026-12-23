"""The merge check of one suite's score (evaluation-scores.spec.md, SCORE-B9 to B20).

It needs no key and asks no model: it reads score files, the cases and what the
caller says is measured now. It writes nothing.
"""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from homespeaker.evaluation.cases import CaseFile
from homespeaker.evaluation.drops import find_drops
from homespeaker.evaluation.fingerprints import cases_fingerprint, tools_fingerprint
from homespeaker.evaluation.scores import (
    ScoreFile,
    base_scored_suites,
    counts,
    read_base_score,
    read_score,
    score_path,
    scored_suites,
)


class Measurement(Protocol):
    """What an evaluation made now would measure, apart from the cases.

    A "protocol": any object with these attributes fits, so the harness needs to
    import nothing of the agent that is measured.
    """

    @property
    def prompts(self) -> Mapping[str, str]: ...
    @property
    def models(self) -> Mapping[str, str]: ...
    @property
    def tools(self) -> Sequence[Mapping[str, Any]]: ...


@dataclass
class Verdict:
    """What the check says of one suite."""

    lines: list[str] = field(default_factory=list)
    failed: bool = False

    def say(self, line: str) -> None:
        self.lines.append(line)

    def fail(self, line: str) -> None:
        self.lines.append(line)
        self.failed = True


def _changed_names(before: Mapping[str, str], now: Mapping[str, str]) -> str:
    names = before.keys() | now.keys()
    return ", ".join(sorted(name for name in names if before.get(name) != now.get(name)))


def _stale_parts(score: ScoreFile, suite: CaseFile, measure: Measurement) -> list[str]:
    """What differs between what the score was taken for and what is there now."""
    parts = []
    if score.prompts != measure.prompts:
        parts.append(f"prompts ({_changed_names(score.prompts, measure.prompts)})")
    if score.cases_fingerprint != cases_fingerprint(suite.cases):
        parts.append("cases")
    if score.tools_fingerprint != tools_fingerprint(measure.tools):
        parts.append("tool definitions")
    if score.models != measure.models:
        parts.append(f"models ({_changed_names(score.models, measure.models)})")
    return parts


def _judge_drops(
    verdict: Verdict, name: str, before: ScoreFile, score: ScoreFile, base: str
) -> None:
    drops = find_drops(counts(before), counts(score))
    found = [(f"case {drop.case_id}", drop.base, drop.new, drop.clear) for drop in drops.cases]
    if drops.suite is not None:
        suite = drops.suite
        found.append(("the whole suite", suite.base, suite.new, suite.clear))
    reason = (score.reason or "").strip()
    for what, old, new, clear in found:
        line = (
            f"suite {name}: {what}: {old[0]} of {old[1]} runs passed on {base},"
            f" {new[0]} of {new[1]} now"
        )
        if not clear:
            verdict.say(f"{line} (a drop that is not clear)")
        elif reason:
            verdict.say(f"{line} (a clear drop, accepted: {reason})")
        else:
            verdict.fail(f"{line} (a clear drop without a reason)")
    for case_id in drops.only_base:
        verdict.say(f"suite {name}: case {case_id} is only in the score on {base}")
    for case_id in drops.only_new:
        verdict.say(f"suite {name}: case {case_id} is only in the score here")


def _how_to_score(name: str) -> str:
    """The commands that give a suite a new score.

    Not joined with `&&`: `eval` exits 1 when any case failed a run, and the report of
    such an evaluation can still be accepted.
    """
    return (
        " Run these two commands, the second also when a case failed:\n"
        f"  uv run homespeaker eval {name}\n"
        f"  uv run homespeaker eval-accept {name}"
    )


def check_suite(name: str, suite: CaseFile, measure: Measurement, *, base: str) -> Verdict:
    """Judge the score of a suite against the repository and the branch `base`.

    Raises CannotReadError when a score or the base branch cannot be read.
    """
    score = read_score(score_path(name))
    before = read_base_score(base, name)
    verdict = Verdict()
    if score is None:
        if before is None:
            verdict.say(f"suite {name}: no score file, and none on {base}")
        else:
            verdict.fail(f"suite {name}: no score file, but {base} has one.{_how_to_score(name)}")
        return verdict
    stale = _stale_parts(score, suite, measure)
    if stale:
        verdict.fail(
            f"suite {name}: {', '.join(stale)} changed since its score was taken."
            f"{_how_to_score(name)}"
        )
    for case in score.cases:
        if case.must_pass and case.passed < case.runs:
            verdict.fail(
                f"suite {name}: must-pass case {case.id} passed {case.passed} of {case.runs} runs"
            )
    # A stale score is still compared, so that all that is wrong is said at once.
    if before is not None:
        _judge_drops(verdict, name, before, score, base)
    if not verdict.failed:
        verdict.say(f"suite {name}: passed")
    return verdict


def check_gone_suites(suites: Collection[str], *, base: str) -> Verdict:
    """Fail each score, here or on `base`, of a suite that is not among `suites`.

    Removing or renaming a suite must not take its score out of the check: its cases,
    also the must-pass ones, would be gone without a word, and after a rename a drop
    would have no earlier score to be measured from.

    Raises CannotReadError when a score or the base branch cannot be read.
    """
    verdict = Verdict()
    for name in sorted((scored_suites() | base_scored_suites(base)) - set(suites)):
        before = read_base_score(base, name)
        score = before if before is not None else read_score(score_path(name))
        where = f"on {base}" if before is not None else "here"
        for case in score.cases if score is not None else []:
            kind = "must-pass case" if case.must_pass else "case"
            verdict.say(f"suite {name}: {kind} {case.id} is only in the score {where}")
        verdict.fail(
            f"suite {name}: it has a score {where}, but no case file here names it. Restore the"
            f" suite. If you removed or renamed it on purpose, delete {score_path(name)} and"
            " merge over this failure."
        )
    return verdict
