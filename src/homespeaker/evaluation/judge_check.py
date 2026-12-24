"""The check of the judge: its data, its figures and its stored result (judge-check.spec.md).

Four YAML files: the made-up rated answers, the owner's private ones (optional),
the made-up cases whose verdict is known, and the owner's private ratings of the
rated answers. Each is validated by pydantic as a whole, so that a mistake is
found before the first model call, which costs money.

The judge is measured by two shares and never by one: of the answers the owner
accepted those it passed, and of those the owner rejected those it failed. A judge
that passes everything would otherwise look good.

The paths are taken from the working directory, the root of the repository. git
ignores what lies below `evals/private/`.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from statistics import NormalDist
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

from homespeaker.conversation import Exchange
from homespeaker.evaluation.cases import EarlierExchange
from homespeaker.evaluation.interface import ToolCall
from homespeaker.evaluation.judge import Outcome, Quality, ToJudge, Verdict

RATED_ANSWERS_PATH = Path("evals/rated-answers.yaml")
PRIVATE_ANSWERS_PATH = Path("evals/private/rated-answers.yaml")
CASES_PATH = Path("evals/judge-cases.yaml")
RATINGS_PATH = Path("evals/private/ratings.yaml")
KEPT_ASIDE_PATH = Path("evals/private/judge-kept-aside.json")

# The page that explains the files, named in the messages.
PAGE = "evals/README.md"

Part = Literal["tuning", "kept aside"]
Rating = Literal["accept", "reject", "unsure"]
# The qualities that the owner rates. `grounded` is checked on made-up cases alone.
RatedQuality = Literal["helpful", "tone"]
RATED_QUALITIES: tuple[RatedQuality, ...] = ("helpful", "tone")
# The verdict that agrees with each rating. An answer rated `unsure` is never judged.
_AGREEING: dict[Rating, Verdict] = {"accept": "pass", "reject": "fail"}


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
    # The exchanges before this one and when it was asked. None: not known.
    earlier: tuple[EarlierExchange, ...] | None = None
    asked_at: datetime | None = None


class Opinion(_Strict):
    """The owner's rating of one quality, and why if a reason was given."""

    rating: Rating
    # Spaces are cut off first, so a reason of spaces alone is too short.
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)] | None = None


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
    # The exchanges before this one. None: not known.
    earlier: tuple[EarlierExchange, ...] | None = None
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


def load_all_answers(
    public: Path = RATED_ANSWERS_PATH, private: Path = PRIVATE_ANSWERS_PATH
) -> tuple[RatedAnswer, ...]:
    """The public rated answers, then the private ones if that file exists.

    An id names one answer in both files together. Raises `CheckFileError`.
    """
    answers = load_answers(public)
    if not private.exists():
        return answers
    own = load_answers(private)
    twice = sorted({one.id for one in answers} & {one.id for one in own})
    if twice:
        msg = f"Both {public} and {private} have the ids: {', '.join(twice)}. Rename them."
        raise CheckFileError(msg)
    return answers + own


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
    hint = f" {PAGE} says how to add ratings."
    ratings = {entry.id: entry for entry in _load(path, _RatingFile, hint=hint).ratings}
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
def _load[F: _Strict](path: Path, shape: type[F], *, hint: str = "") -> F:
    """Read a YAML file as `shape`. The error names the file, the place and the problem.

    `hint` is added to the message: what to read to put the file right.
    """
    try:
        return shape.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    except (OSError, UnicodeDecodeError) as error:
        raise _broken(path, str(error), hint) from error
    except yaml.MarkedYAMLError as error:
        # Without the quoted line that `str(error)` holds: the place says enough.
        mark = error.problem_mark
        place = "" if mark is None else f"line {mark.line + 1}, column {mark.column + 1}: "
        raise _broken(path, f"{place}{error.problem}", hint) from error
    except yaml.YAMLError as error:
        raise _broken(path, str(error), hint) from error
    except ValidationError as error:
        # Without the input: a private file is not repeated on the screen.
        problems = "; ".join(
            f"{'.'.join(str(part) for part in problem['loc']) or 'the file'}: {problem['msg']}"
            for problem in error.errors(include_input=False, include_url=False)
        )
        raise _broken(path, problems, hint) from error
    except ValueError as error:
        # PyYAML raises it for an unquoted date that does not exist, such as month 13.
        # This clause stands last: a `ValidationError` is a `ValueError` too.
        raise _broken(path, str(error), hint) from error


