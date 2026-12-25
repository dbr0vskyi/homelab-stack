"""What is recorded of a run of the brain (brain-records.spec.md)."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import shutil
import sqlite3
import tempfile
import threading
import time
import urllib.error
from collections.abc import AsyncIterator, Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from email.message import Message
from pathlib import Path
from typing import Any
from uuid import uuid4
from zoneinfo import ZoneInfo

import httpx2
import pytest
import requests
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, LLMResult
from langsmith import utils as langsmith_utils
from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export import SpanExporter, SpanExportResult
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from homespeaker import cli, outbox, tracing
from homespeaker import journal as journal_module
from homespeaker.agent_evaluation import PRICES
from homespeaker.brain.assistant import Assistant
from homespeaker.brain.client import ask, socket_path
from homespeaker.brain.messages import Incoming, Reply, Request, Source, reply_from_line
from homespeaker.brain.recorder import RunRecorder
from homespeaker.brain.service import BrainService, run
from homespeaker.brain.tasks import TaskStore
from homespeaker.conversation import Exchange
from homespeaker.costs import calls_cost, entries_cost
from homespeaker.journal import Entry, Journal
from homespeaker.records import ModelCall
from homespeaker.settings import Settings
from homespeaker.telegram.watch import Watch
from homespeaker.tools import ToolRegistry
from tests.fake_claude_brain import (
    Block,
    Body,
    FakeClaude,
    brain,
    closing,
    found,
    moving_clock,
    refused_use,
    reply,
    role,
    search,
    service_on_socket,
    serving,
    task,
    tool_results,
    use,
)
from tests.test_brain_service import killed_with_tasks
from tests.test_brain_tasks import (
    Disk,
    Gate,
    about,
    blocked,
    cancel,
    chat_and_tasks,
    has_result,
    of_task,
    sending,
    settled,
    start,
    tasks_kept,
    tried_again,
    turn,
)


@pytest.mark.parametrize(
    ("details", "writes_5m", "writes_1h"),
    [
        # With the lifetimes named, and with the one number for all writes.
        (
            {
                "cache_creation": 0,
                "ephemeral_5m_input_tokens": 200,
                "ephemeral_1h_input_tokens": 300,
            },
            200,
            300,
        ),
        ({"cache_creation": 500}, 500, 0),
    ],
)
# BREC-AC2
def test_a_reply_is_recorded_with_every_billed_number(
    clean_env: object, details: dict[str, Any], writes_5m: int, writes_1h: int
) -> None:
    recorder = RunRecorder(Settings())
    run_id = uuid4()
    message = AIMessage(
        "An answer.",
        usage_metadata={
            "input_tokens": 1_500,
            "output_tokens": 40,
            "total_tokens": 1_540,
            "input_token_details": {"cache_read": 900, **details},
        },
    )
    # LangChain passes the model that was asked in the metadata.
    recorder.on_chat_model_start(
        {}, [[]], run_id=run_id, metadata={"ls_model_name": "claude-test-model"}
    )
    recorder.on_llm_end(
        LLMResult(
            generations=[[ChatGeneration(message=message)]],
            llm_output={"usage": {"server_tool_use": {"web_search_requests": 2}}},
        ),
        run_id=run_id,
    )

    (call,) = recorder.model_calls
    assert call.input_tokens == 1_500
    assert call.cache_read_tokens == 900
    assert call.cache_write_5m_tokens == writes_5m
    assert call.cache_write_1h_tokens == writes_1h
    assert call.web_searches == 2


CHAT = "zebra-conversation-4711"
ACCOUNT = "987654321"
PHOENIX_KEY = "phoenix-fake-key"


@pytest.fixture
def home(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A home folder whose path is short enough for a Unix socket."""
    folder = Path(tempfile.mkdtemp(prefix="hs-", dir="/tmp"))
    monkeypatch.setenv("HOME", str(folder))
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(clean_env / "data"))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-fake")
    monkeypatch.setenv("TELEGRAM_ACCOUNTS", ACCOUNT)
    yield folder
    shutil.rmtree(folder, ignore_errors=True)


@pytest.fixture
def claude(monkeypatch: pytest.MonkeyPatch) -> FakeClaude:
    return FakeClaude(monkeypatch)


@pytest.fixture
def exported(monkeypatch: pytest.MonkeyPatch) -> InMemorySpanExporter:
    exporter = InMemorySpanExporter()
    monkeypatch.setattr(tracing, "make_exporter", lambda settings: exporter)
    return exporter


def fetch(call: str = "2") -> list[Block]:
    return [
        {
            "type": "server_tool_use",
            "id": f"srvtoolu_{call}",
            "name": "web_fetch",
            "input": {"url": "https://example.org/fetched"},
        },
        {
            "type": "web_fetch_tool_result",
            "tool_use_id": f"srvtoolu_{call}",
            "content": {
                "type": "web_fetch_result",
                "url": "https://example.org/fetched",
                "content": {
                    "type": "document",
                    "source": {"type": "text", "media_type": "text/plain", "data": "a page"},
                },
                "retrieved_at": None,
            },
        },
    ]


def researched(body: Body) -> Body:
    """One research task with a search and a page read, then an answer."""
    if role(body) == "research":
        return reply(search(), found(), *fetch(), "REPORTWORD", stop="end_turn")
    return reply("ANSWERWORD") if tool_results(body) else reply(task())


def asked(
    text: str,
    *,
    wait: float | None = None,
    voice: bool = False,
    terminal: bool = False,
) -> Request:
    source = Source.VOICE if voice else Source.TELEGRAM
    return Request(Incoming(text, CHAT, source), wait, terminal)


@asynccontextmanager
async def service(folder: Path) -> AsyncIterator[BrainService]:
    async with brain(folder) as home_:
        running = BrainService(home_.assistant)
        try:
            yield running
        finally:
            await running.close(grace=0.5)


def journal() -> list[Entry]:
    today = date.today()
    return Journal(Settings()).read(today - timedelta(days=1), today + timedelta(days=1))


class Slow:
    """Holds the requests of the answering model until it is opened."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.hold = False
        self.arrived = 0
        self.let_through = 0  # requests answered before the next ones are held
        self.holds: Callable[[Body], object] = lambda body: True  # which requests may be held
        self._open = asyncio.Event()
        answer = httpx2.AsyncHTTPTransport.handle_async_request

        async def held(transport: object, request: httpx2.Request) -> httpx2.Response:
            self.arrived += 1
            may = self.holds(json.loads(request.content))
            if self.hold and may and self.arrived > self.let_through:
                await self._open.wait()
            return await answer(transport, request)  # type: ignore[arg-type]

        monkeypatch.setattr(httpx2.AsyncHTTPTransport, "handle_async_request", held)

    def open(self) -> None:
        self.hold = False
        self._open.set()

    def close(self) -> None:
        self.hold = True
        self.arrived = 0
        self.let_through = 0
        self._open = asyncio.Event()


async def until(condition: Any) -> None:  # noqa: ANN401
    async with asyncio.timeout(10):
        while not condition():
            await asyncio.sleep(0.01)


def billed(body: Body) -> Body:
    """`researched`, with cache reads and writes on every request and the researcher's searches."""
    usage: Body = {
        "input_tokens": 10,
        "output_tokens": 20,
        "cache_read_input_tokens": 100,
        "cache_creation_input_tokens": 200,
        "cache_creation": {"ephemeral_5m_input_tokens": 200, "ephemeral_1h_input_tokens": 0},
    }
    if role(body) == "research":
        usage["server_tool_use"] = {"web_search_requests": 2}
    return {**researched(body), "usage": usage}


