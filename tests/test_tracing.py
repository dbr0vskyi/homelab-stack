"""Tests for the tracing of a turn, as text-agent.spec.md states it.

The model is replaced at HTTP level and Phoenix by replacing
`tracing.make_exporter`, so a test reads every span that would be sent. The
tests of the sender itself replace `tracing.post_once` instead, or, where they
count the connections it opens, `socket.create_connection`.
"""

from __future__ import annotations

import email.message
import io
import json
import re
import socket
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

# The SDK is built on `httpx2`, the successor of `httpx`.
import httpx2 as httpx
import pytest
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest
from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export import SpanExporter, SpanExportResult
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from homespeaker import agent, cli, prompts, tracing
from homespeaker.costs import calls_cost
from homespeaker.records import (
    AskedFrom,
    FailedModelCall,
    FailedTurn,
    ModelCall,
    StageTime,
    ToolCall,
    TurnResult,
)
from homespeaker.settings import MASK, Settings
from homespeaker.tools import ToolRegistry
from tests.test_agent import API_KEY, FakeClaude, asks, use, words

PHOENIX_KEY = "phoenix-fake-key-0123456789"  # gitleaks:allow
DEVICE_KEY = "ZmFrZS1kZXZpY2Uta2V5LWZvci10ZXN0cy0wMDAwMDA="  # gitleaks:allow
QUESTION = "What time is it?"


@pytest.fixture
def phoenix_key(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    # These tests compare all of what `ask` writes, so no request lines (CFG-B8).
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "WARNING")


def send_to(monkeypatch: pytest.MonkeyPatch, exporter: SpanExporter) -> None:
    """Make the next turns send their traces to `exporter` instead of Phoenix."""
    monkeypatch.setattr(tracing, "make_exporter", lambda settings: exporter)


@pytest.fixture
def exported(monkeypatch: pytest.MonkeyPatch) -> InMemorySpanExporter:
    exporter = InMemorySpanExporter()
    send_to(monkeypatch, exporter)
    return exporter


