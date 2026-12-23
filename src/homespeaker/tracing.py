"""Send what a turn did to Langfuse, as one trace (text-agent.spec.md).

Langfuse accepts OpenTelemetry. A trace is a tree of "spans": one for the turn,
with one below it for each model call and each tool call. The spans are built
from the record of an ended turn and then sent in one go, so this module sets
every attribute that leaves the program, and a failure here cannot change the
answer. The program that ran the turn calls `send_trace` (AGT-B23).
"""

from __future__ import annotations

import base64
import json
import logging
import threading
from collections.abc import Callable, Sequence

from opentelemetry import trace
from opentelemetry.context import Context
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from homespeaker.records import (
    FailedModelCall,
    FailedTurn,
    ModelCall,
    StageTime,
    ToolCall,
    TurnResult,
)
from homespeaker.redaction import redact
from homespeaker.settings import Settings

SEND_TIMEOUT_SECONDS = 5.0  # AGT-B25

logger = logging.getLogger(__name__)


def make_exporter(settings: Settings) -> SpanExporter:
    """Build the sender for Langfuse's OpenTelemetry address. Tests replace it."""
    public = settings.langfuse_public_key
    secret = settings.langfuse_secret_key
    if public is None or secret is None:
        msg = "both Langfuse keys are needed"
        raise ValueError(msg)
    pair = f"{public.get_secret_value()}:{secret.get_secret_value()}"
    host = str(settings.langfuse_host).rstrip("/")
    return OTLPSpanExporter(
        endpoint=f"{host}/api/public/otel/v1/traces",
        headers={"Authorization": f"Basic {base64.b64encode(pair.encode()).decode()}"},
        timeout=SEND_TIMEOUT_SECONDS,
    )


def send_trace(
    question: str,
    turn: TurnResult | FailedTurn,
    settings: Settings,
    *,
    evaluation: bool = False,
    stages: Sequence[StageTime] = (),
) -> None:
    """Send the trace of one ended turn, if both Langfuse keys are set.

    With `evaluation`, the trace is marked as an evaluation's (AGT-B36).
    `stages` are the times of the caller's own stages (AGT-B37).
    Waits for at most `SEND_TIMEOUT_SECONDS` and never raises.
    """
    model_calls: list[ModelCall | FailedModelCall] = [*turn.model_calls]
    answer: str | None = None
    # Every turn begins and ends with a model call. A failed turn ends with the
    # failed one, which is its only one when the first call failed.
    if isinstance(turn, FailedTurn):
        model_calls.append(turn.failed_call)
    else:
        answer = turn.answer
    _send(
        settings,
        lambda: _build_spans(
            question,
            settings,
            started_ns=min([model_calls[0].started_ns, *(stage.started_ns for stage in stages)]),
            ended_ns=max([model_calls[-1].ended_ns, *(stage.ended_ns for stage in stages)]),
            model_calls=model_calls,
            tool_calls=turn.tool_calls,
            answer=answer,
            evaluation=evaluation,
            stages=stages,
        ),
    )


def send_run_trace(
    question: str,
    settings: Settings,
    *,
    started_ns: int,
    ended_ns: int,
    model_calls: Sequence[ModelCall | FailedModelCall],
    tool_calls: Sequence[ToolCall],
    answer: str | None,
) -> None:
    """Send the trace of one run of the brain, if both Langfuse keys are set.

    A run may have failed, been cancelled or sent no request at all, so its times
    are given, and `answer` is `None` when it has none. Never raises.
    """
    _send(
        settings,
        lambda: _build_spans(
            question,
            settings,
            started_ns=started_ns,
            ended_ns=ended_ns,
            model_calls=model_calls,
            tool_calls=tool_calls,
            answer=answer,
        ),
    )


