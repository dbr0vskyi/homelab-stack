"""Tests for sending evaluations to Phoenix (evaluation-in-phoenix.spec.md).

The tests of the sender replace `socket.create_connection`, so they count the
connections it opens and read what it would send. The tests of the sending use a
fake Phoenix. All data is made up.
"""

from __future__ import annotations

import copy
import http.client
import json
import re
import shlex
import shutil
import socket
import subprocess
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from homespeaker import agent, cli, evaluation_in_phoenix, phoenix_http, tracing
from homespeaker.agent_evaluation import suite_report_path
from homespeaker.conversation import Exchange
from homespeaker.evaluation import report as report_module
from homespeaker.evaluation.cases import CaseFile
from homespeaker.evaluation.interface import AgentResult, AnswerFunction
from homespeaker.evaluation.report import Price, Report, Score, write_report
from homespeaker.evaluation.runner import run_cases
from homespeaker.evaluation.scores import score_path
from homespeaker.evaluation.suites import find_suites
from homespeaker.settings import Settings
from tests.conftest import REPO_ROOT
from tests.fake_phoenix import REFUSAL_BODY, Experiment, FakePhoenix
from tests.test_agent import API_KEY, FakeClaude, words
from tests.test_tracing import FakeSocket

KEY = "phoenix-fake-key-0123456789"  # gitleaks:allow
HOST = "http://phoenix.example:6006"
REPLY_BODY = b"body-of-the-answer"


def _reply(status: int, headers: str = "", body: bytes = b"") -> bytes:
    head = (
        f"HTTP/1.1 {status} Reason\r\n{headers}"
        f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n"
    )
    return head.encode() + body


def _request() -> urllib.request.Request:
    return urllib.request.Request(  # noqa: S310
        f"{HOST}/v1/datasets",
        data=b"{}",
        headers={"Authorization": f"Bearer {KEY}"},
        method="POST",
    )


def _connect_with(
    monkeypatch: pytest.MonkeyPatch, outcome: bytes | OSError
) -> list[tuple[tuple[str, int], FakeSocket]]:
    """Answer every connection with `outcome`; give back the connections opened."""
    opened: list[tuple[tuple[str, int], FakeSocket]] = []

    def connect(address: tuple[str, int], *_args: object, **_kwargs: object) -> FakeSocket:
        # A connection that fails is listed too: where it went to still counts.
        opened.append((address, FakeSocket(outcome if isinstance(outcome, bytes) else b"")))
        if isinstance(outcome, OSError):
            raise outcome
        return opened[-1][1]

    monkeypatch.setattr(socket, "create_connection", connect)
    # A proxy that must not be used (AGT-B49).
    monkeypatch.setenv("HTTP_PROXY", "http://proxy.example:3128")
    monkeypatch.setenv("http_proxy", "http://proxy.example:3128")
    monkeypatch.delenv("NO_PROXY", raising=False)
    monkeypatch.delenv("no_proxy", raising=False)
    return opened


def test_the_sender_gives_back_the_body_of_the_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    # AGT-AC48
    opened = _connect_with(monkeypatch, _reply(200, body=REPLY_BODY))

    assert phoenix_http.send_once(_request(), timeout=30) == REPLY_BODY

    [(address, connection)] = opened
    assert address == ("phoenix.example", 6006)
    assert connection.sent.startswith(b"POST /v1/datasets HTTP/1.1\r\n")


@pytest.mark.parametrize(
    "location",
    ["http://elsewhere.example/v1/datasets", f"{HOST}/other"],
    ids=["other host", "same host"],
)
@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
def test_the_sender_follows_no_redirect_and_uses_no_proxy(
    monkeypatch: pytest.MonkeyPatch, status: int, location: str
) -> None:
    # AGT-AC48
    reply = _reply(status, f"Location: {location}\r\n", REPLY_BODY)
    opened = _connect_with(monkeypatch, reply)

    with pytest.raises(urllib.error.HTTPError) as raised:
        phoenix_http.send_once(_request(), timeout=30)

    [(address, connection)] = opened
    assert address == ("phoenix.example", 6006)
    assert connection.sent.count(b"POST ") == 1
    assert phoenix_http.failure_reason(raised.value) == (
        f"Phoenix answered with a redirect (HTTP {status}), which is not followed"
    )


@pytest.mark.parametrize(
    ("outcome", "reason"),
    [
        (_reply(401, body=REPLY_BODY), "Phoenix refused the key (HTTP 401)"),
        (_reply(507, body=REPLY_BODY), "Phoenix's storage is full (HTTP 507)"),
        (ConnectionRefusedError(KEY), "Phoenix could not be reached"),
        (TimeoutError(KEY), "no answer from Phoenix in time"),
    ],
    ids=["401", "507", "unreachable", "time-out"],
)
def test_a_failed_sending_is_worded_without_the_key_or_the_answer(
    monkeypatch: pytest.MonkeyPatch, outcome: bytes | OSError, reason: str
) -> None:
    # AGT-AC48
    opened = _connect_with(monkeypatch, outcome)

    with pytest.raises(urllib.error.URLError) as raised:
        phoenix_http.send_once(_request(), timeout=30)

    assert [address for address, _ in opened] == [("phoenix.example", 6006)]
    assert phoenix_http.failure_reason(raised.value) == reason


# Sending a report: the suite, its report and the fake Phoenix.

SUITE = "kettle"
# The checks that every answer of a suite gets beside its case's expectations.
EVERY_ANSWER = ("no_markdown", "finished")

CASES: list[dict[str, object]] = [
    {"id": "kettle-on", "question": "Is the kettle on?", "expect": [{"contains": "yes"}]},
    {
        "id": "kettle-again",
        "question": "And now?",
        "earlier": [
            {"question": "Is the kettle on?", "answer": "No."},
            {"question": "Switch it on.", "answer": "Done."},
        ],
        "expect": [{"tool_call": "kettle", "args": {"on": True}}, {"max_words": 5}],
    },
    {"id": "kettle-off", "question": "Is it off?", "expect": [{"no_tool_call": True}]},
]


