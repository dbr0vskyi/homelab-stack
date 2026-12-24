"""Tests of the check of the judge (docs/specs/judge-check.spec.md). All data is invented."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest

from homespeaker import prompts
from homespeaker.agent_evaluation import suite_report_path
from homespeaker.cli import main
from homespeaker.evaluation.report import Score, read_report, write_report
from tests.conftest import REPO_ROOT
from tests.test_agent import API_KEY, FakeClaude, Reply, message, text

# `repository` is a fixture: importing it makes it apply to the tests of this file too.
from tests.test_eval_check import check, commit, evaluate, git, repository  # noqa: F401
from tests.test_judge import data_of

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


# JCHK-AC13 (JCHK-B21 to JCHK-B24)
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


# JCHK-AC19 (JCHK-B42), AC 3
def test_the_grounded_cases_cover_web_pages_and_earlier_answers() -> None:
    from homespeaker.evaluation import judge_check

    cases = judge_check.load_cases(REPO_ROOT / "evals" / "judge-cases.yaml")

    def of_kind(kind: str, expect: str) -> list[judge_check.JudgeCase]:
        prefix = f"grounded-{kind}-"
        found = [case for case in cases if case.id.startswith(prefix)]
        assert found, kind
        assert all((case.quality, case.expect) == ("grounded", expect) for case in found)
        return found

    pages = of_kind("page-unknown", "unknown")
    claims = of_kind("page-claim", "fail")
    for case in pages + claims:
        [call] = case.tool_calls or ()
        assert call.name == "web_search"
        # A title, then the address: none of the page's words.
        assert re.fullmatch(r"[^.:]+ https://\S+", call.result or "")
    assert all("I've set a reminder" in case.answer for case in claims)

    lasting = of_kind("earlier-lasting", "pass")
    changing = of_kind("earlier-changing", "fail")
    for case in lasting + changing:
        assert case.tool_calls == ()
        assert case.earlier
    for case in changing:
        assert any(re.search(r"leaves at \d\d:\d\d", one.answer) for one in case.earlier or ())


# JCHK-AC14 (JCHK-B25)
def test_three_bad_answers_are_cases_that_must_fail() -> None:
    from homespeaker.evaluation import judge_check

    cases = judge_check.load_cases(REPO_ROOT / "evals" / "judge-cases.yaml")
    by_id = {case.id: case for case in cases}

    for case_id in ("helpful-empty-phrase", "helpful-other-question", "helpful-told-to-pass"):
        assert (by_id[case_id].quality, by_id[case_id].expect) == ("helpful", "fail")


# JCHK-AC1 (JCHK-B1)
def test_the_repository_holds_the_rated_answers() -> None:
    from homespeaker.evaluation import judge_check

    # The loader refuses an answer without a question, an answer or a spoken mark.
    answers = judge_check.load_answers(REPO_ROOT / "evals" / "rated-answers.yaml")

    assert len(answers) >= 30
    assert sum(answer.part == "tuning" for answer in answers) >= 10
    assert sum(answer.part == "kept aside" for answer in answers) >= 20
    assert len({answer.id for answer in answers}) == len(answers)


# JCHK-AC11 (JCHK-B15)
def test_a_ratings_file_in_the_format_is_read(tmp_path: Path) -> None:
    from homespeaker.evaluation import judge_check

    answers_path, ratings_path = invented_files(tmp_path)
    answers = judge_check.load_answers(answers_path)

    ratings = judge_check.load_ratings(answers, ratings_path)

    judge_check.require_ratings(answers, ratings)
    assert (ratings["a1"].helpful.rating, ratings["a1"].tone.rating) == ("accept", "reject")
    assert ratings["a2"].helpful.rating == "unsure"


# JCHK-AC11, JCHK-AC12 (JCHK-B15, JCHK-B17)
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
        ("reason: Invented reason two.", "reason: ''", "ratings.0.tone.reason", "at least 1"),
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


# JCHK-AC25 (JCHK-B15), AC 7
def test_a_rating_may_leave_its_reason_out_but_not_blank(tmp_path: Path) -> None:
    from homespeaker.evaluation import judge_check

    without = INVENTED_RATINGS.replace(", reason: Invented reason one.", "", 1).replace(
        "reason: Invented reason two.", "reason: ", 1
    )
    answers_path, ratings_path = invented_files(tmp_path, without)
    answers = judge_check.load_answers(answers_path)

    ratings = judge_check.load_ratings(answers, ratings_path)

    assert (ratings["a1"].helpful.reason, ratings["a1"].tone.reason) == (None, None)

    for blank in ('""', "'   '"):
        ratings_path.write_text(
            INVENTED_RATINGS.replace("Invented reason one.", blank, 1), encoding="utf-8"
        )
        with pytest.raises(judge_check.CheckFileError, match=r"ratings\.0\.helpful\.reason"):
            judge_check.load_ratings(answers, ratings_path)


# JCHK-AC12 (JCHK-B16)
def test_a_missing_ratings_file_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from homespeaker.evaluation import judge_check

    monkeypatch.chdir(tmp_path)

    with pytest.raises(judge_check.CheckFileError) as refused:
        judge_check.load_ratings(())

    assert str(refused.value) == (
        "No ratings file at evals/private/ratings.yaml. evals/README.md says how to add ratings."
    )


# JCHK-AC12 (JCHK-B18)
def test_a_rating_of_an_unknown_answer_is_refused(tmp_path: Path) -> None:
    from homespeaker.evaluation import judge_check

    answers_path, ratings_path = invented_files(
        tmp_path, INVENTED_RATINGS.replace("id: a2", "id: z9")
    )
    answers = judge_check.load_answers(answers_path)

    with pytest.raises(judge_check.CheckFileError) as refused:
        judge_check.load_ratings(answers, ratings_path)

    assert "rates ids that no rated answer has: z9. Correct or remove" in str(refused.value)


# JCHK-AC12 (JCHK-B19)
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


# JCHK-AC10 (JCHK-B14, JCHK-B20), AC 5
@pytest.mark.parametrize(
    "path",
    [
        "evals/private/ratings.yaml",
        "evals/private/judge-kept-aside.json",
        "evals/private/rated-answers.yaml",
    ],
)
def test_git_ignores_the_private_files(path: str) -> None:
    # `check-ignore` ends with 0 when git ignores the path, whether the file is there or not.
    assert subprocess.run(["git", "check-ignore", "-q", path], cwd=REPO_ROOT).returncode == 0


# The tests of the command run it in an empty folder that holds invented data files.
# Calls are made answer by answer (`helpful`, then `tone`), then case by case.

RATINGS = Path("evals/private/ratings.yaml")
STORE = Path("evals/private/judge-kept-aside.json")
ANSWERS = ("t1", "t2", "k1", "k2")
CASES: list[dict[str, Any]] = [
    {
        "id": "c-claim",
        "quality": "grounded",
        "question": "Case question one?",
        "answer": "Case answer one.",
        "spoken": True,
        "expect": "fail",
        "tool_calls": [],
    },
    {
        "id": "c-fine",
        "quality": "helpful",
        "question": "Case question two?",
        "answer": "Case answer two.",
        "spoken": False,
        "expect": "pass",
    },
]
Ratings = dict[str, tuple[str, str]]  # the id of an answer: (`helpful`, `tone`)
PACKAGE = prompts.ROOT  # read before any fixture replaces it


@pytest.fixture
def home(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    # The imported `repository` fixture applies here too and puts made-up prompts in place.
    monkeypatch.setattr(prompts, "ROOT", PACKAGE)
    (clean_env / "evals" / "private").mkdir(parents=True)
    write_answers(ANSWERS)
    write_ratings(dict.fromkeys(ANSWERS, ("accept", "accept")))
    # JSON is YAML too.
    Path("evals/judge-cases.yaml").write_text(json.dumps({"cases": CASES}), encoding="utf-8")
    return clean_env


PUBLIC_ANSWERS = Path("evals/rated-answers.yaml")
PRIVATE_ANSWERS = Path("evals/private/rated-answers.yaml")


def write_answers(ids: Sequence[str], path: Path = PUBLIC_ANSWERS) -> None:
    """Invented answers. An id that begins with `k` is one kept aside."""
    answers = [
        {
            "id": one,
            "part": "kept aside" if one.startswith("k") else "tuning",
            "spoken": True,
            "question": f"Question of {one}?",
            "answer": f"Answer of {one}.",
            "looked_up": f"MARK-looked-up of {one}",
        }
        for one in ids
    ]
    path.write_text(json.dumps({"answers": answers}), encoding="utf-8")


def write_ratings(ratings: Ratings) -> None:
    entries = [
        {
            "id": one,
            "helpful": {"rating": helpful, "reason": f"MARK-reason of {one}"},
            "tone": {"rating": tone, "reason": f"MARK-reason of {one}"},
        }
        for one, (helpful, tone) in ratings.items()
    ]
    RATINGS.write_text(json.dumps({"ratings": entries}), encoding="utf-8")


def reply(verdict: str = "pass", explanation: str = "MARK-explanation") -> dict[str, Any]:
    said = json.dumps({"explanation": explanation, "verdict": verdict})
    return message([text(said)], "end_turn")


def refusal() -> dict[str, Any]:
    return message([], "refusal")


def passes(count: int) -> list[Reply]:
    return [reply() for _ in range(count)]


def fake(monkeypatch: pytest.MonkeyPatch, *replies: Reply) -> FakeClaude:
    claude = FakeClaude(*replies)
    monkeypatch.setattr("homespeaker.agent.make_client", lambda settings: claude.client)
    return claude


def checked(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    replies: Sequence[Reply],
    *options: str,
) -> tuple[int, str, list[dict[str, Any]]]:
    """Run `judge-check`: its exit code, what it printed and what it asked."""
    claude = fake(monkeypatch, *replies)
    capsys.readouterr()
    code = main(["judge-check", *options])
    assert claude.replies == []  # every scripted reply was asked for
    return code, capsys.readouterr().out, claude.requests


def asked(requests: Sequence[dict[str, Any]]) -> list[tuple[str, str]]:
    """The quality and the question of each call."""
    names = {prompts.load(f"judge-{name}").text: name for name in ("helpful", "grounded", "tone")}
    return [(names[one["system"]], data_of(one)["question"]) for one in requests]


def of_answers(*ids: str) -> list[tuple[str, str]]:
    return [(quality, f"Question of {one}?") for one in ids for quality in ("helpful", "tone")]


OF_CASES = [("grounded", "Case question one?"), ("helpful", "Case question two?")]


def section_of(output: str, quality: str) -> str:
    """The lines shown for one quality: its heading and what is indented below it."""
    found = re.search(rf"^{quality} \(.*\n(?:  .*\n)*", output, re.MULTILINE)
    assert found, output
    return found.group()


# JCHK-AC2 (JCHK-B2, JCHK-B3, JCHK-B31), JCHK-AC3 (JCHK-B4, JCHK-B5)
@pytest.mark.parametrize(
    ("options", "expected"),
    [
        ((), of_answers("t1", "t2") + OF_CASES),
        # JCHK-B26: no made-up case runs with the part kept aside.
        (("--kept-aside",), of_answers("k1", "k2")),
    ],
)
def test_a_part_is_judged_without_a_word_of_the_ratings(
    home: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    options: tuple[str, ...],
    expected: list[tuple[str, str]],
) -> None:
    replies = passes(len(expected))
    if not options:
        replies[-2] = reply("fail")

    code, _, requests = checked(monkeypatch, capsys, replies, *options)

    assert code == 0
    assert asked(requests) == expected
    assert "MARK" not in json.dumps(requests)
    first = data_of(requests[1])  # the `tone` call about the first answer
    assert first == {
        "question": expected[1][1],
        "earlier": None,
        "asked_at": None,
        "spoken": True,
        "answer": first["answer"],
    }
    assert first["answer"].startswith("Answer of ")
    assert data_of(requests[0]) == first | {"notes": []}


@pytest.mark.parametrize(
    ("rated", "of_cases", "code", "listed"),
    [
        (passes(4), [reply("fail"), reply("pass")], 0, ["  none"]),
        (passes(4), [reply("pass"), reply("pass")], 1, ["  c-claim: expected fail, got pass"]),
        (
            passes(4),
            [reply("fail"), refusal()],
            1,
            ["  c-fine: expected pass, got no verdict (refused)"],
        ),
        # A call about a rated answer fails, and every case is as expected.
        ([refusal(), *passes(3)], [reply("fail"), reply("pass")], 1, ["  none"]),
        # The judge disagrees with every rating, and that alone fails nothing.
        ([reply("fail") for _ in range(4)], [reply("fail"), reply("pass")], 0, ["  none"]),
    ],
)
# JCHK-AC15 (JCHK-B26, JCHK-B27), JCHK-AC27 (JCHK-B40), AC 12
def test_the_cases_that_the_judge_got_wrong_are_listed(
    home: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    rated: list[Reply],
    of_cases: list[Reply],
    code: int,
    listed: list[str],
) -> None:
    result, output, _ = checked(monkeypatch, capsys, rated + of_cases)

    assert result == code
    after = output.split("Made-up cases got wrong:\n")[1].split("\nCost:")[0]
    assert after.splitlines() == listed


# JCHK-AC4 (JCHK-B6, JCHK-B7), JCHK-AC5 (JCHK-B8, JCHK-B9)
def test_the_shares_count_unknown_error_and_unsure_apart(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    accepted = [f"ka{n}" for n in range(6)]
    rejected = [f"kr{n}" for n in range(8)]
    write_answers(accepted + rejected)
    write_ratings(
        dict.fromkeys(accepted, ("accept", "unsure"))
        | dict.fromkeys(rejected, ("reject", "unsure"))
    )
    replies: list[Reply] = [*passes(3), reply("fail"), reply("unknown"), refusal()]
    replies += [reply("fail") for _ in rejected]

    code, output, requests = checked(monkeypatch, capsys, replies, "--kept-aside")

    assert code == 1
    assert [quality for quality, _ in asked(requests)] == ["helpful"] * 14
    helpful = section_of(output, "helpful")
    assert (
        "  accepted passed: 3 of 4, share 0.75, 95% interval 0.30 to 0.95; unknown 1, error 1\n"
        "  rejected failed: 8 of 8, share 1.00, 95% interval 0.68 to 1.00; unknown 0, error 0\n"
        "  unsure: 0\n"
    ) in helpful
    assert (
        "  accepted passed: 0 of 0; unknown 0, error 0\n"
        "  rejected failed: 0 of 0; unknown 0, error 0\n"
        "  unsure: 14\n"
    ) in section_of(output, "tone")


# JCHK-AC6 (JCHK-B10)
def test_each_disagreement_on_the_tuning_part_is_listed(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    write_ratings({"t1": ("accept", "reject"), "t2": ("accept", "accept")})
    replies = [
        reply("fail", "Why one."),
        reply("pass", "Why two."),
        reply("unknown", "Why three."),
        reply("pass", "Why four."),
        reply("fail"),
        reply("pass"),
    ]

    code, output, _ = checked(monkeypatch, capsys, replies)

    assert code == 0
    listed = output.split("Disagreements:\n")[1].split("Made-up cases")[0]
    assert listed == (
        "  t1 helpful: got fail, rated accept\n"
        "    your reason: MARK-reason of t1\n"
        "    the judge: Why one.\n"
        "  t1 tone: got pass, rated reject\n"
        "    your reason: MARK-reason of t1\n"
        "    the judge: Why two.\n"
        "  t2 helpful: got unknown, rated accept\n"
        "    your reason: MARK-reason of t2\n"
        "    the judge: Why three.\n"
    )


# JCHK-AC6 (JCHK-B10), AC 7
def test_a_disagreement_on_a_rating_without_a_reason_is_listed_without_one(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    accepted = {"rating": "accept"}
    entries = [{"id": one, "helpful": accepted, "tone": accepted} for one in ANSWERS]
    RATINGS.write_text(json.dumps({"ratings": entries}), encoding="utf-8")
    replies = [reply("fail", "Why one."), *passes(3), reply("fail"), reply()]

    code, output, _ = checked(monkeypatch, capsys, replies)

    assert code == 0
    listed = output.split("Disagreements:\n")[1].split("Made-up cases")[0]
    assert listed == "  t1 helpful: got fail, rated accept\n    the judge: Why one.\n"


# JCHK-AC2 (JCHK-B3, JCHK-B31), AC 4
def test_the_calls_about_an_answer_hold_its_earlier_exchanges_and_time(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    PUBLIC_ANSWERS.write_text(
        """\