def _broken(path: Path, problem: str, hint: str) -> CheckFileError:
    return CheckFileError(f"Cannot read {path}: {problem}.{hint}")


# What is asked


@dataclass(frozen=True)
class Item:
    """One verdict that the check needs: about a rated answer or a made-up case."""

    id: str
    quality: Quality
    what: ToJudge
    # Of a rated answer: what the owner said. It is compared with, never sent.
    opinion: Opinion | None = field(default=None, repr=False)
    # Of a made-up case: the verdict it expects.
    expect: Verdict | None = None


@dataclass(frozen=True)
class Judged:
    """An item with the outcome of its call, and of the second one when asked twice."""

    item: Item
    first: Outcome
    second: Outcome | None = None


def answer_items(
    answers: Sequence[RatedAnswer],
    ratings: dict[str, RatingEntry],
    qualities: Sequence[RatedQuality],
) -> list[Item]:
    """What to ask about rated answers, leaving out those rated `unsure`."""
    return [
        Item(
            answer.id,
            quality,
            # Nothing of the ratings and nothing of `looked_up` goes in here.
            ToJudge(
                question=answer.question,
                answer=answer.answer,
                spoken=answer.spoken,
                earlier=_exchanges(answer.earlier),
                asked_at=answer.asked_at,
            ),
            opinion=opinion,
        )
        for answer in answers
        for quality in qualities
        if (opinion := _opinion(ratings[answer.id], quality)).rating != "unsure"
    ]


def case_items(cases: Sequence[JudgeCase]) -> list[Item]:
    """What to ask about the made-up cases: each on its own quality."""
    return [
        Item(
            case.id,
            case.quality,
            ToJudge(
                question=case.question,
                answer=case.answer,
                spoken=case.spoken,
                earlier=_exchanges(case.earlier),
                tool_calls=None
                if case.tool_calls is None
                else [ToolCall(one.name, one.arguments, one.result) for one in case.tool_calls],
            ),
            expect=case.expect,
        )
        for case in cases
    ]


def _exchanges(earlier: tuple[EarlierExchange, ...] | None) -> list[Exchange] | None:
    """The exchanges of a file in the form that the judge takes. None stays None."""
    if earlier is None:
        return None
    return [Exchange(one.question, one.answer) for one in earlier]


def _opinion(entry: RatingEntry, quality: RatedQuality) -> Opinion:
    return entry.helpful if quality == "helpful" else entry.tone


# The figures. All of them come from the first verdict of a pair.


class Group(_Strict):
    """The verdicts on the answers with one rating."""

    agreed: int = 0  # passed an accepted answer, or failed a rejected one
    disagreed: int = 0
    unknown: int = 0
    error: int = 0


class QualityTotals(_Strict):
    """What a run gave for one quality. It names no answer, so it can be stored."""

    quality: RatedQuality
    model: str
    prompt_version: str
    # Which answers were measured, see `fingerprint`. None: stored in the older form.
    answers_fingerprint: str | None = None
    accepted: Group
    rejected: Group
    unsure: int


def fingerprint(answers: Sequence[RatedAnswer]) -> str:
    """A short text that stands for what the judge is given of these answers.

    A hash (here SHA-256) turns any text into a short one of fixed length. The same
    input always gives the same hash and another input gives another one, so two
    hashes can be compared instead of the texts. The stored file can so say which
    answers were measured without holding any of their private words.
    """
    described = [
        [
            one.id,
            one.question,
            one.answer,
            one.spoken,
            None if one.earlier is None else [[e.question, e.answer] for e in one.earlier],
            None if one.asked_at is None else one.asked_at.isoformat(),
        ]
        for one in sorted(answers, key=lambda answer: answer.id)
    ]
    return hashlib.sha256(json.dumps(described).encode("utf-8")).hexdigest()