def _suite(cases: Sequence[dict[str, object]] = CASES) -> CaseFile:
    return CaseFile.model_validate({"suite": SUITE, "cases": list(cases)})


def _answer(_question: str, _earlier: Sequence[Exchange]) -> AgentResult:
    return AgentResult(answer="yes", tool_calls=[], seconds=1.5)


def _report(suite: CaseFile) -> Report:
    return run_cases(suite.cases, _answer, suite=suite.suite)


def _saved(folder: Path, report: Report) -> Path:
    path = folder / "report.json"
    write_report(report, path)
    return path


def _git(*arguments: str) -> None:
    identity = ["-c", "user.name=Test", "-c", "user.email=test@example.com"]
    subprocess.run(["git", *identity, "-c", "commit.gpgsign=false", *arguments], check=True)


@pytest.fixture
def git_repository(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Make the working directory a git repository of the test's own."""
    # A hook that runs the tests sets these, and they would point git at the real repository.
    for variable in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        monkeypatch.delenv(variable, raising=False)
    # git looks no higher than this folder, wherever the temporary folder is.
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(clean_env.parent))
    _git("init", "-q", "-b", "main")
    return clean_env


@pytest.fixture
def settings(git_repository: Path, monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.setenv("PHOENIX_URL", f"{HOST}/")
    monkeypatch.setenv("PHOENIX_API_KEY", KEY)
    return Settings()


@pytest.fixture
def phoenix(monkeypatch: pytest.MonkeyPatch) -> FakePhoenix:
    return FakePhoenix(monkeypatch)


def _tracked_file() -> Path:
    """A case file of the suite that git tracks; `send_report` reads no more of it than that."""
    return _case_file(Path("evals/kettle.yaml"), SUITE)


def _send(folder: Path, suite: CaseFile, settings: Settings) -> None:
    path = _saved(folder, _report(suite))
    evaluation_in_phoenix.send_report(SUITE, suite, _tracked_file(), path, settings)


def _command(path: Path, cases: Sequence[dict[str, object]] = CASES) -> int:
    """Send the report at `path` as the owner does, with the suite's file in `evals/`."""
    # A case that does not say runs once, as in `_suite`; in a suite's file it would run 3 times.
    _case_file(Path("evals/kettle.yaml"), SUITE, [{"runs": 1, **case} for case in cases])
    return cli.main(["eval-send", SUITE, "--report", str(path)])


def _send_report(
    folder: Path, report: Report, name: str = "r", cases: Sequence[dict[str, object]] = CASES
) -> None:
    """Save the report and send it with `eval-send`, which has to succeed."""
    path = folder / f"{name}.json"
    write_report(report, path)
    assert _command(path, cases) == cli.EXIT_OK


def test_the_first_sending_makes_a_dataset_with_an_example_for_each_case(
    tmp_path: Path, settings: Settings, phoenix: FakePhoenix
) -> None:
    # PHX-AC3, AC 3
    suite = _suite()
    price = Price(input=1_000_000, output=0)

    def costly(_question: str, _earlier: Sequence[Exchange]) -> AgentResult:
        return AgentResult("yes", [], 1.0, input_tokens=1, output_tokens=0)

    # The limit is reached before the last case runs.
    report = run_cases(suite.cases, costly, suite=SUITE, price=price, limit_dollars=2)
    assert report.cases[-1].runs == []

    _send_report(tmp_path, report)

    assert list(phoenix.datasets) == [SUITE]
    examples = phoenix.datasets[SUITE].examples
    assert list(examples) == ["kettle-on", "kettle-again", "kettle-off"]
    assert examples["kettle-again"] == {
        "input": {
            "question": "And now?",
            "earlier": [
                {"question": "Is the kettle on?", "answer": "No."},
                {"question": "Switch it on.", "answer": "Done."},
            ],
        },
        "output": {"expect": [{"tool_call": "kettle", "args": {"on": True}}, {"max_words": 5}]},
        "metadata": {"case_id": "kettle-again"},
    }
    assert examples["kettle-off"]["input"] == {"question": "Is it off?", "earlier": []}


def test_a_later_report_of_unchanged_cases_adds_nothing_to_the_dataset(
    tmp_path: Path, settings: Settings, phoenix: FakePhoenix
) -> None:
    # PHX-AC4, AC 4
    _send_report(tmp_path, _report(_suite()))
    dataset = phoenix.datasets[SUITE]
    node_ids = dict(dataset.node_ids)

    _send_report(tmp_path, _report(_suite()))

    assert list(phoenix.datasets) == [SUITE]
    assert len(dataset.versions) == 1
    assert dataset.node_ids == node_ids


def test_the_dataset_follows_the_case_file(
    tmp_path: Path, settings: Settings, phoenix: FakePhoenix
) -> None:
    # PHX-AC5, PHX-AC6, AC 5
    _send_report(tmp_path, _report(_suite()))
    [earlier] = phoenix.experiments
    held = copy.deepcopy(earlier)
    node_id = phoenix.datasets[SUITE].node_ids["kettle-on"]
    changed = {**CASES[0], "question": "Is the kettle still on?"}
    added: dict[str, object] = {
        "id": "kettle-full",
        "question": "Is it full?",
        "expect": [{"contains": "no"}],
    }

    cases = [changed, CASES[1], added]
    _send_report(tmp_path, _report(_suite(cases)), cases=cases)

    dataset = phoenix.datasets[SUITE]
    assert list(dataset.examples) == ["kettle-on", "kettle-again", "kettle-full"]
    assert dataset.examples["kettle-on"]["input"]["question"] == "Is the kettle still on?"
    assert dataset.node_ids["kettle-on"] == node_id
    assert len(phoenix.experiments) == 2
    assert phoenix.experiments[0] == held


def _other_case_id(report: Report) -> Report:
    first = report.cases[0].model_copy(update={"id": "kettle-unknown"})
    return report.model_copy(update={"cases": [first, *report.cases[1:]]})


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"suite": "toaster"}, f"not of the suite {SUITE}"),
        ({"suite": None}, f"not of the suite {SUITE}"),
        ({"cases_fingerprint": None}, "no fingerprint of its cases"),
        ({"cases_fingerprint": "0" * 64}, "differ from the suite's case file"),
        (None, "differ from the suite's case file"),
    ],
    ids=["other suite", "no suite", "no fingerprint", "other fingerprint", "unknown case"],
)
def test_a_report_that_is_not_of_the_suites_cases_is_not_sent(
    tmp_path: Path,
    settings: Settings,
    phoenix: FakePhoenix,
    changes: dict[str, str | None] | None,
    reason: str,
) -> None:
    # PHX-AC17
    suite = _suite()
    report = _report(suite)
    report = _other_case_id(report) if changes is None else report.model_copy(update=changes)
    path = _saved(tmp_path, report)

    with pytest.raises(evaluation_in_phoenix.NotSentError) as raised:
        evaluation_in_phoenix.send_report(SUITE, suite, _tracked_file(), path, settings)

    assert reason in str(raised.value)
    assert "\n" not in str(raised.value)
    assert phoenix.requests == []


