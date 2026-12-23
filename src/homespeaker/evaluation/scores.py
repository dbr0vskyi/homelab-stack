"""The accepted score of a suite: its file (evaluation-scores.spec.md).

A score file is committed, so it holds numbers, ids and fingerprints only: no
question, answer or error text.
"""

from datetime import date
from pathlib import Path
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

# From the working directory: run the commands in the repository.
SCORES_PATH = Path("evals/scores")


class ScoreFileError(ValueError):
    """A file cannot be read or is no score; the message names it."""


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


def read_score(path: Path) -> ScoreFile | None:
    """The score in this file, or None when there is no file."""
    try:
        return ScoreFile.model_validate_json(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except ValidationError as error:
        # Without the input: the file may hold something that must not be printed.
        cause = error.errors(include_input=False, include_url=False)[0]["msg"]
        msg = f"{path} is not a score file: {cause}"
        raise ScoreFileError(msg) from error
    except (OSError, UnicodeDecodeError) as error:
        msg = f"{path} cannot be read: {error}"
        raise ScoreFileError(msg) from error


def accepted_shares(score: ScoreFile) -> dict[str, float]:
    """The share of runs that passed of each case, by case id."""
    return {case.id: case.passed / case.runs for case in score.cases}
