"""The accepted score of a suite: its file and how one is accepted (evaluation-scores.spec.md).

A score file is committed, so it holds numbers, ids and fingerprints only: no
question, answer or error text.
"""

import os
import shutil
import subprocess
from datetime import date
from pathlib import Path
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from homespeaker.evaluation.drops import Drops, find_drops
from homespeaker.evaluation.report import Report, read_report

# From the working directory: run the commands in the repository.
SCORES_PATH = Path("evals/scores")


class CannotReadError(ValueError):
    """Something that is needed cannot be read or written; the message names it."""


class ScoreFileError(CannotReadError):
    """A file cannot be read or is no score; the message names it."""


class NotAcceptedError(ValueError):
    """A report that may not be accepted; the message says why."""


class _Model(BaseModel):
    # forbid: an unknown field is an error. strict: `"3"` is not a number.
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class CaseScore(_Model):
    """How many runs of one case there were and how many of them passed."""

    id: str
    must_pass: bool
    runs: int = Field(ge=1)
    passed: int = Field(ge=0)

    @model_validator(mode="after")
    def _no_more_passed_than_runs(self) -> Self:
        if self.passed > self.runs:
            msg = "more runs passed than were made"
            raise ValueError(msg)
        return self


class ScoreFile(_Model):
    """A score file. Every field is written, `null` when there is nothing to say."""

    suite: str
    prompts: dict[str, str]
    cases_fingerprint: str
    tools_fingerprint: str
    models: dict[str, str]
    made_on: date
    cost_dollars: float | None
    reason: str | None
    cases: list[CaseScore]

    @model_validator(mode="after")
    def _ids_are_unique(self) -> Self:
        if len({case.id for case in self.cases}) != len(self.cases):
            msg = "a case id is used twice"
            raise ValueError(msg)
        return self


def score_path(suite: str) -> Path:
    """Where the score file of a suite is."""
    return SCORES_PATH / f"{suite}.json"


def _parse(content: str | bytes, name: str) -> ScoreFile:
    """The score in this text; `name` says in an error where the text is from."""
    try:
        return ScoreFile.model_validate_json(content)
    except ValidationError as error:
        # Without the input: the file may hold something that must not be printed.
        cause = error.errors(include_input=False, include_url=False)[0]["msg"]
        msg = f"{name} is not a score file: {cause}"
        raise ScoreFileError(msg) from error


def read_score(path: Path) -> ScoreFile | None:
    """The score in this file, or None when there is no file."""
    try:
        content = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError) as error:
        msg = f"{path} cannot be read: {error}"
        raise ScoreFileError(msg) from error
    return _parse(content, str(path))


def _git(*arguments: str) -> bytes | None:
    """What a git command prints, or None when it fails."""
    git = shutil.which("git")
    if git is None:
        msg = "git is not installed, so no base branch can be read"
        raise CannotReadError(msg)
    # S603: no shell runs, and the only free text is the branch the caller names, which
    # `rev-parse --end-of-options` has checked to be a commit before any other use.
    done = subprocess.run([git, *arguments], capture_output=True, check=False)  # noqa: S603
    return done.stdout if done.returncode == 0 else None


def _check_base(base: str) -> None:
    """Refuse a base branch that git does not know, before it is used for anything else."""
    if _git("rev-parse", "--verify", "--quiet", "--end-of-options", f"{base}^{{commit}}") is None:
        msg = f"the base branch {base!r} cannot be read"
        raise CannotReadError(msg)


def scored_suites() -> set[str]:
    """The names of the suites that have a score file here."""
    return {path.stem for path in SCORES_PATH.glob("*.json")}


def base_scored_suites(base: str) -> set[str]:
    """The names of the suites that have a score file on the branch `base`."""
    _check_base(base)
    # The closing `/` lists what the folder holds; `-z` gives each name as it is.
    listed = _git("ls-tree", "--name-only", "-z", base, "--", f"{SCORES_PATH.as_posix()}/")
    if listed is None:
        msg = f"{base}:{SCORES_PATH.as_posix()} cannot be read"
        raise CannotReadError(msg)
    paths = [Path(os.fsdecode(name)) for name in listed.split(b"\0") if name]
    return {path.stem for path in paths if path.suffix == ".json"}


def read_base_score(base: str, suite: str) -> ScoreFile | None:
    """The score of a suite on the branch `base`, or None when that branch has none."""
    _check_base(base)
    path = score_path(suite).as_posix()
    listed = _git("ls-tree", base, "--", path)
    if listed == b"":
        return None
    # `./` makes the path one from the working directory, as `ls-tree` takes it.
    content = None if listed is None else _git("show", f"{base}:./{path}")
    if content is None:
        msg = f"{base}:{path} cannot be read"
        raise ScoreFileError(msg)
    return _parse(content, f"{base}:{path}")


