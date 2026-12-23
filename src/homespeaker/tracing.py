"""Send what a turn did to Phoenix, as one trace (text-agent.spec.md).

Phoenix accepts OpenTelemetry and reads the attribute names of OpenInference.
A trace is a tree of "spans": one for the turn, with one below it for each
model call, each tool call and each stage of the caller. The spans are built
from the record of an ended turn and then sent in one go, so this module sets
every attribute that leaves the program, and a failure here cannot change the
answer. The program that ran the turn calls `send_trace` (AGT-B23).
"""

from __future__ import annotations

import json
import logging
import re
import secrets
import threading
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from http.client import HTTPMessage
from typing import IO

from opentelemetry import trace
from opentelemetry.context import Context
from opentelemetry.exporter.otlp.proto.common.trace_encoder import encode_spans
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.sdk.trace.id_generator import RandomIdGenerator
from opentelemetry.trace import NonRecordingSpan, SpanContext, Status, StatusCode, TraceFlags
from opentelemetry.util.types import AttributeValue

from homespeaker.hand_over_tool import ask_smart_agent
from homespeaker.records import (
    AskedFrom,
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


@dataclass(frozen=True)
class TraceContext:
    """A place in a trace, which a caller names so that a run can be put below it."""

    trace_id: int
    span_id: int

    def traceparent(self) -> str:
        """The place in the W3C form, always marked as sampled."""
        return f"00-{self.trace_id:032x}-{self.span_id:016x}-01"


def new_trace_context() -> TraceContext:
    """Draw the ids of a trace and of one entry in it, before the trace is built."""
    ids = RandomIdGenerator()
    return TraceContext(ids.generate_trace_id(), ids.generate_span_id())


def read_trace_context(text: str | None) -> TraceContext | None:
    """Read what a caller sent; `None` for anything that is not a usable trace context.

    OpenTelemetry's own reader is not used: it also takes other versions and
    surrounding blanks (BREC-B33).
    """
    found = re.fullmatch(r"00-([0-9a-f]{32})-([0-9a-f]{16})-[0-9a-f]{2}", text or "")
    if found is None:
        return None
    context = TraceContext(int(found[1], 16), int(found[2], 16))
    # An id of zeros only names nothing.
    return context if context.trace_id and context.span_id else None


def new_session_name() -> str:
    """A random name for a spoken conversation (TRACE-B12)."""
    return secrets.token_hex(16)


def read_session_name(text: str | None) -> str | None:
    """`text` if it has the form of a session name, else `None`."""
    return text if text is not None and re.fullmatch(r"[0-9a-f]{32}", text) else None


class _ChosenIds(RandomIdGenerator):
    """Give a trace its chosen id, and one of its entries the other chosen id."""

    def __init__(self, context: TraceContext) -> None:
        self._trace_id = context.trace_id
        self.next_span_id: int | None = None  # used once, by the next entry started

    def generate_trace_id(self) -> int:
        return self._trace_id

    def generate_span_id(self) -> int:
        chosen, self.next_span_id = self.next_span_id, None
        return super().generate_span_id() if chosen is None else chosen


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Follow no redirect: it could lead the trace and its key elsewhere (AGT-B50)."""

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: HTTPMessage,
        newurl: str,
    ) -> None:
        """Make no new request, so the redirect is raised as an `HTTPError`."""


def post_once(request: urllib.request.Request, *, timeout: float) -> None:
    """Send `request` to the host it names and no other; raise if that fails.

    `urlopen` is not used: it follows redirects and takes a proxy from the
    environment (AGT-B49). The empty `ProxyHandler` turns proxies off.
    """
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    # The opener raises for any status that is not a success.
    with opener.open(request, timeout=timeout):
        pass


class PhoenixExporter(SpanExporter):
    """Post spans to Phoenix, once.

    OpenTelemetry's own HTTP sender only answers success or failure and writes
    log lines of its own. This one lets the error out, so that the caller can
    say why the trace was not delivered (AGT-B47).
    """

    def __init__(self, url: str, api_key: str) -> None:
        self._url = f"{url.rstrip('/')}/v1/traces"
        self._api_key = api_key

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        """Send the spans in OpenTelemetry's protobuf form; raise if that fails."""
        # S310 warns of `file:` and other schemes: the settings accept only http and https.
        request = urllib.request.Request(  # noqa: S310
            self._url,
            data=encode_spans(spans).SerializeToString(),
            headers={
                "Content-Type": "application/x-protobuf",
                "Authorization": f"Bearer {self._api_key}",
            },
            method="POST",
        )
        post_once(request, timeout=SEND_TIMEOUT_SECONDS)
        return SpanExportResult.SUCCESS


def make_exporter(settings: Settings) -> SpanExporter:
    """Build the sender for Phoenix. Tests replace it."""
    key = settings.phoenix_api_key
    if key is None:
        msg = "the Phoenix key is needed"
        raise ValueError(msg)
    return PhoenixExporter(str(settings.phoenix_url), key.get_secret_value())


def send_trace(
    question: str,
    turn: TurnResult | FailedTurn,
    settings: Settings,
    *,
    evaluation: bool = False,
    stages: Sequence[StageTime] = (),
    source: AskedFrom = AskedFrom.TERMINAL,
    session: str | None = None,
    context: TraceContext | None = None,
) -> None:
    """Send the trace of one ended turn, if the Phoenix key is set.

    With `evaluation`, the trace goes to the evaluations' project (AGT-B36) and
    its source is the evaluation, whatever `source` says.
    `stages` are the times of the caller's own stages (AGT-B37).
    `session` names the spoken conversation of the turn (TRACE-B8). `context`
    holds the ids the brain was already given: the trace takes its trace id, and
    the entry of the hand-over its entry id (TRACE-B6).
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
            source=AskedFrom.EVALUATION if evaluation else source,
            evaluation=evaluation,
            stages=stages,
            session=session,
            context=context,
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
    source: AskedFrom,
    failure: str = "",
    answered_at_limit: bool = False,
    session: str | None = None,
    below: TraceContext | None = None,
) -> None:
    """Send the trace of one run of the brain, if the Phoenix key is set.

    A run may have failed, been cancelled or sent no request at all, so its times
    are given, and `answer` is `None` when it has none; `failure` then says at
    which stage and in which way it ended (BREC-B9). With `below`, the run is
    part of that trace, below that entry (TRACE-B6). Never raises.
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
            source=source,
            of_run=True,
            failure=failure,
            answered_at_limit=answered_at_limit,
            session=session,
            below=below,
        ),
    )


