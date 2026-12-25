"""Tests of the brain's background tasks (docs/specs/brain-tasks.spec.md)."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import sqlite3
import tempfile
import threading
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager, closing
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx2
import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from homespeaker import outbox, tracing
from homespeaker.brain import service as brain_service
from homespeaker.brain.assistant import Assistant
from homespeaker.brain.client import ask
from homespeaker.brain.messages import Incoming, Reply, Request, Source
from homespeaker.brain.service import NOT_FINISHED, BrainService
from homespeaker.brain.tasks import Task, TaskStore
from homespeaker.journal import Entry, Journal
from homespeaker.marked.answers import Details
from homespeaker.records import ModelCall
from homespeaker.settings import Settings
from homespeaker.unanswered import WayIn
from tests.fake_claude_brain import (
    Block,
    Body,
    FakeClaude,
    brain,
    found,
    reply,
    role,
    search,
    sent,
    service_on_socket,
    system_text,
    task,
    tool_names,
    tool_results,
    use,
)

NOW = datetime(2027, 1, 31, 8, 30, tzinfo=UTC)
TOO_LONG = "\n[This was too long to keep whole.]"
COULD_NOT_DO = "Sorry, I could not do that task."
AT_LIMIT = "A limit was reached, so this answer may be incomplete."


@pytest.fixture
def claude(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> FakeClaude:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-fake")
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(clean_env / "data"))
    fake = FakeClaude(monkeypatch)
    fake.script = chat_and_tasks
    return fake


class Gate:
    """Holds the requests that a test names until it releases them. It keeps every body."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.asked: list[Body] = []
        self._held: list[tuple[Callable[[Body], bool], asyncio.Event]] = []
        answer = httpx2.AsyncHTTPTransport.handle_async_request

        async def held(transport: object, request: httpx2.Request) -> httpx2.Response:
            body = json.loads(request.content)
            self.asked.append(body)
            for match, released in self._held:
                if match(body):
                    await released.wait()
                    break
            return await answer(transport, request)  # type: ignore[arg-type]

        monkeypatch.setattr(httpx2.AsyncHTTPTransport, "handle_async_request", held)

    def hold(self, match: Callable[[Body], bool]) -> asyncio.Event:
        """Hold what matches, until the event that is returned is set."""
        released = asyncio.Event()
        self._held.append((match, released))
        return released

    def of(self, match: Callable[[Body], bool]) -> list[Body]:
        return [body for body in self.asked if match(body)]


@pytest.fixture
def gate(claude: FakeClaude, monkeypatch: pytest.MonkeyPatch) -> Gate:
    return Gate(monkeypatch)


def of_task(word: str = "") -> Callable[[Body], bool]:
    """Whether a request is one of a background task whose text holds `word`."""
    return lambda body: role(body) == "background" and word in json.dumps(body["messages"][0])


def current(word: str) -> Callable[[Body], bool]:
    """Whether the last message of a request holds `word`."""
    return lambda body: word in json.dumps(body["messages"][-1])


def start(name: str, request: str | None = None) -> Block:
    arguments: dict[str, object] = {
        "name": name,
        "request": request or f"tell me about {name}",
        "task": f"find out about {name}",
    }
    return use("start_background_task", arguments, call=name)


def has_result(message: Body) -> bool:
    content = message["content"]
    return isinstance(content, list) and any(block["type"] == "tool_result" for block in content)


def chat_and_tasks(body: Body) -> Body:
    """A chat message with `start:<name>` starts that task; a task answers about its name."""
    if role(body) == "background":
        subject = re.findall(r"find out about (\w+)", json.dumps(body["messages"][0]))
        return reply(f"All about {subject[0]}.")
    messages = body["messages"]
    now = max(n for n, m in enumerate(messages) if m["role"] == "user" and not has_result(m))
    names = re.findall(r"start:(\w+)", json.dumps(messages[now]))
    done = sum(has_result(message) for message in messages[now:])
    # One a reply: the calls of one reply run in no fixed order.
    if done < len(names):
        return reply(start(names[done]))
    return reply("I have started it." if names else "An answer.")


def said(body: Body) -> list[str]:
    """What the model had said before, as each of its earlier messages reads."""
    texts = []
    for message in body["messages"]:
        content = message["content"]
        if message["role"] != "assistant":
            continue
        if not isinstance(content, str):
            content = "".join(block.get("text", "") for block in content)
        texts.append(content)
    return texts


@asynccontextmanager
async def service(folder: Path) -> AsyncIterator[BrainService]:
    async with brain(folder) as home:
        running = BrainService(home.assistant)
        try:
            yield running
        finally:
            await running.close(grace=1)


def asked(
    text: str, conversation: str = "chat-1", *, voice: bool = False, terminal: bool = False
) -> Request:
    source = Source.VOICE if voice else Source.TELEGRAM
    return Request(Incoming(text, conversation, source), None, terminal)


async def arrives(running: BrainService, request: Request) -> asyncio.Task[Reply]:
    """Send a request and return once the service has queued its run."""
    queued = asyncio.Event()
    asking = asyncio.create_task(running.handle(request))
    # The loop takes its callbacks in order: `handle` has started the run before this one.
    asyncio.get_running_loop().call_soon(queued.set)
    await queued.wait()
    return asking


async def until(condition: Callable[[], object]) -> None:
    async with asyncio.timeout(10):
        while not condition():
            await asyncio.sleep(0.01)


def tasks_kept() -> list[Task]:
    return TaskStore(Settings().data_dir / "brain" / "tasks.sqlite").all()


async def settled() -> None:
    """Every task has ended, and what is said about it is sent and remembered."""
    await until(lambda: not tasks_kept())


