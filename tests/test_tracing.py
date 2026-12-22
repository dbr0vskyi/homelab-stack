"""Tests for the tracing of a turn, as text-agent.spec.md states it.

The model is replaced at HTTP level and Langfuse by replacing
`tracing.make_exporter`, so a test reads every span that would be sent.
"""

from __future__ import annotations

import base64
import json
import threading
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

# The SDK is built on `httpx2`, the successor of `httpx`.
import httpx2 as httpx
import pytest
from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export import SpanExporter, SpanExportResult
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from homespeaker import agent, cli, tracing
from homespeaker.records import (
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

PUBLIC_KEY = "pk-lf-fake-0123456789"  # gitleaks:allow
SECRET_KEY = "sk-lf-fake-9876543210"  # gitleaks:allow


@pytest.fixture
def langfuse_keys(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", PUBLIC_KEY)
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", SECRET_KEY)
    # These tests compare all of what `ask` writes, so no request lines (CFG-B8).
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "WARNING")


def send_to(monkeypatch: pytest.MonkeyPatch, exporter: SpanExporter) -> None:
    """Make the next turns send their traces to `exporter` instead of Langfuse."""
    monkeypatch.setattr(tracing, "make_exporter", lambda settings: exporter)


@pytest.fixture
def exported(monkeypatch: pytest.MonkeyPatch) -> InMemorySpanExporter:
    exporter = InMemorySpanExporter()
    send_to(monkeypatch, exporter)
    return exporter


def run(
    claude: FakeClaude, *functions: Callable[..., object], question: str = "What time is it?"
) -> TurnResult:
    """Run a turn and trace it, as a calling program does (AGT-B23)."""
    settings = Settings()
    result = agent.run_turn(
        question, settings=settings, client=claude.client, tools=ToolRegistry(functions)
    )
    tracing.send_trace(question, result, settings)
    return result


def run_failing(
    claude: FakeClaude, *functions: Callable[..., object], question: str = "What time is it?"
) -> FailedTurn:
    """Run a turn whose model call fails and trace it."""
    with pytest.raises(agent.ModelCallError) as raised:
        run(claude, *functions, question=question)
    tracing.send_trace(question, raised.value.turn, Settings())
    return raised.value.turn


def attributes(span: ReadableSpan) -> dict[str, Any]:
    return dict(span.attributes or {})


def named(exporter: InMemorySpanExporter, name: str) -> list[dict[str, Any]]:
    """The attributes of every exported span of that name, in the order they started."""
    spans = sorted(exporter.get_finished_spans(), key=lambda span: span.start_time or 0)
    return [attributes(span) for span in spans if span.name == name]


def set_timer(minutes: int) -> str:
    """Start a timer."""
    return f"A timer of {minutes} minutes is running."


@pytest.mark.usefixtures("langfuse_keys")
def test_each_turn_is_one_trace_with_question_and_answer(
    exported: InMemorySpanExporter,
) -> None:
    # AGT-AC15, AC 10
    run(FakeClaude(words("It is noon.")))

    spans = exported.get_finished_spans()
    assert len({span.context.trace_id for span in spans if span.context}) == 1
    [root] = [span for span in spans if span.parent is None]
    assert root.name == "turn"
    assert attributes(root) == {
        "langfuse.trace.name": "homespeaker.turn",
        "langfuse.trace.input": "What time is it?",
        "langfuse.observation.input": "What time is it?",
        "langfuse.trace.output": "It is noon.",
        "langfuse.observation.output": "It is noon.",
    }

    run(FakeClaude(words()))
    spans = exported.get_finished_spans()
    assert len({span.context.trace_id for span in spans if span.context}) == 2


@pytest.mark.usefixtures("langfuse_keys")
def test_a_turn_returns_before_anything_is_sent(exported: InMemorySpanExporter) -> None:
    # AGT-AC22
    settings = Settings()
    claude = FakeClaude(words("It is noon."))
    result = agent.run_turn(
        "What time is it?", settings=settings, client=claude.client, tools=ToolRegistry([])
    )
    assert result.answer == "It is noon."
    assert exported.get_finished_spans() == ()

    tracing.send_trace("What time is it?", result, settings)
    assert len(named(exported, "turn")) == 1


def refused(text: str) -> httpx.Response:
    return httpx.Response(500, json={"type": "error", "error": {"message": text}})


@pytest.mark.parametrize("tool_first", [False, True], ids=["first call", "later call"])
@pytest.mark.usefixtures("langfuse_keys")
def test_a_failed_model_call_leaves_a_trace_with_the_calls_before_it(
    monkeypatch: pytest.MonkeyPatch, exported: InMemorySpanExporter, tool_first: bool
) -> None:
    # AGT-AC26, CFG-AC5, AC 10, AC 14
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    before = [asks(use("set_timer", {"minutes": 3}), tokens=(20, 7))] if tool_first else []
    failure = refused(f"no {API_KEY} {PUBLIC_KEY} {SECRET_KEY}")
    turn = run_failing(FakeClaude(*before, failure), set_timer)

    spans = exported.get_finished_spans()
    assert len({span.context.trace_id for span in spans if span.context}) == 1
    [root] = [span for span in spans if span.parent is None]
    assert attributes(root) == {
        "langfuse.trace.name": "homespeaker.turn",
        "langfuse.trace.input": "What time is it?",
        "langfuse.observation.input": "What time is it?",
    }

    *succeeded, failed = named(exported, "model-call")
    assert failed == {
        "langfuse.observation.type": "generation",
        "langfuse.observation.model.name": "claude-haiku-5-5",
        "langfuse.observation.level": "ERROR",
        "langfuse.observation.status_message": turn.failed_call.cause,
    }
    assert f"no {MASK} {MASK} {MASK}" in turn.failed_call.cause
    usage = [json.loads(call["langfuse.observation.usage_details"]) for call in succeeded]
    assert usage == ([{"input": 20, "output": 7}] if tool_first else [])
    tool_calls = named(exported, "set_timer")
    assert len(tool_calls) == len(before)
    assert not [c for c in [*succeeded, *tool_calls] if "langfuse.observation.level" in c]

    # The turn spans all its calls, the failed one included.
    assert root.start_time == min(span.start_time or 0 for span in spans)
    assert root.end_time == max(span.end_time or 0 for span in spans)
    for key in (API_KEY, PUBLIC_KEY, SECRET_KEY):
        assert not [span for span in spans if key in span.to_json()]


def test_exporter_sends_to_the_langfuse_host_with_the_keys(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch, langfuse_keys: None
) -> None:
    # AGT-B15
    monkeypatch.setenv("LANGFUSE_HOST", "https://langfuse.example.test/base/")
    given: dict[str, Any] = {}

    def record(**arguments: Any) -> InMemorySpanExporter:  # noqa: ANN401
        given.update(arguments)
        return InMemorySpanExporter()

    monkeypatch.setattr(tracing, "OTLPSpanExporter", record)
    tracing.make_exporter(Settings())

    basic = base64.b64encode(f"{PUBLIC_KEY}:{SECRET_KEY}".encode()).decode()
    assert given == {
        "endpoint": "https://langfuse.example.test/base/api/public/otel/v1/traces",
        "headers": {"Authorization": f"Basic {basic}"},
        "timeout": 5.0,
    }


@pytest.mark.usefixtures("langfuse_keys")
def test_each_model_call_is_a_generation_with_its_tokens(
    exported: InMemorySpanExporter,
) -> None:
    # AGT-AC16, AC 10
    claude = FakeClaude(
        asks(use("set_timer", {"minutes": 3}), tokens=(10, 5)), words(tokens=(20, 7))
    )
    run(claude, set_timer)

    calls = named(exported, "model-call")
    assert [call["langfuse.observation.type"] for call in calls] == ["generation"] * 2
    assert [call["langfuse.observation.model.name"] for call in calls] == ["claude-haiku-5-5"] * 2
    assert [json.loads(call["langfuse.observation.usage_details"]) for call in calls] == [
        {"input": 10, "output": 5},
        {"input": 20, "output": 7},
    ]
    [root] = [span for span in exported.get_finished_spans() if span.parent is None]
    children = [span for span in exported.get_finished_spans() if span.name == "model-call"]
    assert root.context is not None
    assert all(c.parent and c.parent.span_id == root.context.span_id for c in children)


@pytest.mark.usefixtures("langfuse_keys")
def test_each_tool_call_is_an_entry_and_a_failed_one_is_an_error(
    exported: InMemorySpanExporter,
) -> None:
    # AGT-AC17, AC 10
    calls = asks(use("set_timer", {"minutes": "soon"}, "a"), use("set_timer", {"minutes": 3}, "b"))
    run(FakeClaude(calls, words()), set_timer)

    failed, succeeded = named(exported, "set_timer")
    assert failed["langfuse.observation.type"] == "tool"
    assert json.loads(failed["langfuse.observation.input"]) == {"minutes": "soon"}
    assert failed["langfuse.observation.output"].startswith("Error: ")
    assert failed["langfuse.observation.level"] == "ERROR"
    assert succeeded["langfuse.observation.type"] == "tool"
    assert json.loads(succeeded["langfuse.observation.input"]) == {"minutes": 3}
    assert succeeded["langfuse.observation.output"] == "A timer of 3 minutes is running."
    assert "langfuse.observation.level" not in succeeded


@pytest.mark.parametrize(
    "keys",
    [{}, {"LANGFUSE_PUBLIC_KEY": PUBLIC_KEY}, {"LANGFUSE_SECRET_KEY": SECRET_KEY}],
    ids=["no key", "public only", "secret only"],
)
def test_nothing_is_sent_without_both_keys(
    clean_env: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    keys: dict[str, str],
) -> None:
    # AGT-AC18, AC 11
    for name, value in keys.items():
        monkeypatch.setenv(name, value)
    made: list[InMemorySpanExporter] = []

    def make(settings: Settings) -> InMemorySpanExporter:
        made.append(InMemorySpanExporter())
        return made[-1]

    monkeypatch.setattr(tracing, "make_exporter", make)

    assert run(FakeClaude(words("It is noon."))).answer == "It is noon."
    assert made == []
    assert capsys.readouterr() == ("", "")


class RaisingExporter(SpanExporter):
    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        raise ConnectionError("no route to Langfuse")


class FailingExporter(SpanExporter):
    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        return SpanExportResult.FAILURE


class BlockingExporter(SpanExporter):
    def __init__(self) -> None:
        self.release = threading.Event()
        self.finished = threading.Event()

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        self.release.wait(10)
        self.finished.set()
        return SpanExportResult.SUCCESS


@pytest.mark.usefixtures("langfuse_keys")
@pytest.mark.parametrize("exporter", [RaisingExporter(), FailingExporter(), BlockingExporter()])
def test_a_trace_that_cannot_be_delivered_does_not_fail_the_turn(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    exporter: SpanExporter,
) -> None:
    # AGT-AC19
    send_to(monkeypatch, exporter)
    monkeypatch.setattr(tracing, "SEND_TIMEOUT_SECONDS", 0.05)
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    claude = FakeClaude(words("It is noon."))
    monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)

    started = time.monotonic()
    try:
        result = run(FakeClaude(words("It is noon.")))
        waited = time.monotonic() - started
        printed_by_the_turn = capsys.readouterr()
        exit_code = cli.main(["ask", "What time is it?"])
    finally:
        if isinstance(exporter, BlockingExporter):
            exporter.release.set()

    assert result.answer == "It is noon."
    assert waited < 5
    assert printed_by_the_turn == ("", "")
    assert exit_code == cli.EXIT_OK
    assert capsys.readouterr() == ("It is noon.\n", "")