@pytest.mark.parametrize(
    ("content", "said"),
    [(None, f"uv run homespeaker eval {SUITE}"), ('{"share_passed": "PRIVATE-TEXT"}', "report")],
    ids=["no file", "not a report"],
)
def test_without_a_readable_report_nothing_is_sent(
    tmp_path: Path, settings: Settings, phoenix: FakePhoenix, content: str | None, said: str
) -> None:
    path = tmp_path / "report.json"
    if content is not None:
        path.write_text(content, encoding="utf-8")

    with pytest.raises(evaluation_in_phoenix.NotSentError) as raised:
        evaluation_in_phoenix.send_report(SUITE, _suite(), _tracked_file(), path, settings)

    assert said in str(raised.value)
    assert "PRIVATE-TEXT" not in str(raised.value)
    assert "\n" not in str(raised.value)
    assert phoenix.requests == []


def test_without_a_key_nothing_is_sent(
    tmp_path: Path, settings: Settings, phoenix: FakePhoenix, monkeypatch: pytest.MonkeyPatch
) -> None:
    # PHX-AC18
    monkeypatch.delenv("PHOENIX_API_KEY")

    with pytest.raises(evaluation_in_phoenix.NotSentError, match="PHOENIX_API_KEY"):
        _send(tmp_path, _suite(), Settings())

    assert phoenix.requests == []


@pytest.mark.parametrize(
    ("fault", "reason"),
    [
        (401, "Phoenix refused the key (HTTP 401)"),
        (507, "Phoenix's storage is full (HTTP 507)"),
        (302, "Phoenix answered with a redirect (HTTP 302), which is not followed"),
        (TimeoutError(KEY), "no answer from Phoenix in time"),
        (urllib.error.URLError(KEY), "Phoenix could not be reached"),
        (OSError(KEY), "Phoenix gave no answer"),
        (http.client.RemoteDisconnected(KEY), "Phoenix gave no answer"),
        (http.client.IncompleteRead(KEY.encode()), "Phoenix gave no answer"),
        (b'{"data": "' + KEY.encode() + b'"}', "Phoenix's answer could not be read"),
        (KEY.encode(), "Phoenix's answer could not be read"),
    ],
    ids=[
        "key refused",
        "full",
        "redirect",
        "time-out",
        "unreachable",
        "bare OSError",
        "closed",
        "cut off",
        "does not fit",
        "not JSON",
    ],
)
@pytest.mark.parametrize("after", [0, 1], ids=["first request", "second request"])
def test_a_failed_request_ends_the_sending_with_one_reason(
    tmp_path: Path,
    settings: Settings,
    phoenix: FakePhoenix,
    fault: int | Exception | bytes,
    reason: str,
    after: int,
) -> None:
    # PHX-AC19
    phoenix.fail(fault, after=after)

    with pytest.raises(evaluation_in_phoenix.PhoenixError) as raised:
        _send(tmp_path, _suite(), settings)

    message = str(raised.value)
    assert message == reason
    assert KEY not in message
    assert REFUSAL_BODY not in message
    # The error that caused it can hold the key, so it is not shown with this one.
    assert raised.value.__suppress_context__
    assert len(phoenix.requests) == after + 1


def test_a_dataset_that_lacks_a_case_of_the_suite_ends_the_sending(
    tmp_path: Path, settings: Settings, phoenix: FakePhoenix
) -> None:
    phoenix.fail(b'{"data": {"examples": []}}', after=1)

    with pytest.raises(evaluation_in_phoenix.PhoenixError) as raised:
        _send(tmp_path, _suite(), settings)

    assert "\n" not in str(raised.value)
    assert len(phoenix.requests) == 2


def test_every_request_is_masked_authorized_and_limited_in_time(
    tmp_path: Path, settings: Settings, phoenix: FakePhoenix
) -> None:
    # CFG-AC5
    case: dict[str, object] = {
        "id": "kettle-key",
        "question": f"Is {KEY} the key?",
        "expect": [{"tool_call": "kettle", "args": {KEY: [f"with {KEY}"]}}],
    }

    _send(tmp_path, _suite([case]), settings)

    example = phoenix.datasets[SUITE].examples["kettle-key"]
    assert example["input"]["question"] == "Is ********** the key?"
    assert example["output"]["expect"][0]["args"] == {"**********": ["with **********"]}
    assert KEY not in str([sent.body for sent in phoenix.requests])
    assert phoenix.requests
    for sent in phoenix.requests:
        assert sent.url.startswith(f"{HOST}/v1/")
        assert sent.authorization == f"Bearer {KEY}"
        assert sent.timeout == 30.0


