"""Accepting a report as a suite's score (evaluation-scores.spec.md). All data is invented.

Each test works in a git repository of its own, made in `tmp_path`.
"""

import json
import subprocess
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from homespeaker.cli import main
from homespeaker.conversation import Exchange
from homespeaker.evaluation.interface import AgentResult, RunFailedError, ToolCall
from homespeaker.evaluation.report import Price, write_report
from homespeaker.evaluation.runner import run_cases
from homespeaker.evaluation.suites import find_suites

SUITE = (
    "suite: {name}\n"
    "cases:\n"
    "  - {{id: safe, question: 'secret question safe', must_pass: true,"
    " expect: [{{contains: noon}}]}}\n"
    "  - {{id: other, question: 'secret question other', expect: [{{contains: noon}}]}}\n"
)
MODELS = {"SPEAKER_LLM_MODEL": "made-up-model"}
PROMPTS = {"helper": "f" * 64}
SCORE = Path("evals/scores/travel.json")
REPORT = Path("evals/reports/suites/travel.json")


def git(*arguments: str) -> None:
    identity = ["-c", "user.name=Test", "-c", "user.email=test@example.com"]
    subprocess.run(["git", *identity, "-c", "commit.gpgsign=false", *arguments], check=True)


def commit() -> None:
    git("add", "evals")
    git("commit", "-q", "--allow-empty", "-m", "made up")