@pytest.mark.usefixtures("langfuse_keys")
def test_ask_waits_at_most_5_seconds_for_langfuse(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # AGT-AC24
    assert tracing.SEND_TIMEOUT_SECONDS == 5.0
    monkeypatch.setattr(tracing, "SEND_TIMEOUT_SECONDS", 0.05)  # so that the test is quick
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    claude = FakeClaude(words("It is noon."))
    monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)
    exporter = BlockingExporter()
    send_to(monkeypatch, exporter)
    try:
        exit_code = cli.main(["ask", "What time is it?"])
        # Nobody released the exporter, so `ask` came back while it was still blocked.
        assert not exporter.finished.is_set()
    finally:
        exporter.release.set()
    assert exit_code == cli.EXIT_OK
    assert capsys.readouterr() == ("It is noon.\n", "")


@pytest.mark.parametrize("fails", [False, True], ids=["ended turn", "failed turn"])
@pytest.mark.usefixtures("langfuse_keys")
def test_only_the_trace_of_an_evaluation_is_marked(
    monkeypatch: pytest.MonkeyPatch, exported: InMemorySpanExporter, fails: bool
) -> None:
    # AGT-AC35, AC 12
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    reply = refused("overloaded") if fails else words("It is noon.")
    claude = FakeClaude(reply)
    monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)

    cli.main(["ask", "What time is it?"])
    asked = exported.get_finished_spans()
    assert asked
    assert not [span for span in asked if "langfuse.environment" in span.resource.attributes]
    exported.clear()

    settings = Settings()
    turn: TurnResult | FailedTurn
    try:
        turn = agent.run_turn(
            "What time is it?",
            settings=settings,
            client=FakeClaude(reply).client,
            tools=ToolRegistry([]),
        )
    except agent.ModelCallError as error:
        turn = error.turn
    assert isinstance(turn, FailedTurn) is fails
    tracing.send_trace("What time is it?", turn, settings, evaluation=True)

    marked = exported.get_finished_spans()
    assert {span.name for span in marked} == {"turn", "model-call"}
    assert all(span.resource.attributes["langfuse.environment"] == "evaluation" for span in marked)