# The experiment of a report: its name, metadata, runs and evaluations.


def _with_scores(report: Report, *scores: Score, case: int = 0) -> Report:
    """A copy of the report with `scores` added to the first run of one case."""
    later = report.model_copy(deep=True)
    later.cases[case].runs[0].scores.extend(scores)
    return later


def _judged(name: str, score: float | None = 1.0, kind: str = "LLM") -> Score:
    return Score.model_validate({"name": name, "annotator_kind": kind, "score": score})


def _run_of(
    phoenix: FakePhoenix, experiment: Experiment, case_id: str, number: int = 1
) -> dict[str, Any]:
    return experiment.runs[(phoenix.datasets[SUITE].node_ids[case_id], number)]


def _evaluations(experiment: Experiment, run: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        name: each for (run_id, name), each in experiment.evaluations.items() if run_id == run["id"]
    }


def _held(phoenix: FakePhoenix) -> object:
    """Everything the fake keeps, to compare before and after."""
    return copy.deepcopy((phoenix.datasets, phoenix.experiments))


def _other_answer(_question: str, _earlier: Sequence[Exchange]) -> AgentResult:
    return AgentResult(answer="no", tool_calls=[], seconds=1.5)


def _other_time(_question: str, _earlier: Sequence[Exchange]) -> AgentResult:
    return AgentResult(answer="yes", tool_calls=[], seconds=2.5)


@pytest.mark.parametrize("other", [_other_answer, _other_time], ids=["answer", "time"])
def test_two_different_reports_are_two_experiments(
    tmp_path: Path, settings: Settings, phoenix: FakePhoenix, other: AnswerFunction
) -> None:
    # PHX-AC7
    prompts = {"voice-agent": "a" * 64}
    models = {"agent_model": "model-a"}
    for answer in (_answer, other):
        report = run_cases(_suite().cases, answer, suite=SUITE, prompts=prompts, models=models)
        _send_report(tmp_path, report)

    assert len(phoenix.experiments) == 2
    assert [len(experiment.runs) for experiment in phoenix.experiments] == [3, 3]


def test_a_report_with_added_scores_reaches_its_experiment(
    tmp_path: Path, settings: Settings, phoenix: FakePhoenix
) -> None:
    # PHX-AC14, AC 9
    for answer in (_other_answer, _other_time):
        _send_report(tmp_path, run_cases(_suite().cases, answer, suite=SUITE))

    def breaks_once(question: str, earlier: Sequence[Exchange]) -> AgentResult:
        if question == "Is the kettle on?":
            msg = "the kettle broke"
            raise RuntimeError(msg)
        return _answer(question, earlier)

    report = run_cases(_suite().cases, breaks_once, suite=SUITE)
    # A run that raised has no score, so its first one is added later.
    assert report.cases[0].runs[0].scores == []
    _send_report(tmp_path, report)
    assert len(phoenix.experiments) == 3
    experiment = phoenix.experiments[-1]  # on the second page of the list

    _send_report(tmp_path, report, "copy")
    judged = _with_scores(report, _judged("helpful"), _judged("liked", kind="HUMAN"))
    _send_report(tmp_path, judged)

    assert len(phoenix.experiments) == 3
    assert len(phoenix.datasets[SUITE].versions) == 1
    assert len(experiment.runs) == 3
    run = _run_of(phoenix, experiment, "kettle-on")
    assert sorted(_evaluations(experiment, run)) == ["helpful", "liked"]


@pytest.mark.parametrize(
    ("prompts", "name"),
    [
        (
            {"voice-agent": "0123456789ab" + "c" * 52, "spoken-lines": "f" * 64},
            "kettle: voice-agent 0123456789ab, spoken-lines ffffffffffff",
        ),
        ({}, "kettle"),
    ],
    ids=["two prompts", "no prompt"],
)
def test_the_experiment_is_named_for_the_suite_and_its_prompts(
    tmp_path: Path,
    settings: Settings,
    phoenix: FakePhoenix,
    prompts: dict[str, str],
    name: str,
) -> None:
    # PHX-AC8
    report = run_cases(_suite().cases, _answer, suite=SUITE, prompts=prompts)

    _send_report(tmp_path, report)

    assert [experiment.name for experiment in phoenix.experiments] == [name]


@pytest.mark.parametrize("priced", [True, False], ids=["cost known", "cost not known"])
def test_the_metadata_of_the_experiment_says_what_was_measured(
    tmp_path: Path, settings: Settings, phoenix: FakePhoenix, priced: bool
) -> None:
    # PHX-AC9, AC 6
    def answer(_question: str, _earlier: Sequence[Exchange]) -> AgentResult:
        return AgentResult("yes", [], 1.0, input_tokens=1, output_tokens=0)

    prompts = {"voice-agent": "a" * 64}
    models = {"agent_model": "model-a"}
    report = run_cases(
        _suite().cases,
        answer,
        suite=SUITE,
        prompts=prompts,
        models=models,
        price=Price(input=10_000, output=0) if priced else None,
    )

    _send_report(tmp_path, report)

    [experiment] = phoenix.experiments
    assert experiment.name == f"{SUITE}: voice-agent {'a' * 12}"
    metadata = dict(experiment.metadata)
    assert len(metadata.pop("report")) == 64
    assert metadata == {
        "prompts": prompts,
        "models": models,
        "cost_usd": pytest.approx(0.03) if priced else None,
        "share_passed": report.share_passed,
        "stopped_at_limit": False,
    }
    [created] = [
        sent
        for sent in phoenix.requests
        if sent.method == "POST" and sent.url.endswith("/experiments")
    ]
    assert "version_id" not in created.body


