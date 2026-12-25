"""Measure the reading on made-up conversations (conversation-reading-evaluation.spec.md).

It only makes the reading's call: it builds no `Readings`, journal or store, so
nothing is left behind (RDEV-B5). Only `homespeaker reading-eval` imports it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import anthropic
import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from homespeaker.agent_evaluation import PRICES
from homespeaker.clock import utc_now
from homespeaker.costs import calls_cost
from homespeaker.journal import Usage
from homespeaker.marked.answers import Verdict
from homespeaker.reading import call
from homespeaker.reading.held import MAX_EXCHANGES
from homespeaker.settings import Settings

CASES_PATH = Path("evals/conversation-readings.yaml")


class CaseFileError(ValueError):
    """The case file cannot be loaded."""


class _Strict(BaseModel):
    # A mistyped field name is refused instead of ignored.
    model_config = ConfigDict(extra="forbid", frozen=True)


class Said(_Strict):
    """One exchange of a made-up conversation."""

    question: str
    answer: str
    # The question was said to the speaker, not written.
    spoken: bool
    # The person cut the spoken answer off.
    interrupted: bool = False


class Expected(_Strict):
    """The verdict expected for one answer, by the number of its exchange, from 1."""

    answer: int
    verdict: Verdict


class ReadingCase(_Strict):
    """One made-up conversation, with the verdicts expected of its reading."""

    id: str
    # The first five are the sorts that the file has to hold (RDEV-B2).
    sort: Literal[
        "thanks after a bad answer",
        "change of topic",
        "joke",
        "complaint about something else",
        "builds on a good answer",
        "corrected",
        "asked again",
        "interrupted",
        "praised or complained",
    ]
    # A conversation of one question is not read (READ-B8).
    exchanges: tuple[Said, ...] = Field(min_length=2)
    # An answer that is not named here is expected to get no `bad`.
    expect: tuple[Expected, ...] = ()

    @model_validator(mode="after")
    def _expectations_name_answers_once(self) -> ReadingCase:
        numbers = [expected.answer for expected in self.expect]
        if not set(numbers) <= set(range(1, len(self.exchanges) + 1)):
            msg = "a verdict is expected for an exchange that the case does not have"
            raise ValueError(msg)
        if len(set(numbers)) != len(numbers):
            msg = "two verdicts are expected for one answer"
            raise ValueError(msg)
        return self


class _CaseFile(_Strict):
    cases: tuple[ReadingCase, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _ids_are_unique(self) -> _CaseFile:
        ids = [case.id for case in self.cases]
        twice = sorted({case_id for case_id in ids if ids.count(case_id) > 1})
        if twice:
            msg = f"ids used twice: {', '.join(twice)}"
            raise ValueError(msg)
        return self


def load_cases(path: Path) -> tuple[ReadingCase, ...]:
    """Read the case file. Raises `CaseFileError` when it cannot be read or is not valid."""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        return _CaseFile.model_validate(data).cases
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as error:
        raise CaseFileError(str(error)) from error
    except ValidationError as error:
        # Without the input: the file may be one that somebody typed a key into.
        problems = error.errors(include_input=False, include_url=False)
        msg = "; ".join(
            f"{'.'.join(str(part) for part in problem['loc'])}: {problem['msg']}"
            for problem in problems
        )
        raise CaseFileError(msg) from error


@dataclass
class Report:
    """What the reading got wrong, each entry led by the case's id (RDEV-B4)."""

    read: int = 0
    wrong_bad: list[str] = field(default_factory=list)
    missed_bad: list[str] = field(default_factory=list)
    no_result: list[str] = field(default_factory=list)
    # The model of the calls and what each reply that came back was billed for (RDEV-B7).
    model: str = ""
    usage: list[Usage] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not (self.wrong_bad or self.missed_bad or self.no_result)

    def lines(self) -> list[str]:
        listed = (
            ("Wrong bad", self.wrong_bad),
            ("Missed bad", self.missed_bad),
            ("No result", self.no_result),
        )
        return [
            f"Read: {self.read}",
            *(f"{heading}: {', '.join(entries) or 'none'}" for heading, entries in listed),
            self._cost_line(),
        ]

    def _cost_line(self) -> str:
        if self.model not in PRICES:
            return f"Cost: not known (no price is held for {self.model})"
        return f"Cost: ${calls_cost(self.usage):.4f}"


def evaluate(
    client: anthropic.Anthropic, settings: Settings, cases: Sequence[ReadingCase]
) -> Report:
    """Read each case as a conversation of the home is read, one after another."""
    report = Report(model=settings.llm_model)
    for case in cases:
        report.read += 1
        expected = {one.answer for one in case.expect if one.verdict is Verdict.BAD}
        given = case.exchanges[-MAX_EXCHANGES:]
        # The reply numbers the exchanges it was given, the case all of them.
        left_out = len(case.exchanges) - len(given)
        try:
            reply = call.call(client, settings, given)
            # Counted before the reply is read: a reply with no result was billed too.
            report.usage.append(
                Usage(
                    model=settings.llm_model,
                    input_tokens=reply.usage.input_tokens,
                    output_tokens=reply.usage.output_tokens,
                )
            )
            findings = call.findings_of(reply, given, utc_now())
        except Exception:  # as in the home, any failure means there is no result
            report.no_result.append(case.id)
            findings = {}
        bad = {
            number + left_out
            for number, finding in findings.items()
            if finding.verdict is Verdict.BAD
        }
        report.wrong_bad += [f"{case.id} (answer {number})" for number in sorted(bad - expected)]
        report.missed_bad += [f"{case.id} (answer {number})" for number in sorted(expected - bad)]
    return report