@pytest.mark.usefixtures("langfuse_keys")
def test_a_trace_holds_the_times_of_the_stages_it_is_given(
    exported: InMemorySpanExporter,
) -> None:
    # AGT-AC36, AC 2
    settings = Settings()
    claude = FakeClaude(words("It is noon."))
    # With all the agent's tools, as a spoken question is answered.
    result = agent.run_turn(
        "What time is it?",
        settings=settings,
        client=claude.client,
        tools=agent.default_tools(settings),
    )
    tracing.send_trace("What time is it?", result, settings)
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
    tracing.send_trace("What time is it?", result, settings, stages=stages)

    spans = {span.name: span for span in exported.get_finished_spans()}
    root = spans["turn"]
    assert root.context is not None
    for stage in stages:
        span = spans[stage.name]
        assert (span.start_time, span.end_time) == (stage.started_ns, stage.ended_ns)
        assert span.parent is not None
        assert span.parent.span_id == root.context.span_id
    assert (root.start_time, root.end_time) == (stages[0].started_ns, stages[-1].ended_ns)
    assert attributes(root)["langfuse.trace.input"] == "What time is it?"
    assert attributes(root)["langfuse.trace.output"] == "It is noon."
    # The stages add times only: the turn's span holds what it held without them.
    assert attributes(root) == attributes(plain)