def answer_ask_with(
    monkeypatch: pytest.MonkeyPatch, *replies: httpx.Response | dict[str, Any]
) -> None:
    """Give `homespeaker ask` a key and a fake model."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    claude = FakeClaude(*replies)
    monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)


def run(
    claude: FakeClaude, *functions: Callable[..., object], question: str = QUESTION
) -> TurnResult:
    """Run a turn and trace it, as a calling program does (AGT-B23)."""
    settings = Settings()
    result = agent.run_turn(
        question, settings=settings, client=claude.client, tools=ToolRegistry(functions)
    )
    tracing.send_trace(question, result, settings)
    return result


def run_failing(
    claude: FakeClaude, *functions: Callable[..., object], question: str = QUESTION
) -> FailedTurn:
    """Run a turn whose model call fails and trace it."""
    with pytest.raises(agent.ModelCallError) as raised:
        run(claude, *functions, question=question)
    tracing.send_trace(question, raised.value.turn, Settings())
    return raised.value.turn


def attributes(span: ReadableSpan) -> dict[str, Any]:
    return dict(span.attributes or {})


def spans_named(exporter: InMemorySpanExporter, name: str) -> list[ReadableSpan]:
    """The exported spans of that name, in the order they started."""
    spans = sorted(exporter.get_finished_spans(), key=lambda span: span.start_time or 0)
    return [span for span in spans if span.name == name]


def named(exporter: InMemorySpanExporter, name: str) -> list[dict[str, Any]]:
    """The attributes of every exported span of that name, in the order they started."""
    return [attributes(span) for span in spans_named(exporter, name)]


def trace_ids(spans: Sequence[ReadableSpan]) -> set[int]:
    return {span.context.trace_id for span in spans if span.context}


def times(span: ReadableSpan) -> tuple[int | None, int | None]:
    return span.start_time, span.end_time


def set_timer(minutes: int) -> str:
    """Start a timer."""
    return f"A timer of {minutes} minutes is running."


@pytest.mark.usefixtures("phoenix_key")
def test_each_turn_is_one_trace_with_question_and_answer(
    exported: InMemorySpanExporter,
) -> None:
    # AGT-AC15, AGT-AC51, AC 1
    run(FakeClaude(words("It is noon.")))

    spans = exported.get_finished_spans()
    assert len(trace_ids(spans)) == 1
    [root] = [span for span in spans if span.parent is None]
    assert root.name == "turn"
    held = attributes(root)
    assert json.loads(held.pop("metadata"))["source"] == "terminal"
    assert held == {
        "openinference.span.kind": "AGENT",
        "input.value": QUESTION,
        "output.value": "It is noon.",
    }
    assert {span.resource.attributes["service.name"] for span in spans} == {"homespeaker"}
    assert root.context is not None
    for span in spans:
        if span is not root:
            assert span.parent is not None
            assert span.parent.span_id == root.context.span_id

    run(FakeClaude(words()))
    assert len(trace_ids(exported.get_finished_spans())) == 2


@pytest.mark.usefixtures("phoenix_key")
def test_a_turn_returns_before_anything_is_sent(exported: InMemorySpanExporter) -> None:
    # AGT-AC22
    settings = Settings()
    claude = FakeClaude(words("It is noon."))
    result = agent.run_turn(
        QUESTION, settings=settings, client=claude.client, tools=ToolRegistry([])
    )
    assert result.answer == "It is noon."
    assert exported.get_finished_spans() == ()

    tracing.send_trace(QUESTION, result, settings)
    assert len(named(exported, "turn")) == 1


@pytest.mark.usefixtures("phoenix_key")
def test_each_model_call_is_an_entry_with_model_provider_and_tokens(
    exported: InMemorySpanExporter,
) -> None:
    # AGT-AC16, AGT-B16, AGT-AC50, AGT-AC51, AGT-AC46, AC 1
    claude = FakeClaude(
        asks(use("set_timer", {"minutes": 3}), tokens=(10, 5)), words(tokens=(20, 7))
    )
    result = run(claude, set_timer)

    # The default model's name and the provider are what Phoenix finds a price by.
    shared = {
        "openinference.span.kind": "LLM",
        "llm.model_name": "claude-haiku-5-5",
        "llm.provider": "anthropic",
        # TRACE-AC13
        "prompt.id": "voice-agent",
        "llm.prompt_template.version": prompts.load("voice-agent").version,
    }
    assert named(exported, "model-call") == [
        shared
        | {
            "llm.token_count.prompt": prompt,
            "llm.token_count.completion": completion,
            "llm.token_count.total": prompt + completion,
        }
        for prompt, completion in [(10, 5), (20, 7)]
    ]
    assert [times(span) for span in spans_named(exported, "model-call")] == [
        (call.started_ns, call.ended_ns) for call in result.model_calls
    ]
    [tool] = spans_named(exported, "set_timer")
    assert times(tool) == (result.tool_calls[0].started_ns, result.tool_calls[0].ended_ns)
    [root] = spans_named(exported, "turn")
    assert times(root) == (result.model_calls[0].started_ns, result.model_calls[-1].ended_ns)


@pytest.mark.usefixtures("phoenix_key")
def test_each_tool_call_is_an_entry_with_input_and_output(
    exported: InMemorySpanExporter,
) -> None:
    # AGT-AC17, AGT-AC51, AGT-AC44, AC 1, AC 2
    calls = asks(use("set_timer", {"minutes": "soon"}, "a"), use("set_timer", {"minutes": 3}, "b"))
    run(FakeClaude(calls, words()), set_timer)

    failed, succeeded = spans_named(exported, "set_timer")
    for span in (failed, succeeded):
        assert attributes(span)["openinference.span.kind"] == "TOOL"
        assert attributes(span)["tool.name"] == "set_timer"
    assert json.loads(attributes(failed)["input.value"]) == {"minutes": "soon"}
    assert attributes(failed)["output.value"].startswith("Error: ")
    assert json.loads(attributes(succeeded)["input.value"]) == {"minutes": 3}
    assert attributes(succeeded)["output.value"] == "A timer of 3 minutes is running."

    assert failed.status.status_code is StatusCode.ERROR
    assert failed.status.description is None
    others = [span for span in exported.get_finished_spans() if span is not failed]
    assert {span.status.status_code for span in others} == {StatusCode.UNSET}
    # The light agent has no research task: every call lies directly below the turn.
    [root] = spans_named(exported, "turn")
    assert root.context is not None
    calls_of_turn = [span for span in exported.get_finished_spans() if span is not root]
    assert len(calls_of_turn) == 4
    assert {span.parent.span_id for span in calls_of_turn if span.parent} == {root.context.span_id}


def refused(text: str) -> httpx.Response:
    return httpx.Response(500, json={"type": "error", "error": {"message": text}})


@pytest.mark.parametrize("tool_first", [False, True], ids=["first call", "later call"])
@pytest.mark.usefixtures("phoenix_key")
def test_a_failed_model_call_leaves_a_trace_with_the_calls_before_it(
    monkeypatch: pytest.MonkeyPatch, exported: InMemorySpanExporter, tool_first: bool
) -> None:
    # AGT-AC26, AGT-AC45, CFG-AC5, AC 2
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    monkeypatch.setenv("SPEAKER_API_KEY", DEVICE_KEY)
    before = [asks(use("set_timer", {"minutes": 3}), tokens=(20, 7))] if tool_first else []
    failure = refused(f"no {API_KEY} {PHOENIX_KEY} {DEVICE_KEY}")
    turn = run_failing(FakeClaude(*before, failure), set_timer)
    assert f"no {MASK} {MASK} {MASK}" in turn.failed_call.cause

    spans = exported.get_finished_spans()
    assert len(trace_ids(spans)) == 1
    [root] = spans_named(exported, "turn")
    held = attributes(root)
    assert json.loads(held.pop("metadata"))["source"] == "terminal"
    assert held == {"openinference.span.kind": "AGENT", "input.value": QUESTION}

    *succeeded, failed = spans_named(exported, "model-call")
    assert attributes(failed) == {
        "openinference.span.kind": "LLM",
        "llm.model_name": "claude-haiku-5-5",
        "llm.provider": "anthropic",
        # TRACE-AC13
        "prompt.id": "voice-agent",
        "llm.prompt_template.version": prompts.load("voice-agent").version,
    }
    for span in (root, failed):
        assert span.status.status_code is StatusCode.ERROR
        assert span.status.description == turn.failed_call.cause
    assert [attributes(span)["llm.token_count.total"] for span in succeeded] == (
        [27] if tool_first else []
    )
    tool_calls = spans_named(exported, "set_timer")
    assert len(tool_calls) == len(before)
    assert not [
        s for s in [*succeeded, *tool_calls] if s.status.status_code is not StatusCode.UNSET
    ]

    # The turn spans all its calls, the failed one included.
    assert root.start_time == min(span.start_time or 0 for span in spans)
    assert root.end_time == max(span.end_time or 0 for span in spans)
    for key in (API_KEY, PHOENIX_KEY, DEVICE_KEY):
        assert not [span for span in spans if key in span.to_json()]


@pytest.mark.parametrize("fails", [False, True], ids=["ended turn", "failed turn"])
@pytest.mark.usefixtures("phoenix_key")
def test_only_the_trace_of_an_evaluation_goes_to_its_own_project(
    monkeypatch: pytest.MonkeyPatch, exported: InMemorySpanExporter, fails: bool
) -> None:
    # AGT-AC35, AC 4
    reply = refused("overloaded") if fails else words("It is noon.")
    answer_ask_with(monkeypatch, reply)

    def projects() -> set[object]:
        spans = exported.get_finished_spans()
        return {span.resource.attributes["openinference.project.name"] for span in spans}

    cli.main(["ask", QUESTION])
    assert projects() == {"homespeaker"}
    exported.clear()

    settings = Settings()
    turn: TurnResult | FailedTurn
    try:
        turn = agent.run_turn(
            QUESTION, settings=settings, client=FakeClaude(reply).client, tools=ToolRegistry([])
        )
    except agent.ModelCallError as error:
        turn = error.turn
    assert isinstance(turn, FailedTurn) is fails
    tracing.send_trace(QUESTION, turn, settings, evaluation=True)

    assert {span.name for span in exported.get_finished_spans()} == {"turn", "model-call"}
    assert projects() == {"homespeaker-evaluation"}


@pytest.mark.usefixtures("phoenix_key")
def test_a_trace_holds_the_times_of_the_stages_it_is_given(
    exported: InMemorySpanExporter,
) -> None:
    # AGT-AC36, AGT-AC51, AGT-AC46, AC 1
    settings = Settings()
    claude = FakeClaude(words("It is noon."))
    # With all the agent's tools, as a spoken question is answered.
    result = agent.run_turn(
        QUESTION, settings=settings, client=claude.client, tools=agent.default_tools(settings)
    )
    tracing.send_trace(QUESTION, result, settings)
    assert claude.requests[0]["tools"] == agent.default_tools(settings).definitions()
    [plain] = [span for span in exported.get_finished_spans() if span.parent is None]
    assert {span.name for span in exported.get_finished_spans()} == {"turn", "model-call"}
    exported.clear()

    # One stage starts before the first model call and one ends after the last.
    first, last = result.model_calls[0].started_ns, result.model_calls[-1].ended_ns
    stages = [
        StageTime("speech-to-text", first - 2000, first - 1000),
        StageTime("agent", first, last),
        StageTime("text-to-speech", last + 1000, last + 2000),
    ]
    tracing.send_trace(QUESTION, result, settings, stages=stages)

    spans = {span.name: span for span in exported.get_finished_spans()}
    root = spans["turn"]
    assert root.context is not None
    for stage in stages:
        span = spans[stage.name]
        assert attributes(span) == {"openinference.span.kind": "CHAIN"}
        assert times(span) == (stage.started_ns, stage.ended_ns)
        assert span.parent is not None
        assert span.parent.span_id == root.context.span_id
    assert times(root) == (stages[0].started_ns, stages[-1].ended_ns)
    # The stages add times only: the turn's span holds what it held without them.
    assert attributes(root) == attributes(plain)


@pytest.mark.parametrize("answer", ["It is noon.", None], ids=["answered", "not answered"])
@pytest.mark.usefixtures("phoenix_key")
# BREC-AC4, BREC-AC8
def test_a_run_is_one_trace_with_answered_failed_and_no_calls(
    exported: InMemorySpanExporter, answer: str | None
) -> None:
    settings = Settings()
    calls: list[ModelCall | FailedModelCall] = [
        ModelCall("claude-sonnet-5-6", 10, 5, 2_000, 3_000),
        FailedModelCall("claude-sonnet-5-6", "CancelledError", 4_000, 5_000),
    ]
    tool = ToolCall("web_search", {"input": "a query"}, "a page", False, 3_000, 3_500)
    send = tracing.send_run_trace
    send(
        "What is new?",
        settings,
        started_ns=1_000,
        ended_ns=6_000,
        model_calls=calls,
        tool_calls=[tool],
        answer=answer,
        source=AskedFrom.TELEGRAM,
        failure="brain: CancelledError",
    )

    spans = {span.name: span for span in exported.get_finished_spans()}
    assert len(exported.get_finished_spans()) == 4
    assert len(named(exported, "model-call")) == 2
    assert (spans["turn"].start_time, spans["turn"].end_time) == (1_000, 6_000)
    assert attributes(spans["turn"]).get("output.value") == answer
    # A failed call makes the whole run a failure only when there is no answer.
    [good, bad] = spans_named(exported, "model-call")
    assert good.status.status_code is StatusCode.UNSET
    assert bad.status.status_code is StatusCode.ERROR
    status = spans["turn"].status
    if answer is None:
        assert (status.status_code, status.description) == (
            StatusCode.ERROR,
            "brain: CancelledError",
        )
    else:
        assert status.status_code is StatusCode.UNSET
    # BREC-AC14: only an answer at a limit is marked, and it is no error.
    assert "answered_at_limit" not in json.loads(attributes(spans["turn"])["metadata"])
    if answer is not None:
        exported.clear()
        send(
            "What is new?",
            settings,
            started_ns=1_000,
            ended_ns=2_000,
            model_calls=[],
            tool_calls=[],
            answer=answer,
            source=AskedFrom.TELEGRAM,
            answered_at_limit=True,
        )
        assert own_metadata(exported)["answered_at_limit"] is True
        [limited] = exported.get_finished_spans()
        assert limited.status.status_code is StatusCode.UNSET

    # A run that sent no request is a trace too.
    exported.clear()
    send(
        "What is new?",
        settings,
        started_ns=1_000,
        ended_ns=2_000,
        model_calls=[],
        tool_calls=[],
        answer=None,
        source=AskedFrom.TELEGRAM,
    )
    [only] = exported.get_finished_spans()
    assert (only.name, only.status.status_code) == ("turn", StatusCode.ERROR)
    assert only.status.description is None  # no failure was named


@pytest.mark.usefixtures("phoenix_key")
# FREC-AC1: the answer's trace has the id that was chosen before it was sent.
def test_a_run_trace_takes_the_id_it_is_given(exported: InMemorySpanExporter) -> None:
    context = tracing.new_trace_context()

    tracing.send_run_trace(
        "What is new?",
        Settings(),
        started_ns=1_000,
        ended_ns=2_000,
        model_calls=[ModelCall("claude-sonnet-5-6", 10, 5, 1_000, 2_000)],
        tool_calls=[],
        answer="Nothing.",
        source=AskedFrom.TELEGRAM,
        context=context,
    )

    assert trace_ids(exported.get_finished_spans()) == {context.trace_id}


# BREC-AC4
def test_a_run_trace_needs_the_key_and_never_raises(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def send() -> None:
        tracing.send_run_trace(
            "Hello",
            Settings(),
            started_ns=1,
            ended_ns=2,
            model_calls=[],
            tool_calls=[],
            answer=None,
            source=AskedFrom.TERMINAL,
        )

    made: list[Settings] = []

    def make(settings: Settings) -> SpanExporter:
        made.append(settings)
        return RaisingExporter()

    monkeypatch.setattr(tracing, "make_exporter", make)
    send()
    assert made == []

    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    send()
    assert len(made) == 1


@pytest.mark.usefixtures("phoenix_key")
def test_no_key_leaves_in_a_trace(
    monkeypatch: pytest.MonkeyPatch, exported: InMemorySpanExporter
) -> None:
    # CFG-AC5, AC 2
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    monkeypatch.setenv("SPEAKER_API_KEY", DEVICE_KEY)

    def look_up(term: str) -> str:
        """Look something up."""
        return f"found {DEVICE_KEY}"

    def fail() -> str:
        """Fail."""
        raise RuntimeError(f"refused {PHOENIX_KEY}")

    claude = FakeClaude(
        asks(use("look_up", {"term": API_KEY}, "a"), use("fail", {}, "b"), use(API_KEY, {}, "c")),
        words(f"The key is {API_KEY}."),
    )
    run(claude, look_up, fail, question=f"Is {DEVICE_KEY} my key?")

    spans = exported.get_finished_spans()
    sent: list[object] = []
    for span in spans:
        sent += [span.name, span.status.description]
        sent += attributes(span).values()
        sent += span.resource.attributes.values()
        scope = span.instrumentation_scope
        assert scope is not None
        sent += [scope.name, scope.version, *(scope.attributes or {}).values()]
    for key in (API_KEY, PHOENIX_KEY, DEVICE_KEY):
        assert not [value for value in sent if key in str(value)]

    [root] = named(exported, "turn")
    [looked_up] = named(exported, "look_up")
    [failed] = named(exported, "fail")
    [unknown] = named(exported, MASK)
    assert root["input.value"] == f"Is {MASK} my key?"
    assert root["output.value"] == f"The key is {MASK}."
    assert json.loads(looked_up["input.value"]) == {"term": MASK}
    assert looked_up["output.value"] == f"found {MASK}"
    assert failed["output.value"] == f"Error: RuntimeError: refused {MASK}"
    assert unknown["tool.name"] == MASK


@pytest.mark.parametrize(
    "url", [None, "https://phoenix.example.test/base/"], ids=["default", "trailing slash"]
)
@pytest.mark.usefixtures("phoenix_key")
def test_the_exporter_posts_the_spans_to_phoenix_with_the_key(
    monkeypatch: pytest.MonkeyPatch, url: str | None
) -> None:
    # AGT-AC15, AC 1
    if url is not None:
        monkeypatch.setenv("PHOENIX_URL", url)
    posted: list[tuple[urllib.request.Request, float]] = []

    def accept(request: urllib.request.Request, *, timeout: float) -> None:
        posted.append((request, timeout))

    monkeypatch.setattr(tracing, "post_once", accept)
    run(FakeClaude(words("It is noon.")))

    [(request, timeout)] = posted
    base = "http://127.0.0.1:6006" if url is None else "https://phoenix.example.test/base"
    assert request.full_url == f"{base}/v1/traces"
    assert request.get_method() == "POST"
    assert request.get_header("Content-type") == "application/x-protobuf"
    assert request.get_header("Authorization") == f"Bearer {PHOENIX_KEY}"
    assert timeout == 5.0

    assert isinstance(request.data, bytes)
    body = ExportTraceServiceRequest.FromString(request.data)
    sent = [s.name for r in body.resource_spans for scope in r.scope_spans for s in scope.spans]
    assert sorted(sent) == ["model-call", "turn"]


def test_nothing_is_sent_without_the_phoenix_key(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # AGT-AC18, AC 3
    made: list[Settings] = []
    monkeypatch.setattr(tracing, "make_exporter", made.append)
    requested: list[object] = []
    monkeypatch.setattr(tracing, "post_once", lambda request, *, timeout: requested.append(request))

    assert run(FakeClaude(words("It is noon."))).answer == "It is noon."
    assert made == []
    assert requested == []
    assert capsys.readouterr() == ("", "")


# Text that a failure brings with it and no log line may hold.
FOREIGN = "message-from-outside"


def http_error(status: int) -> urllib.error.HTTPError:
    body = io.BytesIO(f"{FOREIGN} {QUESTION}".encode())
    return urllib.error.HTTPError(
        "http://127.0.0.1:6006/v1/traces", status, FOREIGN, email.message.Message(), body
    )


class RaisingExporter(SpanExporter):
    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        raise ConnectionError("no route to Phoenix")


@pytest.mark.parametrize(
    ("error", "line"),
    [
        (http_error(401), "Phoenix refused the key (HTTP 401)"),
        (http_error(403), "Phoenix refused the key (HTTP 403)"),
        (http_error(503), "Phoenix is too busy (HTTP 503)"),
        (http_error(507), "Phoenix's storage is full (HTTP 507)"),
        (http_error(500), "Phoenix answered with an error (HTTP 500)"),
        (urllib.error.URLError(OSError(FOREIGN)), "Phoenix could not be reached"),
        (urllib.error.URLError(TimeoutError(FOREIGN)), "no answer from Phoenix in time"),
        (TimeoutError(FOREIGN), "no answer from Phoenix in time"),
        (ValueError(f"{FOREIGN} {QUESTION} {PHOENIX_KEY}"), "ValueError"),
    ],
    ids=["401", "403", "503", "507", "500", "unreachable", "connect timeout", "timeout", "other"],
)
@pytest.mark.usefixtures("phoenix_key")
def test_a_failed_send_is_explained_at_debug_only(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
    error: Exception,
    line: str,
) -> None:
    # AGT-AC19, AGT-AC47, AC 5
    def fail(*_args: object, **_kwargs: object) -> None:
        raise error

    monkeypatch.setattr(tracing, "post_once", fail)
    answer_ask_with(monkeypatch, words("It is noon."))
    caplog.set_level("DEBUG", logger="homespeaker")

    assert cli.main(["ask", QUESTION]) == cli.EXIT_OK

    assert capsys.readouterr().out == "It is noon.\n"
    assert_only_debug_lines(caplog, line)


def assert_only_debug_lines(caplog: pytest.LogCaptureFixture, line: str) -> None:
    """One DEBUG line of the sender says why; nothing about the send is above DEBUG."""
    ours = [record for record in caplog.records if record.name == "homespeaker.tracing"]
    assert [(record.levelname, record.getMessage()) for record in ours] == [
        ("DEBUG", f"The trace was not sent: {line}")
    ]
    assert not [record for record in caplog.records if record.name.startswith("opentelemetry")]
    for unwanted in (PHOENIX_KEY, QUESTION, FOREIGN):
        assert unwanted not in caplog.text


@pytest.mark.usefixtures("phoenix_key")
def test_a_failure_while_the_spans_are_built_is_explained_at_debug_only(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    # AGT-AC47, AC 5
    def fail(*_args: object, **_kwargs: object) -> None:
        raise KeyError(f"{FOREIGN} {QUESTION}")

    monkeypatch.setattr(tracing, "redact", fail)
    caplog.set_level("DEBUG", logger="homespeaker")

    assert run(FakeClaude(words("It is noon."))).answer == "It is noon."

    assert_only_debug_lines(caplog, "KeyError")


class FakeSocket:
    """The connection the sender opens: it keeps what was sent and gives one reply."""

    def __init__(self, reply: bytes) -> None:
        self.reply = reply
        self.sent = b""

    def setsockopt(self, *_args: object) -> None:
        pass

    def settimeout(self, _timeout: float | None) -> None:
        pass

    def sendall(self, data: bytes) -> None:
        self.sent += data

    def makefile(self, *_args: object, **_kwargs: object) -> io.BytesIO:
        return io.BytesIO(self.reply)

    def close(self) -> None:
        pass


# A redirect to each of these must reach neither of the hosts they name.
ELSEWHERE = "http://elsewhere.example.test/v1/traces"
SAME_HOST = "http://phoenix.example.test:6006/other"


@pytest.mark.parametrize(
    ("status", "location", "proxy"),
    [
        (301, ELSEWHERE, False),
        (302, ELSEWHERE, False),
        (303, ELSEWHERE, False),
        (307, ELSEWHERE, False),
        (308, ELSEWHERE, False),
        (301, SAME_HOST, False),
        (302, SAME_HOST, False),
        (303, SAME_HOST, False),
        (307, SAME_HOST, False),
        (308, SAME_HOST, False),
        (307, ELSEWHERE, True),
    ],
    ids=[
        "301",
        "302",
        "303",
        "307",
        "308",
        "301 same host",
        "302 same host",
        "303 same host",
        "307 same host",
        "308 same host",
        "proxy",
    ],
)
@pytest.mark.usefixtures("phoenix_key")
def test_a_trace_and_its_key_go_to_phoenix_alone(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
    status: int,
    location: str,
    proxy: bool,
) -> None:
    # AGT-AC48, AGT-AC49, AC 5
    monkeypatch.setenv("PHOENIX_URL", "http://phoenix.example.test:6006")
    for name in ("HTTP_PROXY", "http_proxy", "HTTPS_PROXY", "https_proxy"):
        if proxy:
            monkeypatch.setenv(name, "http://proxy.example.test:3128")
        else:
            monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("NO_PROXY", raising=False)
    monkeypatch.delenv("no_proxy", raising=False)

    reply = (
        f"HTTP/1.1 {status} Moved\r\nLocation: {location}\r\n"
        "Content-Length: 0\r\nConnection: close\r\n\r\n"
    ).encode()
    opened: list[tuple[tuple[str, int], FakeSocket]] = []

    def connect(address: tuple[str, int], *_args: object, **_kwargs: object) -> FakeSocket:
        opened.append((address, FakeSocket(reply)))
        return opened[-1][1]

    monkeypatch.setattr(socket, "create_connection", connect)
    # So that `send_trace` returns only after the sending has ended.
    monkeypatch.setattr(tracing, "SEND_TIMEOUT_SECONDS", 30)
    answer_ask_with(monkeypatch, words("It is noon."))
    caplog.set_level("DEBUG", logger="homespeaker")

    assert cli.main(["ask", QUESTION]) == cli.EXIT_OK

    assert capsys.readouterr().out == "It is noon.\n"
    [(address, connection)] = opened
    assert address == ("phoenix.example.test", 6006)
    assert connection.sent.count(b"POST ") == 1
    assert connection.sent.startswith(b"POST /v1/traces HTTP/1.1\r\n")
    assert f"Bearer {PHOENIX_KEY}".encode() in connection.sent
    assert_only_debug_lines(
        caplog, f"Phoenix answered with a redirect (HTTP {status}), which is not followed"
    )


class BlockingExporter(SpanExporter):
    """A Phoenix that answers only once the test releases it."""

    def __init__(self) -> None:
        self.release = threading.Event()
        self.finished = threading.Event()

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        self.release.wait(10)
        self.finished.set()
        return SpanExportResult.SUCCESS


@pytest.mark.usefixtures("phoenix_key")
def test_ask_waits_at_most_5_seconds_for_phoenix(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    # AGT-AC24, AGT-AC47, AC 5
    assert tracing.SEND_TIMEOUT_SECONDS == 5.0
    monkeypatch.setattr(tracing, "SEND_TIMEOUT_SECONDS", 0.05)  # so that the test is quick
    answer_ask_with(monkeypatch, words("It is noon."))
    exporter = BlockingExporter()
    send_to(monkeypatch, exporter)
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "DEBUG")
    try:
        started = time.monotonic()
        exit_code = cli.main(["ask", QUESTION])
        waited = time.monotonic() - started
        # Nobody released the exporter, so `ask` came back while it was still blocked.
        assert not exporter.finished.is_set()
    finally:
        exporter.release.set()
    assert exit_code == cli.EXIT_OK
    assert waited < 5
    captured = capsys.readouterr()
    assert captured.out == "It is noon.\n"
    [line] = [text for text in captured.err.splitlines() if "homespeaker.tracing" in text]
    assert "DEBUG" in line
    # The line names the limit in force, here the patched one.
    assert "no answer from Phoenix in 0.05 seconds" in line
    assert PHOENIX_KEY not in line
    assert QUESTION not in line


def send_turn(calls: Sequence[ModelCall], failed: FailedModelCall | None = None) -> None:
    """Trace a turn made of these records."""
    turn: TurnResult | FailedTurn = (
        TurnResult("It is noon.", (), tuple(calls), 1.0)
        if failed is None
        else FailedTurn(failed, (), tuple(calls))
    )
    tracing.send_trace(QUESTION, turn, Settings())


def send_run(calls: Sequence[ModelCall | FailedModelCall]) -> None:
    """Trace a run made of these records."""
    tracing.send_run_trace(
        QUESTION,
        Settings(),
        started_ns=1,
        ended_ns=9,
        model_calls=calls,
        tool_calls=[],
        answer="It is noon.",
        source=AskedFrom.TELEGRAM,
    )


def own_metadata(exporter: InMemorySpanExporter) -> dict[str, Any]:
    """The `metadata` of the only turn's or run's own entry."""
    [own] = named(exporter, "turn")
    held: dict[str, Any] = json.loads(own["metadata"])
    return held


@pytest.mark.parametrize("send", [send_turn, send_run], ids=["turn", "run"])
@pytest.mark.usefixtures("phoenix_key")
def test_a_call_entry_shows_cached_tokens_as_parts_of_its_input(
    exported: InMemorySpanExporter, send: Callable[[list[ModelCall]], None]
) -> None:
    # TRACE-AC2, AC 1, AC 7
    model = "claude-sonnet-5-6"
    send(
        [
            ModelCall(
                model,
                1_500,
                40,
                1,
                2,
                cache_read_tokens=1_000,
                cache_write_5m_tokens=200,
                cache_write_1h_tokens=300,
            ),
            ModelCall(model, 1_500, 40, 3, 4, cache_read_tokens=1_000),
            ModelCall(model, 1_500, 40, 5, 6, cache_write_1h_tokens=300),
        ]
    )

    both, only_read, only_wrote = named(exported, "model-call")
    read = "llm.token_count.prompt_details.cache_read"
    write = "llm.token_count.prompt_details.cache_write"
    assert both["llm.token_count.prompt"] == 1_500
    assert (both[read], both[write]) == (1_000, 500)
    assert only_read[read] == 1_000
    assert write not in only_read
    assert only_wrote[write] == 300
    assert read not in only_wrote


@pytest.mark.usefixtures("phoenix_key")
def test_a_call_entry_shows_its_web_searches_when_it_ran_any(
    exported: InMemorySpanExporter,
) -> None:
    # TRACE-AC3, AC 1, AC 7
    model = "claude-sonnet-5-6"
    send_run([ModelCall(model, 10, 5, 1, 2, web_searches=2), ModelCall(model, 10, 5, 3, 4)])

    searched, plain = named(exported, "model-call")
    assert json.loads(searched["metadata"]) == {"web_searches": 2}
    assert "metadata" not in plain


@pytest.mark.usefixtures("phoenix_key")
def test_the_own_entry_holds_the_cost_of_the_calls_with_a_reply(
    exported: InMemorySpanExporter,
) -> None:
    # TRACE-AC4, AC 4, AC 7
    priced = ModelCall(
        "claude-sonnet-5-6",
        1_500,
        40,
        1,
        2,
        cache_read_tokens=1_000,
        cache_write_5m_tokens=200,
        cache_write_1h_tokens=300,
        web_searches=2,
    )
    unpriced = ModelCall("claude-unknown", 5_000, 500, 3, 4)
    failed = FailedModelCall("claude-sonnet-5-6", "CancelledError", 5, 6)
    cost = calls_cost([priced])
    assert cost > 0

    send_turn([priced, unpriced], failed)
    held = own_metadata(exported)
    assert held["cost_usd"] == cost
    assert "web_searches" not in held

    exported.clear()
    send_run([priced, unpriced, failed])
    assert own_metadata(exported)["cost_usd"] == cost

    # No priced call and no search.
    exported.clear()
    send_turn([], failed)
    assert own_metadata(exported)["cost_usd"] == 0
    exported.clear()
    send_run([unpriced])
    assert own_metadata(exported)["cost_usd"] == 0


@pytest.mark.usefixtures("phoenix_key")
def test_the_own_entry_holds_the_number_of_earlier_exchanges(
    exported: InMemorySpanExporter,
) -> None:
    # TRACE-AC22
    call = ModelCall("claude-sonnet-5-6", 10, 5, 1, 2)
    turn = TurnResult("It is noon.", (), (call,), 1.0)

    tracing.send_trace(QUESTION, turn, Settings(), earlier_exchanges=2)
    assert own_metadata(exported)["earlier_exchanges"] == 2
    exported.clear()
    tracing.send_trace(QUESTION, turn, Settings())
    assert own_metadata(exported)["earlier_exchanges"] == 0

    exported.clear()
    tracing.send_run_trace(
        QUESTION,
        Settings(),
        started_ns=1,
        ended_ns=9,
        model_calls=[call],
        tool_calls=[],
        answer="It is noon.",
        source=AskedFrom.TELEGRAM,
        earlier_exchanges=2,
    )
    held = own_metadata(exported)["earlier_exchanges"]
    assert held == 2
    assert type(held) is int
    exported.clear()
    send_run([call])
    assert own_metadata(exported)["earlier_exchanges"] == 0


@pytest.mark.parametrize(("searches", "total"), [((1, 1), 2), ((0, 0), 0)], ids=["two", "none"])
@pytest.mark.usefixtures("phoenix_key")
def test_a_runs_entry_holds_its_number_of_web_searches(
    exported: InMemorySpanExporter, searches: tuple[int, int], total: int
) -> None:
    # BREC-AC13, AC 4
    send_run(
        [
            ModelCall("claude-sonnet-5-6", 10, 5, start, start + 1, web_searches=number)
            for start, number in zip((1, 3), searches, strict=True)
        ]
    )

    assert own_metadata(exported)["web_searches"] == total


@pytest.mark.usefixtures("phoenix_key")
def test_a_trace_says_where_its_question_came_from(
    monkeypatch: pytest.MonkeyPatch, exported: InMemorySpanExporter
) -> None:
    # TRACE-AC1, AC 3, AC 7
    # TRACE-AC4, AC 4: the cost of what the model reported for `ask`.
    answer_ask_with(monkeypatch, words("It is noon.", tokens=(10, 5)))
    assert cli.main(["ask", QUESTION]) == cli.EXIT_OK
    assert own_metadata(exported)["source"] == "terminal"
    reported = ModelCall("claude-haiku-5-5", 10, 5, 0, 0)
    assert own_metadata(exported)["cost_usd"] == calls_cost([reported]) > 0

    exported.clear()
    settings = Settings()
    turn = agent.run_turn(
        QUESTION,
        settings=settings,
        client=FakeClaude(words("It is noon.")).client,
        tools=ToolRegistry([]),
    )
    tracing.send_trace(QUESTION, turn, settings, evaluation=True)
    assert own_metadata(exported)["source"] == "evaluation"


def hand_over_call(started_ns: int, *, failed: bool = False) -> ToolCall:
    return ToolCall("ask_smart_agent", {}, "", failed, started_ns, started_ns + 1)


def own_entry_of_run(context_text: str) -> None:
    """Trace a run that was given `context_text` by its caller."""
    tracing.send_run_trace(
        QUESTION,
        Settings(),
        started_ns=20,
        ended_ns=30,
        model_calls=[ModelCall("claude-sonnet-5-6", 10, 5, start, start + 1) for start in (21, 23)],
        tool_calls=[],
        answer="It is noon.",
        source=AskedFrom.VOICE,
        below=tracing.read_trace_context(context_text),
    )


def span_id(span: ReadableSpan) -> int:
    assert span.context is not None
    return int(span.context.span_id)


def parent_id(span: ReadableSpan) -> int | None:
    return span.parent.span_id if span.parent else None


@pytest.mark.parametrize("flags", ["01", "00"])
@pytest.mark.usefixtures("phoenix_key")
def test_a_run_joins_the_turns_trace_below_the_hand_over(
    exported: InMemorySpanExporter, flags: str
) -> None:
    # TRACE-AC6, AC 1
    context = tracing.new_trace_context()
    text = context.traceparent()
    assert re.fullmatch(r"00-[0-9a-f]{32}-[0-9a-f]{16}-01", text)
    turn = TurnResult(
        "", (hand_over_call(3),), (ModelCall("claude-haiku-5-5", 1, 1, 1, 2),), 1.0, True
    )

    tracing.send_trace(QUESTION, turn, Settings(), context=context)
    [hand_over] = spans_named(exported, "ask_smart_agent")
    assert trace_ids(exported.get_finished_spans()) == {context.trace_id}
    assert span_id(hand_over) == context.span_id

    exported.clear()
    own_entry_of_run(text[:-2] + flags)
    spans = exported.get_finished_spans()
    assert trace_ids(spans) == {context.trace_id}
    [own] = spans_named(exported, "turn")
    assert parent_id(own) == context.span_id


@pytest.mark.usefixtures("phoenix_key")
def test_the_chosen_entry_id_goes_to_the_first_hand_over_that_did_not_fail(
    exported: InMemorySpanExporter,
) -> None:
    # TRACE-AC6, AC 1
    context = tracing.new_trace_context()
    calls = (hand_over_call(3, failed=True), hand_over_call(5), hand_over_call(7))
    turn = TurnResult("", calls, (ModelCall("claude-haiku-5-5", 1, 1, 1, 2),), 1.0, True)

    tracing.send_trace(QUESTION, turn, Settings(), context=context)

    _, first, _ = spans_named(exported, "ask_smart_agent")
    ids = [span_id(span) for span in exported.get_finished_spans()]
    chosen = [span for span in exported.get_finished_spans() if span_id(span) == context.span_id]
    assert chosen == [first]
    assert len(set(ids)) == len(ids)


@pytest.mark.usefixtures("phoenix_key")
def test_a_joined_trace_costs_each_call_on_one_own_entry(
    exported: InMemorySpanExporter,
) -> None:
    # TRACE-AC7, AC 7
    context = tracing.new_trace_context()
    spoken = ModelCall("claude-haiku-5-5", 100, 10, 1, 2)
    turn = TurnResult("", (hand_over_call(3),), (spoken,), 1.0, True)

    tracing.send_trace(QUESTION, turn, Settings(), context=context)
    own_entry_of_run(context.traceparent())

    [of_turn, of_run] = spans_named(exported, "turn")
    assert of_turn.parent is None
    assert parent_id(of_run) == context.span_id
    of_the_run = [ModelCall("claude-sonnet-5-6", 10, 5, start, start + 1) for start in (21, 23)]
    costs = [json.loads(attributes(span)["metadata"])["cost_usd"] for span in (of_turn, of_run)]
    assert costs == [calls_cost([spoken]), calls_cost(of_the_run)]


def test_a_session_name_is_drawn_at_random_and_read_only_in_its_form() -> None:
    # TRACE-AC11, AC 6
    first, second = tracing.new_session_name(), tracing.new_session_name()
    assert re.fullmatch(r"[0-9a-f]{32}", first)
    assert first != second
    assert tracing.read_session_name(first) == first
    for unusable in (None, "A" * 32, "a" * 31 + " ", "a" * 32 + " ", "a" * 31, "a" * 33):
        assert tracing.read_session_name(unusable) is None


@pytest.mark.usefixtures("phoenix_key")
def test_a_question_of_the_terminal_and_of_an_evaluation_is_a_trace_of_its_own(
    monkeypatch: pytest.MonkeyPatch, exported: InMemorySpanExporter
) -> None:
    # TRACE-AC10, AC 3
    answer_ask_with(monkeypatch, words("It is noon."))
    assert cli.main(["ask", QUESTION]) == cli.EXIT_OK
    turn = TurnResult("It is noon.", (), (ModelCall("claude-haiku-5-5", 1, 1, 1, 2),), 1.0)
    tracing.send_trace(QUESTION, turn, Settings(), evaluation=True)

    assert [span.parent for span in spans_named(exported, "turn")] == [None, None]
    assert not [s for s in exported.get_finished_spans() if "session.id" in attributes(s)]


@pytest.mark.parametrize("broken", ["homespeaker.costs.calls_cost", "homespeaker.tracing.redact"])
@pytest.mark.usefixtures("phoenix_key")
def test_ask_answers_although_its_trace_cannot_be_built(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    exported: InMemorySpanExporter,
    broken: str,
) -> None:
    # TRACE-AC5, AC 9
    def fail(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("cannot be built")

    monkeypatch.setattr(broken, fail)
    answer_ask_with(monkeypatch, words("It is noon."))

    assert cli.main(["ask", QUESTION]) == cli.EXIT_OK
    assert capsys.readouterr().out == "It is noon.\n"