def _uneven_report() -> Report:
    """Three runs of the first case, the last raising; one of the second; none of the third."""
    cases = [{**CASES[0], "runs": 3}, CASES[1], CASES[2]]
    asked = 0

    def answer(_question: str, _earlier: Sequence[Exchange]) -> AgentResult:
        nonlocal asked
        asked += 1
        if asked == 3:
            msg = "the kettle broke"
            raise RuntimeError(msg)
        return AgentResult("yes", [], 1.5, input_tokens=1, output_tokens=0)

    price = Price(input=1_000_000, output=0)
    # The raising run costs nothing, so the limit is reached after the fourth run.
    report = run_cases(_suite(cases).cases, answer, suite=SUITE, price=price, limit_dollars=3)
    assert [len(case.runs) for case in report.cases] == [3, 1, 0]
    return report


@pytest.mark.parametrize(
    ("made_on", "day"),
    [(date(2026, 3, 4), "2026-03-04"), (None, "1970-01-01")],
    ids=["dated", "no date"],
)
def test_every_run_is_a_run_of_the_experiment(
    tmp_path: Path, settings: Settings, phoenix: FakePhoenix, made_on: date | None, day: str
) -> None:
    # PHX-AC10, AC 7
    report = _uneven_report().model_copy(update={"made_on": made_on})

    _send_report(tmp_path, report, cases=[{**CASES[0], "runs": 3}, CASES[1], CASES[2]])

    [experiment] = phoenix.experiments
    node_ids = phoenix.datasets[SUITE].node_ids
    assert sorted(experiment.runs) == sorted(
        [(node_ids["kettle-on"], n) for n in (1, 2, 3)] + [(node_ids["kettle-again"], 1)]
    )
    first = dict(_run_of(phoenix, experiment, "kettle-on", 1))
    del first["id"]
    assert first == {
        "dataset_example_id": node_ids["kettle-on"],
        "repetition_number": 1,
        "output": "yes",
        "start_time": f"{day}T00:00:00+00:00",
        "end_time": f"{day}T00:00:01.500000+00:00",
    }
    third = _run_of(phoenix, experiment, "kettle-on", 3)
    assert third["error"] == report.cases[0].runs[2].error
    assert third["error"] is not None
    assert third["output"] is None
    assert third["end_time"] == third["start_time"] == f"{day}T00:00:00+00:00"


@pytest.mark.parametrize("ran", [True, False], ids=["uneven runs", "no run"])
def test_the_experiment_has_room_for_the_most_runs(
    tmp_path: Path, settings: Settings, phoenix: FakePhoenix, ran: bool
) -> None:
    # PHX-AC11
    cases = [{**CASES[0], "runs": 3}, CASES[1], CASES[2]]
    report = (
        _uneven_report()
        if ran
        else run_cases(_suite(cases).cases, _answer, suite=SUITE, limit_dollars=0)
    )

    _send_report(tmp_path, report, cases=cases)

    [experiment] = phoenix.experiments
    assert experiment.repetitions == (3 if ran else 1)


def test_every_score_of_a_run_is_an_evaluation(
    tmp_path: Path, settings: Settings, phoenix: FakePhoenix
) -> None:
    # PHX-AC12, AC 8
    judged = Score(
        name="helpful",
        annotator_kind="LLM",
        explanation="cannot say",
        metadata={"model": "judge-a"},
    )
    bare = _judged("liked", score=None, kind="HUMAN")

    def wordy(question: str, _earlier: Sequence[Exchange]) -> AgentResult:
        # Six words to the case that allows five.
        said = "no, it is not on yet" if question == "And now?" else "yes"
        return AgentResult(answer=said, tool_calls=[], seconds=1.5)

    report = _with_scores(run_cases(_suite().cases, wordy, suite=SUITE), judged, bare)
    explanation = report.cases[1].runs[0].scores[1].explanation
    assert explanation

    _send_report(tmp_path, report)

    [experiment] = phoenix.experiments
    run = _run_of(phoenix, experiment, "kettle-on")
    evaluations = _evaluations(experiment, run)
    assert evaluations["helpful"] == {
        "experiment_run_id": run["id"],
        "name": "helpful",
        "annotator_kind": "LLM",
        "start_time": run["end_time"],
        "end_time": run["end_time"],
        "result": {"explanation": "cannot say"},
        "metadata": {"model": "judge-a"},
    }
    assert evaluations["liked"]["result"] == {}
    assert evaluations["liked"]["annotator_kind"] == "HUMAN"
    assert evaluations["contains"]["result"] == {"score": 1.0, "label": "pass"}
    again = _run_of(phoenix, experiment, "kettle-again")
    assert _evaluations(experiment, again)["max_words"]["result"] == {
        "score": 0.0,
        "label": "fail",
        "explanation": explanation,
    }


def test_an_example_holds_the_expectations_as_the_file_has_them(
    tmp_path: Path, settings: Settings, phoenix: FakePhoenix
) -> None:
    # PHX-B3
    due = {"text": "bread", "from": "2026-06-03 17:00", "to": "2026-06-03 18:00"}
    expect: list[dict[str, object]] = [
        {"reminder": due},
        {"reminder_count": {"at_least": 1}},
        {"contains": "yes", "part": "spoken"},
        {"max_words": 5},
        {"every_call": "weather", "args": {"place": "Berlin"}},
        {
            "any_of": [
                [{"contains": "yes", "part": "spoken"}, {"reminder": due}],
                [{"max_words": 5}],
            ]
        },
    ]
    cases = [{**CASES[0], "expect": expect}]

    _send_report(tmp_path, _report(_suite(cases)), cases=cases)

    [example] = phoenix.datasets[SUITE].examples.values()
    assert example["output"] == {"expect": expect}