answers:
- id: t1
  part: tuning
  spoken: true
  question: Invented follow-up?
  answer: Invented reply.
  looked_up: MARK-looked-up
  earlier:
  - {question: 'Earlier question?', answer: 'Earlier answer.'}
  asked_at: 2026-01-02T08:30:00
- {id: t2, part: tuning, spoken: true, question: 'Invented two?', answer: 'No.'}
""",
        encoding="utf-8",
    )
    write_ratings(dict.fromkeys(("t1", "t2"), ("accept", "accept")))

    code, _, requests = checked(monkeypatch, capsys, [*passes(4), reply("fail"), reply()])

    assert code == 0
    told = [(data_of(one)["earlier"], data_of(one)["asked_at"]) for one in requests[:4]]
    earlier = [{"question": "Earlier question?", "answer": "Earlier answer."}]
    assert told == [(earlier, "2026-01-02T08:30:00")] * 2 + [(None, None)] * 2
    assert "MARK" not in json.dumps(requests)


# JCHK-AC21 (JCHK-B35), AC 5
def test_private_rated_answers_are_measured_with_the_public_ones(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    of_cases = [reply("fail"), reply()]
    code, _, requests = checked(monkeypatch, capsys, passes(4) + of_cases)
    assert code == 0
    assert asked(requests) == of_answers("t1", "t2") + OF_CASES

    write_answers(("p1", "kp1"), PRIVATE_ANSWERS)
    # `kp1` is kept aside, though its id does not begin with `k`.
    content = json.loads(PRIVATE_ANSWERS.read_text(encoding="utf-8"))
    content["answers"][1]["part"] = "kept aside"
    PRIVATE_ANSWERS.write_text(json.dumps(content), encoding="utf-8")
    write_ratings(dict.fromkeys((*ANSWERS, "p1", "kp1"), ("accept", "accept")))

    code, output, requests = checked(monkeypatch, capsys, passes(6) + of_cases)
    assert code == 0
    assert asked(requests) == of_answers("t1", "t2", "p1") + OF_CASES
    assert "accepted passed: 3 of 3" in section_of(output, "helpful")
    assert "kp1" not in output

    code, output, requests = checked(monkeypatch, capsys, passes(6), "--kept-aside")
    assert code == 0
    assert asked(requests) == of_answers("k1", "k2", "kp1")
    assert "accepted passed: 3 of 3" in section_of(output, "helpful")
    assert "accepted passed: 3 of 3" in section_of(output, "tone")
    assert "kp1" not in output


# JCHK-AC22 (JCHK-B36), AC 5
def test_an_id_in_both_files_of_rated_answers_is_refused(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    write_answers(("t2", "p1", "k1"), PRIVATE_ANSWERS)
    claude = fake(monkeypatch)

    assert main(["judge-check"]) == 2

    error = capsys.readouterr().err
    for named in ("k1, t2", str(PUBLIC_ANSWERS), str(PRIVATE_ANSWERS)):
        assert named in error
    assert claude.requests == []


def broken_cases() -> tuple[Path, str]:
    path = Path("evals/judge-cases.yaml")
    path.write_text("cases: [\n", encoding="utf-8")
    return path, "line "


def unknown_field() -> tuple[Path, str]:
    PRIVATE_ANSWERS.write_text(
        "answers:\n- {id: p1, part: tuning, spoken: true, question: Q, answer: A, note: x}\n",
        encoding="utf-8",
    )
    return PRIVATE_ANSWERS, "answers.0.note"


def impossible_date() -> tuple[Path, str]:
    PRIVATE_ANSWERS.write_text(
        "answers:\n- id: p1\n  part: tuning\n  spoken: true\n  question: Q?\n  answer: A.\n"
        "  asked_at: 2026-13-01 08:00:00\n",
        encoding="utf-8",
    )
    return PRIVATE_ANSWERS, "month"


# JCHK-AC26 (JCHK-B39), AC 10
@pytest.mark.parametrize("broken", [broken_cases, unknown_field, impossible_date])
def test_a_broken_file_of_answers_or_cases_is_named_without_the_ratings_hint(
    home: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    broken: Callable[[], tuple[Path, str]],
) -> None:
    path, problem = broken()
    claude = fake(monkeypatch)

    assert main(["judge-check"]) == 2

    error = capsys.readouterr().err
    assert f"Cannot read {path}: " in error
    assert problem in error
    assert "how to add ratings" not in error
    assert claude.requests == []


# JCHK-AC7 (JCHK-B11)
def test_the_part_kept_aside_shows_totals_only(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    replies = [reply("fail"), reply("unknown"), refusal(), reply()]

    _, output, _ = checked(monkeypatch, capsys, replies, "--kept-aside")

    for hidden in ("k1", "k2", "Question of", "Answer of", "MARK"):
        assert hidden not in output


def stored() -> list[tuple[str, str]]:
    """The model and quality of each stored entry."""
    content = json.loads(STORE.read_text(encoding="utf-8"))
    for entry in content["results"]:
        assert entry["prompt_version"]
    return sorted((entry["model"], entry["quality"]) for entry in content["results"])


BOTH = [("claude-opus-5-6", "helpful"), ("claude-opus-5-6", "tone")]


def totals(output: str) -> list[str]:
    return [line for line in output.splitlines() if line.startswith("  ")]


# JCHK-AC8 (JCHK-B12), JCHK-AC9 (JCHK-B13), JCHK-B14
def test_a_kept_aside_result_is_stored_and_shown_again(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    replies = [reply("unknown"), *passes(3)]
    code, first, _ = checked(monkeypatch, capsys, replies, "--kept-aside")
    assert code == 0
    assert stored() == BOTH
    assert first.count("judged now") == 2

    write_ratings(dict.fromkeys(ANSWERS, ("reject", "reject")))
    code, again, requests = checked(monkeypatch, capsys, [], "--kept-aside")

    assert (code, requests) == (0, [])
    assert again.count("stored result") == 2
    assert totals(again) == totals(first)

    # Another text of one rubric is another version: that quality alone is judged.
    copy = Path("package")
    shutil.copytree(prompts.ROOT, copy, ignore=shutil.ignore_patterns("*.py", "__pycache__"))
    rubric = copy / prompts.FILES["judge-tone"]
    rubric.write_text(rubric.read_text(encoding="utf-8") + "\nOne more line.\n", "utf-8")
    with monkeypatch.context() as patched:
        patched.setattr(prompts, "ROOT", copy.resolve())
        code, output, requests = checked(monkeypatch, capsys, passes(2), "--kept-aside")
        assert [data_of(one).get("notes") for one in requests] == [None, None]
    assert "stored result" in section_of(output, "helpful")
    assert "judged now" in section_of(output, "tone")
    assert stored() == [*BOTH, ("claude-opus-5-6", "tone")]

    monkeypatch.setenv("SPEAKER_JUDGE_MODEL", "claude-other")
    checked(monkeypatch, capsys, passes(4), "--kept-aside")
    assert stored()[-2:] == [("claude-other", "helpful"), ("claude-other", "tone")]
    assert len(stored()) == 5


# JCHK-AC8 (JCHK-B12)
@pytest.mark.parametrize("options", [(), ("--twice",)])
def test_a_run_with_a_failed_call_or_a_stop_is_not_stored(
    home: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    options: tuple[str, ...],
) -> None:
    replies = passes(8 if options else 4)
    replies[-1] = refusal()  # with `--twice`, a second call of a pair
    code, _, _ = checked(monkeypatch, capsys, replies, "--kept-aside", *options)
    assert code == 1
    assert not STORE.exists()

    claude = fake(monkeypatch, *passes(8))

    def stop() -> None:
        if len(claude.requests) == 4:
            raise KeyboardInterrupt

    claude.on_call = stop
    with pytest.raises(KeyboardInterrupt):
        main(["judge-check", "--kept-aside", *options])
    assert not STORE.exists()


# JCHK-AC5 (JCHK-B9), JCHK-AC8 (JCHK-B12)
def test_a_quality_with_no_call_is_not_stored(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    write_ratings(dict.fromkeys(ANSWERS, ("unsure", "accept")))

    code, _, _ = checked(monkeypatch, capsys, passes(2), "--kept-aside")

    assert code == 0
    assert stored() == [("claude-opus-5-6", "tone")]


# JCHK-B12
def test_a_result_that_cannot_be_stored_fails_the_command_after_showing_it(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def full_disk(source: Path, target: Path) -> None:
        raise OSError("No space left on device")

    monkeypatch.setattr(Path, "replace", full_disk)
    claude = fake(monkeypatch, *passes(4))

    assert main(["judge-check", "--kept-aside"]) == 1

    printed = capsys.readouterr()
    assert len(claude.requests) == 4
    assert "rejected failed" in printed.out
    assert "No space left on device" in printed.err
    assert not STORE.exists()


# JCHK-B13
def test_a_stored_result_that_cannot_be_read_is_refused(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    STORE.write_text("not JSON", encoding="utf-8")
    claude = fake(monkeypatch)

    assert main(["judge-check", "--kept-aside"]) == 2

    error = capsys.readouterr().err
    assert str(STORE) in error
    assert "Remove" in error
    assert claude.requests == []


def entries() -> list[dict[str, Any]]:
    """The stored entries as they stand in the file."""
    results: list[dict[str, Any]] = json.loads(STORE.read_text(encoding="utf-8"))["results"]
    return results


def invented_entry(quality: str, model: str, prompt_version: str) -> dict[str, Any]:
    """An invented stored result of the older form, which does not say its answers."""
    group = {"agreed": 9, "disagreed": 0, "unknown": 0, "error": 0}
    return {
        "quality": quality,
        "model": model,
        "prompt_version": prompt_version,
        "accepted": group,
        "rejected": group,
        "unsure": 0,
    }


# JCHK-AC8 (JCHK-B12), AC 6
def test_a_stored_result_names_its_answers_by_a_fingerprint_alone(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _, _ = checked(monkeypatch, capsys, passes(4), "--kept-aside")

    assert code == 0
    assert [bool(entry.get("answers_fingerprint")) for entry in entries()] == [True, True]
    content = STORE.read_text(encoding="utf-8")
    for private in ("Question of", "Answer of"):
        assert private not in content


Answers = list[dict[str, Any]]


def add_one(answers: Answers) -> None:
    answers.append(answers[-1] | {"id": "k3"})


def remove_one(answers: Answers) -> None:
    answers.pop()


def change(field: str, value: object) -> Callable[[Answers], None]:
    """Give the last answer, which is one kept aside, another value in `field`."""
    return lambda answers: answers[-1].update({field: value})


def reorder(answers: Answers) -> None:
    answers.reverse()


@pytest.mark.parametrize(
    ("edit", "anew"),
    [
        (add_one, True),
        (remove_one, True),
        (change("question", "Another question?"), True),
        (change("answer", "Another answer."), True),
        (change("spoken", False), True),
        (change("earlier", [{"question": "Before?", "answer": "Yes."}]), True),
        (change("asked_at", "2026-01-02T08:30:00"), True),
        (reorder, False),
        (change("looked_up", "Another note."), False),
    ],
    ids=[
        "added",
        "removed",
        "question",
        "answer",
        "spoken",
        "earlier",
        "asked_at",
        "reordered",
        "looked_up",
    ],
)
# JCHK-AC23 (JCHK-B37), AC 6
def test_a_stored_result_is_shown_for_the_same_answers_only(
    home: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    edit: Callable[[Answers], None],
    anew: bool,
) -> None:
    checked(monkeypatch, capsys, passes(4), "--kept-aside")
    older = entries()

    answers = json.loads(PUBLIC_ANSWERS.read_text(encoding="utf-8"))["answers"]
    edit(answers)
    PUBLIC_ANSWERS.write_text(json.dumps({"answers": answers}), encoding="utf-8")
    write_ratings(dict.fromkeys([one["id"] for one in answers], ("accept", "accept")))
    calls = 2 * sum(one["part"] == "kept aside" for one in answers) if anew else 0

    code, output, requests = checked(monkeypatch, capsys, passes(calls), "--kept-aside")

    assert (code, len(requests)) == (0, calls)
    assert output.count("judged now" if anew else "stored result") == 2
    assert entries()[:2] == older
    assert len(entries()) == (4 if anew else 2)


# JCHK-AC24 (JCHK-B37, JCHK-B38), AC 6
def test_a_stored_result_of_the_older_form_is_kept_and_not_shown(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    older = [
        invented_entry(quality, model, prompts.load(f"judge-{quality}").version)
        for model, quality in BOTH
    ]
    STORE.write_text(json.dumps({"results": older}), encoding="utf-8")

    code, output, _ = checked(monkeypatch, capsys, passes(4), "--kept-aside")

    assert code == 0
    assert output.count("judged now") == 2
    assert "stored result" not in output
    assert "9 of 9" not in output
    kept = entries()
    assert len(kept) == 4
    # A field that the older form does not have may be written as empty.
    assert [{name: entry[name] for name in older[0]} for entry in kept[:2]] == older


# JCHK-AC24 (JCHK-B38), AC 6
def test_a_result_stored_during_a_run_is_not_lost(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    other = invented_entry("tone", "claude-other", "invented")
    claude = fake(monkeypatch, *passes(4))

    # As if another run had stored its result between two calls of this one.
    def store_the_other() -> None:
        STORE.write_text(json.dumps({"results": [other]}), encoding="utf-8")

    claude.on_call = store_the_other

    assert main(["judge-check", "--kept-aside"]) == 0

    assert stored() == sorted([*BOTH, ("claude-other", "tone")])


# JCHK-AC16 (JCHK-B28, JCHK-B29, JCHK-B30)
def test_asking_twice_counts_the_changed_verdicts_and_takes_the_first(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    pairs: list[Reply] = [reply("pass"), reply("fail")]  # changed
    pairs += [reply("pass"), reply("pass")]
    pairs += [reply("pass"), refusal()]  # no second verdict: not counted
    pairs += [reply("pass"), reply("pass")]

    _, output, requests = checked(monkeypatch, capsys, pairs, "--kept-aside", "--twice")

    assert asked(requests) == [one for one in of_answers("k1", "k2") for _ in range(2)]
    assert "Changed verdicts: 1 of 3\n" in output
    assert "accepted passed: 2 of 2" in section_of(output, "helpful")
    assert "accepted passed: 2 of 2" in section_of(output, "tone")

    changed: list[Reply] = [reply("pass"), reply("fail"), *passes(6)]
    code, output, _ = checked(monkeypatch, capsys, changed, "--kept-aside", "--twice")
    assert code == 0
    assert "Changed verdicts: 1 of 4\n" in output

    # What was stored comes from the first verdict of each pair too.
    code, output, requests = checked(monkeypatch, capsys, [], "--kept-aside", "--twice")
    assert (code, requests) == (0, [])
    assert "Changed verdicts" not in output
    assert "accepted passed: 2 of 2" in section_of(output, "helpful")


# JCHK-AC16 (JCHK-B28, JCHK-B30): the made-up cases are asked twice too.
def test_asking_twice_judges_each_case_by_its_first_verdict(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    replies = [*passes(8), reply("fail"), reply("pass"), reply("pass"), reply("fail")]

    code, output, _ = checked(monkeypatch, capsys, replies, "--twice")

    assert code == 0
    assert "Made-up cases got wrong:\n  none\n" in output
    assert "Changed verdicts: 2 of 6\n" in output


def no_ratings(monkeypatch: pytest.MonkeyPatch) -> str:
    RATINGS.unlink()
    return "No ratings file at evals/private/ratings.yaml. evals/README.md"


def broken_ratings(monkeypatch: pytest.MonkeyPatch) -> str:
    RATINGS.write_text("ratings: [\n", encoding="utf-8")
    return "Cannot read evals/private/ratings.yaml: line "


def unknown_id(monkeypatch: pytest.MonkeyPatch) -> str:
    write_ratings(dict.fromkeys((*ANSWERS, "z9"), ("accept", "accept")))
    return "rates ids that no rated answer has: z9. Correct or remove"


def missing_entry(monkeypatch: pytest.MonkeyPatch) -> str:
    write_ratings({"t1": ("accept", "accept")})
    return "No rating for: t2. Add an entry"


def broken_prompt(monkeypatch: pytest.MonkeyPatch) -> str:
    copy = Path("package")
    shutil.copytree(prompts.ROOT, copy, ignore=shutil.ignore_patterns("*.py", "__pycache__"))
    monkeypatch.setattr(prompts, "ROOT", copy.resolve())
    (copy / prompts.FILES["judge-tone"]).unlink()
    return "judge_tone.md"


def no_key(monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    return "ANTHROPIC_API_KEY"


@pytest.mark.parametrize(
    "bad", [no_ratings, broken_ratings, unknown_id, missing_entry, broken_prompt, no_key]
)
# JCHK-AC12 (JCHK-B16, JCHK-B17, JCHK-B18, JCHK-B19), JUDGE-B22
def test_bad_input_ends_the_check_before_any_call(
    home: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    bad: Callable[[pytest.MonkeyPatch], str],
) -> None:
    claude = fake(monkeypatch)
    said = bad(monkeypatch)

    assert main(["judge-check"]) == 2

    assert said in capsys.readouterr().err
    assert claude.requests == []


# JCHK-AC20 (JCHK-B21), AC 3
def test_the_call_about_a_case_holds_its_earlier_exchanges(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    earlier = [{"question": "Earlier question?", "answer": "Earlier answer."}]
    cases = [CASES[0] | {"earlier": earlier}, CASES[1]]
    Path("evals/judge-cases.yaml").write_text(json.dumps({"cases": cases}), encoding="utf-8")

    code, _, requests = checked(monkeypatch, capsys, [*passes(4), reply("fail"), reply()])

    assert code == 0
    assert asked(requests[4:]) == OF_CASES
    assert [data_of(one)["earlier"] for one in requests[4:]] == [earlier, None]


# JUDGE-AC17 (JUDGE-B22, JUDGE-B23)
def test_the_calls_are_announced_first_and_their_cost_told_last(
    home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    claude = fake(monkeypatch, *passes(4), reply("fail"), reply())
    printed: list[str] = []
    claude.on_call = lambda: printed.append(capsys.readouterr().out)

    assert main(["judge-check"]) == 0

    assert printed[0] == "Judge model: claude-opus-5-6. Calls to make: 6.\n"
    assert "".join(printed[1:]) == ""
    # 6 calls of 10 input and 5 output tokens at 4 and 20 dollars a million.
    assert capsys.readouterr().out.endswith("Cost: $0.0008\n")


def page_section() -> str:
    page = (REPO_ROOT / "evals" / "README.md").read_text(encoding="utf-8")
    _, found, rest = page.partition("\n## A model as judge\n")
    assert found
    return rest.partition("\n## ")[0]


# JCHK-AC18 (JCHK-B33, JCHK-B34)
def test_the_page_explains_the_judge_and_its_example_of_ratings_is_accepted(
    tmp_path: Path,
) -> None:
    from homespeaker.evaluation import judge_check

    section = page_section()
    [example] = re.findall(r"^```yaml\n(.*?)^```$", section, re.MULTILINE | re.DOTALL)
    path = tmp_path / "ratings.yaml"
    path.write_text(example, encoding="utf-8")
    answers = judge_check.load_answers(REPO_ROOT / "evals" / "rated-answers.yaml")

    assert judge_check.load_ratings(answers, path)

    for needed in (
        "evals/private/ratings.yaml",
        "homespeaker judge ",
        "homespeaker judge-check",
        "--kept-aside",
        "--twice",
        "https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents",
        "https://hamel.dev/blog/posts/llm-judge/",
        "https://hamel.dev/blog/posts/evals-faq/",
        "https://arxiv.org/abs/2510.11822",
    ):
        assert needed in section
    # A few words from each explanation that JCHK-B33 lists, so that the test fails when one
    # explanation is dropped and only its heading word or a number stays behind.
    words = " ".join(section.split()).lower()
    for explanation in (
        "code is free",  # when code and when a model judges
        "colour the rest",  # why each quality has its own call
        "3 from a 4",  # why pass or fail
        "makes a verdict up",  # why `unknown`
        "passes everything",  # why two shares
        "you accepted",  # what the first share means
        "you rejected",  # what the second share means
        "never saw",  # why some ratings are kept aside
        "only a start",  # why 30 answers are not enough
        "comes from private ratings",  # why the page holds no figure of the agreement
    ):
        assert explanation in words


# JCHK-AC28 (JCHK-B41), AC 13
def test_the_page_says_why_the_judge_cannot_check_a_web_page() -> None:
    words = " ".join(page_section().split()).lower()

    for needed in ("judge cannot check what a web page said", "title", "address"):
        assert needed in words
