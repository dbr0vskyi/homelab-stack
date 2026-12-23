"""The merge check of scores, `homespeaker eval-check` (evaluation-scores.spec.md).

All data is invented. Each test works in a git repository of its own, made in
`tmp_path`, with a prompt file of its own, so that a test can edit the prompt.
"""

import json
import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path

import pytest

from homespeaker import prompts
from homespeaker.agent_evaluation import measured, suite_report_path
from homespeaker.cli import main
from homespeaker.conversation import Exchange
from homespeaker.evaluation.interface import AgentResult
from homespeaker.evaluation.report import write_report
from homespeaker.evaluation.runner import run_cases
from homespeaker.evaluation.suites import find_suites
from homespeaker.settings import Settings
from homespeaker.spoken_lines import SPOKEN_LINES

CASE = "  - {{id: {id}, question: 'question {id}', expect: [{{contains: noon}}]{extra}}}\n"
PROMPT = "You help with made-up journeys.\n"


def write_suite(
    name: str, ids: Sequence[str], measures: str = "voice-agent", must_pass: str = ""
) -> None:
    cases = "".join(
        CASE.format(id=case_id, extra=", must_pass: true" if case_id == must_pass else "")
        for case_id in ids
    )
    text = f"suite: {name}\nprompts: [{measures}]\ncases:\n{cases}"
    Path(f"evals/{name}.yaml").write_text(text, encoding="utf-8")


def git(*arguments: str) -> None:
    identity = ["-c", "user.name=Test", "-c", "user.email=test@example.com"]
    subprocess.run(["git", *identity, "-c", "commit.gpgsign=false", *arguments], check=True)


def commit() -> None:
    git("add", "-A", "evals")
    git("commit", "-q", "--allow-empty", "-m", "made up")


@pytest.fixture(autouse=True)
def repository(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    # A hook that runs the tests sets these, and they would point git at the real repository.
    for variable in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        monkeypatch.delenv(variable, raising=False)
    (clean_env / "prompts").mkdir()
    (clean_env / "prompts" / "instructions.md").write_text(PROMPT, encoding="utf-8")
    monkeypatch.setattr(prompts, "ROOT", clean_env / "prompts")
    (clean_env / "evals").mkdir()
    write_suite("travel", ["safe", "other"], must_pass="safe")
    git("init", "-q", "-b", "main")
    commit()
    git("tag", "no-scores")  # a base on which no suite has a score
    return clean_env


def evaluate(name: str = "travel", failing: dict[str, int] | None = None) -> None:
    """Keep the report of a made-up evaluation: `failing` is how many runs of a case fail."""
    left = dict(failing or {})

    def answer(question: str, earlier: Sequence[Exchange]) -> AgentResult:
        case_id = question.rsplit(" ", 1)[1]
        said = "at noon"
        if left.get(case_id, 0) > 0:
            left[case_id] -= 1
            said = "at night"
        return AgentResult(answer=said, tool_calls=[], seconds=1.0, input_tokens=1, output_tokens=1)

    suite = find_suites(Path("evals"))[name]
    measure = measured(suite, Settings.model_construct())
    report = run_cases(
        suite.cases,
        answer,
        suite=name,
        prompts=measure.prompts,
        models=measure.models,
        tools=measure.tools,
    )
    path = suite_report_path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_report(report, path)


def score(
    name: str = "travel",
    failing: dict[str, int] | None = None,
    *,
    base: str = "main",
    reason: str | None = None,
) -> None:
    """Evaluate a suite and accept the report as its score."""
    evaluate(name, failing)
    extra = [] if reason is None else ["--reason", reason]
    assert main(["eval-accept", name, "--base", base, *extra]) == 0


def scored_main(*names: str) -> None:
    """Give each of these suites a score, and commit it on `main`."""
    for name in names:
        score(name)
    commit()


def edit_score(name: str, **changes: object) -> None:
    path = Path(f"evals/scores/{name}.json")
    content = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(content | changes), encoding="utf-8")