def test_scores_of_one_name_stay_apart(
    tmp_path: Path, settings: Settings, phoenix: FakePhoenix
) -> None:
    # PHX-AC13
    # Another name stands between the two `contains`: the number counts one name only.
    checks = [{"contains": "yes"}, {"max_words": 5}, {"contains": "no"}]
    cases = [{**CASES[0], "expect": checks}]
    # An added score that already has the name the next `contains` would take.
    report = _with_scores(_report(_suite(cases)), _judged("contains 3", score=0.5, kind="HUMAN"))

    def sent_scores() -> dict[str, float]:
        [experiment] = phoenix.experiments
        run = _run_of(phoenix, experiment, "kettle-on")
        return {
            name: each["result"]["score"] for name, each in _evaluations(experiment, run).items()
        }

    _send_report(tmp_path, report, cases=cases)
    first = {
        "contains": 1.0,
        "max_words": 1.0,
        "contains 2": 0.0,
        **dict.fromkeys(EVERY_ANSWER, 1.0),
        "contains 3": 0.5,
    }
    assert sent_scores() == first

    later = _with_scores(report, _judged("contains", score=0.25, kind="HUMAN"))
    _send_report(tmp_path, later, cases=cases)

    assert sent_scores() == {**first, "contains 4": 0.25}


# A first sending of the report of `CASES` makes: the upload, the examples, the list of
# experiments, the experiment, the list of runs, then each run with its evaluations.
@pytest.mark.parametrize(
    "after",
    [4, 6, 12, 15, None],
    ids=["experiment made", "one run", "some evaluations", "last run", "sent in full"],
)
@pytest.mark.parametrize("fault", [507, urllib.error.URLError("gone")], ids=["full", "gone"])
def test_sending_again_leaves_everything_once(
    tmp_path: Path,
    settings: Settings,
    phoenix: FakePhoenix,
    after: int | None,
    fault: int | Exception,
) -> None:
    # PHX-AC15
    path = _saved(tmp_path, _report(_suite()))
    if after is not None:
        phoenix.fail(fault, after=after)
        # A full storage still takes evaluations, so it may not end the sending.
        _command(path)
        phoenix.mend()
    else:
        assert _command(path) == cli.EXIT_OK

    assert _command(path) == cli.EXIT_OK

    assert list(phoenix.datasets) == [SUITE]
    assert len(phoenix.datasets[SUITE].versions) == 1
    [experiment] = phoenix.experiments
    # Three runs, on two pages of the list, and every score of each.
    assert len(experiment.runs) == 3
    assert sorted(name for _, name in experiment.evaluations) == [
        "contains",
        *["finished"] * 3,
        "max_words",
        *["no_markdown"] * 3,
        "no_tool_call",
        "tool_call",
    ]

    sent_before = len(phoenix.requests)
    assert _command(path) == cli.EXIT_OK

    posted = [
        sent.url
        for sent in phoenix.requests[sent_before:]
        if sent.method == "POST" and sent.url.endswith(("/runs", "/experiments"))
    ]
    assert posted == []


def test_a_changed_added_score_replaces_its_evaluation(
    tmp_path: Path, settings: Settings, phoenix: FakePhoenix
) -> None:
    # PHX-AC15
    report = _report(_suite())
    _send_report(tmp_path, _with_scores(report, _judged("helpful", score=0.25)))

    _send_report(tmp_path, _with_scores(report, _judged("helpful", score=0.75)))

    [experiment] = phoenix.experiments
    run = _run_of(phoenix, experiment, "kettle-on")
    evaluations = _evaluations(experiment, run)
    assert set(evaluations) == {"contains", "helpful", *EVERY_ANSWER}
    assert evaluations["helpful"]["result"] == {"score": 0.75}


def test_secrets_in_runs_and_scores_are_masked_and_the_report_kept(
    tmp_path: Path, settings: Settings, phoenix: FakePhoenix
) -> None:
    # PHX-AC22
    def answer(question: str, _earlier: Sequence[Exchange]) -> AgentResult:
        if question == "And now?":
            msg = f"refused {KEY}"
            raise RuntimeError(msg)
        return AgentResult(f"the key is {KEY}", [], 1.0)

    judged = Score(name="helpful", annotator_kind="LLM", explanation=f"it says {KEY}")
    report = _with_scores(run_cases(_suite().cases, answer, suite=SUITE), judged)
    path = _saved(tmp_path, report)
    content = path.read_bytes()

    assert _command(path) == cli.EXIT_OK
    assert _command(path) == cli.EXIT_OK

    [experiment] = phoenix.experiments
    run = _run_of(phoenix, experiment, "kettle-on")
    assert run["output"] == "the key is **********"
    assert _evaluations(experiment, run)["helpful"]["result"] == {
        "explanation": "it says **********"
    }
    error = _run_of(phoenix, experiment, "kettle-again")["error"]
    assert "**********" in error
    assert KEY not in str([sent.body for sent in phoenix.requests])
    assert path.read_bytes() == content


# The commands: `eval-send` and `eval --send`, in a folder with its own `evals/`.


def _write_cases(path: Path, suite: str, cases: Sequence[dict[str, object]] = CASES) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    # JSON is YAML too.
    path.write_text(json.dumps({"suite": suite, "cases": list(cases)}), encoding="utf-8")
    return path


def _case_file(path: Path, suite: str, cases: Sequence[dict[str, object]] = CASES) -> Path:
    """Write a case file and have git track it."""
    _write_cases(path, suite, cases)
    _git("add", "--", str(path))
    return path


@pytest.fixture
def repository(settings: Settings, clean_env: Path) -> Path:
    """A working directory with the suite's case file and its latest report."""
    _case_file(clean_env / "evals" / "kettle.yaml", SUITE)
    suite_report_path(SUITE).parent.mkdir(parents=True)
    write_report(_report(_loaded()), suite_report_path(SUITE))
    return clean_env


def _loaded() -> CaseFile:
    """The suite as its file gives it, with the runs that loading sets."""
    return find_suites(Path("evals"))[SUITE]


