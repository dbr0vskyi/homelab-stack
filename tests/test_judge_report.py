"""Tests of `homespeaker judge` (docs/specs/model-judge.spec.md).

Every report here is invented. The model is a `FakeClaude` in the SDK's place, so
nothing is sent anywhere and each test reads what would have been sent.
"""

from __future__ import annotations

import json
import shutil
import stat
from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

# The SDK is built on `httpx2`, the successor of `httpx`.
import httpx2 as httpx
import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from homespeaker import prompts
from homespeaker.cli import main
from homespeaker.evaluation.report import (
    CaseResult,
    Failure,
    Report,
    ReportedExchange,
    ReportedToolCall,
    RunResult,
    Score,
)
from tests.test_agent import API_KEY, FakeClaude, Reply
from tests.test_judge import answered_200, data_of, said
from tests.test_tracing import PHOENIX_KEY, send_to

QUALITIES = ("helpful", "grounded", "tone")
BROKEN = httpx.Response(500, json={"type": "error"})


@pytest.fixture(autouse=True)
def key(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    return clean_env


def fake(monkeypatch: pytest.MonkeyPatch, *replies: Reply) -> FakeClaude:
    """Put a fake model where the command gets its client."""
    claude = FakeClaude(*replies)
    monkeypatch.setattr("homespeaker.agent.make_client", lambda settings: claude.client)
    return claude


def run(answer: str | None, scores: Sequence[Score] = ()) -> RunResult:
    return RunResult(
        passed=True, seconds=1.0, error=None, failures=[], answer=answer, scores=list(scores)
    )


def case(case_id: str, *runs: RunResult, judge: Sequence[str] = ()) -> CaseResult:
    return CaseResult(id=case_id, passed=True, share_passed=1.0, runs=list(runs), judge=list(judge))


def report(*cases: CaseResult, prompts: dict[str, str] | None = None) -> Report:
    return Report(
        share_passed=1.0,
        median_seconds=1.0,
        p95_seconds=1.0,
        cases=list(cases),
        prompts=prompts or {},
    )


def save(what: Report, name: str = "report.json") -> Path:
    path = Path(name)
    path.write_text(what.model_dump_json(indent=2), encoding="utf-8")
    return path


def two_answered() -> Path:
    """A report with two answered runs: six calls of the judge."""
    return save(report(case("a", run("One.")), case("b", run("Two."))))


def data(path: Path) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return loaded


def judge_scores(a_run: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        score
        for score in a_run.get("scores", [])
        if score["annotator_kind"] == "LLM" and score["name"] in QUALITIES
    ]


def without_judge(content: dict[str, Any]) -> dict[str, Any]:
    """The report without the judge's scores, to compare all else."""
    copy: dict[str, Any] = json.loads(json.dumps(content))
    for a_case in copy["cases"]:
        for a_run in a_case["runs"]:
            added = judge_scores(a_run)
            kept = [score for score in a_run.pop("scores", []) if score not in added]
            if kept:
                a_run["scores"] = kept
    return copy


def labels(content: dict[str, Any]) -> list[list[tuple[str, str]]]:
    """For each run, the name and label of each score of the judge."""
    return [
        [(score["name"], score["label"]) for score in judge_scores(a_run)]
        for a_case in content["cases"]
        for a_run in a_case["runs"]
    ]


def older_report() -> Path:
    """A report as it was written before runs kept what they were given and did."""
    a_run: dict[str, object] = {
        "passed": True,
        "seconds": 1.0,
        "error": None,
        "failures": [],
        "answer": "Nine.",
    }
    content = {
        "share_passed": 1.0,
        "median_seconds": 1.0,
        "p95_seconds": 1.0,
        "cases": [{"id": "old", "passed": True, "share_passed": 1.0, "runs": [a_run]}],
    }
    path = Path("older.json")
    path.write_text(json.dumps(content), encoding="utf-8")
    return path


OTHERS = (
    Score(name="contains noon", annotator_kind="CODE", score=1.0),
    Score(name="tone", annotator_kind="HUMAN", score=0.0, label="curt"),
    Score(name="accuracy", annotator_kind="LLM", score=0.5),
)


# JUDGE-AC19 (JUDGE-B26, JUDGE-B27), JUDGE-AC20 (JUDGE-B28), JUDGE-AC21 (JUDGE-B29),
# JUDGE-AC22 (JUDGE-B30), PRM-AC19
def test_every_answered_run_is_scored_and_nothing_else_changes(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = save(
        report(
            case("one", run("36"), run(""), run(None), run("  \n")),
            case("two", run("At noon.", OTHERS)),
        )
    )
    before = data(path)
    scored = [(name, "pass") for name in QUALITIES]
    fake(monkeypatch, *(said() for _ in range(6)))

    assert main(["judge", str(path)]) == 0

    after = data(path)
    assert labels(after) == [scored, [], [], [], scored]
    assert without_judge(after) == without_judge(before)
    versions = {
        score["name"]: score["metadata"]["prompt_version"]
        for score in judge_scores(after["cases"][1]["runs"][0])
    }
    for score in judge_scores(after["cases"][0]["runs"][0]):
        assert score["metadata"] == {
            "model": "claude-opus-5-6",
            "prompt_version": versions[score["name"]],
        }
    capsys.readouterr()
    assert main(["prompts"]) == 0
    listed = capsys.readouterr().out
    for name, version in versions.items():
        facts = prompts.load(f"judge-{name}").metadata
        assert (
            f"judge-{name}\n"
            f"  version: {version}\n"
            f"  purpose: {facts.purpose}\n"
            f"  used_by: {facts.used_by}\n"
            "  model: claude-opus-5-6\n"
        ) in listed

    fake(monkeypatch, *(said("fail") for _ in range(6)))
    assert main(["judge", str(path)]) == 0

    again = data(path)
    failed = [(name, "fail") for name in QUALITIES]
    assert labels(again) == [failed, [], [], [], failed]
    assert without_judge(again) == without_judge(before)


# JUDGE-AC21 (JUDGE-B29)
def test_an_older_report_gains_no_field(monkeypatch: pytest.MonkeyPatch) -> None:
    path = older_report()
    before = data(path)
    fake(monkeypatch, said(), said(), said())

    assert main(["judge", str(path)]) == 0

    assert without_judge(data(path)) == before


# JUDGE-AC3 (JUDGE-B3), JUDGE-AC4 (JUDGE-B4), JUDGE-AC5 (JUDGE-B5), JUDGE-AC6 (JUDGE-B6),
# JUDGE-AC23 (JUDGE-B31): no verdict of code or a person reaches the judge.
def test_a_call_holds_the_run_and_no_verdict_on_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SPEAKER_JUDGE_MODEL", "claude-judge-under-test")
    a_run = RunResult(
        passed=False,
        seconds=1.0,
        error=None,
        failures=[Failure(expected="MARK-expected", seen="MARK-seen")],
        question="When is the made-up ferry?",
        earlier=[ReportedExchange(question="Is there one?", answer="Yes.")],
        asked_at=datetime(2026, 1, 2, 8, 30),
        answer="At nine.",
        tool_calls=[ReportedToolCall(name="timetable", arguments={}, result="09:00")],
        scores=[
            Score(name="MARK-code", annotator_kind="CODE", score=0.0, explanation="MARK-why"),
            Score(name="tone", annotator_kind="HUMAN", score=0.0, label="MARK-person"),
            Score(name="accuracy", annotator_kind="LLM", score=0.0, label="MARK-model"),
        ],
    )
    spoken_case = case("a", a_run, judge=["It gives the time."])
    path = save(report(spoken_case, prompts={"voice-agent": "x"}))
    claude = fake(monkeypatch, said(), said(), said())

    assert main(["judge", str(path)]) == 0

    assert [request["model"] for request in claude.requests] == ["claude-judge-under-test"] * 3
    assert "MARK" not in json.dumps(claude.requests)
    common = {
        "question": "When is the made-up ferry?",
        "earlier": [{"question": "Is there one?", "answer": "Yes."}],
        "asked_at": "2026-01-02T08:30:00",
        "spoken": True,
        "answer": "At nine.",
    }
    helpful, grounded, tone = (data_of(request) for request in claude.requests)
    assert helpful == common | {"notes": ["It gives the time."]}
    assert grounded == common | {
        "tool_calls": [
            {"name": "timetable", "arguments": {}, "result": "09:00", "result_known": True}
        ]
    }
    assert tone == common


# JUDGE-AC4 (JUDGE-B4), JUDGE-AC23 (JUDGE-B31)
@pytest.mark.parametrize("older", [True, False])
def test_what_a_report_does_not_say_is_given_as_not_known(
    monkeypatch: pytest.MonkeyPatch, older: bool
) -> None:
    # A run made here has `earlier` and `tool_calls` set, as empty lists.
    newer = run("Nine.").model_copy(update={"earlier": [], "tool_calls": []})
    path = older_report() if older else save(report(case("new", newer)))
    claude = fake(monkeypatch, said(), said(), said())

    assert main(["judge", str(path)]) == 0

    grounded = data_of(claude.requests[1])
    none: list[object] | None = None if older else []
    assert (grounded["earlier"], grounded["tool_calls"]) == (none, none)
    assert (grounded["spoken"], grounded["asked_at"]) == (None, None)


# JUDGE-AC30 (JUDGE-B38), AC 8
def test_the_spoken_part_is_judged_in_place_of_the_longer_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    a_run = run("MARK-longer: the made-up ferry leaves at nine, from the north pier.")
    a_run.spoken = "The ferry leaves at nine."
    path = save(report(case("a", a_run), prompts={"researcher": "x"}))
    claude = fake(monkeypatch, said(), said(), said())

    assert main(["judge", str(path)]) == 0

    sent = [data_of(request) for request in claude.requests]
    assert [(one["answer"], one["spoken"]) for one in sent] == [
        ("The ferry leaves at nine.", True)
    ] * 3
    assert "MARK" not in json.dumps(claude.requests)


# JUDGE-AC31 (JUDGE-B39), AC 8
@pytest.mark.parametrize("prompt", ["chat-agent", "background-task"])
def test_an_answer_of_the_chat_is_judged_as_written(
    monkeypatch: pytest.MonkeyPatch, prompt: str
) -> None:
    blank = run("Two.")
    blank.spoken = "  \n"  # white space alone is no spoken part
    path = save(report(case("a", run("One."), blank), prompts={prompt: "x"}))
    claude = fake(monkeypatch, *(said() for _ in range(6)))

    assert main(["judge", str(path)]) == 0

    sent = [data_of(request) for request in claude.requests]
    assert [(one["answer"], one["spoken"]) for one in sent] == (
        [("One.", False)] * 3 + [("Two.", False)] * 3
    )


# JUDGE-AC32 (JUDGE-B40), AC 8
@pytest.mark.parametrize("named", [{"researcher": "x"}, {}])
def test_of_any_other_answer_it_is_not_known_whether_it_is_spoken(
    monkeypatch: pytest.MonkeyPatch, named: dict[str, str]
) -> None:
    path = save(report(case("a", run("One.")), prompts=named))
    claude = fake(monkeypatch, said(), said(), said())

    assert main(["judge", str(path)]) == 0

    sent = [data_of(request) for request in claude.requests]
    assert [(one["answer"], one["spoken"]) for one in sent] == [("One.", None)] * 3


# JUDGE-AC33 (JUDGE-B41), AC 9
@pytest.mark.parametrize("mode", [0o644, 0o600])
def test_a_judged_report_keeps_its_file_mode(monkeypatch: pytest.MonkeyPatch, mode: int) -> None:
    path = two_answered()
    path.chmod(mode)
    fake(monkeypatch, *(said() for _ in range(6)))

    assert main(["judge", str(path)]) == 0

    assert stat.S_IMODE(path.stat().st_mode) == mode


# JUDGE-AC24 (JUDGE-B32)
@pytest.mark.parametrize("breaks", ["write_text", "chmod", "replace"])
def test_a_write_that_fails_leaves_the_report_as_it_was(
    monkeypatch: pytest.MonkeyPatch, breaks: str
) -> None:
    path = two_answered()
    before = path.read_bytes()
    fake(monkeypatch, *(said() for _ in range(6)))
    write = Path.write_text

    def full_disk(target: Path, what: str | int | Path, encoding: str = "utf-8") -> None:
        # `write_text` is given the text, `chmod` the mode and `replace` the path that
        # the file is to take.
        if isinstance(what, str):
            write(target, what[: len(what) // 2], encoding=encoding)
        raise OSError("No space left on device")

    with monkeypatch.context() as patched:
        patched.setattr(Path, breaks, full_disk)
        assert main(["judge", str(path)]) == 1

    assert path.read_bytes() == before
    assert list(Path().glob("report*")) == [path]


# JUDGE-AC24 (JUDGE-B32)
def test_a_stopped_command_leaves_the_report_as_it_was(monkeypatch: pytest.MonkeyPatch) -> None:
    path = two_answered()
    before = path.read_bytes()
    claude = fake(monkeypatch, *(said() for _ in range(6)))

    def stop() -> None:
        if len(claude.requests) == 2:
            raise KeyboardInterrupt

    claude.on_call = stop
    with pytest.raises(KeyboardInterrupt):
        main(["judge", str(path)])

    assert path.read_bytes() == before
    assert list(Path().glob("report*")) == [path]


# JUDGE-AC17 (JUDGE-B22, JUDGE-B23)
@pytest.mark.parametrize(
    ("model", "cost"),
    [
        # 6 calls of 10 input and 5 output tokens at 4 and 20 dollars a million.
        ("claude-opus-5-6", "Cost: $0.0008"),
        ("claude-unpriced", "Cost: not known (no price is held for claude-unpriced)"),
    ],
)
def test_calls_are_announced_first_and_their_cost_told_last(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    model: str,
    cost: str,
) -> None:
    monkeypatch.setenv("SPEAKER_JUDGE_MODEL", model)
    path = two_answered()
    claude = fake(monkeypatch, *(said() for _ in range(6)))
    printed: list[str] = []
    claude.on_call = lambda: printed.append(capsys.readouterr().out)

    assert main(["judge", str(path)]) == 0

    assert printed[0] == f"Judge model: {model}. Calls to make: 6.\n"
    assert "".join(printed[1:]) == ""
    assert capsys.readouterr().out == f"{cost}\n"


# JUDGE-AC18 (JUDGE-B24, JUDGE-B25)
def test_judging_sends_no_trace_and_writes_no_journal(
    monkeypatch: pytest.MonkeyPatch, clean_env: Path
) -> None:
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    exporter = InMemorySpanExporter()
    send_to(monkeypatch, exporter)
    path = two_answered()
    fake(monkeypatch, *(said() for _ in range(6)))
    files = sorted(clean_env.rglob("*"))

    assert main(["judge", str(path)]) == 0

    assert exporter.get_finished_spans() == ()
    # The journal is a file below the data folder: no file was made anywhere.
    assert sorted(clean_env.rglob("*")) == files


# JUDGE-AC25 (JUDGE-B33)
def test_failed_calls_are_counted_and_fail_the_command(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = two_answered()
    # An error of the API, and a success that holds a proxy's page and no message.
    page = answered_200("<html>Sign in</html>", "text/html")
    fake(monkeypatch, BROKEN, said(), said(), page, said(), said())

    assert main(["judge", str(path)]) == 1

    assert "2 of 6 calls failed." in capsys.readouterr().out
    # The first call of each run failed; the others were made and gave their verdicts.
    of_a_run = [("helpful", "error"), ("grounded", "pass"), ("tone", "pass")]
    assert labels(data(path)) == [of_a_run, of_a_run]


def no_key(monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    return str(two_answered())


def no_file(monkeypatch: pytest.MonkeyPatch) -> str:
    return "missing.json"


def not_a_report(monkeypatch: pytest.MonkeyPatch) -> str:
    Path("other.json").write_text('{"note": "MARK-content"}', encoding="utf-8")
    return "other.json"


def no_prompt(monkeypatch: pytest.MonkeyPatch) -> str:
    """A copy of the package's prompts that lacks one of the judge's (PRM-B9)."""
    copy = Path("package")
    shutil.copytree(prompts.ROOT, copy, ignore=shutil.ignore_patterns("*.py", "__pycache__"))
    monkeypatch.setattr(prompts, "ROOT", copy.resolve())
    (copy / prompts.FILES["judge-tone"]).unlink()
    return str(two_answered())


# JUDGE-B33, JUDGE-B22
@pytest.mark.parametrize("bad", [no_key, no_file, not_a_report, no_prompt])
def test_bad_input_ends_the_command_before_any_call(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    bad: Callable[[pytest.MonkeyPatch], str],
) -> None:
    claude = fake(monkeypatch)

    assert main(["judge", bad(monkeypatch)]) == 2

    printed = capsys.readouterr()
    assert printed.err
    assert "MARK-content" not in printed.out + printed.err
    assert claude.requests == []