def files() -> dict[str, bytes]:
    """Every file of the working directory but git's own."""
    return {
        str(path): path.read_bytes()
        for path in Path().rglob("*")
        if path.is_file() and ".git" not in path.parts
    }


def check(capsys: pytest.CaptureFixture[str], base: str = "main") -> tuple[int, str]:
    """The exit code of the check and all that it printed. It must write nothing."""
    capsys.readouterr()
    before = files()
    code = main(["eval-check", "--base", base])
    assert files() == before
    printed = capsys.readouterr()
    return code, printed.out + printed.err


# SCORE-B9, SCORE-B10, SCORE-B21, SCORE-AC9, AC 12
def test_an_agreeing_repository_passes_without_a_key_or_a_setting(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    scored_main("travel")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    # No key is set, sockets are blocked, and no setting of this computer counts.
    Path(".env").write_text("SPEAKER_LLM_MODEL=another-model\n", encoding="utf-8")
    monkeypatch.setenv("SPEAKER_LLM_MAX_TOKENS", "nonsense")

    assert check(capsys)[0] == 0
    assert main(["eval-check"]) == 0  # against `origin/main`


# SCORE-B10, SCORE-AC9, AC 12
def test_the_scores_of_the_named_base_branch_are_compared(
    capsys: pytest.CaptureFixture[str],
) -> None:
    scored_main("travel")
    git("branch", "better")
    score(failing={"other": 3}, base="no-scores")
    commit()

    assert check(capsys, base="main")[0] == 0
    assert check(capsys, base="better")[0] == 1


def edit_prompt(monkeypatch: pytest.MonkeyPatch) -> None:
    Path("prompts/instructions.md").write_text("You help.\n", encoding="utf-8")


def edit_model_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Settings.model_fields["llm_model"], "default", "another-model")


def edit_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    def ask_smart_agent() -> str:
        """Another description of the tool."""
        return ""

    monkeypatch.setattr("homespeaker.agent_evaluation.ask_smart_agent", ask_smart_agent)


def edit_case(monkeypatch: pytest.MonkeyPatch) -> None:
    write_suite("travel", ["safe", "other"])  # `safe` is no longer must-pass


