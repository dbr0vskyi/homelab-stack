"""The real answers of the traces that Phoenix holds (answer-judging.spec.md).

The traces of a time are found by their root spans, and all their spans are then
read by trace id (`phoenix-reading-traces-and-annotations.rsrch.md`). A trace
holds no earlier exchange, only their number, so none is given here. The functions block on the
network and raise where Phoenix cannot be read.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from homespeaker.evaluation.interface import ToolCall
from homespeaker.hand_over_tool import ask_smart_agent
from homespeaker.phoenix_http import send_once
from homespeaker.records import AskedFrom
from homespeaker.settings import Settings
from homespeaker.unanswered.cases import WayIn

# A list of many spans takes Phoenix longer than one annotation.
TIMEOUT_SECONDS = 30.0
_PROJECT = "homespeaker"
_PAGE = 1000
# So that the address of a request stays short.
_IDS_PER_REQUEST = 50
_BACKGROUND = "Background task: "
_HAND_OVER = ask_smart_agent.__name__
_WAYS_IN = {AskedFrom.VOICE.value: WayIn.SPEAKER, AskedFrom.TELEGRAM.value: WayIn.TELEGRAM}

# A span as Phoenix gives it.
Span = dict[str, Any]


@dataclass(frozen=True)
class Answer:
    """One real answer, as far as its trace tells. `None` means not known."""

    trace_id: str
    way_in: WayIn
    # `repr=False` keeps the words out of the printed form.
    question: str = field(repr=False)
    answer: str = field(repr=False)
    asked_at: datetime
    spoken: bool | None
    tool_calls: list[ToolCall] | None = field(repr=False)
    prompts: dict[str, str]
    models: list[str]
    background: bool  # the answer of a background task
    # How many earlier exchanges the assistant was given; `None` for an older trace.
    earlier: int | None = None


def answers(settings: Settings, start: datetime, end: datetime) -> list[Answer]:
    """The real answers of the traces that began from `start` to before `end`."""
    roots = _spans(
        settings,
        [("start_time", start.isoformat()), ("end_time", end.isoformat()), ("parent_id", "null")],
    )
    ids = list(dict.fromkeys(_id(root, "trace_id") for root in roots if _is_real(root)))
    traces: dict[str, list[Span]] = {trace_id: [] for trace_id in ids}
    for first in range(0, len(ids), _IDS_PER_REQUEST):
        asked = [("trace_id", one) for one in ids[first : first + _IDS_PER_REQUEST]]
        for span in _spans(settings, asked):
            traces[_id(span, "trace_id")].append(span)
    found = (_answer(trace_id, spans) for trace_id, spans in traces.items())
    return [one for one in found if one is not None]


def _spans(settings: Settings, query: Sequence[tuple[str, str]]) -> list[Span]:
    """Every span that the query finds, page after page."""
    key = settings.phoenix_api_key
    if key is None:
        msg = "the Phoenix key is needed"
        raise ValueError(msg)
    url = f"{str(settings.phoenix_url).rstrip('/')}/v1/projects/{_PROJECT}/spans"
    found: list[Span] = []
    cursor: str | None = None
    while True:
        parts = [*query, ("limit", str(_PAGE))]
        if cursor is not None:
            parts.append(("cursor", cursor))
        request = urllib.request.Request(  # noqa: S310 - the URL is an HttpUrl
            f"{url}?{urllib.parse.urlencode(parts)}",
            headers={"Authorization": f"Bearer {key.get_secret_value()}"},
        )
        page = json.loads(send_once(request, timeout=TIMEOUT_SECONDS))
        found += page["data"]
        cursor = page.get("next_cursor")
        if cursor is None:
            return found


def _id(span: Span, name: str) -> str:
    """The trace or span id, which Phoenix names in `context`."""
    value: str = (span.get("context") or span)[name]
    return value


def _metadata(span: Span) -> dict[str, Any]:
    """The `metadata` of a span, whether it comes as dotted keys or as JSON text."""
    found: dict[str, Any] = {}
    for key, value in span["attributes"].items():
        first, *path = key.split(".")
        if first != "metadata":
            continue
        if not path:
            found |= _read(value)
            continue
        inner = found
        for part in path[:-1]:
            inner = inner.setdefault(part, {})
        inner[path[-1]] = value
    return found


def _read(value: object) -> dict[str, Any]:
    """An object that may come as JSON text; an empty one for anything else."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            return {}
    return value if isinstance(value, dict) else {}


def _prompts(span: Span) -> dict[str, str]:
    return _read(_metadata(span).get("prompts"))


def _earlier(span: Span) -> int | None:
    """The number of earlier exchanges of a span, if it holds a whole number."""
    value = _metadata(span).get("earlier_exchanges")
    # `bool` is a kind of `int` in Python, and a true is no count.
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _is_real(root: Span) -> bool:
    """Whether the root is that of a question a person asked the speaker or the bot."""
    return root["name"] == "turn" and _metadata(root).get("source") in _WAYS_IN


def _answer(trace_id: str, spans: list[Span]) -> Answer | None:
    """The answer of one trace, or `None` where it holds none."""
    spans = sorted(spans, key=lambda span: datetime.fromisoformat(span["start_time"]))
    root = next((span for span in spans if span.get("parent_id") is None), None)
    if root is None:  # deleted between the two listings
        return None
    tools = [span for span in spans if span["span_kind"] == "TOOL"]
    hand_overs = {_id(span, "span_id") for span in tools if span["name"] == _HAND_OVER}
    # A handed-over question has the brain's own `turn` below the hand-over.
    run = next(
        (span for span in spans if span["name"] == "turn" and span.get("parent_id") in hand_overs),
        None,
    )
    if hand_overs and run is None:  # the brain's run has not joined the trace yet
        return None
    answer = (run or root)["attributes"].get("output.value")
    if not answer:
        return None
    source = _metadata(root)["source"]
    question: str = root["attributes"].get("input.value", "")
    spoken = None
    if source == AskedFrom.TELEGRAM.value:
        spoken = False
    elif not hand_overs:
        spoken = True  # a handed-over answer may have gone out as text
    calls = [
        ToolCall(
            span["name"],
            _read(span["attributes"].get("input.value")),
            answer
            if run is not None and _id(span, "span_id") == run["parent_id"]
            else span["attributes"].get("output.value", ""),
        )
        for span in tools
    ]
    # The root's number, else the brain's run's.
    earlier = _earlier(root)
    if earlier is None and run is not None:
        earlier = _earlier(run)
    models = (span["attributes"].get("llm.model_name") for span in spans)
    return Answer(
        trace_id=trace_id,
        way_in=_WAYS_IN[source],
        question=question.removeprefix(_BACKGROUND),
        answer=answer,
        asked_at=datetime.fromisoformat(root["start_time"]),
        spoken=spoken,
        tool_calls=calls,
        prompts=_prompts(root) | (_prompts(run) if run is not None else {}),
        models=list(dict.fromkeys(model for model in models if model)),
        background=question.startswith(_BACKGROUND),
        earlier=earlier,
    )