@pytest.mark.parametrize(
    ("options", "output"),
    [([], "yes"), (["--report", "kept.json"], "no")],
    ids=["latest report", "named report"],
)
def test_eval_send_sends_a_saved_report_of_the_suite(
    repository: Path,
    phoenix: FakePhoenix,
    capsys: pytest.CaptureFixture[str],
    options: list[str],
    output: str,
) -> None:
    # PHX-AC1, PHX-AC2, AC 1
    write_report(run_cases(_loaded().cases, _other_answer, suite=SUITE), Path("kept.json"))

    assert cli.main(["eval-send", SUITE, *options]) == cli.EXIT_OK

    [experiment] = phoenix.experiments
    assert _run_of(phoenix, experiment, "kettle-on")["output"] == output
    assert all(sent.url.startswith(f"{HOST}/") for sent in phoenix.requests)
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize("name", ["travel", "toaster"], ids=["no suite", "outside evals"])
def test_eval_send_refuses_a_name_that_is_no_suite(
    repository: Path, phoenix: FakePhoenix, capsys: pytest.CaptureFixture[str], name: str
) -> None:
    # PHX-AC16, AC 11
    _case_file(repository / "evals" / "kitchen.yaml", "kitchen")
    _case_file(repository / "elsewhere" / "toaster.yaml", "toaster")

    assert cli.main(["eval-send", name]) == cli.EXIT_BAD_SETTINGS

    said = capsys.readouterr().err
    assert SUITE in said
    assert "kitchen" in said
    assert phoenix.requests == []


def _no_report(_monkeypatch: pytest.MonkeyPatch, _phoenix: FakePhoenix) -> None:
    suite_report_path(SUITE).unlink()


def _refusing(_monkeypatch: pytest.MonkeyPatch, phoenix: FakePhoenix) -> None:
    phoenix.fail(401)


def _unreachable(_monkeypatch: pytest.MonkeyPatch, phoenix: FakePhoenix) -> None:
    phoenix.fail(urllib.error.URLError(KEY))


def _no_key(monkeypatch: pytest.MonkeyPatch, _phoenix: FakePhoenix) -> None:
    monkeypatch.delenv("PHOENIX_API_KEY")


def _bad_setting(monkeypatch: pytest.MonkeyPatch, _phoenix: FakePhoenix) -> None:
    monkeypatch.setenv("PHOENIX_URL", "not a url")


def _bad_suite(_monkeypatch: pytest.MonkeyPatch, _phoenix: FakePhoenix) -> None:
    Path("evals/broken.yaml").write_text("suite: broken\n", encoding="utf-8")


@pytest.mark.parametrize(
    ("break_it", "code", "said"),
    [
        (_no_report, 2, "Not sent to Phoenix: there is no report"),
        (_no_key, 2, "Not sent to Phoenix: PHOENIX_API_KEY is not set"),
        (_refusing, 1, "Not sent to Phoenix: Phoenix refused the key (HTTP 401)"),
        (_unreachable, 1, "Not sent to Phoenix: Phoenix could not be reached"),
        (_bad_setting, 2, "PHOENIX_URL"),
        (_bad_suite, 2, "broken.yaml"),
    ],
    ids=["no report", "no key", "refused", "unreachable", "bad settings", "bad suites"],
)
def test_eval_send_says_why_nothing_was_sent(
    repository: Path,
    phoenix: FakePhoenix,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    break_it: Callable[[pytest.MonkeyPatch, FakePhoenix], None],
    code: int,
    said: str,
) -> None:
    # PHX-AC18, PHX-AC19, AC 10
    break_it(monkeypatch, phoenix)
    report = suite_report_path(SUITE)
    before = report.read_bytes() if report.exists() else None

    assert cli.main(["eval-send", SUITE]) == code

    out, err = capsys.readouterr()
    assert out == ""
    assert said in err
    assert KEY not in err
    if said.startswith("Not sent to Phoenix: "):
        assert len(err.splitlines()) == 1
    assert (report.read_bytes() if report.exists() else None) == before


ONE_CASE: list[dict[str, object]] = [
    {"id": "kettle-on", "question": "Is the kettle on?", "runs": 1, "expect": [{"contains": "yes"}]}
]


def _model_says(
    monkeypatch: pytest.MonkeyPatch,
    said: str,
    meanwhile: Callable[[], object] = lambda: None,
) -> None:
    """Fake the model of the next evaluation; `meanwhile` happens once the suite is read."""
    claude = FakeClaude(words(said))

    def client(_settings: Settings) -> object:
        meanwhile()
        return claude.client

    monkeypatch.setattr(agent, "make_client", client)