# BREC-AC1, BREC-AC3, AC 15
# TRACE-AC2, TRACE-AC3, TRACE-AC4, BREC-AC13, AC 1, AC 4: the trace shows what the calls used.
def test_a_waited_reply_holds_every_call_and_is_not_journalled(
    home: Path,
    claude: FakeClaude,
    exported: InMemorySpanExporter,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    claude.script = billed

    async def scenario() -> Reply:
        async with service_on_socket():
            answered = await ask(Incoming("Research this.", CHAT, Source.TELEGRAM))
            await until(lambda: len(traces(exported)) == 1)
            return answered

    result = asyncio.run(scenario())

    assert [role(body) for body in claude.bodies] == ["text", "research", "text"]
    # Input tokens include the cached ones; the second request is the sub-agent's.
    assert [
        (
            call.input_tokens,
            call.output_tokens,
            call.cache_read_tokens,
            call.cache_write_5m_tokens,
            call.web_searches,
        )
        for call in result.model_calls
    ] == [(310, 20, 100, 200, 0), (310, 20, 100, 200, 2), (310, 20, 100, 200, 0)]
    assert journal() == []
    (spans,) = traces(exported)
    assert [
        tuple(
            value(span, key)
            for key in (
                "llm.token_count.prompt",
                "llm.token_count.prompt_details.cache_read",
                "llm.token_count.prompt_details.cache_write",
                "metadata",
            )
        )
        for span in of_kind(spans, "LLM")
    ] == [
        ("310", "100", "200", ""),
        ("310", "100", "200", '{"web_searches": 2}'),
        ("310", "100", "200", ""),
    ]
    held = json.loads(value(the_run(spans), "metadata"))
    assert held["web_searches"] == 2
    assert held["cost_usd"] == calls_cost(result.model_calls) > 0


# BREC-AC23, AC 4
def test_every_record_names_the_model_that_the_request_asked_for(
    home: Path,
    claude: FakeClaude,
    exported: InMemorySpanExporter,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    # A researcher's history is summarized within a run only where the answering
    # model, whose window the copy keeps, has a small one. So it is given such a
    # model, with a price for this test.
    brain_model, researcher = "claude-haiku-4-5", "claude-haiku-5-5"  # the second is the default
    monkeypatch.setitem(PRICES, brain_model, PRICES[researcher])
    monkeypatch.setenv("SPEAKER_BRAIN_MODEL", brain_model)

    def script(body: Body) -> Body | httpx2.Response:
        # Every reply of the fake names the answering model, the researcher's too.
        if role(body) == "text":
            return reply("ANSWERWORD") if tool_results(body) else reply(task())
        if role(body) == "summary":  # of the researcher's own history
            return reply("SUMMARY")
        number = len(claude.of("research"))
        if number <= 3:  # asks for a tool that is not there, so that its history grows
            return reply("notes " * 6_000, use("no_such_tool", call=str(number)))
        if number == 4:
            # The one failure after which a run goes on: the history is summarized
            # and the request is sent again.
            error = {"type": "invalid_request_error", "message": "prompt is too long"}
            return httpx2.Response(400, json={"type": "error", "error": error})
        return reply("REPORTWORD")

    claude.script = script
    replies: list[Reply] = []

    async def scenario() -> None:
        async with service(tmp_path) as running:
            # From the terminal, so that the brain journals the run itself.
            replies.append(await running.handle(asked("Research this.", terminal=True)))

    asyncio.run(scenario())

    [answered] = replies
    assert answered.failure is None
    sent_by = ["text", *["research"] * 4, "summary", "research", "text"]
    assert [role(body) for body in claude.bodies] == sent_by
    # Without the failed request, the fourth of the researcher.
    got_a_reply = [brain_model, *[researcher] * 5, brain_model]
    assert [call.model for call in answered.model_calls] == got_a_reply
    [entry] = journal()
    assert [usage.model for usage in entry.usage] == got_a_reply
    [run_] = traces(exported)
    requests_ = of_kind(run_, "LLM")
    assert [(span.attributes or {})["llm.model_name"] for span in requests_] == [
        brain_model,
        *[researcher] * 6,
        brain_model,
    ]
    assert len(failed_spans(requests_)) == 1


# BREC-AC3, AC 8
def test_a_stop_adds_an_entry_only_for_a_waiting_question_of_think(
    home: Path, claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    claude.script = lambda body: reply(use("current_date_and_time"))
    slow = Slow(monkeypatch)
    slow.hold = True
    slow.holds = tool_results  # the second request of a question: each gets one reply

    async def scenario() -> list[Reply]:
        async with service(tmp_path) as running:
            asking = [asyncio.create_task(running.handle(asked("spoken", voice=True, wait=30)))]
            # The order that must not matter: one question is at its second request
            # before the others have sent their first.
            await until(lambda: slow.arrived == 2)
            questions = [asked("message"), asked("thought", terminal=True)]
            asking += [asyncio.create_task(running.handle(request)) for request in questions]
            await until(lambda: slow.arrived == 6)  # the second request of each is held
            await running.close(grace=0)
            return await asyncio.gather(*asking)

    replies = asyncio.run(scenario())

    assert [len(answered.model_calls) for answered in replies] == [1, 1, 1]
    [entry] = journal()
    assert (entry.source, len(entry.usage)) == ("terminal", 1)


# BREC-AC3, AC 9
def test_a_run_that_failed_before_the_stop_is_replied_to_with_its_own_failure(
    home: Path, claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    claude.script = lambda body: reply("half", stop="max_tokens")
    slow = Slow(monkeypatch)
    slow.hold = True
    slow.let_through = 1  # the message's request is answered, the next one is held

    async def scenario() -> Reply:
        async with brain(tmp_path) as home_:
            noting, release = asyncio.Event(), asyncio.Event()
            remember = Assistant.remember_unfinished

            async def held(*arguments: Any) -> None:  # noqa: ANN401
                noting.set()
                await release.wait()
                await remember(*arguments)

            # On the class: the assistant itself takes no new attribute.
            monkeypatch.setattr(Assistant, "remember_unfinished", held)
            running = BrainService(home_.assistant)
            asking = asyncio.create_task(running.handle(asked("message")))
            async with asyncio.timeout(10):
                await noting.wait()  # the run has failed and writes its note
            other = asyncio.create_task(running.handle(asked("spoken", voice=True, wait=30)))
            await until(lambda: slow.arrived == 2)
            closing_ = asyncio.create_task(running.close(grace=0))
            await other  # a stop cuts every run at once, so it has reached the message too
            release.set()
            await closing_
            return await asking

    answered = asyncio.run(scenario())

    assert answered.failure is not None
    assert (answered.failure.stage, answered.failure.kind) == ("brain", "NoAnswerError")
    assert journal() == []


# BREC-AC1, BREC-AC3, AC 9
def test_work_that_no_caller_records_is_journalled_once(
    home: Path, claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Every run asks for the time first, so it takes two requests.
    claude.script = lambda body: (
        reply("Done.") if tool_results(body) else reply(use("current_date_and_time"))
    )
    slow = Slow(monkeypatch)

    async def scenario() -> None:
        forward = moving_clock(monkeypatch)
        async with service(tmp_path) as running:
            await running.handle(asked("terminal question", terminal=True))
            slow.close()
            slow.let_through = 1
            asking = asyncio.create_task(running.handle(asked("spoken", voice=True, wait=30)))
            await until(lambda: slow.arrived == 2)  # one request has its reply, one is held
            forward(31)  # the caller's wait ends only now
            pending = await asking
            assert pending.pending
            assert pending.model_calls == ()
            slow.open()
            await until(lambda: len(journal()) == 2)

            slow.close()
            slow.let_through = 1
            cancelled = asyncio.create_task(running.handle(asked("cancelled")))
            await until(lambda: slow.arrived == 2)
            cancelled.cancel()
            await asyncio.gather(cancelled, return_exceptions=True)
            await until(lambda: len(journal()) == 3)

            slow.close()
            slow.let_through = 1
            assert (await running.handle(asked("stopped", wait=0.05))).pending
            await until(lambda: slow.arrived == 2)  # its first request has its reply

    asyncio.run(scenario())

    terminal, spoken, cancelled, stopped = journal()
    assert [e.source for e in journal()] == ["terminal", "speaker", "Telegram", "Telegram"]
    # Every call that got a reply: the request under way at a cancel or a stop got none.
    assert [len(e.usage) for e in (terminal, spoken, cancelled, stopped)] == [2, 2, 1, 1]
    assert [e.failed_stage for e in journal()] == [None] * 4


# BREC-AC3
def test_a_failed_run_of_think_is_journalled_with_its_failure(
    home: Path, claude: FakeClaude, tmp_path: Path
) -> None:
    claude.script = lambda body: reply("half", stop="max_tokens")

    async def scenario() -> None:
        async with service(tmp_path) as running:
            await running.handle(asked("terminal question", terminal=True))

    asyncio.run(scenario())

    [entry] = journal()
    assert (entry.failed_stage, entry.cause) == ("brain", "NoAnswerError")
    assert len(entry.usage) == 1


def traces(exporter: InMemorySpanExporter) -> list[list[ReadableSpan]]:
    spans: dict[int, list[ReadableSpan]] = {}
    for span in exporter.get_finished_spans():
        assert span.context is not None
        spans.setdefault(span.context.trace_id, []).append(span)
    return list(spans.values())


# BREC-AC4, BREC-AC5, BREC-AC8, AC 11
def test_each_run_is_one_trace_with_every_call(
    home: Path,
    claude: FakeClaude,
    exported: InMemorySpanExporter,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    claude.script = researched
    slow = Slow(monkeypatch)

    async def scenario() -> None:
        async with service_on_socket():
            await ask(Incoming("Research this.", CHAT, Source.TELEGRAM))
            claude.script = lambda body: reply("cut", stop="max_tokens")
            await ask(Incoming("A failing one.", CHAT, Source.TELEGRAM))
            slow.hold = True
            incoming = Incoming("A cancelled one.", CHAT, Source.TELEGRAM)
            cancelled = asyncio.create_task(ask(incoming))
            await until(lambda: slow.arrived == 5)
            cancelled.cancel()
            await asyncio.gather(cancelled, return_exceptions=True)
            await until(lambda: len(traces(exported)) == 3)

    asyncio.run(scenario())

    attributes = [dict(span.attributes or {}) for span in exported.get_finished_spans()]
    assert CHAT not in json.dumps(attributes)

    first, failed, cancelled = traces(exported)
    names = sorted(span.name for span in first)
    assert names == sorted(
        ["turn", "model-call", "model-call", "model-call", "task", "web_search", "web_fetch"]
    )
    assert [span.name for span in failed] != []
    # Only a run without an answer shows as failed as a whole.
    marked = [
        "turn" in [span.name for span in failed_spans(run)] for run in (first, failed, cancelled)
    ]
    assert marked == [False, True, True]
    # The request under way when its run was cancelled is in the trace too.
    assert sorted(span.name for span in cancelled) == ["model-call", "turn"]


# BREC-AC5
def test_a_tool_call_that_the_brain_refuses_is_in_the_trace_as_failed(
    home: Path,
    claude: FakeClaude,
    exported: InMemorySpanExporter,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)

    def refusals(body: Body) -> Body:
        """Four research tasks, a file tool that no agent has and a tool that does not exist."""
        if role(body) == "research":
            return reply("A report.")
        if tool_results(body):
            return reply("Done.")
        return reply(
            *(task(f"Task {number}", call=str(number)) for number in range(4)),
            use("read_file", {"file_path": "/notes"}, call="file"),
            use("no_such_tool", call="unknown"),
        )

    dear = {"input_tokens": 100, "output_tokens": 96_000}  # leaves no room for a task

    async def scenario() -> None:
        async with service_on_socket():
            claude.script = refusals
            await ask(Incoming("Research four things.", CHAT, Source.TELEGRAM))
            claude.script = lambda body: (
                reply("From what I have.") if closing(body) else reply(task(), usage=dear)
            )
            await ask(Incoming("Research one more.", CHAT, Source.TELEGRAM))
            await until(lambda: len(traces(exported)) == 2)

    asyncio.run(scenario())

    refused, no_room = traces(exported)
    assert [span.name for span in refused].count("task") == 4
    assert sorted(span.name for span in failed_spans(refused)) == [
        "no_such_tool",
        "read_file",
        "task",
    ]
    # Each comes after the model request that asked for it.
    asked_at = min(span.end_time or 0 for span in refused if span.name == "model-call")
    assert all((span.start_time or 0) >= asked_at for span in failed_spans(refused))
    assert [span.name for span in failed_spans(no_room)] == ["task"]
    # BREC-AC12: a refused call takes no request of the model below it. Only the
    # requests of the tasks that ran lie below a tool call.
    ran = {id_of(s) for s in refused if s.name == "task" and s not in failed_spans(refused)}
    below_run = [s for s in of_kind(refused, "LLM") if parent_of(s) not in ran]
    assert [parent_of(s) for s in below_run] == [id_of(the_run(refused))] * 2
    assert {parent_of(s) for s in of_kind(no_room, "LLM")} == {id_of(the_run(no_room))}


def failed_spans(spans: list[ReadableSpan]) -> list[ReadableSpan]:
    return [s for s in spans if s.status.status_code is StatusCode.ERROR]


# BREC-AC4
def test_no_trace_without_the_key(
    home: Path,
    claude: FakeClaude,
    exported: InMemorySpanExporter,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("PHOENIX_API_KEY", raising=False)

    async def scenario() -> None:
        async with service(tmp_path) as running:
            await running.handle(asked("Hello."))

    asyncio.run(scenario())

    assert exported.get_finished_spans() == ()


# TRACE-AC1, AC 3
def test_the_trace_of_a_run_says_where_its_question_came_from(
    home: Path,
    claude: FakeClaude,
    exported: InMemorySpanExporter,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    claude.script = lambda body: reply("Done.")

    async def scenario() -> None:
        async with service(tmp_path) as running:
            await running.handle(asked("a message"))
            await running.handle(asked("spoken", voice=True, wait=30))
            # A question of `think` arrives as a Telegram message.
            await running.handle(asked("a thought", terminal=True))

    asyncio.run(scenario())

    spans = exported.get_finished_spans()
    sources = {
        str(held["input.value"]): json.loads(str(held["metadata"]))["source"]
        for held in (span.attributes or {} for span in spans if span.name == "turn")
    }
    assert sources == {"a message": "telegram", "spoken": "voice", "a thought": "terminal"}
    assert CHAT not in json.dumps([dict(span.attributes or {}) for span in spans])


# TRACE-AC22
def test_the_trace_of_a_run_says_how_many_earlier_exchanges_the_assistant_was_given(
    home: Path,
    claude: FakeClaude,
    exported: InMemorySpanExporter,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    claude.script = lambda body: reply("Done.")
    spoken_before = (Exchange("Fjordone?", "Fjordtwo."), Exchange("Fjordthree?", "Fjordfour."))

    async def scenario() -> None:
        async with service(tmp_path) as running:
            await running.handle(asked("first message"))
            await running.handle(asked("second message"))
            await running.handle(asked("third message"))
            await running.handle(asked("fourth message"))
            alone = Incoming("spoken alone", CHAT, Source.VOICE)
            await running.handle(Request(alone, 30, False))
            two = Incoming("spoken after two", CHAT, Source.VOICE, earlier=spoken_before)
            await running.handle(Request(two, 30, False))

    asyncio.run(scenario())

    spans = exported.get_finished_spans()
    given = {
        str(held["input.value"]): json.loads(str(held["metadata"]))["earlier_exchanges"]
        for held in (span.attributes or {} for span in spans if span.name == "turn")
    }
    # A written question was given the whole memory of its chat: every earlier question.
    assert given == {
        "first message": 0,
        "second message": 1,
        "third message": 2,
        "fourth message": 3,
        "spoken alone": 0,
        "spoken after two": 2,
    }
    assert "Fjord" not in json.dumps([dict(span.attributes or {}) for span in spans])


def seen(answered: Reply) -> object:
    """All of a reply but the times of its calls."""
    calls = [(c.model, c.input_tokens, c.output_tokens) for c in answered.model_calls]
    return answered.text, answered.spoken, answered.failure, calls


# TRACE-AC5, AC 9
def test_a_trace_that_cannot_be_built_changes_no_reply_and_no_journal_entry(
    home: Path,
    claude: FakeClaude,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    claude.script = lambda body: reply("Done.")

    def fail(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("cannot be built")

    monkeypatch.delenv("PHOENIX_API_KEY", raising=False)
    (without,) = handled(tmp_path, asked("a thought", terminal=True))
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    monkeypatch.setattr(tracing, "redact", fail)
    (broken,) = handled(tmp_path, asked("a thought", terminal=True))

    assert seen(broken) == seen(without)
    assert without.trace_id is None
    assert broken.trace_id is not None
    assert re.fullmatch(r"[0-9a-f]{32}", broken.trace_id)
    first, second = [entry.model_dump(exclude={"at"}) for entry in journal()]
    assert second == first


def of_kind(spans: list[ReadableSpan], kind: str) -> list[ReadableSpan]:
    """The entries of one kind, in the order they began."""
    held = [s for s in spans if (s.attributes or {}).get("openinference.span.kind") == kind]
    return sorted(held, key=lambda span: span.start_time or 0)


def value(span: ReadableSpan, key: str) -> str:
    return str((span.attributes or {}).get(key, ""))


def id_of(span: ReadableSpan) -> int:
    assert span.context is not None
    return int(span.context.span_id)


def parent_of(span: ReadableSpan) -> int | None:
    return span.parent.span_id if span.parent else None


def the_run(spans: list[ReadableSpan]) -> ReadableSpan:
    (run_,) = [span for span in spans if span.name == "turn"]
    return run_


def times(span: ReadableSpan) -> tuple[int, int]:
    return span.start_time or 0, span.end_time or 0


@pytest.fixture
def traced(monkeypatch: pytest.MonkeyPatch, exported: InMemorySpanExporter) -> InMemorySpanExporter:
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    return exported


def handled(folder: Path, *requests_: Request) -> list[Reply]:
    """Answer the requests one after another, and wait for their traces."""

    async def scenario() -> list[Reply]:
        async with service(folder) as running:
            return [await running.handle(request) for request in requests_]

    return asyncio.run(scenario())


# The researchers of the two tasks, told apart by what each is billed.
TASK_TOKENS = {"task-a": 111, "task-b": 222}


def two_tasks(body: Body) -> Body:
    """Two research tasks at once, each with a search, a pause and a page read."""
    if role(body) != "research":
        if tool_results(body):
            return reply("Done.")
        return reply(*(task(f"Do {name}.", call=name) for name in TASK_TOKENS))
    name = next(name for name in TASK_TOKENS if name in json.dumps(body["messages"][0]))
    usage = {"input_tokens": TASK_TOKENS[name], "output_tokens": 20}
    if len(body["messages"]) == 1:
        searched = {**search(name), "input": {"query": f"query of {name}"}}
        return reply(searched, found(name), stop="pause_turn", usage=usage)
    read, page = fetch(name)
    read = {**read, "input": {"url": f"https://example.org/{name}"}}
    return reply(read, page, "A report.", stop="end_turn", usage=usage)


# BREC-AC12, AC 2
def test_what_each_of_two_research_tasks_did_lies_below_its_task(
    home: Path, claude: FakeClaude, traced: InMemorySpanExporter, tmp_path: Path
) -> None:
    claude.script = two_tasks
    claude.linger = 0.05  # so that the other researcher is waiting to ask

    handled(tmp_path, asked("Research two things."))

    # The tasks did overlap: a researcher asked before the other had finished.
    order = [body["messages"][0]["content"] for body in claude.of("research")]
    assert str(order[0]) != str(order[1])
    (spans,) = traces(traced)
    run_ = the_run(spans)
    tasks = {
        name: span
        for name in TASK_TOKENS
        for span in spans
        if span.name == "task" and name in value(span, "input.value")
    }
    assert len(tasks) == 2
    for name, tokens in TASK_TOKENS.items():
        below = [s for s in spans if parent_of(s) == id_of(tasks[name])]
        assert sorted(value(s, "openinference.span.kind") for s in below) == [
            "LLM",
            "LLM",
            "TOOL",
            "TOOL",
        ]
        assert [value(s, "llm.token_count.prompt") for s in of_kind(below, "LLM")] == [
            str(tokens)
        ] * 2
        assert all(name in value(s, "input.value") for s in of_kind(below, "TOOL"))
    below_tasks = {id_of(span) for span in tasks.values()}
    rest = [s for s in spans if s is not run_ and parent_of(s) not in below_tasks]
    assert sorted(value(s, "openinference.span.kind") for s in rest) == [
        "LLM",
        "LLM",
        "TOOL",
        "TOOL",
    ]
    assert {parent_of(s) for s in rest} == {id_of(run_)}


# BREC-AC12, AC 2
def test_a_cancelled_researchers_request_lies_below_its_task(
    home: Path,
    claude: FakeClaude,
    traced: InMemorySpanExporter,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    claude.script = researched
    slow = Slow(monkeypatch)
    slow.hold = True
    slow.let_through = 1  # the researcher's request is held

    async def scenario() -> None:
        async with service(tmp_path) as running:
            asking = asyncio.create_task(running.handle(asked("Research this.")))
            await until(lambda: slow.arrived == 2)
            asking.cancel()
            await asyncio.gather(asking, return_exceptions=True)

    asyncio.run(scenario())

    (spans,) = traces(traced)
    (task_,) = [span for span in spans if span.name == "task"]
    first, under_way = of_kind(spans, "LLM")
    assert parent_of(first) == id_of(the_run(spans))
    assert under_way.status.status_code is StatusCode.ERROR
    assert parent_of(under_way) == id_of(task_)


# BREC-AC12, AC 2
def test_a_call_refused_to_a_researcher_lies_below_its_task(
    home: Path, claude: FakeClaude, traced: InMemorySpanExporter, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        if role(body) == "research":
            return reply("A report.") if tool_results(body) else reply(use("no_such_tool"))
        return reply("Done.") if tool_results(body) else reply(task())

    claude.script = script
    handled(tmp_path, asked("Research this."))

    (spans,) = traces(traced)
    (task_,) = [span for span in spans if span.name == "task"]
    (refused,) = [span for span in spans if span.name == "no_such_tool"]
    assert refused.status.status_code is StatusCode.ERROR
    assert parent_of(refused) == id_of(task_)


# BREC-AC15, AC 6
def test_summary_closing_and_other_requests_have_names_of_their_own(
    home: Path, claude: FakeClaude, traced: InMemorySpanExporter, tmp_path: Path
) -> None:
    def keeps_asking(body: Body) -> Body:
        """Every agent asks for a tool for as long as it may."""
        if closing(body):
            return reply("Closing words.")
        if role(body) == "research":
            return reply(search(), found(), stop="pause_turn")
        return reply(use("current_date_and_time", call=str(len(body["messages"]))))

    def summarized(body: Body) -> Body:
        return reply("SUMMARY") if role(body) == "summary" else keeps_asking(body)

    def one_task(body: Body) -> Body:
        if role(body) == "research":
            return keeps_asking(body)
        return reply("Done.") if tool_results(body) else reply(task())

    def no_closing_reply(body: Body) -> Body | httpx2.Response:
        if not closing(body):
            return keeps_asking(body)
        error = {"type": "invalid_request_error", "message": "refused"}
        return httpx2.Response(400, json={"type": "error", "error": error})

    async def scenario() -> None:
        async with service(tmp_path) as running:
            claude.script = lambda body: reply("Fine.")
            # Sized so that the chat, instructions included, is summarized once in the run.
            for number in range(6):
                await running.handle(asked(f"note-{number} " + "word " * 3_400))
            claude.script = summarized
            await running.handle(asked("Go on."))
            claude.script = one_task
            await running.handle(asked("Research this.", terminal=True))
            claude.script = no_closing_reply
            await running.handle(asked("spoken", voice=True, wait=30))

    asyncio.run(scenario())

    by_question = {
        value(the_run(spans), "input.value").split()[0]: [s.name for s in of_kind(spans, "LLM")]
        for spans in traces(traced)
    }
    assert by_question["Go"] == ["summary-call", *["model-call"] * 10, "closing-call"]
    assert by_question["Research"] == [*["model-call"] * 6, "closing-call", "model-call"]
    assert by_question["spoken"] == [*["model-call"] * 4, "closing-call"]


# BREC-AC1, BREC-AC3, AC 8
def test_the_recorded_calls_are_those_that_got_a_reply(
    home: Path, claude: FakeClaude, traced: InMemorySpanExporter, tmp_path: Path
) -> None:
    def script(body: Body) -> Body | httpx2.Response:
        if role(body) == "research":
            return reply("A report.", usage={"input_tokens": 222, "output_tokens": 2})
        if not tool_results(body):
            usage = {"input_tokens": 111, "output_tokens": 1}
            return reply(task(), use("read_file", call="file"), usage=usage)
        error = {"type": "invalid_request_error", "message": "refused"}
        return httpx2.Response(400, json={"type": "error", "error": error})

    claude.script = script

    (answered,) = handled(tmp_path, asked("a thought", terminal=True))

    assert len(claude.bodies) == 3  # two were answered with a reply
    assert answered.failure is not None
    numbers = [(111, 1), (222, 2)]
    assert [(c.input_tokens, c.output_tokens) for c in answered.model_calls] == numbers
    [entry] = journal()
    assert [(u.input_tokens, u.output_tokens) for u in entry.usage] == numbers


# BREC-AC21, AC 10
def test_the_entry_of_a_run_covers_it_and_holds_question_and_answer(
    home: Path,
    claude: FakeClaude,
    traced: InMemorySpanExporter,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    claude.script = lambda body: reply(f"The key is {PHOENIX_KEY}.")
    slow = Slow(monkeypatch)
    slow.hold = True

    async def scenario() -> tuple[int, int, int]:
        async with service(tmp_path) as running:
            before = time.time_ns()
            first = asyncio.create_task(running.handle(asked("first")))
            await until(lambda: slow.arrived == 1)
            waiting = asyncio.create_task(running.handle(asked(f"second {PHOENIX_KEY}")))
            await asyncio.sleep(0)  # it has arrived and waits for its turn
            released = time.time_ns()
            slow.open()
            await asyncio.gather(first, waiting)
            claude.script = lambda body: reply("cut", stop="max_tokens")
            await running.handle(asked("third"))
        return before, released, time.time_ns()

    before, released, after = asyncio.run(scenario())

    agents = of_kind(all_of(traced), "AGENT")
    runs = {value(span, "input.value").split()[0]: span for span in agents}
    assert sorted(runs) == ["first", "second", "third"]
    second = runs["second"]
    assert before <= (second.start_time or 0) <= released <= (second.end_time or 0) <= after
    for span in all_of(traced):
        assert span.resource.attributes["openinference.project.name"] == "homespeaker"
    assert PHOENIX_KEY not in value(second, "input.value")
    assert value(second, "output.value").startswith("The key is ")
    assert PHOENIX_KEY not in value(second, "output.value")
    assert "output.value" not in (runs["third"].attributes or {})


def all_of(exporter: InMemorySpanExporter) -> list[ReadableSpan]:
    return list(exporter.get_finished_spans())


# BREC-AC22, AC 10
def test_each_call_entry_of_a_run_holds_what_was_asked_and_what_came(
    home: Path, claude: FakeClaude, traced: InMemorySpanExporter, tmp_path: Path
) -> None:
    def numbered(body: Body) -> Body:
        number = len(claude.bodies)
        usage = {"input_tokens": 100 * number, "output_tokens": number}
        return {**researched(body), "usage": usage}

    claude.script = numbered

    handled(tmp_path, asked("Research this."))

    spans = all_of(traced)
    answering, researcher = Settings().brain_model, Settings().researcher_model
    assert [
        tuple(
            value(span, key)
            for key in (
                "llm.model_name",
                "llm.provider",
                "llm.token_count.prompt",
                "llm.token_count.completion",
                "llm.token_count.total",
            )
        )
        for span in of_kind(spans, "LLM")
    ] == [
        (model, "anthropic", str(100 * n), str(n), str(101 * n))
        for n, model in enumerate((answering, researcher, answering), start=1)
    ]
    tools = {value(span, "tool.name"): span for span in of_kind(spans, "TOOL")}
    assert sorted(tools) == ["task", "web_fetch", "web_search"]
    assert "Look it up." in value(tools["task"], "input.value")
    assert value(tools["task"], "output.value") == "REPORTWORD"
    assert "a query" in value(tools["web_search"], "input.value")
    assert "a found page" in value(tools["web_search"], "output.value")
    assert "https://example.org/fetched" in value(tools["web_fetch"], "input.value")
    assert value(tools["web_fetch"], "output.value") == "https://example.org/fetched"


# BREC-AC11, AC 10
def test_search_and_page_results_hold_addresses_and_no_words_of_a_page(
    home: Path, claude: FakeClaude, traced: InMemorySpanExporter, tmp_path: Path
) -> None:
    claude.script = lambda body: reply(
        search(),
        found(text="Title"),
        *fetch(),
        search("3"),
        refused_use("3"),
        "An answer.",
    )

    handled(tmp_path, asked("spoken", voice=True, wait=30))

    searched, read, refused = of_kind(all_of(traced), "TOOL")
    assert value(searched, "output.value") == "Title https://example.org/page"
    assert value(read, "output.value") == "https://example.org/fetched"
    assert value(refused, "output.value") == "max_uses_exceeded"
    assert [s.status.status_code is StatusCode.ERROR for s in (searched, read, refused)] == [
        False,
        False,
        True,
    ]


# BREC-AC17, AC 10
def test_a_request_without_a_reply_is_an_error_entry_without_a_message(
    home: Path,
    claude: FakeClaude,
    traced: InMemorySpanExporter,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    error = {"type": "invalid_request_error", "message": "SECRETWORD was said"}
    claude.script = lambda body: httpx2.Response(400, json={"type": "error", "error": error})
    slow = Slow(monkeypatch)

    async def scenario() -> None:
        async with service(tmp_path) as running:
            await running.handle(asked("failing"))
            slow.close()
            asking = asyncio.create_task(running.handle(asked("cancelled")))
            await until(lambda: slow.arrived == 1)
            asking.cancel()
            await asyncio.gather(asking, return_exceptions=True)

    asyncio.run(scenario())

    entries = of_kind(all_of(traced), "LLM")
    assert len(entries) == 2
    for entry in entries:
        assert entry.status.status_code is StatusCode.ERROR
        assert value(entry, "llm.model_name") == Settings().brain_model
        assert (entry.status.description or "").isidentifier()  # a type's name
        assert "SECRETWORD" not in json.dumps(dict(entry.attributes or {}))


# BREC-AC18, AC 10
def test_failed_refused_and_unfinished_tool_calls_are_errors(
    home: Path,
    claude: FakeClaude,
    traced: InMemorySpanExporter,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    release = threading.Event()
    at_work = threading.Event()

    def tool(registry: object, name: str, arguments: dict[str, object]) -> tuple[str, bool]:
        if name == "current_date_and_time":
            return "broke", True
        at_work.set()
        release.wait(10)
        return "late", False

    monkeypatch.setattr(ToolRegistry, "run", tool)

    def refusing(body: Body) -> Body:
        if tool_results(body):
            return reply("Done.")
        return reply(
            use("current_date_and_time", call="broken"),
            use("read_file", call="file"),
            use("no_such_tool", call="unknown"),
        )

    async def scenario() -> None:
        async with service(tmp_path) as running:
            claude.script = refusing
            await running.handle(asked("first"))
            claude.script = lambda body: reply(use("list_reminders"))
            assert (await running.handle(asked("second", wait=0))).pending
            await until(at_work.is_set)
        release.set()  # leaving the service stopped the run while the tool was at work

    asyncio.run(scenario())

    first, second = traces(traced)
    assert sorted(span.name for span in failed_spans(first)) == [
        "current_date_and_time",
        "no_such_tool",
        "read_file",
    ]
    (unfinished,) = of_kind(second, "TOOL")
    assert unfinished.status.status_code is StatusCode.ERROR


# BREC-AC19, AC 10
def test_each_entry_of_a_run_begins_and_ends_when_what_it_shows_did(
    home: Path,
    claude: FakeClaude,
    traced: InMemorySpanExporter,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = [time.time_ns()]  # moves only when the test moves it
    monkeypatch.setattr(time, "time_ns", lambda: clock[0])
    second = 1_000_000_000
    release = threading.Event()
    at_work = threading.Event()

    def tool(registry: object, name: str, arguments: dict[str, object]) -> tuple[str, bool]:
        if name == "current_date_and_time":
            clock[0] += 2 * second
            return "noon", False
        at_work.set()
        release.wait(10)
        return "late", False

    monkeypatch.setattr(ToolRegistry, "run", tool)

    def answering(body: Body) -> Body:
        clock[0] += second
        return reply("Done.") if tool_results(body) else reply(use("current_date_and_time"))

    async def scenario() -> Reply:
        async with service(tmp_path) as running:
            claude.script = answering
            answered = await running.handle(asked("first"))
            claude.script = lambda body: reply(use("list_reminders"))
            assert (await running.handle(asked("second", wait=0))).pending
            await until(at_work.is_set)
            clock[0] += 5 * second  # the tool is at work this long when the stop comes
        release.set()
        return answered

    answered = asyncio.run(scenario())

    first, cut_short = traces(traced)
    assert [times(span) for span in of_kind(first, "LLM")] == [
        (call.started_ns, call.ended_ns) for call in answered.model_calls
    ]
    assert [end - start for start, end in map(times, of_kind(first, "LLM"))] == [second] * 2
    (ran,) = of_kind(first, "TOOL")
    assert ran.end_time == (ran.start_time or 0) + 2 * second
    (unfinished,) = of_kind(cut_short, "TOOL")
    assert unfinished.end_time == the_run(cut_short).end_time
    assert unfinished.end_time == (unfinished.start_time or 0) + 5 * second


# BREC-AC19, BREC-AC20
def test_what_got_no_end_ends_exactly_with_the_run(clean_env: Path) -> None:
    recorder = RunRecorder(Settings())
    recorder.on_chat_model_start({}, [], run_id=uuid4())
    recorder.on_tool_start({"name": "slow"}, "", run_id=uuid4())
    ended_ns = time.time_ns() + 1

    [request] = recorder.all_model_calls("CancelledError", ended_ns)
    [tool] = recorder.all_tool_calls(ended_ns)

    assert request.ended_ns == tool.ended_ns == ended_ns


# BREC-AC20, AC 10
def test_a_search_or_page_read_lasts_from_its_request_to_its_result(
    home: Path,
    claude: FakeClaude,
    traced: InMemorySpanExporter,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = [time.time_ns()]  # moves only when the test moves it
    monkeypatch.setattr(time, "time_ns", lambda: clock[0])
    read, page = fetch()

    def script(body: Body) -> Body | httpx2.Response:
        clock[0] += 3_000_000_000
        match len(claude.bodies):
            case 1:  # a search answered at once, and a page read still open
                return reply(search(), found(), read, stop="pause_turn")
            case 2:  # the page, and a search that is never answered
                return reply(page, search("3"), stop="pause_turn")
        error = {"type": "invalid_request_error", "message": "refused"}
        return httpx2.Response(400, json={"type": "error", "error": error})

    claude.script = script

    handled(tmp_path, asked("spoken", voice=True, wait=30))

    spans = all_of(traced)
    first, second, third = (times(span) for span in of_kind(spans, "LLM"))
    entries = {value(span, "output.value"): times(span) for span in of_kind(spans, "TOOL")}
    searched = entries["a found page https://example.org/page"]
    fetched = entries["https://example.org/fetched"]
    unanswered = entries["no result"]
    assert searched == first
    assert fetched == (first[0], second[1])
    assert unanswered == (second[0], third[1])


def refused_request(message: str = "refused") -> httpx2.Response:
    error = {"type": "invalid_request_error", "message": message}
    return httpx2.Response(400, json={"type": "error", "error": error})


def runs_by_question(exporter: InMemorySpanExporter) -> dict[str, list[ReadableSpan]]:
    """The spans of each run, under the first word of its question."""
    return {value(the_run(spans), "input.value").split()[0]: spans for spans in traces(exporter)}


# BREC-AC8, AC 5
def test_only_a_run_without_an_answer_is_an_error_with_stage_and_kind(
    home: Path,
    claude: FakeClaude,
    traced: InMemorySpanExporter,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    slow = Slow(monkeypatch)

    refused: list[Body] = []

    def too_long_once(body: Body) -> Body | httpx2.Response:
        """The API calls a request too long, so the chat is summarized and it is asked again."""
        if role(body) == "text" and not refused:
            refused.append(body)
            return refused_request("prompt is too long: SECRETWORD")
        return reply("Done.")

    def wordless_at_the_limit(body: Body) -> Body:
        if closing(body):
            return reply(stop="end_turn")
        return reply(use("current_date_and_time", call=str(len(body["messages"]))))

    async def scenario() -> None:
        async with service(tmp_path) as running:
            claude.script = lambda body: reply("Done.")
            for _ in range(6):  # enough of a chat for some of it to be summarized
                await running.handle(asked("note QUESTIONWORD " + "word " * 2_000))
            claude.script = too_long_once
            await running.handle(asked("answered QUESTIONWORD"))
            claude.script = lambda body: refused_request("SECRETWORD")
            await running.handle(asked("failed QUESTIONWORD"))
            claude.script = wordless_at_the_limit
            await running.handle(asked("limited QUESTIONWORD", voice=True, wait=30))
            claude.script = lambda body: reply("Done.")
            slow.close()
            asking = asyncio.create_task(running.handle(asked("cancelled QUESTIONWORD")))
            await until(lambda: slow.arrived == 1)
            asking.cancel()
            await asyncio.gather(asking, return_exceptions=True)
            slow.close()
            assert (await running.handle(asked("stopped QUESTIONWORD", wait=0))).pending
            await until(lambda: slow.arrived == 1)
        # Without an owner to write to, a voice question is given up as too late.
        monkeypatch.delenv("TELEGRAM_ACCOUNTS")
        async with service(tmp_path) as running:
            slow.close()
            await running.handle(asked("late QUESTIONWORD", voice=True, wait=0.05))

    asyncio.run(scenario())

    runs = runs_by_question(traced)
    statuses = {
        question: (the_run(spans).status.status_code, the_run(spans).status.description)
        for question, spans in runs.items()
    }
    assert statuses == {
        "note": (StatusCode.UNSET, None),
        "answered": (StatusCode.UNSET, None),
        "failed": (StatusCode.ERROR, "brain: AnthropicInvalidRequestError"),
        "limited": (StatusCode.ERROR, "brain: limit"),
        "cancelled": (StatusCode.ERROR, "brain: CancelledError"),
        "stopped": (StatusCode.ERROR, "brain: CancelledError"),
        "late": (StatusCode.ERROR, "brain: TimeoutError"),
    }
    # The request that failed is the one entry marked in the run that answered.
    assert [span.name for span in failed_spans(runs["answered"])] == ["model-call"]


# BREC-AC14, AC 5
def test_only_an_answer_by_a_closing_request_is_marked_as_at_a_limit(
    home: Path, claude: FakeClaude, traced: InMemorySpanExporter, tmp_path: Path
) -> None:
    def keeps_asking(words_at_the_limit: str) -> Any:  # noqa: ANN401
        def script(body: Body) -> Body:
            if closing(body):
                text = (words_at_the_limit,) if words_at_the_limit else ()
                return reply(*text, stop="end_turn")
            return reply(use("current_date_and_time", call=str(len(body["messages"]))))

        return script

    def researcher_at_its_limit(body: Body) -> Body:
        if role(body) == "research":
            if closing(body):
                return reply("A report.")
            return reply(search(), found(), stop="pause_turn")
        return reply("Done.") if tool_results(body) else reply(task())

    async def scenario() -> None:
        async with service(tmp_path) as running:
            claude.script = keeps_asking("Closing words.")
            await running.handle(asked("limited", voice=True, wait=30))
            claude.script = lambda body: reply("Done.")
            await running.handle(asked("early"))
            claude.script = researcher_at_its_limit
            await running.handle(asked("researched"))
            claude.script = keeps_asking("")
            await running.handle(asked("wordless", voice=True, wait=30))

    asyncio.run(scenario())

    runs = {question: the_run(spans) for question, spans in runs_by_question(traced).items()}
    marks = {
        question: json.loads(value(span, "metadata")).get("answered_at_limit")
        for question, span in runs.items()
    }
    assert marks == {"limited": True, "early": None, "researched": None, "wordless": None}
    assert runs["limited"].status.status_code is StatusCode.UNSET
    # The researcher did reach its closing request.
    assert any(closing(body) for body in claude.of("research"))


class Failing(SpanExporter):
    """A Phoenix that cannot be reached or refuses the key."""

    def __init__(self, error: Exception) -> None:
        self.error = error

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        raise self.error


class Held(SpanExporter):
    """A Phoenix that answers only once the test releases it."""

    def __init__(self) -> None:
        self.release = threading.Event()

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        self.release.wait(30)
        return SpanExportResult.SUCCESS


@pytest.mark.parametrize(
    "phoenix",
    [
        Failing(urllib.error.URLError("unreachable")),
        Failing(urllib.error.HTTPError("", 401, "refused", Message(), None)),
        Held(),
    ],
    ids=["unreachable", "refuses the key", "never answers"],
)
# BREC-AC16, AC 9
def test_an_undelivered_trace_changes_no_reply_and_no_journal_entry(
    home: Path,
    claude: FakeClaude,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    phoenix: SpanExporter,
) -> None:
    claude.script = lambda body: reply("Done.")
    monkeypatch.setattr(tracing, "make_exporter", lambda settings: phoenix)
    monkeypatch.setattr(tracing, "SEND_TIMEOUT_SECONDS", 0.05)

    monkeypatch.delenv("PHOENIX_API_KEY", raising=False)
    (without,) = handled(tmp_path, asked("a thought", terminal=True))
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    try:
        (undelivered,) = handled(tmp_path, asked("a thought", terminal=True))
    finally:
        if isinstance(phoenix, Held):
            phoenix.release.set()

    assert seen(undelivered) == seen(without)
    assert without.trace_id is None
    assert undelivered.trace_id is not None
    assert re.fullmatch(r"[0-9a-f]{32}", undelivered.trace_id)
    first, second = [entry.model_dump(exclude={"at"}) for entry in journal()]
    assert second == first


# BREC-AC16, AC 9
def test_no_reply_waits_for_a_trace(
    home: Path, claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    claude.script = lambda body: reply("Done.")
    phoenix = Held()
    monkeypatch.setattr(tracing, "make_exporter", lambda settings: phoenix)
    monkeypatch.setattr(tracing, "SEND_TIMEOUT_SECONDS", 30.0)
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)

    async def scenario() -> list[str]:
        # One thread for the journal: a trace that waited in it would hold up the reply.
        asyncio.get_running_loop().set_default_executor(ThreadPoolExecutor(max_workers=1))
        async with service(tmp_path) as running:
            try:
                async with asyncio.timeout(10):
                    first = await running.handle(asked("first", terminal=True))
                    second = await running.handle(asked("second", terminal=True))
                assert not phoenix.release.is_set()
            finally:
                phoenix.release.set()
        return [first.text, second.text]

    assert asyncio.run(scenario()) == ["Done.", "Done."]


# BREC-AC6, AC 11
def test_nothing_is_sent_to_langsmith(
    home: Path, claude: FakeClaude, monkeypatch: pytest.MonkeyPatch
) -> None:
    switches = ("LANGSMITH_TRACING_V2", "LANGCHAIN_TRACING_V2")
    for name in (*switches, "LANGSMITH_TRACING", "LANGCHAIN_TRACING"):
        monkeypatch.setenv(name, "true")
    monkeypatch.setenv("LANGSMITH_API_KEY", "lsv2-fake")
    # LangSmith remembers what it read of the environment.
    forget = langsmith_utils.get_env_var.cache_clear  # type: ignore[attr-defined]
    forget()
    sent_to: list[object] = []

    def record(*arguments: object, **keywords: object) -> None:
        sent_to.append(arguments)
        raise requests.ConnectionError

    monkeypatch.setattr(requests.Session, "request", record)

    async def scenario() -> None:
        running = asyncio.create_task(run(Settings()))
        await serving()
        reply_ = await ask(Incoming("Hello.", CHAT, Source.TELEGRAM))
        assert reply_.failure is None
        await asyncio.sleep(0.5)
        running.cancel()
        await asyncio.gather(running, return_exceptions=True)

    try:
        asyncio.run(scenario())
    finally:
        forget()

    assert sent_to == []


# BREC-AC7, TGB-AC11, JRN-AC1, AC 11
def test_no_name_in_any_line_or_trace_and_no_words_above_debug(
    home: Path,
    claude: FakeClaude,
    exported: InMemorySpanExporter,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    caplog.set_level(logging.DEBUG)

    async def scenario() -> None:
        running = asyncio.create_task(run(Settings()))
        await serving()
        chat = f"chat-{ACCOUNT}-{CHAT}"
        claude.script = lambda body: reply("ANSWERWORD")
        await ask(Incoming("QUESTIONWORD one", chat, Source.TELEGRAM))
        async with brain(Settings().data_dir / "brain") as home_:
            home_.assistant.reminders.add(chat, "QUESTIONWORD two", datetime.now(UTC))
        claude.script = lambda body: reply("ANSWERWORD", stop="max_tokens")
        failed = await ask(Incoming("QUESTIONWORD three", chat, Source.TELEGRAM), wait_seconds=30)
        assert failed.failure is not None
        claude.script = lambda body: reply("ANSWERWORD")
        await ask(Incoming("QUESTIONWORD four", chat, Source.TELEGRAM), wait_seconds=0)
        # The reminder is sent, so that its lines are among those searched below.
        await until(
            lambda: any(m.text.startswith("Reminder:") for _, m in outbox.waiting(Settings()))
        )
        running.cancel()
        await asyncio.gather(running, return_exceptions=True)

    asyncio.run(scenario())

    lines = [record.getMessage() for record in caplog.records]
    spans = json.dumps(
        [
            [span.name, dict(span.attributes or {}), span.status.description]
            for span in exported.get_finished_spans()
        ]
    )
    assert exported.get_finished_spans()
    assert [line for line in lines if CHAT in line or ACCOUNT in line] == []
    assert CHAT not in spans
    assert ACCOUNT not in spans
    above = [r.getMessage() for r in caplog.records if r.levelno >= logging.INFO]
    written = "".join(e.model_dump_json() for e in journal())
    assert journal()
    for word in ("QUESTIONWORD", "ANSWERWORD", ACCOUNT, CHAT):
        assert word not in written
        assert not [line for line in above if word in line]


# BREC-AC1, BREC-AC3, AC 12
def test_the_calls_of_a_task_are_in_its_own_entry_and_nowhere_else(
    home: Path, claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def script(body: Body) -> Body:
        # The tasks' requests are billed a number of their own, to tell them apart.
        task_call = role(body) == "background"
        usage = {"input_tokens": 777 if task_call else 10, "output_tokens": 20}
        if task_call and "failing" in str(body["messages"][0]):
            return reply("half", stop="max_tokens", usage=usage)
        if task_call:
            if tool_results(body):
                return reply("Done.", usage=usage)
            return reply(use("current_date_and_time"), usage=usage)
        if has_result(body["messages"][-1]):
            return reply("Started.", usage=usage)
        return reply(start("alpha"), start("failing"), usage=usage)

    claude.script = script
    gate = Gate(monkeypatch)

    async def scenario() -> Reply:
        released = gate.hold(lambda body: role(body) == "text" and bool(tool_results(body)))
        async with service(tmp_path) as running:
            asking = asyncio.create_task(running.handle(asked("Do both.")))
            # Both tasks have had their replies before the message is replied to.
            await until(lambda: len(journal()) == 2)
            released.set()
            reply_ = await asking
            await settled()
            return reply_

    result = asyncio.run(scenario())

    assert [call.input_tokens for call in result.model_calls] == [10, 10]
    entries = journal()
    assert [entry.source for entry in entries] == ["Telegram", "Telegram"]
    assert sorted((len(entry.usage), entry.failed_stage or "") for entry in entries) == [
        (1, "brain"),
        (2, ""),
    ]
    assert {usage.input_tokens for entry in entries for usage in entry.usage} == {777}


# BREC-AC3, AC 12
def test_a_cancelled_task_is_journalled_once_if_it_ran(
    home: Path, claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def script(body: Body) -> Body:
        if role(body) == "background":
            usage: Body = {"input_tokens": 777, "output_tokens": 20}
            if tool_results(body):
                return reply("Done.", usage=usage)
            return reply(use("current_date_and_time"), usage=usage)
        message, done = turn(body)
        if "drop" in message and not done:
            return reply(cancel(1), cancel(3))
        return chat_and_tasks(body)

    claude.script = script
    gate = Gate(monkeypatch)

    def second(body: Body) -> bool:
        return role(body) == "background" and bool(tool_results(body))

    async def scenario() -> None:
        released = gate.hold(second)
        async with service(tmp_path) as running:
            await running.handle(asked("start:alpha start:beta"))
            await until(lambda: len(gate.of(second)) == 2)  # each has one reply
            await running.handle(asked("start:gamma"))  # it waits
            await running.handle(asked("drop"))
            await until(lambda: len(journal()) == 1)
            [entry] = journal()
            assert (entry.source, entry.failed_stage, entry.cause) == ("Telegram", None, None)
            assert [usage.input_tokens for usage in entry.usage] == [777]
            released.set()
            await settled()

    asyncio.run(scenario())

    # The one that was left to go on added its own entry, and nothing else did.
    assert sorted(len(entry.usage) for entry in journal()) == [1, 2]


# BREC-AC9, AC 12
def test_a_task_lost_in_a_crash_is_journalled_once_at_the_next_start(
    home: Path, claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-fake")
    # Two tasks at work after two replies each, and one that only waits.
    killed_with_tasks(monkeypatch, replies=2)
    assert journal() == []

    # And one whose run had ended, with its entry not yet added.
    store = TaskStore(Settings().data_dir / "brain" / "tasks.sqlite")
    ended = store.add("chat-3", "trains", "tell me about trains", "find out about trains")
    assert ended is not None
    assert store.begin(ended, datetime.now(UTC))
    store.add_call(ended, ModelCall("claude-sonnet-5", 555, 20, 1, 2))
    assert store.end(ended, about("trains"), None)

    async def start_and_stop() -> None:
        async with service_on_socket():
            pass

    asyncio.run(start_and_stop())

    entries = journal()
    assert [(e.source, e.failed_stage, e.cause) for e in entries] == [("Telegram", None, None)] * 3
    assert sorted([usage.input_tokens for usage in e.usage] for e in entries) == [
        [555],
        [777, 777],
        [777, 777],
    ]
    asyncio.run(start_and_stop())
    assert len(journal()) == 3


@pytest.mark.parametrize("month", ["has room", "is full"])
# BREC-AC24, AC 7
def test_a_tasks_entry_is_added_once_the_journal_takes_it(
    home: Path,
    claude: FakeClaude,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    month: str,
) -> None:
    claude.script = chat_and_tasks
    tried = sending(monkeypatch)
    # The outbox takes nothing either, so that the task is still to be tried later.
    out = blocked("outbox")

    async def scenario() -> None:
        async with service(tmp_path) as running:
            if month == "is full":
                Journal(Settings()).record("speaker")
                with monkeypatch.context() as full:
                    full.setattr(journal_module, "MAX_FILE_BYTES", 0)
                    await running.handle(asked("start:boats"))
                    await until(lambda: tried)
            else:
                folder = blocked("journal")
                await running.handle(asked("start:boats"))
                await until(lambda: tried)
                await tried_again(running, lambda: len(tried) >= 2)
                folder.unlink()
            out.unlink()
            await tried_again(running, lambda: not tasks_kept())
            running.settle_ended_tasks()
            expected = "speaker" if month == "is full" else "Telegram"
            assert [entry.source for entry in journal()] == [expected]

    asyncio.run(scenario())

    assert len(journal()) == 1


# BREC-AC25, AC 7
def test_a_tasks_entry_holds_the_calls_that_the_kept_tasks_did_not_take(
    home: Path, claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def script(body: Body) -> Body:
        if role(body) != "background":
            return chat_and_tasks(body)
        usage = {"input_tokens": 777, "output_tokens": 20}
        if tool_results(body):
            return reply("All about boats.", usage=usage)
        return reply(use("current_date_and_time"), usage=usage)

    def full(store: TaskStore, number: int, call: ModelCall) -> None:
        msg = "database or disk is full"
        raise sqlite3.OperationalError(msg)

    claude.script = script
    monkeypatch.setattr(TaskStore, "add_call", full)

    async def scenario() -> None:
        async with service(tmp_path) as running:
            await running.handle(asked("start:boats"))
            await settled()
            [entry] = journal()
            assert [usage.input_tokens for usage in entry.usage] == [777, 777]
            assert entry.failed_stage is None

    asyncio.run(scenario())

    assert [message.text for _, message in outbox.waiting(Settings())] == [about("boats")]


@pytest.mark.parametrize("run_", ["ran", "could not begin"])
# BREC-AC9, AC 7
def test_a_start_adds_the_entry_that_a_stop_could_not_write(
    home: Path, claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, run_: str
) -> None:
    claude.script = chat_and_tasks
    tried = sending(monkeypatch)
    folder = blocked("journal")
    if run_ == "could not begin":

        def full(store: TaskStore, number: int, now: datetime, trace_id: str | None) -> bool:
            msg = "database or disk is full"
            raise sqlite3.OperationalError(msg)

        monkeypatch.setattr(TaskStore, "begin", full)

    async def scenario() -> None:
        async with brain(tmp_path) as home_:
            running = BrainService(home_.assistant)
            await running.handle(asked("start:boats"))
            await until(lambda: tried)
            await running.close(grace=1)
            folder.unlink()
            for _ in range(2):  # the second start finds nothing to add
                running = BrainService(home_.assistant)
                await running.recover_tasks()
                await running.close()
                [entry] = journal()
                if run_ == "ran":
                    assert (len(entry.usage), entry.cause) == (1, None)
                else:
                    assert (len(entry.usage), entry.cause) == (0, "OperationalError")
                    assert entry.failed_stage == "brain"

    asyncio.run(scenario())


@pytest.mark.parametrize("fail_from", ["before the task ends", "after its end is kept"])
# BREC-B10, BREC-B31, BTASK-B27, AC 7
def test_a_stop_while_the_kept_tasks_take_no_write_leaves_one_entry_of_a_task(
    home: Path, claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fail_from: str
) -> None:
    claude.script = chat_and_tasks
    gate, disk, tried = Gate(monkeypatch), Disk(monkeypatch), sending(monkeypatch)

    async def scenario() -> None:
        work = gate.hold(of_task())
        async with brain(tmp_path) as home_:
            running = BrainService(home_.assistant)
            await running.handle(asked("start:boats"))
            await until(lambda: gate.of(of_task()))
            if fail_from == "before the task ends":
                disk.takes = "reads"
                work.set()
                await until(lambda: tried)
            else:  # the journal takes nothing until the kept tasks have stopped taking writes
                folder = blocked("journal")
                work.set()
                await until(lambda: tried)
                disk.takes = "reads"
                folder.unlink()
            await running.close(grace=1)
            # The journal takes entries, so it has this one, whatever the kept tasks take.
            [written] = journal()
            assert (written.source, len(written.usage)) == ("Telegram", 1)
            disk.takes = "everything"
            running = BrainService(home_.assistant)
            await running.recover_tasks()
            await running.close()
            assert journal() == [written]

    asyncio.run(scenario())


# BREC-B4, BREC-B10, AC 7
def test_a_task_that_could_not_begin_is_journalled_once_where_its_mark_was_not_kept(
    home: Path, claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def full(*_: object) -> bool:
        msg = "database or disk is full"
        raise sqlite3.OperationalError(msg)

    claude.script = chat_and_tasks
    tried = sending(monkeypatch)
    # The message cannot be left, so the task is still kept when the service starts again.
    out = blocked("outbox")

    async def scenario() -> None:
        async with brain(tmp_path) as home_:
            running = BrainService(home_.assistant)
            with monkeypatch.context() as disk:
                # The kept tasks take the end, but neither the start nor the entry's mark.
                disk.setattr(TaskStore, "begin", full)
                disk.setattr(TaskStore, "mark_journalled", full)
                await running.handle(asked("start:boats"))
                await until(lambda: tried)
                await running.close(grace=1)
            [written] = journal()
            assert (written.cause, written.failed_stage) == ("OperationalError", "brain")
            out.unlink()
            running = BrainService(home_.assistant)
            await running.recover_tasks()
            await running.close()
            assert journal() == [written]

    asyncio.run(scenario())


# TGB-B9
def test_a_failed_task_journalled_after_the_morning_summary_is_told_the_next_morning(
    home: Path, claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def script(body: Body) -> Body:
        if role(body) == "background":
            return reply("half", stop="max_tokens")  # no answer, so the task fails
        return chat_and_tasks(body)

    claude.script = script
    gate = Gate(monkeypatch)
    zone = ZoneInfo(Settings().timezone)
    today = datetime.now(zone).date()
    clock = [datetime(today.year, today.month, today.day, 9, tzinfo=zone)]
    began = clock[0] - timedelta(hours=9, minutes=1)  # a minute before the day began
    sent: list[str] = []

    async def send(text: str) -> None:
        sent.append(text)

    async def scenario() -> None:
        watch = Watch(Settings(), Journal(Settings()), send, now=lambda: clock[0])
        work = gate.hold(of_task())
        async with brain(tmp_path) as home_:
            running = BrainService(replace(home_.assistant, now=lambda: began))
            await running.handle(asked("start:boats"))
            await until(lambda: gate.of(of_task()))
            await watch.check()  # 9:00, and the task is still at work
            work.set()
            await settled()
            await running.close()
        [entry] = journal()
        clock[0] = entry.at.astimezone(zone).replace(hour=9, minute=0) + timedelta(days=1)
        await watch.check()

    asyncio.run(scenario())

    assert sent == ["Yesterday 1 of 1 questions failed:\n• Telegram, brain: NoAnswerError (1x)"]


# TGB-B10, BREC-B10, AC 7
def test_a_task_journalled_in_the_month_after_it_began_counts_there_and_only_once(
    home: Path, claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def script(body: Body) -> Body:
        if role(body) == "background":  # 2 dollars of input
            usage = {"input_tokens": 1_000_000, "output_tokens": 20}
            return reply("All about boats.", usage=usage)
        return chat_and_tasks(body)

    def full(*_: object) -> None:
        msg = "database or disk is full"
        raise sqlite3.OperationalError(msg)

    claude.script = script
    monkeypatch.setenv("SPEAKER_SPEND_ALERTS", "1")
    zone = ZoneInfo(Settings().timezone)
    month = datetime.now(zone).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    began = month - timedelta(minutes=1)  # before midnight at the end of a month
    tried = sending(monkeypatch)
    # The message cannot be left, so the task is still kept when the service starts again.
    out = blocked("outbox")
    sent: list[str] = []

    async def send(text: str) -> None:
        sent.append(text)

    async def scenario() -> None:
        async with brain(tmp_path) as home_:
            running = BrainService(replace(home_.assistant, now=lambda: began))
            with monkeypatch.context() as disk:
                disk.setattr(TaskStore, "mark_journalled", full)
                await running.handle(asked("start:boats"))
                await until(lambda: tried)
                await running.close(grace=1)
            watch = Watch(Settings(), Journal(Settings()), send, now=lambda: datetime.now(UTC))
            await watch.check()
            [message] = sent
            assert "$2.00 this month" in message
            [written] = journal()
            out.unlink()
            running = BrainService(home_.assistant)  # a start in the new month
            await running.recover_tasks()
            await running.close()
            assert journal() == [written]

    asyncio.run(scenario())


# BREC-AC8, BREC-AC10, TRACE-AC1, TRACE-AC4, AC 12
def test_a_task_is_a_trace_of_its_own(
    home: Path,
    claude: FakeClaude,
    exported: InMemorySpanExporter,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    gate = Gate(monkeypatch)

    def gamma(body: Body) -> bool:
        return role(body) == "background" and "about gamma" in str(body["messages"])

    def script(body: Body) -> Body:
        if role(body) == "background" and "about beta" in str(body["messages"]):
            return reply("half", stop="max_tokens")
        if role(body) == "text" and "drop-it" in turn(body)[0] and not turn(body)[1]:
            return reply(cancel(3))
        return chat_and_tasks(body)

    claude.script = script

    async def scenario() -> None:
        gate.hold(gamma)  # never released: it is cancelled
        async with service(tmp_path) as running:
            await running.handle(asked("start:alpha start:beta"))
            await settled()
            await running.handle(asked("start:gamma"))
            await until(lambda: gate.of(gamma))
            await running.handle(asked("drop-it"))
            await settled()

    asyncio.run(scenario())

    # Each run's input, and what the run shows as its failure.
    turns = [span for span in exported.get_finished_spans() if span.name == "turn"]
    runs = {value(span, "input.value"): span.status.description for span in turns}
    assert runs == {
        "start:alpha start:beta": None,
        "start:gamma": None,
        "drop-it": None,
        "Background task: find out about alpha": None,
        "Background task: find out about beta": "brain: NoAnswerError",
        "Background task: find out about gamma": "brain: CancelledError",
    }
    for span in turns:
        failed = span.status.description is not None
        assert (span.status.status_code is StatusCode.ERROR) == failed
    held = [json.loads(value(span, "metadata")) for span in turns]
    assert {metadata["source"] for metadata in held} == {"telegram"}
    # The tasks are what the brain journals here, so both hold the same cost.
    of_tasks = [
        metadata["cost_usd"]
        for span, metadata in zip(turns, held, strict=True)
        if value(span, "input.value").startswith("Background task: ")
    ]
    assert sum(of_tasks) == pytest.approx(entries_cost(journal()))
    assert sum(of_tasks) > 0


# A trace id and an entry id with letters, so that capitals are another text.
TRACE_ID = "ab" * 16
ENTRY_ID = "cd" * 8
CONTEXT = f"00-{TRACE_ID}-{ENTRY_ID}-01"
SESSION = "ef" * 16


def named_context(trace_digit: str) -> str:
    """A trace context of its own for each digit."""
    return f"00-{trace_digit * 32}-{trace_digit * 16}-01"


def runs_by_input(exporter: InMemorySpanExporter) -> dict[str, ReadableSpan]:
    """The own entry of each run, by the question of its trace."""
    return {
        value(span, "input.value"): span
        for span in exporter.get_finished_spans()
        if span.name == "turn"
    }


def trace_of(span: ReadableSpan) -> int:
    assert span.context is not None
    return int(span.context.trace_id)


def sessions_held(exporter: InMemorySpanExporter) -> list[str]:
    return [
        value(span, "session.id")
        for span in exporter.get_finished_spans()
        if "session.id" in (span.attributes or {})
    ]


# BREC-AC4, TRACE-AC6, AC 2, AC 3
def test_a_run_of_a_message_with_a_trace_context_joins_that_trace(
    home: Path,
    claude: FakeClaude,
    traced: InMemorySpanExporter,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    claude.script = lambda body: reply("Done.")
    slow = Slow(monkeypatch)

    def message(text: str, digit: str) -> Incoming:
        return Incoming(text, CHAT, Source.TELEGRAM, trace_context=named_context(digit))

    async def scenario() -> None:
        async with service_on_socket():
            await ask(message("answered", "1"))
            claude.script = lambda body: reply("cut", stop="max_tokens")
            await ask(message("failing", "2"))
            slow.hold = True
            before = slow.arrived
            cancelled = asyncio.create_task(ask(message("cancelled", "3")))
            await until(lambda: slow.arrived > before)
            cancelled.cancel()
            await asyncio.gather(cancelled, return_exceptions=True)
            await until(lambda: len(runs_by_input(traced)) == 3)
            slow.open()
            claude.script = lambda body: reply("Done.")
            await ask(Incoming("plain", CHAT, Source.TELEGRAM))
            await until(lambda: len(runs_by_input(traced)) == 4)

    asyncio.run(scenario())

    runs = runs_by_input(traced)
    assert len([s for s in traced.get_finished_spans() if s.name == "turn"]) == 4
    for text, digit in (("answered", "1"), ("failing", "2"), ("cancelled", "3")):
        own = runs[text]
        assert trace_of(own) == int(digit * 32, 16)
        assert parent_of(own) == int(digit * 16, 16)
        assert (own.status.status_code is StatusCode.ERROR) == (text != "answered")
    assert parent_of(runs["plain"]) is None
    assert trace_of(runs["plain"]) not in {
        trace_of(runs[t]) for t in ("answered", "failing", "cancelled")
    }


async def ask_raw(message: dict[str, object]) -> Reply:
    """Send a message as another program might, with values that `Incoming` does not allow."""
    reader, writer = await asyncio.open_unix_connection(socket_path())
    try:
        incoming = {"conversation": CHAT, "source": "telegram", **message}
        writer.write(json.dumps({"incoming": incoming}).encode() + b"\n")
        await writer.drain()
        return reply_from_line(await reader.readline())
    finally:
        writer.close()


# BREC-AC26, AC 9
def test_an_unusable_trace_context_or_session_name_is_left_out(
    home: Path, claude: FakeClaude, traced: InMemorySpanExporter
) -> None:
    claude.script = lambda body: reply("Done.")
    contexts: dict[str, object] = {
        "trace of zeros": f"00-{'0' * 32}-{ENTRY_ID}-01",
        "entry of zeros": f"00-{TRACE_ID}-{'0' * 16}-01",
        "other version": f"01-{TRACE_ID}-{ENTRY_ID}-01",
        "blanks": f" {CONTEXT} ",
        "capitals": f"00-{TRACE_ID.upper()}-{ENTRY_ID}-01",
        "number": 5,
        "list": [CONTEXT],
        "object": {"traceparent": CONTEXT},
    }
    names: dict[str, object] = {
        "capital name": SESSION.upper(),
        "spaced name": f"{SESSION} ",
        "number name": 7,
        "list name": [SESSION],
    }
    messages = [{"text": text, "trace_context": given} for text, given in contexts.items()]
    messages += [
        {"text": text, "trace_context": CONTEXT, "session_name": given}
        for text, given in names.items()
    ]

    async def scenario() -> list[Reply]:
        async with service_on_socket():
            answers = [await ask_raw(message) for message in messages]
            await until(lambda: len(runs_by_input(traced)) == len(messages))
            return answers

    answers = asyncio.run(scenario())

    assert {(answer.text, answer.failure) for answer in answers} == {("Done.", None)}
    runs = runs_by_input(traced)
    for text in contexts:
        assert parent_of(runs[text]) is None, text
        assert trace_of(runs[text]) != int(TRACE_ID, 16), text
    for text in names:
        assert trace_of(runs[text]) == int(TRACE_ID, 16), text
        assert parent_of(runs[text]) == int(ENTRY_ID, 16), text
    assert sessions_held(traced) == []


# TRACE-AC9, AC 5
def test_the_run_of_a_spoken_question_is_in_the_named_session(
    home: Path, claude: FakeClaude, traced: InMemorySpanExporter, tmp_path: Path
) -> None:
    claude.script = lambda body: reply("Done.")
    # No part of the turn is sent. Nobody waits, so the brain journals the question.
    incoming = Incoming("spoken", CHAT, Source.VOICE, session_name=SESSION)

    handled(tmp_path, Request(incoming, 0))

    own = runs_by_input(traced)["spoken"]
    assert value(own, "session.id") == SESSION
    others = [
        [
            span.name,
            {key: held for key, held in (span.attributes or {}).items() if key != "session.id"},
            span.status.description,
        ]
        for span in traced.get_finished_spans()
    ]
    assert SESSION not in json.dumps(others)
    assert journal()
    assert SESSION not in "".join(entry.model_dump_json() for entry in journal())
    assert claude.bodies
    assert SESSION not in json.dumps(claude.bodies)


# TRACE-AC10, AC 3
def test_a_background_task_and_a_telegram_message_are_in_no_session(
    home: Path, claude: FakeClaude, traced: InMemorySpanExporter, tmp_path: Path
) -> None:
    claude.script = chat_and_tasks
    incoming = Incoming(
        "start:alpha", CHAT, Source.TELEGRAM, trace_context=CONTEXT, session_name=SESSION
    )

    async def scenario() -> None:
        async with service(tmp_path) as running:
            await running.handle(Request(incoming))
            await settled()
            await running.handle(asked("hello"))

    asyncio.run(scenario())

    runs = runs_by_input(traced)
    # The message itself has both, which the task it started does not take over.
    assert trace_of(runs["start:alpha"]) == int(TRACE_ID, 16)
    assert value(runs["start:alpha"], "session.id") == SESSION
    task_run = runs["Background task: find out about alpha"]
    assert parent_of(task_run) is None
    assert trace_of(task_run) != int(TRACE_ID, 16)
    assert "session.id" not in (task_run.attributes or {})
    assert "session.id" not in (runs["hello"].attributes or {})


# TRACE-AC10, AC 3
def test_a_question_of_think_is_a_trace_of_its_own_in_no_session(
    home: Path, claude: FakeClaude, traced: InMemorySpanExporter
) -> None:
    claude.script = lambda body: reply("Done.")

    async def scenario() -> int:
        async with service_on_socket():
            # The command runs an event loop of its own, so it gets its own thread.
            code = await asyncio.to_thread(cli.main, ["think", "a thought"])
            await until(lambda: "a thought" in runs_by_input(traced))
            return code

    assert asyncio.run(scenario()) == cli.EXIT_OK

    assert parent_of(runs_by_input(traced)["a thought"]) is None
    assert sessions_held(traced) == []
