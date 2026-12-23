"""Measure the check on made-up cases with known verdicts (case-check-evaluation.spec.md).

It only calls the check: it builds no `Notes`, journal or store, so nothing is left
behind (CEV-B5).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import anthropic
import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from homespeaker.conversation import Exchange
from homespeaker.settings import Settings
from homespeaker.unanswered import check
from homespeaker.unanswered.cases import CHECK_CAUSES, Ability, Cause

CASES_PATH = Path("evals/case-checks.yaml")


class CaseFileError(ValueError):
    """The case file cannot be loaded."""


class _Strict(BaseModel):
    # A mistyped field name is refused instead of ignored.
    model_config = ConfigDict(extra="forbid", frozen=True)


class Earlier(_Strict):
    question: str
    answer: str


class Tool(_Strict):
    name: str
    result: str


class Expected(_Strict):
    answered: bool
    ability: Ability | None = None
    # A case that names no cause is not compared by cause.
    cause: Cause | None = None

    @model_validator(mode="after")
    def _ability_and_cause_fit_the_verdict(self) -> Expected:
        if self.answered == (self.ability is not None):
            msg = "an ability is given exactly when the case is not answered"
            raise ValueError(msg)
        if self.cause is not None:
            if self.answered:
                msg = "an answered case has no cause"
                raise ValueError(msg)
            if self.cause not in CHECK_CAUSES:
                msg = "the cause is not one that the check gives"
                raise ValueError(msg)
        return self


class CheckCase(_Strict):
    """One made-up question and answer, with the verdict expected of the check."""

    id: str
    kind: Literal[
        "answered",
        "honest no",
        "refusal",
        "half answer",
        "misheard",
        "misheard stop",
        "contradicted",
    ]
    question: str
    answer: str
    earlier: Earlier | None = None
    tools: tuple[Tool, ...] = ()
    # The check is told that there may have been more calls than `tools` lists.
    tools_unknown: bool = False
    # The question was said to the speaker. A case without it is a written question.
    spoken: bool = False
    expect: Expected


class _CaseFile(_Strict):
    cases: tuple[CheckCase, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _ids_are_unique(self) -> _CaseFile:
        ids = [case.id for case in self.cases]
        twice = sorted({case_id for case_id in ids if ids.count(case_id) > 1})
        if twice:
            msg = f"ids used twice: {', '.join(twice)}"
            raise ValueError(msg)
        return self


def load_cases(path: Path) -> tuple[CheckCase, ...]:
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
    """What the check got wrong, each entry led by the case's id (CEV-B4)."""

    checked: int = 0
    misses: list[str] = field(default_factory=list)
    wrongly_found: list[str] = field(default_factory=list)
    wrong_abilities: list[str] = field(default_factory=list)
    wrong_causes: list[str] = field(default_factory=list)
    no_verdict: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not (
            self.misses
            or self.wrongly_found
            or self.wrong_abilities
            or self.wrong_causes
            or self.no_verdict
        )

    def lines(self) -> list[str]:
        listed = (
            ("Misses", self.misses),
            ("Wrongly found", self.wrongly_found),
            ("Wrong abilities", self.wrong_abilities),
            ("Wrong causes", self.wrong_causes),
            ("No verdict", self.no_verdict),
        )
        return [
            f"Checked: {self.checked}",
            *(f"{heading}: {', '.join(entries) or 'none'}" for heading, entries in listed),
        ]


def evaluate(client: anthropic.Anthropic, settings: Settings, cases: Sequence[CheckCase]) -> Report:
    """Check each case as a question of the home is checked, one after another."""
    report = Report()
    for case in cases:
        report.checked += 1
        earlier = case.earlier
        try:
            reply = check.call(
                client,
                settings,
                case.question,
                case.answer,
                [(tool.name, tool.result) for tool in case.tools],
                None if earlier is None else Exchange(earlier.question, earlier.answer),
                spoken=case.spoken,
                every_tool_call=not case.tools_unknown,
            )
            verdict = check.verdict_of(reply)
        except Exception:  # as in the home, any failure means there is no verdict
            report.no_verdict.append(case.id)
            continue
        expected = case.expect
        if verdict.answered and not expected.answered:
            report.misses.append(case.id)
        elif expected.answered and not verdict.answered:
            report.wrongly_found.append(case.id)
        elif not expected.answered:
            # Two separate checks: one case can be wrong in both.
            if verdict.ability != expected.ability:
                report.wrong_abilities.append(
                    f"{case.id} (expected {expected.ability}, got {verdict.ability})"
                )
            if expected.cause is not None and verdict.cause != expected.cause:
                report.wrong_causes.append(
                    f"{case.id} (expected {expected.cause}, got {verdict.cause})"
                )
    return report