def totals_of(
    quality: RatedQuality,
    model: str,
    prompt_version: str,
    answers_fingerprint: str,
    ratings: Sequence[RatingEntry],
    judged: Sequence[Judged],
) -> QualityTotals:
    """Count the verdicts on one quality. `ratings` are those of the answers of the part."""
    groups: dict[Rating, Group] = {}
    for rating, agreeing in _AGREEING.items():
        verdicts = [
            one.first.verdict
            for one in judged
            if one.item.quality == quality
            and one.item.opinion is not None
            and one.item.opinion.rating == rating
        ]
        groups[rating] = Group(
            agreed=verdicts.count(agreeing),
            disagreed=sum(verdict not in (agreeing, "unknown", None) for verdict in verdicts),
            unknown=verdicts.count("unknown"),
            error=verdicts.count(None),
        )
    return QualityTotals(
        quality=quality,
        model=model,
        prompt_version=prompt_version,
        answers_fingerprint=answers_fingerprint,
        accepted=groups["accept"],
        rejected=groups["reject"],
        unsure=sum(_opinion(entry, quality).rating == "unsure" for entry in ratings),
    )


def wilson_interval(count: int, total: int) -> tuple[float, float]:
    """The 95% Wilson score interval of the share `count` of `total`, which is not 0.

    It says where the true share may lie, given so few answers. Unlike the simpler
    "share plus or minus" formula it keeps a width when all or none agree.
    """
    z = NormalDist().inv_cdf(0.975)  # 1.96: 2.5% is left out on each side
    share = count / total
    denominator = 1 + z * z / total
    centre = (share + z * z / (2 * total)) / denominator
    spread = math.sqrt(share * (1 - share) / total + z * z / (4 * total * total))
    half = z * spread / denominator
    # Rounding of floating point numbers must not show a share below 0 or above 1.
    return max(0.0, centre - half), min(1.0, centre + half)


def disagreements(judged: Sequence[Judged]) -> list[Judged]:
    """The rated answers whose verdict is not what the owner's rating asks for."""
    return [
        one
        for one in judged
        if one.item.opinion is not None
        and one.first.verdict is not None
        and one.first.verdict != _AGREEING[one.item.opinion.rating]
    ]


def wrong_cases(judged: Sequence[Judged]) -> list[Judged]:
    """The made-up cases with another verdict than the expected one, or with none."""
    return [
        one
        for one in judged
        if one.item.expect is not None and one.first.verdict != one.item.expect
    ]


def changed_pairs(judged: Sequence[Judged]) -> tuple[int, int]:
    """Of the items with two verdicts, how many got two that differ, and how many there are."""
    pairs = [
        (one.first.verdict, one.second.verdict)
        for one in judged
        if one.second is not None
        and one.first.verdict is not None
        and one.second.verdict is not None
    ]
    return sum(first != second for first, second in pairs), len(pairs)


# The stored result of the part kept aside


class _Store(_Strict):
    results: tuple[QualityTotals, ...] = ()


def read_stored(path: Path = KEPT_ASIDE_PATH) -> tuple[QualityTotals, ...]:
    """The stored results, none when there is no file. Raises `CheckFileError`."""
    if not path.exists():
        return ()
    try:
        return _Store.model_validate_json(path.read_text(encoding="utf-8")).results
    except (OSError, UnicodeDecodeError, ValidationError) as error:
        msg = f"Cannot read the stored result {path}. Remove it to have the part judged anew."
        raise CheckFileError(msg) from error


def stored_for(
    results: Sequence[QualityTotals],
    quality: RatedQuality,
    model: str,
    prompt_version: str,
    answers_fingerprint: str,
) -> QualityTotals | None:
    """The stored result of this quality for these very answers, model and rubric, if any.

    A result of the older form has no fingerprint, so it never matches.
    """
    wanted = (quality, model, prompt_version, answers_fingerprint)
    return next(
        (
            one
            for one in results
            if (one.quality, one.model, one.prompt_version, one.answers_fingerprint) == wanted
        ),
        None,
    )


def store_text(results: Sequence[QualityTotals], added: Sequence[QualityTotals]) -> str:
    """The new text of the file: what it held, and the results just judged.

    A quality is judged only when none is stored for its answers, model and prompt
    version. The new results are added at the end: every older one is kept.
    """
    return _Store(results=(*results, *added)).model_dump_json(indent=2)