def accepted_shares(score: ScoreFile) -> dict[str, float]:
    """The share of runs that passed of each case, by case id."""
    return {case.id: case.passed / case.runs for case in score.cases}


def counts(score: ScoreFile) -> dict[str, tuple[int, int]]:
    """The passed runs and all runs of each case, by case id."""
    return {case.id: (case.passed, case.runs) for case in score.cases}


def _score_of(report: Report, suite: str, path: Path, reason: str | None) -> ScoreFile:
    """The score that a report of this suite gives; `path` is where the report is from."""
    again = f"Evaluate again: uv run homespeaker eval {suite}"
    if (
        report.suite != suite
        or not report.prompts
        or not report.models
        or report.cases_fingerprint is None
        or report.tools_fingerprint is None
        or report.made_on is None
    ):
        msg = f"{path} is not a report of the suite {suite} with all that a score needs. {again}"
        raise CannotReadError(msg)
    # Before the cases are counted: a stopped report may hold a case without any run.
    if report.stopped_at_limit:
        msg = (
            "Not accepted: the evaluation stopped at its cost limit,"
            " so not every run that was due was made."
        )
        raise NotAcceptedError(msg)
    if any(run.model_unasked for case in report.cases for run in case.runs):
        msg = f"Not accepted: in at least one run the model could not be asked. {again}"
        raise NotAcceptedError(msg)
    # Only these fields: a score holds no question, answer, tool call or error text.
    try:
        return ScoreFile(
            suite=suite,
            prompts=report.prompts,
            cases_fingerprint=report.cases_fingerprint,
            tools_fingerprint=report.tools_fingerprint,
            models=report.models,
            made_on=report.made_on,
            cost_dollars=report.cost_dollars,
            reason=reason,
            cases=[
                CaseScore(
                    id=case.id,
                    must_pass=case.must_pass,
                    runs=len(case.runs),
                    passed=sum(run.passed for run in case.runs),
                )
                for case in report.cases
            ],
        )
    except ValidationError as error:
        msg = f"{path} holds cases that cannot give a score. {again}"
        raise CannotReadError(msg) from error


def _clear_drops(drops: Drops, base: str) -> str:
    """The clear drops, one on a line, for a person to read."""
    lines = [f"Not accepted: a clear drop from {base}, for which a reason is needed (--reason)."]
    lines += [
        f"  case {case.case_id}: {case.base[0]} of {case.base[1]} runs passed before,"
        f" {case.new[0]} of {case.new[1]} now"
        for case in drops.cases
        if case.clear
    ]
    if drops.suite is not None and drops.suite.clear:
        before, now = drops.suite.base, drops.suite.new
        lines.append(
            f"  the whole suite: {before[0]} of {before[1]} runs passed before,"
            f" {now[0]} of {now[1]} now"
        )
    return "\n".join(lines)


def accept(suite: str, report_path: Path, *, base: str, reason: str | None) -> Path:
    """Write the score file of a suite from its latest report, and say where it is.

    Nothing is written when this raises: NotAcceptedError for a report that may not
    be accepted, CannotReadError for what cannot be read or written.
    """
    evaluate = f"uv run homespeaker eval {suite}"
    try:
        report = read_report(report_path)
    except FileNotFoundError as error:
        msg = f"there is no report at {report_path}. Run: {evaluate}"
        raise CannotReadError(msg) from error
    except (OSError, UnicodeDecodeError, ValidationError) as error:
        # Without the error's text: it would quote what the report holds.
        msg = f"{report_path} cannot be read as a report. Evaluate again: {evaluate}"
        raise CannotReadError(msg) from error
    if reason is not None and not reason.strip():
        reason = None
    score = _score_of(report, suite, report_path, reason)
    failed = [case.id for case in score.cases if case.must_pass and case.passed < case.runs]
    if failed:
        msg = f"Not accepted: a must-pass case failed a run: {', '.join(failed)}"
        raise NotAcceptedError(msg)
    before = read_base_score(base, suite)
    if before is not None and reason is None:
        drops = find_drops(counts(before), counts(score))
        if drops.clear:
            raise NotAcceptedError(_clear_drops(drops, base))
    path = score_path(suite)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(score.model_dump_json(indent=2) + "\n", encoding="utf-8")
    except OSError as error:
        msg = f"cannot write the score file {path}: {error}"
        raise CannotReadError(msg) from error
    return path