@pytest.fixture
def evaluating(settings: Settings, clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A working directory in which `eval` can run the suite; no trace is sent."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    monkeypatch.setattr(tracing, "post_once", lambda *_args, **_kwargs: None)
    return _case_file(clean_env / "evals" / "kettle.yaml", SUITE, ONE_CASE)


@pytest.mark.parametrize(("said", "code"), [("yes", 0), ("no", 1)], ids=["passes", "fails"])
@pytest.mark.parametrize("sending", ["sent", "refused", "cases edited", "not asked"])
def test_eval_with_send_sends_its_report_and_keeps_the_verdict(
    evaluating: Path,
    phoenix: FakePhoenix,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    said: str,
    code: int,
    sending: str,
) -> None:
    # AEV-AC46, AC 2, AC 10
    edited = [{**ONE_CASE[0], "question": "Is it still on?"}]
    if sending == "cases edited":
        _model_says(monkeypatch, said, lambda: _case_file(evaluating, SUITE, edited))
    else:
        _model_says(monkeypatch, said)
    if sending == "refused":
        phoenix.fail(401)
    options = [] if sending == "not asked" else ["--send"]

    assert cli.main(["eval", SUITE, *options]) == code

    err = capsys.readouterr().err
    said_why = [line for line in err.splitlines() if line.startswith("Not sent to Phoenix: ")]
    assert len(said_why) == (1 if sending in ("refused", "cases edited") else 0)
    assert KEY not in err
    # The report is the one of this evaluation, whatever became of the sending.
    kept = report_module.read_report(suite_report_path(SUITE))
    assert kept.cases[0].runs[0].answer == said
    if sending == "sent":
        [experiment] = phoenix.experiments
        assert _run_of(phoenix, experiment, "kettle-on")["output"] == said
    elif sending != "refused":
        assert phoenix.requests == []


def test_eval_with_send_sends_nothing_when_its_report_was_not_written(
    evaluating: Path,
    phoenix: FakePhoenix,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # AEV-AC46
    _model_says(monkeypatch, "yes")
    write = report_module.write_report

    def write_all_but_the_suites(report: Report, path: Path) -> None:
        if path == suite_report_path(SUITE):
            msg = "disk full"
            raise OSError(msg)
        write(report, path)

    monkeypatch.setattr(report_module, "write_report", write_all_but_the_suites)

    assert cli.main(["eval", SUITE, "--send"]) == cli.EXIT_OK

    assert "Not sent to Phoenix: the report was not written." in capsys.readouterr().err
    assert phoenix.requests == []


@pytest.mark.parametrize(("arrives", "code"), [(True, 0), (False, 1)], ids=["sent", "refused"])
def test_sending_changes_no_file_of_the_repository(
    evaluating: Path,
    phoenix: FakePhoenix,
    monkeypatch: pytest.MonkeyPatch,
    arrives: bool,
    code: int,
) -> None:
    # PHX-AC20
    _model_says(monkeypatch, "yes")
    assert cli.main(["eval", SUITE]) == cli.EXIT_OK
    _git("commit", "-q", "-m", "made up")
    assert cli.main(["eval-accept", SUITE, "--base", "main"]) == cli.EXIT_OK
    files = [suite_report_path(SUITE), evaluating, score_path(SUITE)]
    before = [path.read_bytes() for path in files]
    if not arrives:
        phoenix.fail(401)

    assert cli.main(["eval-send", SUITE]) == code

    assert phoenix.requests
    assert [path.read_bytes() for path in files] == before


def _never_added(_monkeypatch: pytest.MonkeyPatch, case_file: Path) -> None:
    _git("rm", "-q", "--cached", "--", str(case_file))


def _named_like_a_pattern(monkeypatch: pytest.MonkeyPatch, case_file: Path) -> None:
    # git would take `k*.yaml` for a pattern, which the tracked `kitchen.yaml` fits.
    _never_added(monkeypatch, case_file)
    case_file.rename(case_file.with_name("k*.yaml"))
    _case_file(case_file.with_name("kitchen.yaml"), "kitchen", ONE_CASE)


def _no_repository(_monkeypatch: pytest.MonkeyPatch, _case_file: Path) -> None:
    shutil.rmtree(".git")


def _no_git(monkeypatch: pytest.MonkeyPatch, _case_file: Path) -> None:
    monkeypatch.setenv("PATH", str(Path("no-programs").resolve()))


@pytest.mark.parametrize(
    ("command", "code"),
    [(["eval-send", SUITE], 2), (["eval", SUITE, "--send"], 0)],
    ids=["eval-send", "eval --send"],
)
@pytest.mark.parametrize(
    ("arrange", "said"),
    [
        (_never_added, "git does not track"),
        (_named_like_a_pattern, "git does not track"),
        (_no_repository, "git cannot be asked"),
        (_no_git, "git cannot be asked"),
    ],
    ids=["never added", "name like a pattern", "no repository", "no git"],
)
def test_a_case_file_that_git_does_not_track_is_not_sent(
    evaluating: Path,
    phoenix: FakePhoenix,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: list[str],
    code: int,
    arrange: Callable[[pytest.MonkeyPatch, Path], None],
    said: str,
) -> None:
    # PHX-AC23, AC 11
    suite_report_path(SUITE).parent.mkdir(parents=True)
    write_report(_report(_loaded()), suite_report_path(SUITE))
    _model_says(monkeypatch, "yes")
    arrange(monkeypatch, evaluating)

    assert cli.main(command) == code

    err = capsys.readouterr().err
    # `eval` writes lines of its own to stderr beside this one.
    [line] = [line for line in err.splitlines() if line.startswith("Not sent to Phoenix: ")]
    assert said in line
    assert phoenix.requests == []


def test_a_tracked_case_file_with_changes_that_are_not_committed_is_sent(
    repository: Path, phoenix: FakePhoenix
) -> None:
    # PHX-AC23
    _git("commit", "-q", "-m", "made up")
    changed = [{**CASES[0], "question": "Is the kettle still on?"}, *CASES[1:]]
    _write_cases(Path("evals/kettle.yaml"), SUITE, changed)
    write_report(_report(_loaded()), suite_report_path(SUITE))

    assert cli.main(["eval-send", SUITE]) == cli.EXIT_OK

    example = phoenix.datasets[SUITE].examples["kettle-on"]
    assert example["input"]["question"] == "Is the kettle still on?"
    assert len(phoenix.experiments) == 1


def test_the_page_leads_from_sending_reports_to_comparing_them() -> None:
    # PHX-AC21, AC 12
    page = (REPO_ROOT / "evals" / "README.md").read_text(encoding="utf-8")
    # The part about Phoenix is the page's last section.
    section = page.rpartition("\n## ")[2]

    words = " ".join(section.split())
    for named in (
        "dataset",
        "experiment",
        "PHOENIX_URL",
        "PHOENIX_API_KEY",
        "uv run homespeaker eval-send",
        "--report",
        "eval --send",
        "Datasets & Experiments",
        "`Experiments`",
        "`Compare`",
    ):
        assert named in words

    # Every command that the section gives is one that the program takes.
    commands = re.findall(r"uv run homespeaker ([^`\n]+)", section)
    assert commands
    for command in commands:
        cli.build_parser().parse_args(shlex.split(command))
