"""The sample case file and the page on adding a case (EVAL-B28, EVAL-B29)."""

import ast
import re
import shutil
from pathlib import Path

import pytest

from homespeaker import agent, prompts
from homespeaker.cli import build_parser, main
from homespeaker.evaluation.cases import (
    AnyOf,
    Case,
    Contains,
    EveryCall,
    HandedOver,
    Matches,
    MaxWords,
    NotContains,
    NotMatches,
    NoToolCall,
    ReminderCount,
    ReminderExpected,
    ResearcherAsked,
    StartedTaskCount,
    TaskCancelled,
    TaskLeft,
    TaskStarted,
    ToolCallExpected,
    load_cases,
)
from homespeaker.hand_over_tool import INSTRUCTION_LINE
from tests.conftest import REPO_ROOT
from tests.test_agent import API_KEY, FakeClaude, words
from tests.test_agent_evaluation import SPEECH_LINE


def _section(page: str, heading: str) -> str:
    """The text under a `## ` heading, up to the next one."""
    _, found, rest = page.partition(f"\n## {heading}\n")
    assert found, f"no heading: {heading}"
    return rest.partition("\n## ")[0]


def _blocks(text: str, language: str) -> list[str]:
    """The fenced code blocks of one language that are not inside a list."""
    return re.findall(rf"^```{language}\n(.*?)^```$", text, re.MULTILINE | re.DOTALL)


# EVAL-AC28, AC 4, AC 11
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
        NotMatches,
        ReminderExpected,
        ReminderCount,
        TaskStarted,
        StartedTaskCount,
        TaskCancelled,
        TaskLeft,
        ResearcherAsked,
        EveryCall,
        AnyOf,
    }


def _page() -> str:
    return (REPO_ROOT / "evals" / "README.md").read_text(encoding="utf-8")


def _words(text: str) -> str:
    """The text with its lines joined, so that a wrapped sentence is still found."""
    return " ".join(text.split()).lower()


# AEV-AC31
def test_page_says_how_to_run_the_misheard_cases() -> None:
    section = _section(_page(), "Run the misheard cases")

    assert "uv run homespeaker eval misheard" in section
    assert "lines of a spoken question" in _words(section)


# AC 24
def test_the_command_of_the_page_asks_the_misheard_questions_as_spoken_ones(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    section = _section(_page(), "Run the misheard cases")
    [command, *_] = re.findall(r"uv run homespeaker (eval misheard)", section)
    # The suite that the repository ships, run where its report harms nothing.
    suite = REPO_ROOT / "evals" / "misheard.yaml"
    (clean_env / "evals").mkdir()
    shutil.copy(suite, clean_env / "evals")
    cases = load_cases(suite)
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    # More answers than the runs need: what the model says does not matter here.
    claude = FakeClaude(*[words("hello")] * 10 * len(cases))
    monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)

    main(command.split())

    assert {request["messages"][-1]["content"] for request in claude.requests} == {
        case.question for case in cases
    }
    spoken = prompts.load("voice-agent").text + f"{SPEECH_LINE}\n{INSTRUCTION_LINE}\n"
    assert {request["system"] for request in claude.requests} == {spoken}


# EVAL-AC44, AC 22
def test_page_explains_suites_results_and_several_runs() -> None:
    section = _section(_page(), "Suites, results and runs")

    # Of each subject, what its paragraph has to tell beside its name.
    subjects = {
        "suite": [],
        # The reason why the result is judged and not the path.
        "path": ["did not foresee", "good answers"],
        "several times": [],
    }
    for subject, reason in subjects.items():
        [paragraph] = [
            part
            for part in section.strip().split("\n\n")
            if part.startswith(f"**{subject.capitalize()}")
        ]
        assert all(told in _words(paragraph) for told in [subject, *reason])
        assert "](https://" in paragraph


# SCORE-AC21, AC 22
def test_page_explains_must_pass_cases_and_the_merge_check() -> None:
    section = _section(_page(), "The merge check")

    for told in ("must-pass", "10 percentage points", "only sometimes"):
        assert told in _words(section)
    assert "](https://" in section


# SCORE-AC22, AC 23
def test_page_leads_from_an_edited_prompt_to_a_merged_pull_request() -> None:
    steps = _section(_page(), "From an edited prompt to a merged pull request")

    commands = re.findall(r"uv run homespeaker (eval[^\n`]*)", steps)
    parsed = [build_parser().parse_args(command.split()) for command in commands]

    assert [command.split()[0] for command in commands] == ["eval", "eval-accept", "eval-check"]
    assert len(parsed) == 3
    assert "pull request" in _words(steps)
    assert "merge" in _words(steps.rsplit("uv run homespeaker eval-check", 1)[1])


# EVAL-AC29
# The table of case fields names every field a case may have.
def test_page_names_every_field_of_a_case() -> None:
    steps = _section(_page(), "Add a case")

    named = set(re.findall(r"^\| `(\w+)` \|", steps, re.MULTILINE))

    assert named == set(Case.model_fields)


# EVAL-B49, EVAL-AC51, AC 7
def test_page_explains_alternatives(tmp_path: Path) -> None:
    steps = _section(_page(), "Add a case")

    for told in ("at least one alternative", "makes a case weaker"):
        assert told in _words(steps)

    # The example of `any_of` is a whole case file that loads.
    [example] = [block for block in _blocks(steps, "yaml") if "any_of:" in block]
    path = tmp_path / "cases.yaml"
    path.write_text(example, encoding="utf-8")
    [alternatives] = [
        item.any_of for case in load_cases(path) for item in case.expect if isinstance(item, AnyOf)
    ]
    assert len(alternatives) >= 2
    assert max(len(alternative) for alternative in alternatives) >= 2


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