def _send(settings: Settings, build: Callable[[], tuple[ReadableSpan, ...]]) -> None:
    if settings.langfuse_public_key is None or settings.langfuse_secret_key is None:
        return
    try:
        spans = build()
        exporter = make_exporter(settings)
        # A thread, so that waiting for an unreachable Langfuse has a limit.
        # `daemon` lets the program exit while the thread is still waiting.
        sender = threading.Thread(target=_export, args=(exporter, spans, settings), daemon=True)
        sender.start()
        sender.join(SEND_TIMEOUT_SECONDS)
    except Exception as error:
        _log_failure(error, settings)


def _export(exporter: SpanExporter, spans: tuple[ReadableSpan, ...], settings: Settings) -> None:
    """Send the spans; this runs in the sending thread."""
    try:
        outcome = exporter.export(spans)
        logger.debug("Sending the trace ended with %s", outcome.name)
    except Exception as error:
        _log_failure(error, settings)


def _log_failure(error: Exception, settings: Settings) -> None:
    logger.debug("The trace was not sent: %s", redact(f"{type(error).__name__}: {error}", settings))


def _build_spans(
    question: str,
    settings: Settings,
    *,
    started_ns: int,
    ended_ns: int,
    model_calls: Sequence[ModelCall | FailedModelCall],
    tool_calls: Sequence[ToolCall],
    answer: str | None,
    evaluation: bool = False,
    stages: Sequence[StageTime] = (),
) -> tuple[ReadableSpan, ...]:
    """Turn the record of a turn or a run into finished spans, with no key in them."""
    finished = InMemorySpanExporter()
    resource = {"service.name": "homespeaker"}
    if evaluation:
        # Resource attributes belong to every span, so this marks the whole trace.
        resource["langfuse.environment"] = "evaluation"
    # A provider of its own: the global one is left for whoever else wants it.
    provider = TracerProvider(resource=Resource.create(resource), shutdown_on_exit=False)
    provider.add_span_processor(SimpleSpanProcessor(finished))
    tracer = provider.get_tracer("homespeaker")

    asked = redact(question, settings)
    root_attributes = {
        "langfuse.trace.name": "homespeaker.turn",
        "langfuse.trace.input": asked,
        "langfuse.observation.input": asked,
    }
    if answer is not None:
        answered = redact(answer, settings)
        root_attributes["langfuse.trace.output"] = answered
        root_attributes["langfuse.observation.output"] = answered
    # An empty context has no parent span, so each turn is a trace of its own.
    root = tracer.start_span(
        "turn", context=Context(), start_time=started_ns, attributes=root_attributes
    )
    below_root = trace.set_span_in_context(root, Context())

    for stage in stages:
        tracer.start_span(
            stage.name,
            context=below_root,
            start_time=stage.started_ns,
            attributes={"langfuse.observation.type": "span"},
        ).end(end_time=stage.ended_ns)

    for model_call in model_calls:
        call_attributes = {
            "langfuse.observation.type": "generation",
            "langfuse.observation.model.name": model_call.model,
        }
        if isinstance(model_call, FailedModelCall):
            call_attributes["langfuse.observation.level"] = "ERROR"
            call_attributes["langfuse.observation.status_message"] = redact(
                model_call.cause, settings
            )
        else:
            usage = {"input": model_call.input_tokens, "output": model_call.output_tokens}
            call_attributes["langfuse.observation.usage_details"] = json.dumps(usage)
        tracer.start_span(
            "model-call",
            context=below_root,
            start_time=model_call.started_ns,
            attributes=call_attributes,
        ).end(end_time=model_call.ended_ns)

    for tool_call in tool_calls:
        attributes = {
            "langfuse.observation.type": "tool",
            "langfuse.observation.input": redact(
                json.dumps(tool_call.arguments, ensure_ascii=False), settings
            ),
            "langfuse.observation.output": redact(tool_call.output, settings),
        }
        if tool_call.failed:
            attributes["langfuse.observation.level"] = "ERROR"
        # The model chose the name, so it is redacted like any other of its text.
        tracer.start_span(
            redact(tool_call.name, settings),
            context=below_root,
            start_time=tool_call.started_ns,
            attributes=attributes,
        ).end(end_time=tool_call.ended_ns)

    root.end(end_time=ended_ns)
    return finished.get_finished_spans()