def _send(settings: Settings, build: Callable[[], tuple[ReadableSpan, ...]]) -> None:
    if settings.phoenix_api_key is None:
        return
    try:
        spans = build()
        exporter = make_exporter(settings)
        # A thread, so that waiting for an unreachable Phoenix has a limit.
        # `daemon` lets the program exit while the thread is still waiting.
        sender = threading.Thread(target=_export, args=(exporter, spans), daemon=True)
        sender.start()
        sender.join(SEND_TIMEOUT_SECONDS)
        if sender.is_alive():
            _log_not_sent(f"no answer from Phoenix in {SEND_TIMEOUT_SECONDS:g} seconds")
    except Exception as error:
        _log_not_sent(_reason(error))


def _export(exporter: SpanExporter, spans: tuple[ReadableSpan, ...]) -> None:
    """Send the spans; this runs in the sending thread."""
    try:
        exporter.export(spans)
    except Exception as error:
        _log_not_sent(_reason(error))


def _reason(error: Exception) -> str:
    """Say why a trace was not sent (AGT-B47).

    An error's message and a reply's body can hold the key or the question, so
    only fixed text, an HTTP status and the error's type name are used.
    """
    # `HTTPError` is a kind of `URLError`, so it is checked first.
    if isinstance(error, urllib.error.HTTPError):
        match error.code:
            case 301 | 302 | 303 | 307 | 308:
                text = "Phoenix answered with a redirect"
                return f"{text} (HTTP {error.code}), which is not followed"
            case 401 | 403:
                text = "Phoenix refused the key"
            case 503:
                text = "Phoenix is too busy"
            case 507:
                text = "Phoenix's storage is full"
            case _:
                text = "Phoenix answered with an error"
        return f"{text} (HTTP {error.code})"
    # A time-out while connecting arrives wrapped in a `URLError`, a later one bare.
    cause = error.reason if isinstance(error, urllib.error.URLError) else error
    if isinstance(cause, TimeoutError):
        return "no answer from Phoenix in time"
    if isinstance(error, urllib.error.URLError):
        return "Phoenix could not be reached"
    return type(error).__name__