@pytest.fixture(autouse=True)
def repository(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    # A hook that runs the tests sets these, and they would point git at the real repository.
    for variable in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        monkeypatch.delenv(variable, raising=False)
    (clean_env / "evals").mkdir()
    Path("evals/travel.yaml").write_text(SUITE.format(name="travel"), encoding="utf-8")
    git("init", "-q", "-b", "main")
    commit()
    return clean_env


def evaluate(
    name: str = "travel",
    *,
    failing: dict[str, int] | None = None,
    limit: float | None = None,
    price: Price | None = None,
    unasked: str | None = None,
) -> None:
    """Keep the report of a made-up evaluation: `failing` is how many runs of a case fail.

    Every run of the case `unasked` ends because the model could not be asked.
    """
    left = dict(failing or {})

    def answer(question: str, earlier: Sequence[Exchange]) -> AgentResult:
        case_id = question.rsplit(" ", 1)[1]
        if case_id == unasked:
            raise RunFailedError([], model_unasked=True) from ConnectionError("no route")
        said = "secret answer at noon"
        if left.get(case_id, 0) > 0:
            left[case_id] -= 1
            said = "secret answer at night"
        return AgentResult(
            answer=said,
            tool_calls=[ToolCall("lookup", {"place": "secret place"}, "secret result")],
            seconds=1.0,
            input_tokens=1_000_000,
            output_tokens=0,
            asked_at=datetime(2026, 1, 1, 12, tzinfo=ZoneInfo("UTC")),
        )

    report = run_cases(
        find_suites(Path("evals"))[name].cases,
        answer,
        price=price,
        suite=name,
        prompts=PROMPTS,
        models=MODELS,
        tools=[{"name": "lookup"}],
        limit_dollars=limit,
    )
    path = Path(f"evals/reports/suites/{name}.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    write_report(report, path)


def accept(*arguments: str, name: str = "travel") -> int:
    return main(["eval-accept", name, "--base", "main", *arguments])


# SCORE-B1, SCORE-B2, SCORE-B3, SCORE-B4, AEV-B7
# SCORE-AC1, SCORE-AC2, SCORE-AC3, SCORE-AC4, AC 10, AC 11
def test_accepting_writes_the_score_without_words_of_a_run() -> None:
    evaluate(failing={"other": 1}, price=Price(input=0.5, output=0))
    report = json.loads(REPORT.read_text(encoding="utf-8"))

    assert accept() == 0

    text = SCORE.read_text(encoding="utf-8")
    assert json.loads(text) == {
        "suite": "travel",
        "prompts": PROMPTS,
        "cases_fingerprint": report["cases_fingerprint"],
        "tools_fingerprint": report["tools_fingerprint"],
        "models": MODELS,
        "made_on": report["made_on"],
        "cost_dollars": 3.0,
        "reason": None,
        "cases": [
            {"id": "safe", "must_pass": True, "runs": 3, "passed": 3},
            {"id": "other", "must_pass": False, "runs": 3, "passed": 2},
        ],
    }
    # No question, answer, tool call, argument, result or explanation.
    assert "secret" not in text
    assert "lookup" not in text
    assert "noon" not in text
    assert text.endswith("\n")


# SCORE-B2, SCORE-AC2, AC 10
def test_a_cost_that_is_not_known_is_null_and_a_newer_score_replaces_the_file() -> None:
    evaluate(failing={"other": 1})
    assert accept() == 0
    evaluate()

    assert accept() == 0

    score = json.loads(SCORE.read_text(encoding="utf-8"))
    assert score["cost_dollars"] is None
    assert [case["passed"] for case in score["cases"]] == [3, 3]


# AEV-B38, AEV-AC34, AC 10
def test_each_suite_keeps_its_own_report_to_accept() -> None:
    for name in ("voice-agent", "misheard"):
        Path(f"evals/{name}.yaml").write_text(SUITE.format(name=name), encoding="utf-8")
    Path("evals/travel.yaml").unlink()
    evaluate("voice-agent")
    evaluate("misheard")

    assert accept(name="voice-agent") == 0
    assert accept(name="misheard") == 0

    assert sorted(path.name for path in Path("evals/scores").iterdir()) == [
        "misheard.json",
        "voice-agent.json",
    ]


# AC 10: no key, no `.env` and no variable of the settings is read.
def test_accepting_reads_no_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    evaluate()
    Path(".env").write_text("SPEAKER_LOG_LEVEL=nonsense\n", encoding="utf-8")
    monkeypatch.setenv("SPEAKER_LLM_MAX_TOKENS", "nonsense")

    assert accept() == 0


# SCORE-B1, AC 10
def test_an_unknown_suite_is_refused_with_every_suite(capsys: pytest.CaptureFixture[str]) -> None:
    assert accept(name="kitchen") == 2

    assert "travel" in capsys.readouterr().err
    assert not Path("evals/scores").exists()


def _edit_report(**changes: object) -> None:
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    REPORT.write_text(json.dumps(report | changes), encoding="utf-8")


# SCORE-B1, AC 10
@pytest.mark.parametrize(
    "changes",
    [
        None,  # no report at all
        "no report",
        {"suite": "kitchen"},
        {"prompts": {}},
        {"models": {}},
        {"cases_fingerprint": None},
        {"tools_fingerprint": None},
        {"made_on": None},
    ],
)
def test_a_report_that_cannot_give_a_score_is_refused(
    changes: dict[str, object] | str | None, capsys: pytest.CaptureFixture[str]
) -> None:
    if changes is not None:
        evaluate()
        if isinstance(changes, str):
            REPORT.write_text(changes, encoding="utf-8")
        else:
            _edit_report(**changes)

    assert accept() == 2

    assert str(REPORT) in capsys.readouterr().err
    assert not SCORE.exists()


# SCORE-B6, SCORE-AC6, AC 10
@pytest.mark.parametrize("reason", [[], ["--reason", "it is fine"]])
def test_a_stopped_report_cannot_be_accepted(
    reason: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    evaluate(limit=1.0, price=Price(input=1.0, output=0))

    assert accept(*reason) == 1

    assert "limit" in capsys.readouterr().err
    assert not SCORE.exists()


@pytest.mark.parametrize("reason", [[], ["--reason", "it is fine"]])
@pytest.mark.parametrize("first_score", [True, False])
@pytest.mark.parametrize("case_id", ["safe", "other"])  # `safe` is a must-pass case
# SCORE-AC25, AC 13
def test_a_report_of_a_run_that_could_not_ask_the_model_is_refused(
    reason: list[str], first_score: bool, case_id: str, capsys: pytest.CaptureFixture[str]
) -> None:
    before = None
    if not first_score:
        evaluate()
        assert accept() == 0
        before = SCORE.read_bytes()
    evaluate(unasked=case_id)

    assert accept(*reason) == 1

    assert "Evaluate again" in capsys.readouterr().err
    assert (SCORE.read_bytes() if SCORE.exists() else None) == before


# SCORE-B5, SCORE-AC5, AC 20
@pytest.mark.parametrize("reason", [[], ["--reason", "it is fine"]])
def test_a_failed_must_pass_case_cannot_be_accepted(
    reason: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    evaluate()
    assert accept() == 0
    before = SCORE.read_bytes()
    evaluate(failing={"safe": 1})

    assert accept(*reason) == 1

    assert "safe" in capsys.readouterr().err
    assert SCORE.read_bytes() == before


# SCORE-B7, SCORE-B8, SCORE-AC7, SCORE-AC8, AC 19
@pytest.mark.parametrize("no_reason", [[], ["--reason", "  "]])
def test_a_clear_drop_is_accepted_only_with_a_reason(
    no_reason: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    evaluate()
    assert accept() == 0
    commit()
    before = SCORE.read_bytes()
    evaluate(failing={"other": 3})

    assert accept(*no_reason) == 1

    message = capsys.readouterr().err
    assert "other" in message
    assert "a reason is needed" in message
    assert SCORE.read_bytes() == before

    assert accept("--reason", "shorter answers") == 0
    assert json.loads(SCORE.read_text(encoding="utf-8"))["reason"] == "shorter answers"


# SCORE-B7, AC 19
def test_the_drop_is_from_the_base_branch_and_not_from_the_file_here() -> None:
    evaluate()
    assert accept() == 0  # not committed: the base branch has no score
    evaluate(failing={"other": 3})

    assert accept() == 0


# SCORE-B20, SCORE-AC19
def test_a_base_branch_that_cannot_be_read_is_named(capsys: pytest.CaptureFixture[str]) -> None:
    evaluate()

    assert main(["eval-accept", "travel", "--base", "no-such-branch"]) == 2
    # The default base is `origin/main`, which this repository does not have.
    assert main(["eval-accept", "travel"]) == 2

    message = capsys.readouterr().err
    assert "no-such-branch" in message
    assert "origin/main" in message
    assert not SCORE.exists()


# SCORE-B20, SCORE-AC19
@pytest.mark.parametrize("content", ["not a score", '{"suite": "travel"}'])
def test_a_base_score_that_is_no_score_is_named(
    content: str, capsys: pytest.CaptureFixture[str]
) -> None:
    SCORE.parent.mkdir()
    SCORE.write_text(content, encoding="utf-8")
    commit()
    evaluate()

    assert accept("--reason", "it is fine") == 2

    assert str(SCORE) in capsys.readouterr().err
    assert SCORE.read_text(encoding="utf-8") == content
