"""Suites: the case files that name one (evaluation.spec.md). All data is invented."""

from pathlib import Path

import pytest

from homespeaker.evaluation.cases import load_cases
from homespeaker.evaluation.suites import SuiteError, find_suites
from tests.conftest import REPO_ROOT

CASES = (
    "cases:\n"
    "  - {id: a, question: 'Hi?', expect: [{contains: a}]}\n"
    "  - {id: b, question: 'Ho?', runs: 5, expect: [{contains: a}]}\n"
    "  - {id: c, question: 'He?', runs: 1, expect: [{contains: a}]}\n"
)


def write(folder: Path, name: str, text: str) -> None:
    (folder / name).write_text(text, encoding="utf-8")


# EVAL-B14, EVAL-AC15, AC 15
@pytest.mark.parametrize(("head", "runs"), [("suite: travel\n", [3, 5, 1]), ("", [1, 5, 1])])
def test_a_case_without_runs_runs_three_times_in_a_suite_and_once_otherwise(
    tmp_path: Path, head: str, runs: list[int]
) -> None:
    write(tmp_path, "cases.yaml", head + CASES)

    assert [case.runs for case in load_cases(tmp_path / "cases.yaml")] == runs


# AEV-B26, EVAL-B37, AC 4
def test_suites_are_found_by_their_names_in_name_order(tmp_path: Path) -> None:
    write(tmp_path, "a.yaml", "suite: travel\n" + CASES)
    write(tmp_path, "b.yaml", "suite: kitchen\nprompts: [cook]\n" + CASES)
    # No suite: none of these is read as a case file, broken or not.
    write(tmp_path, "plain.yaml", CASES)
    write(tmp_path, "other.yaml", "colour: red\n")
    write(tmp_path, "list.yaml", "- suite\n")
    write(tmp_path, "notes.txt", "suite: [\n")
    (tmp_path / "reports").mkdir()
    write(tmp_path / "reports", "deeper.yaml", "suite: deeper\n" + CASES)

    suites = find_suites(tmp_path)

    assert list(suites) == ["kitchen", "travel"]
    assert suites["kitchen"].prompts == ["cook"]
    assert [case.runs for case in suites["travel"].cases] == [3, 5, 1]


# AEV-B26, EVAL-B37, AC 4
@pytest.mark.parametrize(
    "text",
    [
        "cases: [\n",
        "when: 2026-13-45\n",
        "suite: travel\n",
        "suite: 3\n" + CASES,
        "suite:\n" + CASES,
        "suite: ''\n" + CASES,
        "suite: .hidden\n" + CASES,
        "suite: ..\n" + CASES,
        "suite: a/b\n" + CASES,
        "suite: travel/\n" + CASES,
    ],
)
def test_a_file_that_cannot_be_a_suite_is_refused_by_name(tmp_path: Path, text: str) -> None:
    write(tmp_path, "broken.yaml", text)

    with pytest.raises(SuiteError, match=r"broken\.yaml"):
        find_suites(tmp_path)


# AEV-B26, EVAL-B37, AC 4
def test_a_file_that_cannot_be_read_is_refused_by_name(tmp_path: Path) -> None:
    (tmp_path / "broken.yaml").mkdir()

    with pytest.raises(SuiteError, match=r"broken\.yaml"):
        find_suites(tmp_path)


# AEV-B26, EVAL-B37, AC 4
def test_two_files_of_one_suite_name_are_both_named(tmp_path: Path) -> None:
    write(tmp_path, "first.yaml", "suite: travel\n" + CASES)
    write(tmp_path, "second.yaml", "suite: travel\n" + CASES)

    with pytest.raises(SuiteError) as refusal:
        find_suites(tmp_path)

    assert "first.yaml" in str(refusal.value)
    assert "second.yaml" in str(refusal.value)


# AEV-B28, AEV-AC33, AC 4, BEV-AC17, AC 12
def test_the_case_files_of_the_repository_name_their_suites_and_prompts() -> None:
    suites = find_suites(REPO_ROOT / "evals")

    assert {name: suite.prompts for name, suite in suites.items()} == {
        "background": ["background-task"],
        "chat": ["chat-agent", "chat-tasks"],
        "misheard": ["voice-agent", "spoken-lines"],
        "researcher": ["researcher"],
        "voice-agent": ["voice-agent"],
        "voice-research": ["voice-research"],
    }
    brain = ("chat", "background", "researcher", "voice-research")
    assert [len(suites[name].cases) for name in brain] == [23, 3, 5, 5]
