"""The sample case file and the page on adding a case (EVAL-B28, EVAL-B29)."""

import ast
import re
from pathlib import Path

from homespeaker.evaluation.cases import (
    Contains,
    HandedOver,
    Matches,
    MaxWords,
    NotContains,
    NoToolCall,
    ToolCallExpected,
    load_cases,
)
from tests.conftest import REPO_ROOT


def _section(page: str, heading: str) -> str:
    """The text under a `## ` heading, up to the next one."""
    _, found, rest = page.partition(f"\n## {heading}\n")
    assert found, f"no heading: {heading}"
    return rest.partition("\n## ")[0]


def _blocks(text: str, language: str) -> list[str]:
    """The fenced code blocks of one language that are not inside a list."""
    return re.findall(rf"^```{language}\n(.*?)^```$", text, re.MULTILINE | re.DOTALL)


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
        HandedOver,
    }


# AEV-AC31, AC 2
def test_page_says_how_to_run_the_misheard_cases() -> None:
    page = (REPO_ROOT / "evals" / "README.md").read_text(encoding="utf-8")

    assert "uv run homespeaker eval --cases evals/misheard.yaml --spoken" in page


# EVAL-AC29, AC 9, AC 11
def test_page_gives_the_steps_and_the_reasons(tmp_path: Path) -> None:
    page = (REPO_ROOT / "evals" / "README.md").read_text(encoding="utf-8")

    steps = _section(page, "Add a case")
    reasons = _section(page, "Why code checks tool calls, not a model")

    assert re.search(r"^1\. ", steps, re.MULTILINE)
    assert re.search(r"^2\. ", steps, re.MULTILINE)
    assert re.search(r"^- ", reasons, re.MULTILINE)

    # The example of the field `earlier` is a whole case file that loads.
    assert "`earlier`" in steps
    [example] = [block for block in _blocks(steps, "yaml") if "earlier:" in block]
    path = tmp_path / "cases.yaml"
    path.write_text(example, encoding="utf-8")
    assert any(case.earlier for case in load_cases(path))

    # The function under test that the page shows takes the earlier exchanges.
    script = _blocks(_section(page, "Run the cases"), "python")[0]
    [function] = [
        node
        for node in ast.parse(script).body
        if isinstance(node, ast.FunctionDef) and node.name == "fake_answer"
    ]
    assert [argument.arg for argument in function.args.args] == ["question", "earlier"]
