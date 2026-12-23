"""Tests for sending evaluations to Phoenix (evaluation-in-phoenix.spec.md).

The tests of the sender replace `socket.create_connection`, so they count the
connections it opens and read what it would send. The tests of the sending use a
fake Phoenix. All data is made up.
"""

from __future__ import annotations

import http.client
import socket
import urllib.error
import urllib.request
from collections.abc import Sequence
from pathlib import Path

import pytest

from homespeaker import evaluation_in_phoenix, phoenix_http
from homespeaker.conversation import Exchange
from homespeaker.evaluation.cases import CaseFile
from homespeaker.evaluation.interface import AgentResult
from homespeaker.evaluation.report import Price, Report, write_report
from homespeaker.evaluation.runner import run_cases
from homespeaker.settings import Settings
from tests.fake_phoenix import REFUSAL_BODY, FakePhoenix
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
        if isinstance(outcome, OSError):
            raise outcome
        opened.append((address, FakeSocket(outcome)))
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
    _connect_with(monkeypatch, outcome)

    with pytest.raises(urllib.error.URLError) as raised:
        phoenix_http.send_once(_request(), timeout=30)

    assert phoenix_http.failure_reason(raised.value) == reason


# Sending a report: the suite, its report and the fake Phoenix.

SUITE = "kettle"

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


@pytest.fixture
def settings(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.setenv("PHOENIX_URL", f"{HOST}/")
    monkeypatch.setenv("PHOENIX_API_KEY", KEY)
    return Settings()


@pytest.fixture
def phoenix(monkeypatch: pytest.MonkeyPatch) -> FakePhoenix:
    return FakePhoenix(monkeypatch)


def _send(folder: Path, suite: CaseFile, settings: Settings) -> None:
    path = _saved(folder, _report(suite))
    evaluation_in_phoenix.send_report(SUITE, suite, path, settings)


def test_the_first_sending_makes_a_dataset_with_an_example_for_each_case(
    tmp_path: Path, settings: Settings, phoenix: FakePhoenix
) -> None:
    # PHX-AC3
    suite = _suite()
    price = Price(input=1_000_000, output=0)

    def costly(_question: str, _earlier: Sequence[Exchange]) -> AgentResult:
        return AgentResult("yes", [], 1.0, input_tokens=1, output_tokens=0)

    # The limit is reached before the last case runs.
    report = run_cases(suite.cases, costly, suite=SUITE, price=price, limit_dollars=2)
    assert report.cases[-1].runs == []

    evaluation_in_phoenix.send_report(SUITE, suite, _saved(tmp_path, report), settings)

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
    # PHX-AC4
    _send(tmp_path, _suite(), settings)
    dataset = phoenix.datasets[SUITE]
    node_ids = dict(dataset.node_ids)

    _send(tmp_path, _suite(), settings)

    assert list(phoenix.datasets) == [SUITE]
    assert len(dataset.versions) == 1
    assert dataset.node_ids == node_ids


def test_the_dataset_follows_the_case_file(
    tmp_path: Path, settings: Settings, phoenix: FakePhoenix
) -> None:
    # PHX-AC5
    _send(tmp_path, _suite(), settings)
    node_id = phoenix.datasets[SUITE].node_ids["kettle-on"]
    changed = {**CASES[0], "question": "Is the kettle still on?"}
    added: dict[str, object] = {
        "id": "kettle-full",
        "question": "Is it full?",
        "expect": [{"contains": "no"}],
    }

    _send(tmp_path, _suite([changed, CASES[1], added]), settings)

    dataset = phoenix.datasets[SUITE]
    assert list(dataset.examples) == ["kettle-on", "kettle-again", "kettle-full"]
    assert dataset.examples["kettle-on"]["input"]["question"] == "Is the kettle still on?"
    assert dataset.node_ids["kettle-on"] == node_id


def _other_case_id(report: Report) -> Report:
    first = report.cases[0].model_copy(update={"id": "kettle-unknown"})
    return report.model_copy(update={"cases": [first, *report.cases[1:]]})


@pytest.mark.parametrize(
    "changes",
    [
        {"suite": "toaster"},
        {"suite": None},
        {"cases_fingerprint": None},
        {"cases_fingerprint": "0" * 64},
        None,
    ],
    ids=["other suite", "no suite", "no fingerprint", "other fingerprint", "unknown case"],
)
def test_a_report_that_is_not_of_the_suites_cases_is_not_sent(
    tmp_path: Path,
    settings: Settings,
    phoenix: FakePhoenix,
    changes: dict[str, str | None] | None,
) -> None:
    # PHX-AC17
    suite = _suite()
    report = _report(suite)
    report = _other_case_id(report) if changes is None else report.model_copy(update=changes)

    with pytest.raises(evaluation_in_phoenix.NotSentError) as raised:
        evaluation_in_phoenix.send_report(SUITE, suite, _saved(tmp_path, report), settings)

    assert str(raised.value)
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
    # PHX-AC17
    path = tmp_path / "report.json"
    if content is not None:
        path.write_text(content, encoding="utf-8")

    with pytest.raises(evaluation_in_phoenix.NotSentError) as raised:
        evaluation_in_phoenix.send_report(SUITE, _suite(), path, settings)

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
    # PHX-AC19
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
