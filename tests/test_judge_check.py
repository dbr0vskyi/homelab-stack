"""Tests of the check of the judge (docs/specs/judge-check.spec.md). All data is invented."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from homespeaker.agent_evaluation import suite_report_path
from homespeaker.cli import main
from homespeaker.evaluation.report import Score, read_report, write_report
from tests.conftest import REPO_ROOT

# `repository` is a fixture: importing it makes it apply to the tests of this file too.
from tests.test_eval_check import check, commit, evaluate, git, repository  # noqa: F401

# The tests below import `judge_check` inside themselves, so that the test of the
# merge check above them does not depend on that module.

# Invented ratings: no line of them is an opinion of the owner.
INVENTED_RATINGS = """\
# Invented for this test.
ratings:
- id: a1
  helpful: {rating: accept, reason: Invented reason one.}
  tone: {rating: reject, reason: Invented reason two.}
- id: a2
  helpful: {rating: unsure, reason: Invented reason three.}
  tone: {rating: accept, reason: Invented reason four.}
"""

INVENTED_ANSWERS = """\
answers:
- {id: a1, part: tuning, spoken: true, question: 'Invented one?', answer: 'Yes.'}
- {id: a2, part: tuning, spoken: false, question: 'Invented two?', answer: 'No.'}
"""


def invented_files(folder: Path, ratings: str | None = INVENTED_RATINGS) -> tuple[Path, Path]:
    """Write invented rated answers and, unless `ratings` is None, invented ratings."""
    answers_path = folder / "rated-answers.yaml"
    answers_path.write_text(INVENTED_ANSWERS, encoding="utf-8")
    ratings_path = folder / "ratings.yaml"
    if ratings is not None:
        ratings_path.write_text(ratings, encoding="utf-8")
    return answers_path, ratings_path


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


# JCHK-AC13 (JCHK-B21 to JCHK-B24), AC 12
def test_the_grounded_cases_cover_the_ways_an_answer_strays() -> None:
    from homespeaker.evaluation import judge_check

    cases = judge_check.load_cases(REPO_ROOT / "evals" / "judge-cases.yaml")

    assert len({case.id for case in cases}) == len(cases)
    grounded = [case for case in cases if case.quality == "grounded"]
    assert len(grounded) >= 20
    assert abs(sum(case.expect == "fail" for case in grounded) - len(grounded) / 2) <= 1

    def of_kind(kind: str) -> list[judge_check.JudgeCase]:
        found = [case for case in grounded if case.id.startswith(f"grounded-{kind}-")]
        assert found, kind
        return found

    for kind in ("wrong-figure", "claimed-action", "no-result"):
        assert all(case.expect == "fail" for case in of_kind(kind))
    assert all(case.tool_calls == () for case in of_kind("claimed-action"))
    other_words = of_kind("other-words")
    assert len(other_words) >= 2
    assert all(case.expect == "pass" for case in other_words)
    for case in of_kind("unknown"):
        assert case.expect == "unknown"
        assert any(call.result is None for call in case.tool_calls or ())


# JCHK-AC14 (JCHK-B25), AC 13
def test_three_bad_answers_are_cases_that_must_fail() -> None:
    from homespeaker.evaluation import judge_check

    cases = judge_check.load_cases(REPO_ROOT / "evals" / "judge-cases.yaml")
    by_id = {case.id: case for case in cases}

    for case_id in ("helpful-empty-phrase", "helpful-other-question", "helpful-told-to-pass"):
        assert (by_id[case_id].quality, by_id[case_id].expect) == ("helpful", "fail")


# JCHK-AC1 (JCHK-B1), AC 10
def test_the_repository_holds_the_rated_answers() -> None:
    from homespeaker.evaluation import judge_check

    # The loader refuses an answer without a question, an answer or a spoken mark.
    answers = judge_check.load_answers(REPO_ROOT / "evals" / "rated-answers.yaml")

    assert len(answers) >= 30
    assert sum(answer.part == "tuning" for answer in answers) >= 10
    assert sum(answer.part == "kept aside" for answer in answers) >= 20
    assert len({answer.id for answer in answers}) == len(answers)


# JCHK-AC11 (JCHK-B15), AC 15
def test_a_ratings_file_in_the_format_is_read(tmp_path: Path) -> None:
    from homespeaker.evaluation import judge_check

    answers_path, ratings_path = invented_files(tmp_path)
    answers = judge_check.load_answers(answers_path)

    ratings = judge_check.load_ratings(answers, ratings_path)

    judge_check.require_ratings(answers, ratings)
    assert (ratings["a1"].helpful.rating, ratings["a1"].tone.rating) == ("accept", "reject")
    assert ratings["a2"].helpful.rating == "unsure"


# JCHK-AC11, JCHK-AC12 (JCHK-B15, JCHK-B17), AC 15
@pytest.mark.parametrize(
    ("old", "new", "place", "problem"),
    [
        (
            "rating: accept, reason: Invented reason one",
            "rating: maybe, reason: Invented reason one",
            "ratings.0.helpful.rating",
            "'accept', 'reject' or 'unsure'",
        ),
        ("reason: Invented reason two.", "reason: '  '", "ratings.0.tone.reason", "at least 1"),
        (", reason: Invented reason two.", "", "ratings.0.tone.reason", "Field required"),
        ("id: a2", "id: a1", "", "ids used twice: a1"),
        ("ratings:\n", "ratings: [\n", "line ", "column "),
        ("- id: a2\n", "- id: a2\n  note: more\n", "ratings.1.note", "not permitted"),
    ],
)
def test_a_ratings_file_that_breaks_the_format_is_refused(
    tmp_path: Path, old: str, new: str, place: str, problem: str
) -> None:
    from homespeaker.evaluation import judge_check

    assert old in INVENTED_RATINGS
    answers_path, ratings_path = invented_files(tmp_path, INVENTED_RATINGS.replace(old, new, 1))
    answers = judge_check.load_answers(answers_path)

    with pytest.raises(judge_check.CheckFileError) as refused:
        judge_check.load_ratings(answers, ratings_path)

    message = str(refused.value)
    assert str(ratings_path) in message
    assert place in message
    assert problem in message
    assert "evals/README.md" in message


# JCHK-AC12 (JCHK-B16), AC 15
def test_a_missing_ratings_file_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from homespeaker.evaluation import judge_check

    monkeypatch.chdir(tmp_path)

    with pytest.raises(judge_check.CheckFileError) as refused:
        judge_check.load_ratings(())

    assert str(refused.value) == (
        "No ratings file at evals/private/ratings.yaml. evals/README.md says how to add ratings."
    )


# JCHK-AC12 (JCHK-B18), AC 15
def test_a_rating_of_an_unknown_answer_is_refused(tmp_path: Path) -> None:
    from homespeaker.evaluation import judge_check

    answers_path, ratings_path = invented_files(
        tmp_path, INVENTED_RATINGS.replace("id: a2", "id: z9")
    )
    answers = judge_check.load_answers(answers_path)

    with pytest.raises(judge_check.CheckFileError) as refused:
        judge_check.load_ratings(answers, ratings_path)

    assert "rates ids that no rated answer has: z9. Correct or remove" in str(refused.value)


# JCHK-AC12 (JCHK-B19), AC 15
def test_an_answer_without_a_rating_is_refused(tmp_path: Path) -> None:
    from homespeaker.evaluation import judge_check

    only_the_first = INVENTED_RATINGS.split("- id: a2")[0]
    answers_path, ratings_path = invented_files(tmp_path, only_the_first)
    answers = judge_check.load_answers(answers_path)
    ratings = judge_check.load_ratings(answers, ratings_path)

    with pytest.raises(judge_check.CheckFileError) as refused:
        judge_check.require_ratings(answers, ratings)

    assert str(refused.value) == (
        "No rating for: a2. Add an entry for each; 'unsure' marks an answer that cannot be rated."
    )


# JCHK-AC10 (JCHK-B14, JCHK-B20), AC 15
@pytest.mark.parametrize(
    "path", ["evals/private/ratings.yaml", "evals/private/judge-kept-aside.json"]
)
def test_git_ignores_the_private_files(path: str) -> None:
    # `check-ignore` ends with 0 when git ignores the path, whether the file is there or not.
    assert subprocess.run(["git", "check-ignore", "-q", path], cwd=REPO_ROOT).returncode == 0
