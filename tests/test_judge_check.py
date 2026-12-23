"""Tests of the check of the judge (docs/specs/judge-check.spec.md). All data is invented."""

from __future__ import annotations

from pathlib import Path

import pytest

from homespeaker.agent_evaluation import suite_report_path
from homespeaker.cli import main
from homespeaker.evaluation.report import Score, read_report, write_report

# `repository` is a fixture: importing it makes it apply to the tests of this file too.
from tests.test_eval_check import check, commit, evaluate, git, repository  # noqa: F401


# JCHK-AC17 (JCHK-B32)
def test_the_merge_check_ignores_scores_of_the_judge(
    repository: Path,  # noqa: F811
    capsys: pytest.CaptureFixture[str],
) -> None:
    results: list[tuple[int, str]] = []
    for judged in (False, True):
        evaluate()
        path = suite_report_path("travel")
        if judged:
            report = read_report(path)
            for case in report.cases:
                for run in case.runs:
                    run.scores = [
                        *run.scores,
                        *(
                            Score(name=name, annotator_kind="LLM", score=0.0, label="fail")
                            for name in ("helpful", "grounded", "tone")
                        ),
                    ]
            write_report(report, path)
        assert main(["eval-accept", "travel", "--base", "no-scores"]) == 0
        commit()
        git("tag", f"accepted-{judged}")
        results.append(check(capsys))

    assert results[0] == results[1]
    assert results[0][0] == 0