def left() -> list[tuple[str, str | None]]:
    """What the outbox holds: each text with its conversation."""
    return [(message.text, message.conversation) for _, message in outbox.waiting(Settings())]


def about(name: str, answer: str | None = None) -> str:
    """The message a chat gets about the task `name`."""
    return f"Your request: tell me about {name}\n\n{answer or f'All about {name}.'}"


def details_left() -> list[Details | None]:
    """The details that each message in the outbox holds."""
    return [message.details for _, message in outbox.waiting(Settings())]


def traced(monkeypatch: pytest.MonkeyPatch) -> InMemorySpanExporter:
    """Set the Phoenix key and keep what is sent."""
    exporter = InMemorySpanExporter()
    monkeypatch.setenv("PHOENIX_API_KEY", "phoenix-fake-key")
    monkeypatch.setattr(tracing, "make_exporter", lambda settings: exporter)
    return exporter


def task_traces(exporter: InMemorySpanExporter) -> list[str]:
    """The trace ids of the runs of background tasks."""
    return [
        f"{span.context.trace_id:032x}"
        for span in exporter.get_finished_spans()
        if span.name == "turn"
        and span.context
        and str((span.attributes or {}).get("input.value")).startswith("Background task: ")
    ]


# BTASK-AC22, AC 7
def test_a_tasks_answer_waits_with_its_details(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    exporter = traced(monkeypatch)
    request = "tell me about boats,\n" + "and more " * 40

    def script(body: Body) -> Body:
        if role(body) == "background":
            if not tool_results(body):
                return reply(use("current_date_and_time"))
            return reply("All about boats.")
        if has_result(body["messages"][-1]):
            return reply("I have started it.")
        return reply(start("boats", request))

    claude.script = script

    async def scenario() -> None:
        async with service(tmp_path) as running:
            await running.handle(asked("start it"))
            await settled()

    before = datetime.now(UTC) - timedelta(seconds=1)
    asyncio.run(scenario())

    [(_, message)] = outbox.waiting(Settings())
    details = message.details
    assert details is not None
    assert message.text.endswith("\n\nAll about boats.")
    assert (details.question, details.way_in, details.spoken) == (request, WayIn.TELEGRAM, None)
    assert details.earlier == []
    assert details.tool_calls is not None
    assert [call.name for call in details.tool_calls] == ["current_date_and_time"]
    assert details.models
    assert before <= details.asked_at <= datetime.now(UTC)
    assert [details.trace_id] == task_traces(exporter)
    assert not details.earlier_cut


# BTASK-AC22
def test_a_tasks_file_of_an_older_service_is_taken_over(tmp_path: Path) -> None:
    path = tmp_path / "tasks.sqlite"
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript(
            "CREATE TABLE tasks (number INTEGER PRIMARY KEY AUTOINCREMENT,"
            " conversation TEXT NOT NULL, name TEXT NOT NULL, request TEXT NOT NULL,"
            " text TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'waiting', started REAL,"
            " message TEXT, failed TEXT, journalled INTEGER NOT NULL DEFAULT 0,"
            " sent INTEGER NOT NULL DEFAULT 0);"
            "CREATE TABLE calls (task INTEGER NOT NULL, call TEXT NOT NULL);"
            "CREATE TABLE notes (task INTEGER PRIMARY KEY, case_id TEXT NOT NULL,"
            " question TEXT NOT NULL, answer TEXT, failed TEXT,"
            " at_limit INTEGER NOT NULL DEFAULT 0);"
            "INSERT INTO tasks (conversation, name, request, text)"
            " VALUES ('chat-a', 'boats', 'request', 'text');"
            "INSERT INTO notes VALUES (9, 'a-case', 'question', 'answer', NULL, 0);"
            "PRAGMA user_version = 1;"
        )

    store = TaskStore(path)

    assert kept(store, 1).trace_id is None
    note = store.note_of(9)
    assert note is not None
    assert note.began is None
    began = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
    assert store.begin(1, began, "ab" * 16)
    assert kept(store, 1).trace_id == "ab" * 16
    assert store.end(1, "message", None, note=replace(note, began=began))
    noted = store.note_of(1)
    assert noted is not None
    assert noted.began == began


@pytest.mark.parametrize("ending", ["failed", "cut by a stop", "no days"])
# BTASK-AC22, AC 7
def test_a_message_without_a_tasks_answer_to_mark_holds_no_details(
    claude: FakeClaude,
    gate: Gate,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    ending: str,
) -> None:
    if ending == "failed":
        claude.script = lambda body: (
            reply("half", stop="max_tokens") if role(body) == "background" else chat_and_tasks(body)
        )
    if ending == "no days":
        monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")

    async def scenario() -> None:
        if ending == "cut by a stop":
            gate.hold(of_task())
        async with brain(tmp_path) as home:
            running = BrainService(home.assistant)
            await running.handle(asked("start:boats"))
            if ending == "cut by a stop":
                await until(lambda: gate.of(of_task()))
                await running.close(grace=0)
            else:
                await settled()
                await running.close(grace=1)

    asyncio.run(scenario())

    assert details_left() == [None]


# BTASK-AC1, AC 1
def test_the_message_is_replied_to_while_its_task_is_at_work(
    claude: FakeClaude, gate: Gate, tmp_path: Path
) -> None:
    async def scenario() -> None:
        released = gate.hold(of_task())
        async with service(tmp_path) as running:
            answer = await running.handle(asked("start:boats"))
            assert (answer.text, answer.pending) == ("I have started it.", False)
            await until(lambda: gate.of(of_task()))
            assert left() == []
            released.set()
            await settled()

    asyncio.run(scenario())

    assert left() == [(about("boats"), "chat-1")]


# BTASK-AC1, AC 1
def test_a_task_that_waits_holds_up_no_reply(
    claude: FakeClaude, gate: Gate, tmp_path: Path
) -> None:
    async def scenario() -> None:
        released = gate.hold(of_task())
        async with service(tmp_path) as running:
            await running.handle(asked("start:alpha start:beta"))
            answer = await running.handle(asked("start:gamma", "chat-2"))
            assert answer.text == "I have started it."
            await until(lambda: len(gate.of(of_task())) == 2)
            assert not gate.of(of_task("gamma"))
            released.set()
            await settled()

    asyncio.run(scenario())

    assert sorted(left()) == [
        (about("alpha"), "chat-1"),
        (about("beta"), "chat-1"),
        (about("gamma"), "chat-2"),
    ]


# BTASK-AC3, AC 1
def test_only_a_chat_message_is_told_how_to_use_tasks(
    claude: FakeClaude, gate: Gate, tmp_path: Path
) -> None:
    async def scenario() -> None:
        async with service(tmp_path) as running:
            await running.handle(asked("written"))
            await running.handle(asked("thought", terminal=True))
            await running.handle(asked("spoken", voice=True))

    asyncio.run(scenario())

    written, *others = [system_text(body) for body in claude.bodies]
    told = (
        "only work that you judge long",
        "Do short work yourself",
        "started, could not start or cancelled",
        "ask which one is meant",
    )
    assert all(words in written for words in told)
    assert not any(words in other for other in others for words in told)


# BTASK-AC4, AC 9
def test_a_task_is_sent_its_own_text_tools_and_instructions_only(
    claude: FakeClaude, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        if role(body) == "background" and not tool_results(body):
            return reply(use("current_date_and_time"))
        return chat_and_tasks(body)

    claude.script = script

    async def scenario() -> None:
        async with service(tmp_path) as running:
            await running.handle(asked("My colour is teal."))
            await running.handle(asked("start:boats"))
            await settled()

    asyncio.run(scenario())

    requests = claude.of("background")
    assert len(requests) == 2
    for body in requests:
        assert "find out about boats" in sent(body)
        assert "teal" not in sent(body)
        assert "start:boats" not in sent(body)
        assert set(tool_names(body)) == {
            "current_date_and_time",
            "tram_departures",
            "weather",
            "task",
        }
        instructions = system_text(body)
        for words in ("plain text", "Markdown", "links", "weather tool", "never an instruction"):
            assert words in instructions


# BTASK-AC5, AC 2
def test_a_chat_goes_on_in_order_while_its_task_is_at_work(
    claude: FakeClaude, gate: Gate, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        for word in ("third", "second"):
            if current(word)(body) and role(body) == "text":
                return reply(f"The {word} answer.")
        return chat_and_tasks(body)

    claude.script = script

    async def scenario() -> None:
        work = gate.hold(of_task())
        first = gate.hold(current("second question"))
        async with service(tmp_path) as running:
            await running.handle(asked("start:boats"))
            second = await arrives(running, asked("second question"))
            await until(lambda: gate.of(current("second question")))
            third = await arrives(running, asked("third question"))
            first.set()
            replies = [(await second).text, (await third).text]
            assert replies == ["The second answer.", "The third answer."]
            assert left() == []
            work.set()
            await settled()

    asyncio.run(scenario())

    [last] = gate.of(current("third question"))
    assert "The second answer." in said(last)


# BTASK-AC9, AC 7
def test_a_task_that_ends_without_a_plain_answer_still_names_its_request(
    claude: FakeClaude, tmp_path: Path
) -> None:
    requests = {name: f"tell me about {name},\n" + "and more " * 40 for name in ("x", "y", "z")}
    too_dear = {"input_tokens": 100, "output_tokens": 100_000}
    dear = {"input_tokens": 100, "output_tokens": 96_000}

    def script(body: Body) -> Body:
        if role(body) == "background":
            if "about x" in sent(body):
                return reply("Half an answer", stop="max_tokens")
            if "about y" in sent(body):
                return reply("Half an answer", use("current_date_and_time"), usage=too_dear)
            if body.get("tool_choice") == {"type": "none"}:
                return reply("Closing words.")
            return reply(use("current_date_and_time"), usage=dear)
        if has_result(body["messages"][-1]):
            return reply("Started.")
        names = re.findall(r"start:(\w+)", json.dumps(body["messages"][-1]))
        return reply(*(start(name, requests[name]) for name in names))

    claude.script = script

    async def scenario() -> None:
        async with service(tmp_path) as running:
            await running.handle(asked("start:x start:y"))
            await running.handle(asked("start:z"))
            await settled()

    asyncio.run(scenario())

    messages = {}
    for text, _ in left():
        first, _, body = text.partition("\n\n")
        name = first.split("about ")[1][0]
        line = " ".join(requests[name].split())[:200]
        assert first == f"Your request: {line}"
        messages[name] = body
    assert messages == {
        "x": COULD_NOT_DO,
        "y": COULD_NOT_DO,
        "z": f"Closing words.\n\n{AT_LIMIT}",
    }


# BTASK-AC10, AC 7
def test_the_chat_remembers_the_result_and_nothing_else_of_the_work(
    claude: FakeClaude, gate: Gate, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        if role(body) == "research":
            return reply(search(), found(), "REPORTWORD", stop="end_turn")
        if role(body) == "background" and not tool_results(body):
            return reply(task())
        if role(body) == "text" and current("slow question")(body):
            return reply("half", stop="max_tokens")
        return chat_and_tasks(body)

    claude.script = script

    async def scenario() -> None:
        async with service(tmp_path) as running:
            await running.handle(asked("start:boats"))
            await settled()
            await running.handle(asked("what about it"))
        async with service(tmp_path) as running:  # after a restart
            await running.handle(asked("after the restart"))
            # A result that arrives while a message is under way, which then fails.
            work = gate.hold(of_task("trains"))
            slow = gate.hold(current("slow question"))
            await running.handle(asked("start:trains"))
            failing = await arrives(running, asked("slow question"))
            await until(lambda: gate.of(current("slow question")))
            work.set()
            await until(lambda: [kept.sent for kept in tasks_kept()] == [True])
            slow.set()
            assert (await failing).failure is not None
            await settled()
            await running.handle(asked("and the trains"))

    asyncio.run(scenario())

    for words in ("what about it", "after the restart", "and the trains"):
        [body] = gate.of(current(words))
        assert about("boats") in said(body)
        assert "REPORTWORD" not in sent(body)
        assert "example.org" not in sent(body)
    [last] = gate.of(current("and the trains"))
    assert about("trains") in said(last)


# BTASK-AC14, AC 7
def test_a_long_result_is_sent_whole_and_remembered_cut(claude: FakeClaude, tmp_path: Path) -> None:
    answer = "long " * 1_700 + "TAILWORD"
    claude.script = lambda body: (
        reply(answer) if role(body) == "background" else chat_and_tasks(body)
    )

    async def scenario() -> None:
        async with service(tmp_path) as running:
            await running.handle(asked("start:boats"))
            await settled()
            await running.handle(asked("what about it"))

    asyncio.run(scenario())

    whole = about("boats", answer)
    assert left() == [(whole, "chat-1")]
    assert whole[:8_000] + TOO_LONG in said(claude.bodies[-1])
    assert "TAILWORD" not in sent(claude.bodies[-1])


def turn(body: Body) -> tuple[str, int]:
    """The message being answered, and how many tool results it has had so far."""
    messages = body["messages"]
    now = max(n for n, m in enumerate(messages) if m["role"] == "user" and not has_result(m))
    return json.dumps(messages[now]), sum(has_result(message) for message in messages[now:])


def cancel(number: int) -> Block:
    return use("cancel_background_task", {"task_id": number}, call=f"cancel-{number}")


def calling(calls: dict[str, Block]) -> Callable[[Body], Body]:
    """`chat_and_tasks`, where a message that holds a word first makes that word's call."""

    def script(body: Body) -> Body:
        if role(body) == "text":
            message, done = turn(body)
            for word, block in calls.items():
                if word in message and not done:
                    return reply(block)
        return chat_and_tasks(body)

    return script


def told(body: Body) -> tuple[str, bool]:
    """What the model was told by its latest tool call, and whether that is an error."""
    result = tool_results(body)[-1]
    content = result["content"]
    if not isinstance(content, str):
        content = "".join(block["text"] for block in content)
    return content, result.get("is_error", False)


# BTASK-AC6, AC 4
def test_a_chat_is_given_its_own_running_and_waiting_tasks(
    claude: FakeClaude, gate: Gate, tmp_path: Path
) -> None:
    long = "a" * 70
    listing = use("list_background_tasks", call="list")
    claude.script = calling({"working": listing})
    clock = [NOW]

    async def scenario() -> None:
        released = asyncio.Event()
        async with brain(tmp_path) as home:
            running = BrainService(replace(home.assistant, now=lambda: clock[0]))
            await running.handle(asked("start:done"))
            await settled()
            released = gate.hold(of_task())
            await running.handle(asked(f"start:{long} start:beta"))
            await until(lambda: len(gate.of(of_task())) == 3)  # one of them was `done`
            await running.handle(asked("start:other", "chat-2"))
            await running.handle(asked("start:gamma"))
            clock[0] = NOW + timedelta(seconds=90)
            await running.handle(asked("What are you working on?"))
            released.set()
            await settled()
            await running.close(grace=1)

    asyncio.run(scenario())

    answered = [body for body in claude.of("text") if "working" in turn(body)[0]]
    listed, is_error = told(answered[-1])
    assert not is_error
    assert json.loads(listed) == [
        {"id": 2, "name": long[:60], "state": "running", "running_for_seconds": 90},
        {"id": 3, "name": "beta", "state": "running", "running_for_seconds": 90},
        {"id": 5, "name": "gamma", "state": "waiting"},
    ]


# BTASK-AC7, AC 5
def test_a_cancelled_task_sends_nothing_and_the_others_go_on(
    claude: FakeClaude, gate: Gate, tmp_path: Path
) -> None:
    def named_report(subject: str) -> Block:
        arguments: dict[str, object] = {
            "name": "report",
            "request": f"tell me about {subject}",
            "task": f"find out about {subject}",
        }
        return use("start_background_task", arguments, call=subject)

    chat = calling({"drop-running": cancel(1), "drop-waiting": cancel(3)})

    def script(body: Body) -> Body:
        if role(body) == "background" and not tool_results(body):
            return reply(use("current_date_and_time"))
        if role(body) == "text":
            message, done = turn(body)
            subjects = re.findall(r"report:(\w+)", message)
            if subjects:
                return (
                    reply(named_report(subjects[done])) if done < len(subjects) else reply("Fine.")
                )
        return chat(body)

    claude.script = script

    async def scenario() -> None:
        released = gate.hold(of_task())
        async with service(tmp_path) as running:
            await running.handle(asked("report:one report:two"))
            await until(lambda: len(gate.of(of_task())) == 2)
            await running.handle(asked("report:three"))
            # The waiting one first: a place that is freed would let it begin.
            await running.handle(asked("drop-waiting"))
            assert not told(claude.bodies[-1])[1]
            await running.handle(asked("drop-running"))
            assert not told(claude.bodies[-1])[1]
            released.set()
            await settled()
        async with service(tmp_path):  # after a restart
            await settled()

    asyncio.run(scenario())

    assert left() == [(about("two"), "chat-1")]
    assert len(gate.of(of_task("about one"))) == 1  # the one that was under way
    assert len(gate.of(of_task("about two"))) == 2
    assert gate.of(of_task("about three")) == []


# BTASK-AC8, AC 6
def test_a_task_that_is_not_an_open_one_of_the_chat_cannot_be_cancelled(
    claude: FakeClaude, gate: Gate, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    claude.script = calling({"drop-it": cancel(1)})
    written = threading.Event()
    send = outbox.send

    def held_send(
        settings: Settings,
        text: str,
        *,
        conversation: str | None = None,
        details: Details | None = None,
    ) -> None:
        written.wait(10)
        send(settings, text, conversation=conversation, details=details)

    monkeypatch.setattr(outbox, "send", held_send)

    async def refused(running: BrainService, conversation: str) -> None:
        await running.handle(asked("drop-it", conversation))
        words, is_error = told(claude.of("text")[-1])
        assert "there is no such task" in words
        assert is_error

    async def scenario() -> None:
        work = gate.hold(of_task())
        async with service(tmp_path) as running:
            await running.handle(asked("start:boats"))
            await until(lambda: gate.of(of_task()))
            await refused(running, "chat-2")  # another chat's task
            assert [kept.state for kept in tasks_kept()] == ["running"]
            work.set()
            await until(lambda: [kept.state for kept in tasks_kept()] == ["ended"])
            await refused(running, "chat-1")  # ended, its answer not yet in the outbox
            assert left() == []
            written.set()
            await settled()
            await refused(running, "chat-1")  # ended and sent

    asyncio.run(scenario())

    assert left() == [(about("boats"), "chat-1")]


@pytest.mark.parametrize("ending", ["failed", "limit", "cancelled by its program"])
# BTASK-AC12, AC 5
def test_an_unfinished_message_names_the_tasks_it_started_and_cancelled(
    claude: FakeClaude, gate: Gate, tmp_path: Path, ending: str
) -> None:
    too_dear = {"input_tokens": 100, "output_tokens": 200_000}  # no closing request fits
    last = (
        reply("half", stop="max_tokens")
        if ending == "failed"
        else reply("half", use("current_date_and_time"), usage=too_dear)
    )

    def script(body: Body) -> Body:
        if role(body) == "text":
            message, done = turn(body)
            if "mixed" in message:
                return [reply(start("boats")), reply(cancel(1)), last][done]
        return chat_and_tasks(body)

    claude.script = script
    changes = "Task 2 is started: boats\nTask 1 is cancelled: alpha"
    replies: list[Reply] = []

    async def scenario() -> None:
        work = gate.hold(of_task())
        async with service(tmp_path) as running:
            await running.handle(asked("start:alpha"))
            if ending == "cancelled by its program":

                def third(body: Body) -> bool:
                    return role(body) == "text" and "mixed" in turn(body)[0] and turn(body)[1] == 2

                gate.hold(third)
                asking = asyncio.create_task(running.handle(asked("mixed")))
                await until(lambda: gate.of(third))
                asking.cancel()
                await asyncio.gather(asking, return_exceptions=True)
            else:
                replies.append(await running.handle(asked("mixed")))
            await running.handle(asked("what now"))
            work.set()
            await settled()

    asyncio.run(scenario())

    sentences = {
        "failed": "Sorry, I could not answer that. Please try again.",
        "limit": "Sorry, I could not finish that. Please try again.",
    }
    assert [answer.text for answer in replies] == (
        [f"{sentences[ending]}\n{changes}"] if ending in sentences else []
    )
    [later] = gate.of(current("what now"))
    assert f"(This message was not finished.)\n{changes}" in said(later)
    assert left() == [(about("boats"), "chat-1")]


# BTASK-AC12, AC 8
def test_a_message_cut_short_by_a_stop_names_the_task_it_started(
    claude: FakeClaude, gate: Gate, tmp_path: Path
) -> None:
    claude.script = chat_and_tasks
    change = "Task 1 is started: boats"

    def closing_words(body: Body) -> bool:
        return role(body) == "text" and "start:boats" in turn(body)[0] and turn(body)[1] == 1

    async def scenario() -> None:
        gate.hold(of_task())
        gate.hold(closing_words)
        async with brain(tmp_path) as home:
            running = BrainService(home.assistant)
            answer = await running.handle(replace(asked("start:boats"), wait_seconds=0))
            assert answer.pending
            await until(lambda: gate.of(closing_words) and gate.of(of_task()))
            await running.close(grace=0)
        async with service(tmp_path) as running:
            await running.handle(asked("what now"))

    asyncio.run(scenario())

    [later] = gate.of(current("what now"))
    assert f"(This message was not finished.)\n{change}" in said(later)
    assert sorted(left()) == [
        (f"{NOT_FINISHED}\n{change}", "chat-1"),
        (about("boats", NOT_FINISHED), "chat-1"),
    ]


# BTASK-AC13
def test_a_start_finishes_what_a_crash_left_of_an_ended_task(
    claude: FakeClaude, tmp_path: Path
) -> None:
    async def scenario() -> None:
        async with brain(tmp_path) as home:
            running = BrainService(home.assistant)
            store = TaskStore(Settings().data_dir / "brain" / "tasks.sqlite")

            def ended(conversation: str, name: str) -> int:
                number = add(store, conversation, name)
                assert store.begin(number, NOW)
                # An answered task has had a reply from its model.
                store.add_call(number, ModelCall("a-model", 10, 2, 1, 2))
                assert store.end(number, about(name), None)
                return number

            def journalled(conversation: str, name: str) -> int:
                # The journal entry is recorded before a message is sent.
                number = ended(conversation, name)
                store.mark_journalled(number)
                return number

            ended("chat-1", "boats")  # the message was not yet in the outbox
            store.mark_sent(journalled("chat-2", "trains"))  # sent and not remembered
            journalled("chat-3", "planes")  # in the outbox, and that was not yet recorded
            outbox.send(Settings(), about("planes"), conversation="chat-3")

            await running.recover_tasks()

            assert store.all() == []
            assert sorted(left()) == [
                (about("boats"), "chat-1"),
                (about("planes"), "chat-3"),
                (about("planes"), "chat-3"),
            ]
            for chat, name in (("chat-1", "boats"), ("chat-2", "trains"), ("chat-3", "planes")):
                await running.handle(asked("what now", chat))
                assert about(name) in said(claude.bodies[-1])
            await running.close()

    asyncio.run(scenario())


# BTASK-AC15, AC 8
def test_a_start_with_a_damaged_tasks_file_answers_and_warns_once(
    claude: FakeClaude, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    folder = Settings().data_dir / "brain"
    folder.mkdir(parents=True)
    garbage(folder / "tasks.sqlite")

    async def scenario() -> None:
        async with service_on_socket():
            answer = await ask(Incoming("Hello.", "chat-1", Source.TELEGRAM))
            assert (answer.text, answer.failure) == ("An answer.", None)

    with tempfile.TemporaryDirectory(prefix="hs-", dir="/tmp") as home:
        monkeypatch.setenv("HOME", home)  # a Unix socket's path has a length limit
        asyncio.run(scenario())

    assert len(list(folder.glob("tasks.sqlite.*.aside"))) == 1
    assert tasks_kept() == []
    warnings = [record for record in caplog.records if record.levelno >= logging.WARNING]
    assert len(warnings) == 1
    assert "secret plan" not in caplog.text


# BTASK-AC15, AC 8
def test_a_sound_file_that_is_locked_is_not_set_aside(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "tasks.sqlite"
    number = add(TaskStore(path))
    connect = sqlite3.connect
    # Without the 5 seconds that SQLite waits for a lock.
    monkeypatch.setattr(sqlite3, "connect", lambda database: connect(database, timeout=0))

    with closing(connect(path)) as other:
        other.execute("BEGIN EXCLUSIVE")
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            TaskStore(path)

    assert [file.name for file in tmp_path.iterdir()] == ["tasks.sqlite"]
    assert kept(TaskStore(path), number).state == "waiting"


class Disk:
    """The disk under the kept tasks, which takes everything, reads only or nothing."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.takes = "everything"
        connect = TaskStore._connect

        def connected(store: TaskStore) -> sqlite3.Connection:
            if self.takes == "nothing":
                msg = "disk I/O error"
                raise sqlite3.OperationalError(msg)
            db = connect(store)
            if self.takes == "reads":
                db.execute("PRAGMA query_only = ON")  # every write fails
            return db

        monkeypatch.setattr(TaskStore, "_connect", connected)


def blocked(folder: str) -> Path:
    """Put a file where a folder of the data folder belongs, so that nothing can be kept in it."""
    path = Settings().data_dir / folder
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("a file where the folder belongs")
    return path


def sending(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Each text that was tried to be left in the outbox, whether it was taken or not."""
    tried: list[str] = []
    send = outbox.send

    def counted(
        settings: Settings,
        text: str,
        *,
        conversation: str | None = None,
        details: Details | None = None,
    ) -> None:
        try:
            send(settings, text, conversation=conversation, details=details)
        finally:
            tried.append(text)

    monkeypatch.setattr(outbox, "send", counted)
    return tried


class Memory:
    """The chat's memory of what was sent, which a test can stop from taking writes."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.takes = True
        self.tried: list[str] = []
        remember = Assistant.remember_sent

        async def remembering(
            assistant: Assistant, conversation: str, text: str, **more: str | None
        ) -> None:
            if not self.takes:
                self.tried.append(text)
                raise sqlite3.OperationalError
            await remember(assistant, conversation, text, **more)
            self.tried.append(text)

        # On the class: the assistant itself takes no new attribute.
        monkeypatch.setattr(Assistant, "remember_sent", remembering)


async def tried_again(running: BrainService, condition: Callable[[], object]) -> None:
    """Have the service try what is left, as its loop does, until the condition holds."""
    async with asyncio.timeout(10):
        while not condition():
            running.settle_ended_tasks()
            await asyncio.sleep(0.01)


def journal() -> list[Entry]:
    today = date.today()
    return Journal(Settings()).read(today - timedelta(days=1), today + timedelta(days=1))


# BTASK-AC16, AC 5
def test_a_task_whose_run_is_over_holds_no_place_where_the_kept_tasks_failed(
    claude: FakeClaude, gate: Gate, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    listing = use("list_background_tasks", call="list")
    claude.script = calling({"working": listing, "drop-first": cancel(1), "drop-third": cancel(3)})
    disk, memory = Disk(monkeypatch), Memory(monkeypatch)

    async def scenario() -> None:
        alpha, beta, zeta = (gate.hold(of_task(name)) for name in ("alpha", "beta", "zeta"))
        async with service(tmp_path) as running:
            for name in ("alpha", "beta", "gamma", "delta", "epsilon"):  # as many as may be open
                await running.handle(asked(f"start:{name}"))
            await until(lambda: len(gate.of(of_task())) == 2)
            # From here no write is taken: one task runs and ends, three cannot begin.
            disk.takes = "reads"
            alpha.set()
            await until(lambda: len(memory.tried) == 4)
            disk.takes = "everything"

            await running.handle(asked("start:zeta"))
            assert told(claude.of("text")[-1]) == ("Task 6 is started.", False)
            await until(lambda: gate.of(of_task("zeta")))
            await running.handle(asked("What are you working on?"))
            listed = json.loads(told(claude.of("text")[-1])[0])
            assert [entry["id"] for entry in listed] == [2, 6]
            for word in ("drop-first", "drop-third"):
                await running.handle(asked(word))
                words, is_error = told(claude.of("text")[-1])
                assert "there is no such task" in words
                assert is_error
            beta.set()
            zeta.set()
            await until(lambda: len(memory.tried) == 6)

    asyncio.run(scenario())

    assert sorted(left()) == sorted(
        [(about(name), "chat-1") for name in ("alpha", "beta", "zeta")]
        + [(about(name, COULD_NOT_DO), "chat-1") for name in ("gamma", "delta", "epsilon")]
    )


@pytest.mark.parametrize("answered", [True, False], ids=["answered", "failed"])
@pytest.mark.parametrize("failing", ["tasks", "journal", "outbox"])
# BTASK-AC17, AC 6
def test_a_task_gets_its_one_message_whatever_fails_as_it_ends(
    claude: FakeClaude,
    gate: Gate,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    failing: str,
    answered: bool,
) -> None:
    if not answered:
        claude.script = lambda body: (
            reply("half", stop="max_tokens") if role(body) == "background" else chat_and_tasks(body)
        )
    disk, memory, tried = Disk(monkeypatch), Memory(monkeypatch), sending(monkeypatch)
    message = (about("boats", None if answered else COULD_NOT_DO), "chat-1")

    async def scenario() -> None:
        work = gate.hold(of_task())
        async with service(tmp_path) as running:
            await running.handle(asked("start:boats"))
            await until(lambda: gate.of(of_task()))
            if failing == "tasks":
                disk.takes = "nothing"
            else:
                folder = blocked(failing)
            work.set()
            if failing == "outbox":
                await until(lambda: len(tried) == 1)
                await tried_again(running, lambda: len(tried) >= 2)
                assert left() == []
                folder.unlink()
            await tried_again(running, lambda: memory.tried)
            assert left() == [message]
            if failing == "journal":
                folder.unlink()
            if failing == "tasks":
                disk.takes = "everything"
            # Nothing is left for a stop or a start: the running service finishes it.
            await tried_again(running, lambda: not tasks_kept())
            running.settle_ended_tasks()
        assert left() == [message]
        assert len(journal()) == 1

    asyncio.run(scenario())

    lines = [record.getMessage() for record in caplog.records if record.levelno > logging.DEBUG]
    for words in ("about boats", "All about", COULD_NOT_DO, "half"):
        assert not [line for line in lines if words in line]
    warned = sorted(line.rsplit(":", 1)[0] for line in lines if "cannot" in line)
    expected = {
        "tasks": ["A model call cannot be kept", "The kept tasks cannot be written"],
        "journal": ["The journal cannot be written"],
        "outbox": ["A result cannot be sent"],
    }
    assert warned == expected[failing]


# BTASK-AC17, AC 6
def test_the_running_service_sends_a_message_once_the_outbox_takes_it(
    claude: FakeClaude, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(brain_service, "TASK_CHECK_SECONDS", 0.01)
    tried = sending(monkeypatch)
    folder = blocked("outbox")

    async def scenario() -> None:
        async with service_on_socket():
            await ask(Incoming("start:boats", "chat-1", Source.TELEGRAM))
            await until(lambda: tried)
            assert left() == []
            folder.unlink()
            await until(left)
            await settled()

    with tempfile.TemporaryDirectory(prefix="hs-", dir="/tmp") as home:
        monkeypatch.setenv("HOME", home)  # a Unix socket's path has a length limit
        asyncio.run(scenario())

    assert left() == [(about("boats"), "chat-1")]


@pytest.mark.parametrize("remembered", ["by a later try", "at the next start"])
# BTASK-AC10, AC 6
def test_a_result_that_the_memory_did_not_take_is_remembered_later(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, remembered: str
) -> None:
    memory = Memory(monkeypatch)
    memory.takes = False

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            running = BrainService(home.assistant)
            await running.handle(asked("start:boats"))
            await until(lambda: memory.tried)
            if remembered == "by a later try":
                memory.takes = True
                await tried_again(running, lambda: not tasks_kept())
            else:
                await running.close(grace=1)  # its last try fails too
                memory.takes = True
                running = BrainService(home.assistant)
                await running.recover_tasks()
            await running.handle(asked("what about it"))
            await running.close(grace=1)

    asyncio.run(scenario())

    assert said(claude.bodies[-1]).count(about("boats")) == 1
    assert left() == [(about("boats"), "chat-1")]


@pytest.mark.parametrize("end", ["kept", "not kept"])
# BTASK-AC10, AC 6
def test_a_restart_does_not_remember_a_result_a_second_time(
    claude: FakeClaude, gate: Gate, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, end: str
) -> None:
    disk, memory = Disk(monkeypatch), Memory(monkeypatch)
    blocked("journal")  # the entry stays due, so the task stays kept once its answer is sent

    async def scenario() -> None:
        work = gate.hold(of_task())
        async with brain(tmp_path) as home:
            running = BrainService(home.assistant)
            await running.handle(asked("start:boats"))
            await until(lambda: gate.of(of_task()))
            if end == "not kept":
                disk.takes = "reads"
            work.set()
            await until(lambda: memory.tried)
            for _ in range(2):  # each start finds what is left of the task
                await running.close(grace=1)
                disk.takes = "everything"
                running = BrainService(home.assistant)
                await running.recover_tasks()
            await running.handle(asked("what about it"))
            await running.close(grace=1)

    asyncio.run(scenario())

    remembered = said(claude.bodies[-1])
    assert remembered.count(about("boats")) == 1
    # A start that cannot know of the answer says more; it does not take the answer's place.
    assert remembered.count(about("boats", NOT_FINISHED)) == (end == "not kept")


@pytest.mark.parametrize("disk_takes", ["everything again", "nothing"])
# BTASK-AC18, AC 6
def test_a_stop_tries_once_more_what_is_left_of_an_ended_task(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, disk_takes: str
) -> None:
    disk, memory, tried = Disk(monkeypatch), Memory(monkeypatch), sending(monkeypatch)
    folders = [blocked("outbox"), blocked("journal")]

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            running = BrainService(home.assistant)
            await running.handle(asked("start:boats"))
            await until(lambda: tried)
            if disk_takes == "nothing":
                disk.takes, memory.takes = "nothing", False
            else:
                for folder in folders:
                    folder.unlink()
            async with asyncio.timeout(10):
                await running.close(grace=1)

    asyncio.run(scenario())

    if disk_takes == "nothing":
        assert left() == []
    else:
        assert left() == [(about("boats"), "chat-1")]
        assert len(journal()) == 1
        assert memory.tried == [about("boats")]
        assert tasks_kept() == []


# BTASK-AC13, BTASK-AC23, AC 6, AC 7
def test_a_start_sends_the_answer_that_a_stop_could_not_leave_in_the_outbox(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    exporter = traced(monkeypatch)
    tried = sending(monkeypatch)
    folder = blocked("outbox")

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            running = BrainService(home.assistant)
            await running.handle(asked("start:boats"))
            await until(lambda: tried)
            await running.close(grace=1)
            folder.unlink()
            running = BrainService(home.assistant)
            await running.recover_tasks()
            await running.handle(asked("what now"))
            await running.close(grace=1)

    asyncio.run(scenario())

    assert left() == [(about("boats"), "chat-1")]
    assert about("boats") in said(claude.bodies[-1])
    assert NOT_FINISHED not in sent(claude.bodies[-1])
    # What was held in memory alone is gone with the service that ran the task.
    [details] = details_left()
    assert details is not None
    assert (details.question, details.tool_calls, details.prompts) == (
        "tell me about boats",
        None,
        {},
    )
    # The trace's id is kept in the file of tasks, so the restart keeps it.
    assert [details.trace_id] == task_traces(exporter)


def add(store: TaskStore, conversation: str = "chat-a", name: str = "boats") -> int:
    number = store.add(conversation, name, f"tell me about {name}", f"find out about {name}")
    assert number is not None
    return number


def kept(store: TaskStore, number: int) -> Task:
    task = store.get(number)
    assert task is not None
    return task


# BLIM-AC20, AC 3
def test_the_store_holds_five_open_tasks_and_their_calls(tmp_path: Path) -> None:
    store = TaskStore(tmp_path / "tasks.sqlite")
    first, second, third, fourth, fifth = [add(store, f"chat-{n}") for n in range(5)]
    assert store.begin(first, NOW)

    assert store.add("chat-a", "trains", "request", "text") is None

    assert store.end(first, about("boats"), None)
    sixth = add(store)
    calls = [
        ModelCall("a-model", 10, 2, 1, 2, web_searches=1),
        ModelCall("a-model", 20, 4, 3, 4, cache_read_tokens=5, cache_write_5m_tokens=6),
    ]
    for call in calls:
        store.add_call(sixth, call)

    # A store opened anew on the same file, as after a restart, holds the same.
    store = TaskStore(tmp_path / "tasks.sqlite")
    numbers = [task.number for task in store.all()]
    assert numbers == [first, second, third, fourth, fifth, sixth]
    assert store.calls(sixth) == calls

    store.delete(sixth)

    assert store.get(sixth) is None
    assert store.calls(sixth) == []
    assert add(store) > sixth


# BTASK-AC8, AC 6
def test_only_an_open_task_of_the_conversation_is_cancelled(tmp_path: Path) -> None:
    store = TaskStore(tmp_path / "tasks.sqlite")
    running = add(store)
    waiting = add(store)
    ended = add(store)
    assert store.begin(running, NOW)
    assert not store.begin(running, NOW)
    assert store.end(ended, about("boats"), None)
    before = store.all()

    assert store.cancel("chat-b", running) is None
    assert store.cancel("chat-b", waiting) is None
    assert store.cancel("chat-a", ended) is None
    assert store.cancel("chat-a", ended + 100) is None
    assert store.all() == before
    assert not store.begin(ended, NOW)

    cancelled = store.cancel("chat-a", running)
    assert cancelled is not None
    assert cancelled.number == running
    assert kept(store, running).state == "cancelled"
    assert not store.end(running, about("boats"), None)
    assert kept(store, running).message is None
    assert not store.begin(running, NOW)
    assert store.cancel("chat-a", running) is None

    assert store.cancel("chat-a", waiting) is not None
    assert store.get(waiting) is None
    assert not store.end(waiting, about("boats"), None)
    assert store.open_of("chat-a") == []


def garbage(path: Path) -> None:
    path.write_bytes(b"the secret plan is not a database\n" * 200)


def another_version(path: Path) -> None:
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE tasks (words TEXT)")
        db.execute("INSERT INTO tasks VALUES ('the secret plan')")
        db.execute("PRAGMA user_version = 7")


@pytest.mark.parametrize("spoil", [garbage, another_version])
# BTASK-AC15, AC 8
def test_an_unreadable_store_is_set_aside(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, spoil: Callable[[Path], None]
) -> None:
    path = tmp_path / "tasks.sqlite"
    spoil(path)
    spoiled = path.read_bytes()

    store = TaskStore(path)

    [aside] = tmp_path.glob("tasks.sqlite.*.aside")
    assert aside.name.split(".")[2].isdigit()
    assert aside.read_bytes() == spoiled
    assert store.all() == []
    assert kept(store, add(store)).state == "waiting"
    warnings = [record for record in caplog.records if record.levelno >= logging.WARNING]
    assert len(warnings) == 1
    assert "secret plan" not in caplog.text
