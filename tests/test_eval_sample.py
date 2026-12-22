"""The sample case file and the page on adding a case (EVAL-B28, EVAL-B29)."""

import re

from homespeaker.evaluation.cases import (
    Contains,
    MaxWords,
    Matches,
    NoToolCall,
    NotContains,
    ToolCallExpected,
    load_cases,
)
from tests.conftest import REPO_ROOT


def _section(page: str, heading: str) -> str:
    """The text under a `## ` heading, up to the next one."""
    _, found, rest = page.partition(f"\n## {heading}\n")
    assert found, f"no heading: {heading}"
    return rest.partition("\n## ")[0]


# EVAL-AC28, AC 11
def test_sample_file_loads_and_uses_every_kind() -> None:
    cases = load_cases(REPO_ROOT / "evals" / "sample.yaml")

    assert len(cases) >= 3
    assert {type(expectation) for case in cases for expectation in case.expect} == {
        ToolCallExpected,
        NoToolCall,
        Contains,
        NotContains,
        Matches,
        MaxWords,
    }


# EVAL-AC29, AC 11
def test_page_gives_the_steps_and_the_reasons() -> None:
    page = (REPO_ROOT / "evals" / "README.md").read_text(encoding="utf-8")

    steps = _section(page, "Add a case")
    reasons = _section(page, "Why code checks tool calls, not a model")

    assert re.search(r"^1\. ", steps, re.MULTILINE)
    assert re.search(r"^2\. ", steps, re.MULTILINE)
    assert re.search(r"^- ", reasons, re.MULTILINE)
