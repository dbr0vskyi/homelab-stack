"""What is recorded of a run of the brain (brain-records.spec.md)."""

from __future__ import annotations

import asyncio
import json
import logging
import shutil
import tempfile
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx2
import pytest
import requests
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, LLMResult
from langsmith import utils as langsmith_utils
from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from homespeaker import outbox, tracing
from homespeaker.agent_evaluation import PRICES
from homespeaker.brain.client import ask
from homespeaker.brain.messages import Incoming, Reply, Request, Source
from homespeaker.brain.recorder import RunRecorder
from homespeaker.brain.service import BrainService, run
from homespeaker.brain.tasks import TaskStore
from homespeaker.journal import Entry, Journal
from homespeaker.records import ModelCall
from homespeaker.settings import Settings
from tests.fake_claude_brain import (
    Block,
    Body,
    FakeClaude,
    brain,
    closing,
    found,
    moving_clock,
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
    Gate,
    about,
    cancel,
    chat_and_tasks,
    has_result,
    settled,
    start,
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
        self._open = asyncio.Event()
        answer = httpx2.AsyncHTTPTransport.handle_async_request

        async def held(transport: object, request: httpx2.Request) -> httpx2.Response:
            self.arrived += 1
            if self.hold and self.arrived > self.let_through:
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
def test_a_waited_reply_holds_every_call_and_is_not_journalled(
    home: Path, claude: FakeClaude
) -> None:
    claude.script = billed

    async def scenario() -> Reply:
        async with service_on_socket():
            return await ask(Incoming("Research this.", CHAT, Source.TELEGRAM))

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


# BREC-AC11, AC 4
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
    requests_ = sorted(
        (span for span in run_ if span.name == "model-call"), key=lambda span: span.start_time or 0
    )
    assert [(span.attributes or {})["llm.model_name"] for span in requests_] == [
        brain_model,
        *[researcher] * 6,
        brain_model,
    ]
    assert len(failed_spans(requests_)) == 1


# BREC-AC1, BREC-AC3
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


# BREC-AC8, BREC-AC10, AC 12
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

    # Each run's input, and whether the run shows as failed.
    runs = {
        str((span.attributes or {})["input.value"]): span.status.status_code is StatusCode.ERROR
        for span in exported.get_finished_spans()
        if span.name == "turn"
    }
    assert runs == {
        "start:alpha start:beta": False,
        "start:gamma": False,
        "drop-it": False,
        "Background task: find out about alpha": False,
        "Background task: find out about beta": True,
        "Background task: find out about gamma": True,
    }