@pytest.mark.parametrize(
    ("edit", "changed"),
    [
        (edit_prompt, "voice-agent"),
        (edit_model_default, "models"),
        (edit_tool, "tool definitions"),
        (edit_case, "cases"),
    ],
)
# SCORE-B11, SCORE-AC10, AC 13
def test_a_stale_score_fails_naming_the_suite_and_the_command(
    edit: Callable[[pytest.MonkeyPatch], None],
    changed: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    scored_main("travel")
    edit(monkeypatch)

    code, printed = check(capsys)

    assert code == 1
    assert "suite travel" in printed
    assert changed in printed
    # Each command stands on its own: `eval` exits 1 when any case failed a run, and the
    # report of such an evaluation can still be accepted.
    commands = [line.strip() for line in printed.splitlines()]
    assert "uv run homespeaker eval travel" in commands
    assert "uv run homespeaker eval-accept travel" in commands


# SCORE-B11, SCORE-B21, SCORE-AC12, SCORE-AC20, AC 13, AC 21, AC 24
def test_a_changed_spoken_line_makes_only_the_suite_that_hears_it_stale(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    write_suite("spoken", ["heard"], measures="voice-agent, spoken-lines")
    scored_main("travel", "spoken")
    monkeypatch.setattr(
        "homespeaker.agent_evaluation.SPOKEN_LINES", (*SPOKEN_LINES, "Speak slowly.")
    )

    code, printed = check(capsys)

    assert code == 1
    assert "eval-accept spoken" in printed
    assert "eval-accept travel" not in printed


# SCORE-B11, SCORE-AC11, AC 21
def test_a_change_of_nothing_measured_passes_without_a_new_score(
    capsys: pytest.CaptureFixture[str],
) -> None:
    scored_main("travel")
    # The order of the cases, a comment and a file that is no suite measure nothing.
    write_suite("travel", ["other", "safe"], must_pass="safe")
    with Path("evals/travel.yaml").open("a", encoding="utf-8") as handle:
        handle.write("# a comment\n")
    Path("evals/notes.yaml").write_text("cases: []\n", encoding="utf-8")
    Path("README.md").write_text("made up\n", encoding="utf-8")

    assert check(capsys)[0] == 0


# SCORE-B12, SCORE-AC13, AC 14
def test_a_failed_must_pass_case_fails(capsys: pytest.CaptureFixture[str]) -> None:
    scored_main("travel")
    # `eval-accept` refuses such a score, so it is written by hand.
    edit_score(
        "travel",
        cases=[
            {"id": "safe", "must_pass": True, "runs": 6, "passed": 5},
            {"id": "other", "must_pass": False, "runs": 3, "passed": 3},
        ],
    )

    code, printed = check(capsys)

    assert code == 1
    assert "safe" in printed


# SCORE-B13, SCORE-B15, SCORE-AC14, AC 15
def test_a_clear_drop_of_a_case_fails(capsys: pytest.CaptureFixture[str]) -> None:
    scored_main("travel")
    score(failing={"other": 3}, base="no-scores")

    code, printed = check(capsys)

    assert code == 1
    assert "case other" in printed


# SCORE-B14, SCORE-B15, SCORE-AC14, AC 15
def test_a_clear_drop_of_a_suite_fails(capsys: pytest.CaptureFixture[str]) -> None:
    ids = [f"c{number}" for number in range(20)]
    write_suite("many", ids)
    scored_main("travel", "many")
    score("many", dict.fromkeys(ids[:6], 1), base="no-scores")

    code, printed = check(capsys)

    assert code == 1
    assert "suite many: the whole suite" in printed


# SCORE-B16, SCORE-AC8, AC 19
def test_a_clear_drop_with_a_reason_is_printed_and_passes(
    capsys: pytest.CaptureFixture[str],
) -> None:
    scored_main("travel")
    score(failing={"other": 3}, reason="shorter answers")

    code, printed = check(capsys)

    assert code == 0
    assert "case other" in printed
    assert "shorter answers" in printed


# SCORE-B17, SCORE-B21, SCORE-AC16, SCORE-AC20, AC 16
def test_a_drop_that_is_not_clear_is_printed_and_passes(
    capsys: pytest.CaptureFixture[str],
) -> None:
    scored_main("travel")
    score(failing={"other": 1})

    code, printed = check(capsys)

    assert code == 0
    assert "case other" in printed


# SCORE-B18, SCORE-AC17, AC 17
def test_cases_of_one_side_are_listed_and_are_no_drop(
    capsys: pytest.CaptureFixture[str],
) -> None:
    scored_main("travel")
    write_suite("travel", ["safe", "added"], must_pass="safe")
    score(failing={"added": 3})

    code, printed = check(capsys)

    assert code == 0
    assert "case other" in printed
    assert "case added" in printed


# SCORE-B19, SCORE-AC18
def test_a_suite_without_a_score_passes_only_while_the_base_has_none(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, printed = check(capsys)
    assert code == 0
    assert "suite travel" in printed

    scored_main("travel")
    Path("evals/scores/travel.json").unlink()

    code, printed = check(capsys)
    assert code == 1
    assert "suite travel" in printed


def remove_case_file() -> None:
    Path("evals/travel.yaml").unlink()


def remove_suite_key() -> None:
    path = Path("evals/travel.yaml")
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("suite: travel\nprompts: [voice-agent]\n", ""), encoding="utf-8")


def rename_suite() -> None:
    Path("evals/travel.yaml").unlink()
    write_suite("trips", ["safe", "other"], must_pass="safe")
    # The new name has no score on `main`, so this drop is accepted without a reason.
    score("trips", failing={"other": 3})


@pytest.mark.parametrize("remove", [remove_case_file, remove_suite_key, rename_suite])
# SCORE-B25, SCORE-AC23, SCORE-B18, SCORE-B19, SCORE-AC17, SCORE-AC18, AC 13, AC 15, AC 17
def test_a_scored_suite_that_is_gone_fails_until_the_removal_is_merged(
    remove: Callable[[], None], capsys: pytest.CaptureFixture[str]
) -> None:
    write_suite("kept", ["stays"])  # a suite is left, so the check has one to judge
    scored_main("travel")
    remove()

    code, printed = check(capsys)

    assert code == 1
    assert "suite travel" in printed
    assert "must-pass case safe" in printed
    assert "case other" in printed

    Path("evals/scores/travel.json").unlink()
    assert check(capsys)[0] == 1  # `main` still holds the score

    commit()  # the removal is merged over the failure
    assert check(capsys)[0] == 0


# SCORE-B25, SCORE-AC23
def test_a_score_file_that_no_suite_names_fails(capsys: pytest.CaptureFixture[str]) -> None:
    write_suite("kept", ["stays"])
    score("travel", base="no-scores")
    remove_case_file()

    code, printed = check(capsys, base="no-scores")

    assert code == 1
    assert "suite travel" in printed
    assert "must-pass case safe" in printed
    assert "case other" in printed


def stale_score_seen_from_a_subfolder(monkeypatch: pytest.MonkeyPatch) -> None:
    edit_prompt(monkeypatch)
    Path("src").mkdir()
    monkeypatch.chdir("src")


def no_case_file_names_a_suite(monkeypatch: pytest.MonkeyPatch) -> None:
    remove_suite_key()


@pytest.mark.parametrize("lose", [stale_score_seen_from_a_subfolder, no_case_file_names_a_suite])
# SCORE-B26, SCORE-AC24
def test_a_check_that_finds_no_suite_is_no_pass(
    lose: Callable[[pytest.MonkeyPatch], None],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    scored_main("travel")
    lose(monkeypatch)

    code, printed = check(capsys)

    assert code == 2
    assert "no suite" in printed
    assert "root of the repository" in printed


# AEV-B39, AEV-AC45
def test_a_suite_with_a_prompt_that_is_not_measured_is_refused(
    capsys: pytest.CaptureFixture[str],
) -> None:
    write_suite("typo", ["heard"], measures="voice-agent, spoken_lines")

    code, printed = check(capsys)

    assert code == 2
    assert "typo" in printed
    assert "spoken_lines" in printed


def lose_base() -> str:
    return "no-such-branch"


def break_score() -> str:
    Path("evals/scores/travel.json").write_text("not a score", encoding="utf-8")
    return "evals/scores/travel.json"


def break_base_score() -> str:
    path = Path("evals/scores/travel.json")
    good = path.read_bytes()
    path.write_text("not a score", encoding="utf-8")
    commit()
    path.write_bytes(good)
    return "main:evals/scores/travel.json"


def break_case_file() -> str:
    Path("evals/travel.yaml").write_text("suite: travel\ncases: 3\n", encoding="utf-8")
    return "evals/travel.yaml"


def break_prompt() -> str:
    Path("prompts/instructions.md").write_text("---\nnever closed\n", encoding="utf-8")
    return "voice-agent"


@pytest.mark.parametrize(
    "damage", [lose_base, break_score, break_base_score, break_case_file, break_prompt]
)
# SCORE-B20, SCORE-AC19
def test_what_cannot_be_read_is_named_and_is_no_pass(
    damage: Callable[[], str], capsys: pytest.CaptureFixture[str]
) -> None:
    scored_main("travel")
    named = damage()

    code, printed = check(capsys, base=named if damage is lose_base else "main")

    assert code == 2
    assert named in printed