@pytest.mark.parametrize("answer", ["It is noon.", None], ids=["answered", "not answered"])
@pytest.mark.usefixtures("langfuse_keys")
def test_a_run_is_one_trace_with_answered_failed_and_no_calls(
    exported: InMemorySpanExporter, answer: str | None
) -> None:
    # BREC-AC4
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
    )

    spans = {span.name: span for span in exported.get_finished_spans()}
    assert len(exported.get_finished_spans()) == 4
    assert len(named(exported, "model-call")) == 2
    assert (spans["turn"].start_time, spans["turn"].end_time) == (1_000, 6_000)
    assert attributes(spans["turn"]).get("langfuse.trace.output") == answer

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
    )
    assert [span.name for span in exported.get_finished_spans()] == ["turn"]


def test_a_run_trace_needs_both_keys_and_never_raises(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # BREC-AC4
    def send() -> None:
        tracing.send_run_trace(
            "Hello",
            Settings(),
            started_ns=1,
            ended_ns=2,
            model_calls=[],
            tool_calls=[],
            answer=None,
        )

    made: list[Settings] = []

    def make(settings: Settings) -> SpanExporter:
        made.append(settings)
        return RaisingExporter()

    monkeypatch.setattr(tracing, "make_exporter", make)
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", PUBLIC_KEY)
    send()
    assert made == []

    monkeypatch.setenv("LANGFUSE_SECRET_KEY", SECRET_KEY)
    send()
    assert len(made) == 1


@pytest.mark.usefixtures("langfuse_keys")
def test_no_key_leaves_in_a_trace(
    monkeypatch: pytest.MonkeyPatch, exported: InMemorySpanExporter
) -> None:
    # CFG-AC5, AC 14
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)

    def look_up(term: str) -> str:
        """Look something up."""
        return f"found {SECRET_KEY}"

    def fail() -> str:
        """Fail."""
        raise RuntimeError(f"refused {PUBLIC_KEY}")

    claude = FakeClaude(
        asks(use("look_up", {"term": API_KEY}, "a"), use("fail", {}, "b")),
        words(f"The key is {API_KEY}."),
    )
    run(claude, look_up, fail, question=f"Is {SECRET_KEY} my key?")

    spans = exported.get_finished_spans()
    sent: list[object] = []
    for span in spans:
        sent += attributes(span).values()
        sent += span.resource.attributes.values()
        scope = span.instrumentation_scope
        assert scope is not None
        sent += [scope.name, scope.version, *(scope.attributes or {}).values()]
    for key in (API_KEY, PUBLIC_KEY, SECRET_KEY):
        assert not [value for value in sent if key in str(value)]

    [root] = named(exported, "turn")
    [looked_up] = named(exported, "look_up")
    [failed] = named(exported, "fail")
    assert root["langfuse.trace.input"] == f"Is {MASK} my key?"
    assert root["langfuse.trace.output"] == f"The key is {MASK}."
    assert json.loads(looked_up["langfuse.observation.input"]) == {"term": MASK}
    assert looked_up["langfuse.observation.output"] == f"found {MASK}"
    assert failed["langfuse.observation.output"] == f"Error: RuntimeError: refused {MASK}"
