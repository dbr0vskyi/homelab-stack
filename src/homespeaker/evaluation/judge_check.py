"""The data of the check of the judge (judge-check.spec.md).

Three YAML files: the made-up rated answers, the made-up cases whose verdict is
known, and the owner's private ratings of the rated answers. Each is validated by
pydantic as a whole, so that a mistake is found before the first model call, which
costs money.

The paths are taken from the working directory, the root of the repository. git
ignores what lies below `evals/private/`.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    model_validator,
)

from homespeaker.evaluation.judge import Quality, Verdict

RATED_ANSWERS_PATH = Path("evals/rated-answers.yaml")
CASES_PATH = Path("evals/judge-cases.yaml")
RATINGS_PATH = Path("evals/private/ratings.yaml")
KEPT_ASIDE_PATH = Path("evals/private/judge-kept-aside.json")

# The page that explains the files, named in the messages.
PAGE = "evals/README.md"

Part = Literal["tuning", "kept aside"]
Rating = Literal["accept", "reject", "unsure"]


class CheckFileError(ValueError):
    """A file of the check cannot be used. The message says what to do."""


class _Strict(BaseModel):
    # A mistyped field name is refused instead of ignored.
    model_config = ConfigDict(extra="forbid", frozen=True)


class RatedAnswer(_Strict):
    """One made-up answer that the owner rates."""

    id: str
    part: Part
    spoken: bool
    question: str
    answer: str
    # What a tool had said, as a help for the person who rates. Never sent to the judge.
    looked_up: str | None = None


class Opinion(_Strict):
    """The owner's rating of one quality, and why."""

    rating: Rating
    # Spaces are cut off first, so a reason of spaces alone is too short.
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class RatingEntry(_Strict):
    """What the owner thinks of one rated answer."""

    id: str
    helpful: Opinion
    tone: Opinion


class CaseToolCall(_Strict):
    name: str
    arguments: dict[str, object]
    # None: what the call gave back is not known.
    result: str | None = None


class JudgeCase(_Strict):
    """One made-up answer and the verdict expected of the judge on one quality."""

    id: str
    quality: Quality
    question: str
    answer: str
    spoken: bool
    expect: Verdict
    # An empty list says that no tool was called.
    tool_calls: tuple[CaseToolCall, ...] | None = None

    @model_validator(mode="after")
    def _only_grounded_has_tool_calls(self) -> JudgeCase:
        if (self.quality == "grounded") != (self.tool_calls is not None):
            msg = "tool_calls are given for a grounded case and for no other"
            raise ValueError(msg)
        return self


def _refuse_repeated(ids: Sequence[str]) -> None:
    twice = sorted({one for one in ids if ids.count(one) > 1})
    if twice:
        msg = f"ids used twice: {', '.join(twice)}"
        raise ValueError(msg)


class _AnswerFile(_Strict):
    answers: tuple[RatedAnswer, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _ids_are_unique(self) -> _AnswerFile:
        _refuse_repeated([answer.id for answer in self.answers])
        return self


class _CaseFile(_Strict):
    cases: tuple[JudgeCase, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _ids_are_unique(self) -> _CaseFile:
        _refuse_repeated([case.id for case in self.cases])
        return self


class _RatingFile(_Strict):
    ratings: tuple[RatingEntry, ...]

    @model_validator(mode="after")
    def _ids_are_unique(self) -> _RatingFile:
        _refuse_repeated([entry.id for entry in self.ratings])
        return self


def load_answers(path: Path = RATED_ANSWERS_PATH) -> tuple[RatedAnswer, ...]:
    """Read the rated answers. Raises `CheckFileError`."""
    return _load(path, _AnswerFile).answers


def load_cases(path: Path = CASES_PATH) -> tuple[JudgeCase, ...]:
    """Read the made-up cases. Raises `CheckFileError`."""
    return _load(path, _CaseFile).cases


def load_ratings(
    answers: Sequence[RatedAnswer], path: Path = RATINGS_PATH
) -> dict[str, RatingEntry]:
    """Read the ratings, by the id of the answer. Raises `CheckFileError`.

    Every id must be one of `answers`, which are all the rated answers, of both
    parts. Whether each answer has its rating is asked by `require_ratings`.
    """
    if not path.exists():
        msg = f"No ratings file at {path}. {PAGE} says how to add ratings."
        raise CheckFileError(msg)
    ratings = {entry.id: entry for entry in _load(path, _RatingFile).ratings}
    unknown = sorted(ratings.keys() - {answer.id for answer in answers})
    if unknown:
        msg = (
            f"{path} rates ids that no rated answer has: {', '.join(unknown)}. "
            "Correct or remove each such entry."
        )
        raise CheckFileError(msg)
    return ratings


def require_ratings(answers: Sequence[RatedAnswer], ratings: dict[str, RatingEntry]) -> None:
    """Raise `CheckFileError` when one of the answers to be judged has no rating."""
    missing = [answer.id for answer in answers if answer.id not in ratings]
    if missing:
        msg = (
            f"No rating for: {', '.join(missing)}. "
            "Add an entry for each; 'unsure' marks an answer that cannot be rated."
        )
        raise CheckFileError(msg)


# `[F: _Strict]` makes the function generic: it returns the class that it is given.
def _load[F: _Strict](path: Path, shape: type[F]) -> F:
    """Read a YAML file as `shape`. The error names the file, the place and the problem."""
    try:
        return shape.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    except (OSError, UnicodeDecodeError) as error:
        raise _broken(path, str(error)) from error
    except yaml.MarkedYAMLError as error:
        # Without the quoted line that `str(error)` holds: the place says enough.
        mark = error.problem_mark
        place = "" if mark is None else f"line {mark.line + 1}, column {mark.column + 1}: "
        raise _broken(path, f"{place}{error.problem}") from error
    except yaml.YAMLError as error:
        raise _broken(path, str(error)) from error
    except ValidationError as error:
        # Without the input: a private file is not repeated on the screen.
        problems = "; ".join(
            f"{'.'.join(str(part) for part in problem['loc']) or 'the file'}: {problem['msg']}"
            for problem in error.errors(include_input=False, include_url=False)
        )
        raise _broken(path, problems) from error


def _broken(path: Path, problem: str) -> CheckFileError:
    return CheckFileError(f"Cannot read {path}: {problem}. {PAGE} says how to add ratings.")