def _log_not_sent(reason: str) -> None:
    logger.debug("The trace was not sent: %s", reason)


def _prompts_of(calls: Sequence[ModelCall | FailedModelCall]) -> dict[str, str]:
    """Each prompt that a request carried, with its version or versions (TRACE-B19)."""
    versions: dict[str, list[str]] = {}
    for call in calls:
        for item in call.carried:
            if item.added_line:  # a line that code adds is no prompt
                continue
            held = versions.setdefault(item.name, [])
            if item.version not in held:
                held.append(item.version)
    return {name: ",".join(held) for name, held in versions.items()}


def _build_spans(
    question: str,
    settings: Settings,
    *,
    started_ns: int,
    ended_ns: int,
    model_calls: Sequence[ModelCall | FailedModelCall],
    tool_calls: Sequence[ToolCall],
    answer: str | None,
    source: AskedFrom,
    of_run: bool = False,
    failure: str = "",
    answered_at_limit: bool = False,
    evaluation: bool = False,
    stages: Sequence[StageTime] = (),
    session: str | None = None,
    context: TraceContext | None = None,
    below: TraceContext | None = None,
) -> tuple[ReadableSpan, ...]:
    """Turn the record of a turn or a run into finished spans, with no key in them."""
    # Imported here: `costs` imports `agent_evaluation`, which imports this module.
    from homespeaker.costs import calls_cost

    finished = InMemorySpanExporter()
    # Resource attributes belong to every span, so this puts the whole trace in a project.
    resource = {
        "service.name": "homespeaker",
        "openinference.project.name": "homespeaker-evaluation" if evaluation else "homespeaker",
    }
    # A provider of its own: the global one is left for whoever else wants it.
    ids = None if context is None else _ChosenIds(context)
    provider = TracerProvider(
        resource=Resource.create(resource), shutdown_on_exit=False, id_generator=ids
    )
    provider.add_span_processor(SimpleSpanProcessor(finished))
    tracer = provider.get_tracer("homespeaker")

    root_attributes = {
        "openinference.span.kind": "AGENT",
        "input.value": redact(question, settings),
    }
    if answer is not None:
        root_attributes["output.value"] = redact(answer, settings)
    # A request without a reply is not billed.
    replied = [call for call in model_calls if isinstance(call, ModelCall)]
    # Phoenix shows each key of `metadata`, a JSON object, and filters by it.
    metadata: dict[str, object] = {"source": source, "cost_usd": calls_cost(replied)}
    metadata["prompts"] = _prompts_of(model_calls)
    if of_run:
        metadata["web_searches"] = sum(call.web_searches for call in replied)
    if answered_at_limit:
        metadata["answered_at_limit"] = True
    root_attributes["metadata"] = json.dumps(metadata)
    if session is not None:
        root_attributes["session.id"] = session
    # An empty context has no parent span, so the turn or run is a trace of its own.
    parent = Context()
    if below is not None:
        # A stand-in for the caller's entry, which the caller sends itself. Marked
        # as sampled here, so that the sampler never drops the run.
        caller = SpanContext(
            below.trace_id,
            below.span_id,
            is_remote=True,
            trace_flags=TraceFlags(TraceFlags.SAMPLED),
        )
        parent = trace.set_span_in_context(NonRecordingSpan(caller), Context())
    root = tracer.start_span(
        "turn", context=parent, start_time=started_ns, attributes=root_attributes
    )
    below_root = trace.set_span_in_context(root, Context())

    for stage in stages:
        tracer.start_span(
            stage.name,
            context=below_root,
            start_time=stage.started_ns,
            attributes={"openinference.span.kind": "CHAIN"},
        ).end(end_time=stage.ended_ns)

    def start_tool_span(tool_call: ToolCall, below: Context) -> trace.Span:
        # The model chose the name, so it is redacted like any other of its text.
        name = redact(tool_call.name, settings)
        span = tracer.start_span(
            name,
            context=below,
            start_time=tool_call.started_ns,
            attributes={
                "openinference.span.kind": "TOOL",
                "tool.name": name,
                "input.value": redact(
                    json.dumps(tool_call.arguments, ensure_ascii=False), settings
                ),
                "output.value": redact(tool_call.output, settings),
            },
        )
        if tool_call.failed:
            span.set_status(Status(StatusCode.ERROR))
        return span

    # The call that handed the question over, whose entry id the brain was given.
    hand_over = next(
        (
            call
            for call in tool_calls
            if call.name == ask_smart_agent.__name__ and not call.failed and not call.task_id
        ),
        None,
    )

    # A span must exist before another can lie below it, so the calls of no
    # research task, the `task` calls among them, are started first.
    outer: list[tuple[ToolCall, trace.Span]] = []
    for call in tool_calls:
        if call.task_id:
            continue
        if ids is not None and context is not None and call is hand_over:
            ids.next_span_id = context.span_id
        outer.append((call, start_tool_span(call, below_root)))
    # Refused calls and the light agent's have no id. They are no research task, and
    # under the key "" every call of no task would be put below one of them.
    below_task = {
        call.call_id: trace.set_span_in_context(span, Context())
        for call, span in outer
        if call.call_id
    }

    for model_call in model_calls:
        call_attributes: dict[str, AttributeValue] = {
            "openinference.span.kind": "LLM",
            "llm.model_name": model_call.model,
            "llm.provider": "anthropic",
        }
        if model_call.carried:  # in the order of the request (TRACE-B14)
            call_attributes["prompt.id"] = ",".join(item.name for item in model_call.carried)
            call_attributes["llm.prompt_template.version"] = ",".join(
                item.version for item in model_call.carried
            )
        if not isinstance(model_call, FailedModelCall):
            call_attributes |= {
                "llm.token_count.prompt": model_call.input_tokens,
                "llm.token_count.completion": model_call.output_tokens,
                "llm.token_count.total": model_call.input_tokens + model_call.output_tokens,
            }
            # Parts of the input tokens above. A zero is left out.
            written = model_call.cache_write_5m_tokens + model_call.cache_write_1h_tokens
            if model_call.cache_read_tokens:
                call_attributes["llm.token_count.prompt_details.cache_read"] = (
                    model_call.cache_read_tokens
                )
            if written:
                call_attributes["llm.token_count.prompt_details.cache_write"] = written
            if model_call.web_searches:
                searches = {"web_searches": model_call.web_searches}
                call_attributes["metadata"] = json.dumps(searches)
        span = tracer.start_span(
            model_call.kind.value,
            context=below_task.get(model_call.task_id, below_root),
            start_time=model_call.started_ns,
            attributes=call_attributes,
        )
        if isinstance(model_call, FailedModelCall):
            span.set_status(Status(StatusCode.ERROR, redact(model_call.cause, settings)))
        span.end(end_time=model_call.ended_ns)

    for tool_call, span in outer:
        span.end(end_time=tool_call.ended_ns)
    for tool_call in tool_calls:
        if tool_call.task_id:
            below_its_task = below_task.get(tool_call.task_id, below_root)
            start_tool_span(tool_call, below_its_task).end(end_time=tool_call.ended_ns)

    if answer is None:
        # Only then has the whole failed (AGT-B45, BREC-B9): a run of the brain
        # can answer although one of its calls failed. A run says how it ended,
        # a turn's entry shows the cause of its failed call.
        if not of_run:
            causes = [call.cause for call in model_calls if isinstance(call, FailedModelCall)]
            failure = causes[-1] if causes else ""
        text = redact(failure, settings) if failure else None
        root.set_status(Status(StatusCode.ERROR, text))
    root.end(end_time=ended_ns)
    return finished.get_finished_spans()
