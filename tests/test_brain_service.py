"""The brain's runs: queues, time limits, `pending`, cancel, stop and memory notes."""

from __future__ import annotations

import asyncio
import contextlib
import json
import re
import shutil
import socket
import sqlite3
import stat
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import asynccontextmanager, contextmanager
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx2
import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from telegram.request import RequestData

from homespeaker import cli, outbox, tracing
from homespeaker.brain import client, server
from homespeaker.brain.client import ask, socket_path
from homespeaker.brain.messages import (
    NOT_REACHED,
    Failure,
    Incoming,
    Reply,
    Request,
    Source,
    reply_from_line,
    request_to_line,
)
from homespeaker.brain.reminders import ReminderStore
from homespeaker.brain.service import BrainService, run
from homespeaker.brain.tasks import Task, TaskStore
from homespeaker.conversation import Exchange
from homespeaker.journal import Entry, Journal
from homespeaker.settings import Settings
from homespeaker.telegram import bot
from homespeaker.unanswered import WayIn
from tests.conftest import REPO_ROOT
from tests.fake_claude_brain import (
    Body,
    FakeClaude,
    brain,
    closing,
    moving_clock,
    reply,
    role,
    sent,
    service_on_socket,
    serving,
    system_text,
    task,
    tool_names,
    tool_results,
    use,
)
from tests.test_agent import FakeClaude as FakeAnthropic
from tests.test_brain_tasks import (
    Disk,
    about,
    blocked,
    calling,
    chat_and_tasks,
    of_task,
    sending,
    start,
    told,
)
from tests.test_telegram_bot import OWNER, TOKEN, FakeTelegram, update
from tests.test_telegram_bot import run as run_bot

NOT_FINISHED = "Sorry, the work was not finished: I was stopped. Please ask again."

NOTE = "(This message was not finished.)"
FAKE_KEY = "sk-ant-fake"
# Only tools that look things up, and so no reminders.
VOICE_TOOLS = {"current_date_and_time", "tram_departures", "weather", "web_search", "web_fetch"}


@pytest.fixture(autouse=True)
def home(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A home folder whose path is short enough for a Unix socket."""
    folder = Path(tempfile.mkdtemp(prefix="hs-", dir="/tmp"))
    monkeypatch.setenv("HOME", str(folder))
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(clean_env / "data"))
    yield folder
    shutil.rmtree(folder, ignore_errors=True)


@pytest.fixture
def claude(monkeypatch: pytest.MonkeyPatch) -> FakeClaude:
    monkeypatch.setenv("ANTHROPIC_API_KEY", FAKE_KEY)
    return FakeClaude(monkeypatch)


class Gate:
    """Holds the requests that match until it is opened. It keeps every request's body."""

    def __init__(self, claude: FakeClaude, monkeypatch: pytest.MonkeyPatch) -> None:
        self.asked: list[Body] = []
        self.hold: Callable[[Body], bool] = lambda body: False
        self._open = asyncio.Event()
        # A held request that is cancelled says so, and takes this long to stop.
        self.cancelled = asyncio.Event()
        self.seconds_to_stop = 0.0
        answer = httpx2.AsyncHTTPTransport.handle_async_request

        async def held(transport: object, request: httpx2.Request) -> httpx2.Response:
            body = json.loads(request.content)
            self.asked.append(body)
            if self.hold(body):
                try:
                    await self._open.wait()
                except asyncio.CancelledError:
                    self.cancelled.set()
                    await asyncio.sleep(self.seconds_to_stop)
                    raise
            return await answer(transport, request)  # type: ignore[arg-type]

        monkeypatch.setattr(httpx2.AsyncHTTPTransport, "handle_async_request", held)

    def open(self) -> None:
        self.hold = lambda body: False
        self._open.set()

    async def requests(self, number: int) -> None:
        async with asyncio.timeout(10):
            while len(self.asked) < number:
                await asyncio.sleep(0.01)


@pytest.fixture
def gate(claude: FakeClaude, monkeypatch: pytest.MonkeyPatch) -> Gate:
    return Gate(claude, monkeypatch)


def holding(*words: str) -> Callable[[Body], bool]:
    """Whether the current message of a request holds one of these words."""
    return lambda body: any(word in json.dumps(body["messages"][-1]) for word in words)


@asynccontextmanager
async def service(
    folder: Path, *, text_seconds: float = 300.0, voice_seconds: float = 120.0
) -> AsyncIterator[BrainService]:
    async with brain(folder) as home:
        running = BrainService(
            home.assistant, text_seconds=text_seconds, voice_seconds=voice_seconds
        )
        try:
            yield running
        finally:
            await running.close(grace=1)


def asked(
    text: str,
    conversation: str = "chat-1",
    *,
    wait: float | None = None,
    voice: bool = False,
    terminal: bool = False,
    earlier: tuple[Exchange, ...] = (),
) -> Request:
    source = Source.VOICE if voice else Source.TELEGRAM
    return Request(Incoming(text, conversation, source, earlier), wait, terminal)


def journal() -> list[Entry]:
    today = date.today()
    return Journal(Settings()).read(today - timedelta(days=1), today + timedelta(days=1))


def left() -> list[tuple[str, str | None]]:
    """What the outbox holds: each text with its conversation."""
    return [(message.text, message.conversation) for _, message in outbox.waiting(Settings())]


async def outbox_holds(number: int, seconds: float = 10) -> None:
    async with asyncio.timeout(seconds):
        while len(left()) < number:
            await asyncio.sleep(0.01)


async def arrives(running: BrainService, request: Request) -> asyncio.Task[Reply]:
    """Send a request and return once the service has queued its run."""
    queued = asyncio.Event()
    asking = asyncio.create_task(running.handle(request))
    # The loop takes its callbacks in order: `handle` has started the run before this one.
    asyncio.get_running_loop().call_soon(queued.set)
    await queued.wait()
    return asking


# BRAIN-AC6, AC 2
def test_three_messages_of_one_conversation_run_in_order(
    claude: FakeClaude, gate: Gate, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        for word in ("third", "second", "first"):
            if holding(word)(body):
                return reply(f"The {word} answer.")
        return reply("Elsewhere.")

    claude.script = script

    async def scenario() -> None:
        async with service(tmp_path) as running:
            gate.hold = holding("first")
            first = await arrives(running, asked("first question"))
            await gate.requests(1)
            second = await arrives(running, asked("second question"))
            third = await arrives(running, asked("third question"))
            # A whole run of another chat: whatever did not wait has asked its model by now.
            await running.handle(asked("another chat", "chat-2"))
            assert len(gate.asked) == 2
            gate.open()
            replies = [(await asking).text for asking in (first, second, third)]
            assert replies == ["The first answer.", "The second answer.", "The third answer."]

    asyncio.run(scenario())

    second_request, third_request = gate.asked[2:]
    assert "second question" in json.dumps(second_request["messages"][-1])
    assert "The first answer." in sent(second_request)
    assert "third question" in json.dumps(third_request["messages"][-1])
    assert "The second answer." in sent(third_request)


# BRAIN-AC13, AC 7
def test_a_voice_question_and_the_memory_stay_apart(claude: FakeClaude, gate: Gate) -> None:
    async def scenario() -> None:
        async with service_on_socket():
            claude.script = lambda body: reply("Noted: teal.")
            await ask(Incoming("My colour is teal.", "chat-1", Source.TELEGRAM))
            kept = ReminderStore(Settings().data_dir / "brain" / "reminders.sqlite")
            kept.add("chat-1", "Feed the heron", datetime.now(UTC) + timedelta(days=1))
            claude.script = lambda body: reply("Noon.\n\nIt is exactly noon.")
            gate.hold = holding("otter")
            otters = []
            for words in ("spoken otter question", "second otter question"):
                asking = ask(Incoming(words, "chat-1", Source.VOICE))
                otters.append(asyncio.create_task(asking))
            await gate.requests(3)
            busy = await ask(Incoming("another question", "chat-1", Source.VOICE))
            assert busy.spoken == busy.text
            assert "earlier question" in busy.spoken
            gate.open()
            for answer in await asyncio.gather(*otters):
                assert (answer.spoken, answer.text) == ("Noon.", "It is exactly noon.")
            await ask(Incoming("And again?", "chat-1", Source.TELEGRAM))

    asyncio.run(scenario())

    _, *voices, later = claude.bodies
    assert len(voices) == 2
    for voice in voices:
        assert set(tool_names(voice)) == VOICE_TOOLS
        assert "25 words" in system_text(voice)
        assert "teal" not in sent(voice)
        assert "heron" not in sent(voice)
    assert "otter" not in sent(later)


@pytest.mark.parametrize(
    ("answer", "spoken", "text"),
    [
        ("Short.\n\nOne.\n\nTwo.", "Short.", "One.\n\nTwo."),
        ("Just one sentence.", "Just one sentence.", "Just one sentence."),
    ],
)
# BRAIN-AC15
def test_a_voice_answer_is_split_at_the_first_empty_line(
    claude: FakeClaude, tmp_path: Path, answer: str, spoken: str, text: str
) -> None:
    claude.script = lambda body: reply(answer)

    async def scenario() -> Reply:
        async with service(tmp_path) as running:
            return await running.handle(asked("A question?", voice=True))

    result = asyncio.run(scenario())

    assert (result.spoken, result.text) == (spoken, text)
    # The model is asked for those two parts, in that order.
    asked_for = r"two parts.*empty line.*spoken answer.*full answer"
    assert re.search(asked_for, system_text(claude.bodies[0]), re.DOTALL)


# BRAIN-AC16, AC 10
def test_two_voice_questions_run_and_a_third_is_turned_away(
    claude: FakeClaude, gate: Gate, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TELEGRAM_ACCOUNTS", "1001")

    async def scenario() -> None:
        async with service(tmp_path) as running:
            gate.hold = holding("first", "second")
            first = await running.handle(asked("first", voice=True, wait=0.05))
            assert first.pending
            await gate.requests(1)
            second = asyncio.create_task(running.handle(asked("second", voice=True)))
            await gate.requests(2)
            busy = await running.handle(asked("third", voice=True))
            assert busy.spoken == busy.text
            assert "earlier question" in busy.spoken
            assert len(gate.asked) == 2
            gate.open()
            assert (await second).failure is None
            await outbox_holds(1)
            assert (await running.handle(asked("fourth", voice=True))).failure is None

    asyncio.run(scenario())


# BRAIN-AC16, AC 10
def test_two_voice_questions_are_worked_on_beside_three_text_messages(
    claude: FakeClaude, gate: Gate, tmp_path: Path
) -> None:
    async def scenario() -> None:
        async with service(tmp_path) as running:
            gate.hold = holding("written", "spoken")
            texts = [
                asyncio.create_task(running.handle(asked(f"written {n}", f"chat-{n}")))
                for n in range(3)
            ]
            await gate.requests(3)
            voices = [
                asyncio.create_task(running.handle(asked(f"spoken {n}", voice=True)))
                for n in range(2)
            ]
            await gate.requests(5)
            for body in gate.asked[3:]:
                assert holding("spoken")(body)
                assert set(tool_names(body)) == VOICE_TOOLS
            gate.open()
            await asyncio.gather(*texts, *voices)

    asyncio.run(scenario())


# Nobody is set as the owner, so each voice question's caller is the only one who waits for it.
# BRAIN-AC16, AC 10
def test_a_voice_question_given_up_by_its_caller_no_longer_counts(
    claude: FakeClaude, gate: Gate, tmp_path: Path
) -> None:
    async def scenario() -> None:
        async with service(tmp_path) as running:
            gate.hold = holding("written", "spoken")
            texts = [
                asyncio.create_task(running.handle(asked(f"written {n}", f"chat-{n}")))
                for n in range(3)
            ]
            await gate.requests(3)
            kept = asyncio.create_task(running.handle(asked("spoken, kept", voice=True)))
            gone = asyncio.create_task(running.handle(asked("spoken, gone", voice=True)))
            await gate.requests(5)  # neither waits for a place of the text messages
            gone.cancel()
            await asyncio.gather(gone, return_exceptions=True)
            async with asyncio.timeout(10):
                while not journal():
                    await asyncio.sleep(0.01)
                # The run ends a moment after its entry is written. Turning away takes
                # no wait, so a question that is still running after one turn was taken.
                while True:
                    third = asyncio.create_task(running.handle(asked("spoken, third", voice=True)))
                    await asyncio.sleep(0)
                    if not third.done():
                        break
                    await asyncio.sleep(0.01)
            await gate.requests(6)
            gate.open()
            assert (await third).failure is None
            assert (await kept).failure is None
            await asyncio.gather(*texts)

    asyncio.run(scenario())

    assert [entry.source for entry in journal()] == ["speaker"]


@pytest.mark.parametrize(
    ("source", "seconds", "answered"),
    [
        (Source.TELEGRAM, 298, True),
        (Source.TELEGRAM, 302, False),
        (Source.VOICE, 118, True),
        (Source.VOICE, 122, False),
    ],
)
# BLIM-AC6
def test_a_text_message_has_300_seconds_and_a_voice_question_120(
    claude: FakeClaude,
    gate: Gate,
    monkeypatch: pytest.MonkeyPatch,
    source: Source,
    seconds: int,
    answered: bool,
) -> None:
    async def scenario() -> Reply:
        # The event loop's clock is moved forward, so that nothing has to be waited for.
        loop = asyncio.get_running_loop()
        real_time, passed = loop.time, [0]
        monkeypatch.setattr(loop, "time", lambda: real_time() + passed[0])
        async with service_on_socket():
            gate.hold = holding("long")
            asking = asyncio.create_task(ask(Incoming("long work", "chat-1", source)))
            await gate.requests(1)
            passed[0] = seconds
            await asyncio.sleep(0.1)  # a run whose time is up ends now
            gate.open()
            return await asking

    result = asyncio.run(scenario())

    assert (result.failure is None) is answered
    assert ("could not finish" in result.text) is not answered


@pytest.mark.parametrize("voice", [False, True])
# BLIM-AC6, BLIM-AC7, AC 8
def test_a_run_ends_at_its_time_and_waiting_is_not_counted(
    claude: FakeClaude,
    gate: Gate,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    voice: bool,
) -> None:
    async def scenario() -> None:
        async with service(tmp_path, text_seconds=0.6, voice_seconds=0.6) as running:
            gate.hold = holding("never")
            started = asyncio.get_running_loop().time()
            late = await running.handle(asked("never answered", voice=voice))
            assert 0.5 < asyncio.get_running_loop().time() - started < 5
            assert late.failure is not None
            assert late.failure.kind in ("TimeoutError", "limit")
            assert late.failure.stage == "brain"
            assert "could not finish" in late.text
            assert late.spoken == late.text
        if voice:
            return
        # A second message waits longer than the limit for the first, and is answered.
        forward = moving_clock(monkeypatch)
        async with service(tmp_path) as running:
            before = len(gate.asked)
            blocking = asyncio.create_task(running.handle(asked("never again")))
            waiting = asyncio.create_task(running.handle(asked("waiting")))
            await gate.requests(before + 1)  # the first of these two is at work
            forward(302)
            assert (await blocking).failure is not None
            assert (await waiting).failure is None

    asyncio.run(scenario())


# BLIM-AC8
def test_three_of_four_messages_run_and_the_fourth_begins_when_one_ends(
    claude: FakeClaude, gate: Gate, tmp_path: Path
) -> None:
    async def scenario() -> None:
        async with service(tmp_path) as running:
            gate.hold = holding("question")
            runs = [
                asyncio.create_task(running.handle(asked(f"question {n}", f"chat-{n}")))
                for n in range(4)
            ]
            await gate.requests(3)
            await asyncio.sleep(0.2)
            assert len(gate.asked) == 3
            runs[0].cancel()
            await gate.requests(4)
            gate.open()
            await asyncio.gather(*runs, return_exceptions=True)

    asyncio.run(scenario())


@pytest.mark.parametrize("variable", ["SPEAKER_BRAIN_MODEL", "SPEAKER_RESEARCHER_MODEL"])
# BLIM-AC15, AC 7
def test_a_model_without_a_price_is_not_asked_and_reminders_are_still_sent(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, variable: str
) -> None:
    monkeypatch.setenv(variable, "claude-unpriced-1")

    async def scenario() -> Reply:
        async with brain(tmp_path) as home:
            now = home.assistant.now()
            home.assistant.reminders.add("chat-1", "Water the plants.", now)
            running = BrainService(home.assistant)
            result = await running.handle(asked("Hello"))
            await running.send_due_reminders(home.assistant.now())
            await running.close()
            return result

    result = asyncio.run(scenario())

    assert claude.bodies == []
    assert result.failure is not None
    assert result.failure.kind == "NoPrice"
    assert "could not answer" in result.text
    assert left() == [("Reminder: Water the plants.", "chat-1")]


# BSVC-AC4, AC 1, AC 11, AC 12
def test_memory_and_reminders_survive_a_new_service_in_a_private_folder(claude: FakeClaude) -> None:
    due = "2099-01-31T08:30:00"

    def script(body: Body) -> Body:
        if "remind me" in sent(body) and not tool_results(body):
            return reply(use("set_reminder", {"text": "Call.", "at": due}))
        if holding("which")(body):
            return reply(use("list_reminders", call="9"))
        return reply("Noted.")

    claude.script = script

    async def once(text: str, conversation: str = "chat-1") -> None:
        async with service_on_socket():
            answer = await ask(Incoming(text, conversation, Source.TELEGRAM))
            assert (answer.text, answer.failure) == ("Noted.", None)

    asyncio.run(once("teal: remind me"))
    asyncio.run(once("which reminders?"))

    assert "teal" in sent(claude.bodies[-1])
    assert "Call." in json.dumps(tool_results(claude.bodies[-1]))
    assert "plain text" in system_text(claude.bodies[-1]).lower()

    asyncio.run(once("which reminders?", "chat-2"))

    # Another conversation sees neither the messages nor the reminders.
    assert "teal" not in sent(claude.bodies[-1])
    assert "Call." not in json.dumps(tool_results(claude.bodies[-1]))
    folder = Settings().data_dir / "brain"
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700
    assert (folder / "tasks.sqlite").is_file()  # BSVC-AC4, AC 11: the kept tasks too


@pytest.mark.parametrize(("voice", "conversation"), [(False, "chat-1"), (True, None)])
# BASK-AC3, AC 4
def test_a_slow_run_is_pending_and_its_text_goes_to_the_outbox(
    claude: FakeClaude,
    gate: Gate,
    monkeypatch: pytest.MonkeyPatch,
    voice: bool,
    conversation: str | None,
) -> None:
    monkeypatch.setenv("TELEGRAM_ACCOUNTS", "1001")
    claude.script = lambda body: reply("Short.\n\nThe full answer." if voice else "Full.")
    source = Source.VOICE if voice else Source.TELEGRAM

    async def scenario() -> None:
        async with service_on_socket():
            gate.hold = holding("slow")
            result = await ask(Incoming("slow", "chat-1", source), wait_seconds=0.05)
            assert result.pending
            assert result.failure is None
            assert "answer" in result.text
            assert left() == []
            gate.open()
            await outbox_holds(1)
            quick = await ask(Incoming("quick", "chat-1", source), wait_seconds=30)
            assert not quick.pending

    asyncio.run(scenario())

    assert left() == [("The full answer." if voice else "Full.", conversation)]


# BASK-AC4, AC 5
def test_without_an_owner_a_slow_voice_question_ends_in_time(
    claude: FakeClaude, gate: Gate, monkeypatch: pytest.MonkeyPatch
) -> None:
    claude.script = lambda body: reply(use("current_date_and_time"))

    async def scenario() -> None:
        forward = moving_clock(monkeypatch)
        async with service_on_socket():
            gate.hold = lambda body: bool(tool_results(body))
            incoming = Incoming("slow", "chat-1", Source.VOICE)
            asking = asyncio.create_task(ask(incoming, wait_seconds=30))
            await gate.requests(2)  # the first request is answered, the second held
            forward(31)
            result = await asking
            assert result.pending is False
            assert "in time" in result.spoken
            assert result.failure is not None
            assert len(result.model_calls) == 1
            gate.open()
            await asyncio.sleep(0.2)

    asyncio.run(scenario())

    assert len(gate.asked) == 2
    assert left() == []


def test_a_stop_tells_a_waiting_voice_caller_that_the_brain_cannot_be_reached(
    claude: FakeClaude, gate: Gate, tmp_path: Path
) -> None:
    # BASK-AC14, AC 8
    claude.script = lambda body: reply(use("current_date_and_time"))

    async def scenario() -> Reply:
        async with brain(tmp_path) as home:
            running = BrainService(home.assistant)
            gate.hold = lambda body: bool(tool_results(body))
            asking = await arrives(running, asked("slow", voice=True, wait=30))
            await gate.requests(2)
            await running.close(grace=0)
            return await asking

    result = asyncio.run(scenario())

    assert (result.text, result.spoken) == (NOT_REACHED, NOT_REACHED)
    assert result.failure == Failure("connection", "CancelledError")
    assert not result.pending
    assert len(result.model_calls) == 1


@pytest.mark.parametrize("terminal", [False, True], ids=["text message", "think"])
def test_a_stop_tells_a_waiting_text_caller_that_the_work_was_not_finished(
    claude: FakeClaude, gate: Gate, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, terminal: bool
) -> None:
    # BASK-AC15, AC 8
    monkeypatch.setenv("TELEGRAM_ACCOUNTS", "1001")
    reminder = use("set_reminder", {"text": "Buy bread.", "at": "2099-01-31T08:30:00"})
    # The terminal has neither reminders nor tasks, so its run changes nothing.
    changes = [] if terminal else [reminder, start("alpha")]
    first = reply(*changes) if changes else reply(use("current_date_and_time"))

    def script(body: Body) -> Body:
        return reply("A report.") if role(body) == "background" else first

    claude.script = script

    async def scenario() -> Reply:
        async with brain(tmp_path) as home:
            running = BrainService(home.assistant)
            gate.hold = lambda body: role(body) == "text" and bool(tool_results(body))
            asking = await arrives(running, asked("change them", terminal=terminal))
            async with asyncio.timeout(10):
                while not any(map(gate.hold, gate.asked)):  # the tools have run
                    await asyncio.sleep(0.01)
            await running.close(grace=0)
            return await asking

    result = asyncio.run(scenario())

    sentence, *lines = result.text.split("\n")
    assert sentence == "Sorry, I could not finish that. Please try again."
    if terminal:
        assert lines == []
    else:
        added, started = sorted(lines, key=lambda line: line.startswith("Task "))
        assert added.startswith("Reminder 1 is set for ")
        assert added.endswith(": Buy bread.")
        assert started == "Task 1 is started: alpha"
    assert result.failure == Failure("brain", "CancelledError")
    assert not result.pending
    assert len(result.model_calls) == 1
    # The caller got it: only the background task has a message of its own.
    assert [text for text, _ in left() if not text.startswith("Your request: ")] == []


def test_a_stop_while_a_voice_question_is_given_up_does_not_record_it_twice(
    claude: FakeClaude, gate: Gate, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    claude.script = lambda body: reply(use("current_date_and_time"))

    async def scenario() -> Reply:
        forward = moving_clock(monkeypatch)
        async with brain(tmp_path) as home:
            running = BrainService(home.assistant)
            gate.hold = lambda body: bool(tool_results(body))
            gate.seconds_to_stop = 0.2
            asking = asyncio.create_task(running.handle(asked("slow", voice=True, wait=30)))
            await gate.requests(2)
            forward(31)
            async with asyncio.timeout(10):
                await gate.cancelled.wait()  # the wait is over, the run is still stopping
            await running.close(grace=0)
            return await asking

    result = asyncio.run(scenario())

    assert len(result.model_calls) == 1  # the caller records these
    assert journal() == []


# BASK-AC5, BRAIN-AC12, AC 6
def test_a_lost_client_stops_the_work_of_a_running_and_of_a_queued_message(
    claude: FakeClaude, gate: Gate, monkeypatch: pytest.MonkeyPatch
) -> None:
    claude.script = lambda body: reply(use("current_date_and_time"))
    queued, given_up = asyncio.Event(), asyncio.Event()
    handle = BrainService.handle

    async def watched(self: BrainService, request: Request) -> Reply:
        # `handle` starts the run before it first waits, so the loop's next turn has it queued.
        second = request.incoming is not None and request.incoming.text == "bravo"
        if second:
            asyncio.get_running_loop().call_soon(queued.set)
        try:
            return await handle(self, request)
        finally:
            if second:
                given_up.set()

    monkeypatch.setattr(BrainService, "handle", watched)

    async def scenario() -> None:
        running = asyncio.create_task(run(Settings()))
        await serving()
        gate.hold = holding("alpha")
        first = asyncio.create_task(ask(Incoming("alpha", "chat-1", Source.TELEGRAM)))
        await gate.requests(1)
        second = asyncio.create_task(ask(Incoming("bravo", "chat-1", Source.TELEGRAM)))
        async with asyncio.timeout(10):
            await queued.wait()
            second.cancel()  # closes its connection
            await given_up.wait()
            first.cancel()
            await gate.cancelled.wait()  # the service has stopped the request under way
        gate.open()
        claude.script = lambda body: reply("Fine.")
        assert (await ask(Incoming("charlie", "chat-1", Source.TELEGRAM))).text == "Fine."
        running.cancel()
        await asyncio.gather(running, return_exceptions=True)

    asyncio.run(scenario())

    assert len(gate.asked) == 2
    later = json.dumps(gate.asked[-1]["messages"])
    assert later.index("alpha") < later.index("bravo") < later.index("charlie")
    assert later.count(NOTE) == 2
    assert "tool_use" not in later


@pytest.mark.parametrize("end", ["cancelled", "connection closed"])
# BASK-AC5, AC 12, BREC-AC32, AC 13
def test_a_caller_that_goes_before_pending_stops_the_run_and_the_brain_journals_it(
    claude: FakeClaude, gate: Gate, end: str
) -> None:
    claude.script = lambda body: reply(use("current_date_and_time"))

    async def scenario() -> None:
        async with service_on_socket():
            gate.hold = holding("slow")
            if end == "cancelled":
                incoming = Incoming("slow", "chat-1", Source.TELEGRAM)
                asking = asyncio.create_task(ask(incoming, wait_seconds=1000))
                await gate.requests(1)
                asking.cancel()
            else:  # a program that ended: it says nothing before the connection goes
                _reader, writer = await asyncio.open_unix_connection(socket_path())
                writer.write(request_to_line(asked("slow", wait=1000)))
                await gate.requests(1)
                writer.close()
            async with asyncio.timeout(10):
                await gate.cancelled.wait()
            gate.open()

    asyncio.run(scenario())

    assert len(gate.asked) == 1
    assert len(journal()) == 1


@pytest.mark.parametrize("voice", [False, True], ids=["chat", "spoken"])
# BREC-AC32, AC 13
def test_a_question_the_client_gave_up_on_is_left_to_the_caller(
    claude: FakeClaude, gate: Gate, monkeypatch: pytest.MonkeyPatch, voice: bool
) -> None:
    # The client's limit is then 60 seconds: within the run's time and long before the
    # service's own wait is over.
    monkeypatch.setattr(client, "MARGIN_SECONDS", -940.0)
    claude.script = lambda body: reply(use("current_date_and_time"))
    source = Source.VOICE if voice else Source.TELEGRAM

    async def scenario() -> Reply:
        forward = moving_clock(monkeypatch)
        async with service_on_socket():
            gate.hold = holding("slow")
            incoming = Incoming("slow", "chat-1", source)
            asking = asyncio.create_task(ask(incoming, wait_seconds=1000))
            await gate.requests(1)
            forward(61)
            async with asyncio.timeout(10):
                result = await asking
                await gate.cancelled.wait()
            return result

    result = asyncio.run(scenario())

    assert result.failure == Failure("connection", "TimeoutError")
    assert len(gate.asked) == 1
    assert journal() == []


# BREC-AC32, AC 13
@pytest.mark.parametrize("voice", [False, True], ids=["chat", "spoken"])
def test_a_wait_that_runs_out_after_the_client_gave_up_stops_the_run(
    claude: FakeClaude, gate: Gate, monkeypatch: pytest.MonkeyPatch, voice: bool
) -> None:
    # With an owner, a voice question too would be told `pending`.
    monkeypatch.setenv("TELEGRAM_ACCOUNTS", "1001")
    claude.script = lambda body: reply(use("current_date_and_time"))
    source = Source.VOICE if voice else Source.TELEGRAM

    async def scenario() -> Reply:
        forward = moving_clock(monkeypatch)
        async with service_on_socket():
            gate.hold = holding("slow")
            incoming = Incoming("slow", "chat-1", source)
            asking = asyncio.create_task(ask(incoming, wait_seconds=30))
            await gate.requests(1)
            # In one step, as after a stall: when the loop goes on, both the service's
            # wait and the client's limit are due.
            forward(30 + client.MARGIN_SECONDS + 1)
            async with asyncio.timeout(10):
                result = await asking
                await gate.cancelled.wait()
            return result

    result = asyncio.run(scenario())

    assert result.failure == Failure("connection", "TimeoutError")
    assert len(gate.asked) == 1
    assert journal() == []
    assert left() == []


# BREC-AC32, AC 13
def test_a_service_that_reads_late_still_leaves_the_question_to_the_caller(
    claude: FakeClaude, monkeypatch: pytest.MonkeyPatch
) -> None:
    handled = asyncio.Event()
    handle = BrainService.handle

    async def watched(self: BrainService, request: Request) -> Reply:
        try:
            return await handle(self, request)
        finally:
            handled.set()

    monkeypatch.setattr(BrainService, "handle", watched)

    async def scenario() -> None:
        async with service_on_socket():
            # Without a turn of the loop, so the service finds all of it waiting: the
            # line, the client's byte and the end of the connection.
            with socket.socket(socket.AF_UNIX) as late:
                late.connect(str(socket_path()))
                late.sendall(request_to_line(asked("slow", wait=1000)) + client.GIVEN_UP)
            async with asyncio.timeout(10):
                await handled.wait()

    asyncio.run(scenario())

    assert journal() == []


class OutwaitedTelegram(FakeTelegram):
    """Lets the bot's limit for a reply pass, once `under_way` says so."""

    def __init__(
        self,
        monkeypatch: pytest.MonkeyPatch,
        under_way: Callable[[], bool],
        *updates: dict[str, Any],
    ) -> None:
        super().__init__(*updates)
        self.monkeypatch = monkeypatch
        self.under_way = under_way
        self.outwaited = False
        self.done = lambda: self.sent

    async def do_request(
        self,
        url: str,
        method: str,
        request_data: RequestData | None = None,
        *_args: object,
        **_kwargs: object,
    ) -> tuple[int, bytes]:
        # The bot shows that it is typing while it waits, on the loop whose clock counts.
        if url.endswith("/sendChatAction") and not self.outwaited:
            async with asyncio.timeout(10):
                while not self.under_way():
                    await asyncio.sleep(0.01)
            self.outwaited = True
            moving_clock(self.monkeypatch)(bot.WAIT_SECONDS + client.MARGIN_SECONDS + 1)
        return await super().do_request(url, method, request_data)


@contextmanager
def frozen_brain() -> Iterator[None]:
    """A socket that takes a connection and never reads it, as a frozen process does."""
    socket_path().parent.mkdir(parents=True, exist_ok=True)
    with socket.socket(socket.AF_UNIX) as frozen:
        frozen.bind(str(socket_path()))
        frozen.listen()
        yield


@contextmanager
def brain_in_a_thread(folder: Path) -> Iterator[None]:
    """The service on its socket, beside the bot, which runs an event loop of its own."""
    ready, stop = threading.Event(), threading.Event()

    async def serve() -> None:
        async with service(folder) as running:
            listening = await server.serve(running.handle, socket_path())
            ready.set()
            await asyncio.to_thread(stop.wait)
            listening.close()

    thread = threading.Thread(target=lambda: asyncio.run(serve()))
    thread.start()
    try:
        assert ready.wait(10)
        yield
    finally:
        stop.set()
        thread.join()


@pytest.mark.parametrize("runs_it", [False, True], ids=["never run", "noticed later"])
# BREC-AC32, AC 13
def test_a_question_the_bot_gave_up_on_has_one_entry_in_the_end(
    claude: FakeClaude, gate: Gate, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, runs_it: bool
) -> None:
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", TOKEN)
    monkeypatch.setenv("TELEGRAM_ACCOUNTS", str(OWNER))
    claude.script = lambda body: reply(use("current_date_and_time"))
    gate.hold = holding("slow")
    under_way = (lambda: bool(gate.asked)) if runs_it else (lambda: True)
    telegram = OutwaitedTelegram(monkeypatch, under_way, update(1, text="slow"))

    with brain_in_a_thread(tmp_path) if runs_it else frozen_brain():
        assert run_bot(monkeypatch, telegram, FakeAnthropic()) == 0
        if runs_it:  # the service has seen that the bot gave up, before it is stopped
            deadline = time.monotonic() + 10
            while not gate.cancelled.is_set():
                assert time.monotonic() < deadline
                time.sleep(0.01)

    [entry] = journal()
    assert (entry.source, entry.failed_stage, entry.cause) == (
        "Telegram",
        "connection",
        "TimeoutError",
    )
    assert len(gate.asked) == int(runs_it)


# BREC-AC32, AC 13
def test_a_line_that_was_cut_off_is_no_request(claude: FakeClaude) -> None:
    async def scenario() -> bytes:
        async with service_on_socket():
            reader, writer = await asyncio.open_unix_connection(socket_path())
            writer.write(request_to_line(asked("cut off")).removesuffix(b"\n"))
            writer.write_eof()
            async with asyncio.timeout(10):
                answer = await reader.read()
            writer.close()
            return answer

    assert asyncio.run(scenario()) == b""
    assert claude.bodies == []
    assert journal() == []


# BREC-AC32, AC 13
def test_a_pending_run_is_journalled_by_the_brain_whatever_the_client_then_says(
    claude: FakeClaude, gate: Gate
) -> None:
    async def scenario() -> None:
        async with service_on_socket():
            gate.hold = holding("slow")
            reader, writer = await asyncio.open_unix_connection(socket_path())
            writer.write(request_to_line(asked("slow", wait=0.05)))
            async with asyncio.timeout(10):
                assert reply_from_line(await reader.readline()).pending
            writer.write(client.GIVEN_UP)
            writer.close()
            gate.open()
            await outbox_holds(1)

    asyncio.run(scenario())

    assert len(journal()) == 1


@pytest.mark.parametrize(("voice", "conversation"), [(False, "chat-1"), (True, None)])
# BASK-AC6, AC 4
def test_a_stop_says_where_the_result_was_due_that_the_work_was_not_finished(
    claude: FakeClaude,
    gate: Gate,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    voice: bool,
    conversation: str | None,
) -> None:
    monkeypatch.setenv("TELEGRAM_ACCOUNTS", "1001")

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            running = BrainService(home.assistant)
            gate.hold = holding("slow")
            assert (await running.handle(asked("slow", voice=voice, wait=0.05))).pending
            await running.close(grace=0.1)
            gate.open()
            if not voice:
                await BrainService(home.assistant).handle(asked("next"))

    asyncio.run(scenario())

    [(text, where)] = left()
    assert "not finished" in text
    assert where == conversation
    if not voice:
        assert NOTE in sent(claude.bodies[-1])


@pytest.mark.parametrize("voice", [False, True], ids=["typed", "spoken"])
# BASK-AC23, AC 1
def test_a_late_answer_waits_with_its_details(
    claude: FakeClaude,
    gate: Gate,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    voice: bool,
) -> None:
    monkeypatch.setenv("TELEGRAM_ACCOUNTS", "1001")

    def script(body: Body) -> Body:
        if "slow" not in sent(body):
            return reply("First answer.")
        if not tool_results(body):
            return reply(use("current_date_and_time"))
        return reply("It is late.")

    claude.script = script
    spoken = (Exchange("One?", "One."), Exchange("Two?", "Two."))

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            running = BrainService(home.assistant)
            if not voice:
                await running.handle(asked("First question"))
            gate.hold = holding("slow")
            request = asked("slow", voice=voice, wait=0.05, earlier=spoken if voice else ())
            assert (await running.handle(request)).pending
            gate.open()
            await outbox_holds(1)
            await running.close(grace=1)

    before = datetime.now(UTC) - timedelta(seconds=1)
    asyncio.run(scenario())

    [(_, message)] = outbox.waiting(Settings())
    details = message.details
    assert details is not None
    way_in = WayIn.SPEAKER if voice else WayIn.TELEGRAM
    assert (details.question, details.way_in, details.spoken) == ("slow", way_in, None)
    earlier = [(exchange.question, exchange.answer) for exchange in details.earlier]
    assert earlier == (
        [("One?", "One."), ("Two?", "Two.")] if voice else [("First question", "First answer.")]
    )
    assert details.tool_calls is not None
    assert [call.name for call in details.tool_calls] == ["current_date_and_time"]
    assert details.models
    assert before <= details.asked_at <= datetime.now(UTC)


@pytest.mark.parametrize("ending", ["failed", "cut by a stop", "no days"])
# BASK-AC23, AC 1
def test_what_is_no_late_answer_to_mark_waits_without_details(
    claude: FakeClaude,
    gate: Gate,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    ending: str,
) -> None:
    if ending == "no days":
        monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")
    claude.script = lambda body: (
        reply("half", stop="max_tokens") if ending == "failed" else reply("Full.")
    )

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            home.assistant.reminders.add("chat-1", "Water the plants.", home.assistant.now())
            running = BrainService(home.assistant)
            gate.hold = holding("slow")
            assert (await running.handle(asked("slow", wait=0.05))).pending
            if ending == "cut by a stop":
                await running.close(grace=0)
            else:
                gate.open()
                await outbox_holds(1)
            await running.send_due_reminders(home.assistant.now())
            await running.close(grace=1)

    asyncio.run(scenario())

    assert [message.details for _, message in outbox.waiting(Settings())] == [None, None]


@pytest.mark.parametrize("traced", [True, False], ids=["with the key", "without"])
# BASK-AC24, MARK-AC30, BASK-AC23
def test_a_reply_and_a_late_answer_name_their_trace_and_what_was_cut(
    claude: FakeClaude,
    gate: Gate,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    traced: bool,
) -> None:
    monkeypatch.setenv("TELEGRAM_ACCOUNTS", "1001")
    exporter = InMemorySpanExporter()
    if traced:
        monkeypatch.setenv("PHOENIX_API_KEY", "phoenix-fake-key")
        monkeypatch.setattr(tracing, "make_exporter", lambda settings: exporter)
    claude.script = lambda body: reply("Fine.")
    spoken = (Exchange("Before?", "Yes."), Exchange("And?", "No."))
    of_caller = "ab" * 16
    context = f"00-{of_caller}-{'cd' * 8}-01"

    async def scenario() -> list[Reply]:
        async with brain(tmp_path) as home:
            running = BrainService(home.assistant)
            replies = [await running.handle(asked(text)) for text in ("One", "Two", "Three")]
            handed_over = Incoming("Spoken", "speaker", Source.VOICE, spoken, trace_context=context)
            replies.append(await running.handle(Request(handed_over)))
            gate.hold = holding("slow")
            replies.append(await running.handle(asked("slow typed", wait=0.05)))
            said = asked("slow said", voice=True, wait=0.05, earlier=spoken)
            replies.append(await running.handle(said))
            gate.open()
            await outbox_holds(2)
            await running.close(grace=1)
            return replies

    one, two, three, handed, *pending = asyncio.run(scenario())

    traces = {
        span.attributes["input.value"]: f"{span.context.trace_id:032x}"
        for span in exporter.get_finished_spans()
        if span.name == "turn" and span.context and span.attributes
    }
    assert [each.trace_id for each in (one, two, three)] == (
        [traces["One"], traces["Two"], traces["Three"]] if traced else [None] * 3
    )
    assert handed.trace_id == (of_caller if traced else None)
    assert [each.earlier_cut for each in (one, two, three, handed)] == [False, False, True, False]
    assert [(each.pending, each.trace_id) for each in pending] == [(True, None)] * 2
    late = {
        message.details.question: (message.details.trace_id, message.details.earlier_cut)
        for _, message in outbox.waiting(Settings())
        if message.details
    }
    assert late == {
        "slow typed": (traces.get("slow typed"), True),
        "slow said": (traces.get("slow said"), False),
    }
    assert bool(traces) is traced


# The service is killed while a caller was told `pending`.
KILLED = """
import asyncio, os
import httpx2

async def hang(*arguments):
    await asyncio.sleep(60)

httpx2.AsyncHTTPTransport.handle_async_request = hang

from homespeaker.brain.client import Incoming, Source, ask, socket_path
from homespeaker.brain.service import run
from homespeaker.settings import Settings

async def main():
    running = asyncio.create_task(run(Settings()))
    while not socket_path().exists():
        await asyncio.sleep(0.01)
    reply = await ask(Incoming("slow", "chat-1", Source.TELEGRAM), wait_seconds=0.2)
    assert reply.pending, reply
    os._exit(7)

asyncio.run(main())
"""


# BASK-AC10
def test_a_killed_service_leaves_nothing_about_its_run(claude: FakeClaude) -> None:
    done = subprocess.run(
        [sys.executable, "-c", KILLED], capture_output=True, text=True, timeout=60
    )
    assert done.returncode == 7, done.stderr

    async def scenario() -> None:
        running = asyncio.create_task(run(Settings()))
        await serving()
        await asyncio.sleep(0.5)
        running.cancel()
        await asyncio.gather(running, return_exceptions=True)

    asyncio.run(scenario())

    assert left() == []


def refused() -> httpx2.Response:
    return httpx2.Response(400, json={"type": "error", "error": {"message": "secret cause"}})


@pytest.mark.parametrize(
    "answer",
    [
        refused(),
        reply("half a sen", stop="refusal"),
        reply("half a sen", stop="max_tokens"),
        reply(),
    ],
    ids=["failed model", "refused", "cut off", "wordless"],
)
# BASK-AC7, BRAIN-AC10, BRAIN-AC12, AC 9
def test_a_failed_run_is_a_reply_without_the_error_or_the_models_words(
    claude: FakeClaude, answer: Body | httpx2.Response
) -> None:
    async def scenario() -> Reply:
        async with service_on_socket():
            claude.script = lambda body: answer
            result = await ask(Incoming("failing message", "chat-1", Source.TELEGRAM))
            claude.script = lambda body: reply("Fine.")
            await ask(Incoming("next", "chat-1", Source.TELEGRAM))
            return result

    result = asyncio.run(scenario())

    assert result.failure is not None
    assert result.failure.stage == "brain"
    assert result.failure.kind.endswith("Error")
    assert "could not answer" in result.text
    assert "secret cause" not in result.text
    assert "half a sen" not in result.text
    later = sent(claude.bodies[-1])
    assert "failing message" in later
    assert NOTE in later
    assert "half a sen" not in later


# BRAIN-AC12, BLIM-AC7
def test_a_run_that_could_not_finish_leaves_the_message_and_the_note_only(
    claude: FakeClaude, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        if role(body) == "research":
            return reply("THE REPORT")
        # The closing request, after a fourth task, gives no words.
        return reply() if closing(body) else reply(task())

    claude.script = script

    async def scenario() -> None:
        async with service(tmp_path) as running:
            first = await running.handle(asked("researched message"))
            assert first.failure is not None
            assert first.failure.kind == "limit"
            assert "could not finish" in first.text
            claude.script = lambda body: reply("Fine.")
            await running.handle(asked("next"))

    asyncio.run(scenario())

    later = sent(claude.bodies[-1])
    assert "researched message" in later
    assert NOTE in later
    assert "THE REPORT" not in later


@pytest.mark.parametrize("end", ["failed", "cancelled", "stopped"])
# BRAIN-AC17
def test_an_unfinished_run_names_the_reminders_it_set_and_cancelled(
    claude: FakeClaude, gate: Gate, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, end: str
) -> None:
    monkeypatch.setenv("TELEGRAM_ACCOUNTS", "1001")
    change = reply(
        use("set_reminder", {"text": "Buy bread.", "at": "2099-01-31T08:30:00"}),
        use("cancel_reminder", {"number": 1}, call="2"),
    )

    def named(text: str) -> None:
        first, *changes = text.split("\n")
        assert first.startswith("Sorry")
        cancelled, added = sorted(changes, key=lambda line: "is set for" in line)
        assert cancelled == "Reminder 1 is cancelled: Old words."
        assert added.startswith("Reminder 2 is set for ")
        assert added.endswith(": Buy bread.")

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            home.assistant.reminders.add("chat-1", "Old words.", home.assistant.now())
            running = BrainService(home.assistant)
            claude.script = lambda body: refused() if tool_results(body) else change
            if end == "failed":
                result = await running.handle(asked("change them"))
                assert "could not answer" in result.text
                assert result.spoken == result.text
                named(result.text)
            else:
                gate.hold = lambda body: bool(tool_results(body))
                wait = 0.05 if end == "stopped" else None
                asking = asyncio.create_task(running.handle(asked("change them", wait=wait)))
                await gate.requests(2)  # both tools have run
                if end == "cancelled":
                    asking.cancel()
                    await asyncio.gather(asking, return_exceptions=True)
                else:
                    assert (await asking).pending
                    await running.close(grace=0.1)
                    [(notice, _)] = left()
                    assert "not finished" in notice
                    named(notice)
                    running = BrainService(home.assistant)
                gate.open()
            claude.script = lambda body: reply("Fine.")
            await running.handle(asked("next"))
            await running.close()

    asyncio.run(scenario())

    later = sent(claude.bodies[-1])
    assert NOTE in later
    assert "Reminder 1 is cancelled: Old words." in later
    assert "Reminder 2 is set for " in later


def test_a_memory_with_a_dangling_tool_call_still_takes_a_message(
    claude: FakeClaude, gate: Gate, tmp_path: Path
) -> None:
    claude.script = lambda body: reply(task())

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            gate.hold = lambda body: role(body) == "research"
            # Run without the service and cut off, as a crash leaves the memory.
            crashed = asyncio.create_task(home.text("before the crash"))
            await gate.requests(2)
            crashed.cancel()
            await asyncio.gather(crashed, return_exceptions=True)
            gate.open()
            claude.script = lambda body: reply("Fine.")
            running = BrainService(home.assistant)
            assert (await running.handle(asked("after the crash"))).text == "Fine."
            await running.close()

    asyncio.run(scenario())

    assert "task" in tool_names(claude.bodies[-1])
    assert "before the crash" in sent(claude.bodies[-1])


# BASK-AC9
def test_think_has_a_conversation_of_its_own(claude: FakeClaude, tmp_path: Path) -> None:
    async def scenario() -> None:
        async with service(tmp_path) as running:
            claude.script = lambda body: reply("Teal noted.")
            await running.handle(asked("chat secret", "terminal"))
            claude.script = lambda body: reply("First.")
            await running.handle(asked("first think", "terminal", terminal=True))
            await running.handle(asked("second think", "terminal", terminal=True))

    asyncio.run(scenario())

    second = sent(claude.bodies[-1])
    assert "first think" in second
    assert "First." in second
    assert "chat secret" not in second


def test_brain_without_a_key_exits_2_and_names_it(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["brain"]) == 2
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err


# BASK-AC11, AC 8
def test_a_second_brain_exits_1_and_takes_over_nothing(claude: FakeClaude) -> None:
    async def other(request: Request) -> Reply:
        return Reply(text="ready")

    # What the first one keeps: a task at work.
    folder = Settings().data_dir / "brain"
    folder.mkdir(parents=True)
    store = TaskStore(folder / "tasks.sqlite")
    number = store.add("chat-1", "boats", "tell me about boats", "find out about boats")
    assert number is not None
    assert store.begin(number, datetime.now(UTC))
    kept_before: list[Task] = store.all()

    loop = asyncio.new_event_loop()
    thread = threading.Thread(target=loop.run_forever)
    thread.start()
    try:
        listening = asyncio.run_coroutine_threadsafe(server.serve(other, socket_path()), loop)
        first = listening.result(timeout=5)

        # The lock the first one holds while it writes: the second must not take
        # the file it cannot read for a damaged one.
        with contextlib.closing(sqlite3.connect(folder / "tasks.sqlite")) as writing:
            writing.execute("BEGIN EXCLUSIVE")
            assert cli.main(["brain"]) == 1
        assert store.all() == kept_before
        assert left() == []

        loop.call_soon_threadsafe(first.close)
    finally:
        loop.call_soon_threadsafe(loop.stop)
        thread.join()
        loop.close()


def not_finished(name: str, conversation: str = "chat-1") -> tuple[str, str]:
    return about(name, NOT_FINISHED), conversation


def hold_tasks(gate: Gate) -> None:
    """Hold every request of a task and every message with the word `slow`."""
    gate.hold = lambda body: of_task()(body) or holding("slow")(body)


async def tasks_at_work(gate: Gate, number: int) -> None:
    async with asyncio.timeout(10):
        while len([body for body in gate.asked if of_task()(body)]) < number:
            await asyncio.sleep(0.01)


# BASK-AC6, AC 8
def test_a_stop_tells_of_a_pending_run_and_of_each_task_once(
    claude: FakeClaude, gate: Gate, tmp_path: Path
) -> None:
    claude.script = chat_and_tasks

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            running = BrainService(home.assistant)
            hold_tasks(gate)
            await running.handle(asked("start:alpha start:beta"))
            await running.handle(asked("start:gamma", "chat-2"))  # it waits
            await tasks_at_work(gate, 2)
            assert (await running.handle(asked("slow", "chat-3", wait=0.05))).pending
            await running.close(grace=0.1)
            told_at_the_stop = sorted(left())
            assert [where for _, where in told_at_the_stop] == [
                "chat-3",
                "chat-1",
                "chat-1",
                "chat-2",
            ]
            assert set(told_at_the_stop) >= {
                not_finished("alpha"),
                not_finished("beta"),
                not_finished("gamma", "chat-2"),
            }
            assert "not finished" in told_at_the_stop[0][0]

            next_start = BrainService(home.assistant)
            await next_start.recover_tasks()
            assert sorted(left()) == told_at_the_stop

    asyncio.run(scenario())


# The service is killed with two tasks at work and a third one waiting. Each task has
# had `REPLIES` replies of its model, and its next request is never answered.
KILLED_WITH_TASKS = """
import asyncio, json, os
import httpx2
import pytest

from homespeaker.brain.client import Incoming, Source, ask
from homespeaker.brain.service import run
from homespeaker.settings import Settings
from tests.fake_claude_brain import FakeClaude, reply, role, serving, tool_results, use
from tests.test_brain_tasks import chat_and_tasks

REPLIES = int(os.environ["KILL_AFTER_REPLIES"])
hanging = []

def script(body):
    if role(body) == "background":
        usage = {"input_tokens": 777, "output_tokens": 20}
        call = str(len(body["messages"]))
        return reply(use("current_date_and_time", call=call), usage=usage)
    return chat_and_tasks(body)

async def main():
    claude = FakeClaude(pytest.MonkeyPatch())
    claude.script = script
    answer = httpx2.AsyncHTTPTransport.handle_async_request

    async def handle(transport, request):
        body = json.loads(request.content)
        if role(body) == "background" and len(tool_results(body)) == REPLIES:
            hanging.append(body)
            await asyncio.sleep(60)
        return await answer(transport, request)

    httpx2.AsyncHTTPTransport.handle_async_request = handle
    running = asyncio.create_task(run(Settings()))
    await serving()
    await ask(Incoming("start:alpha start:beta", "chat-1", Source.TELEGRAM))
    await ask(Incoming("start:gamma", "chat-2", Source.TELEGRAM))
    async with asyncio.timeout(30):
        while len(hanging) < 2:
            await asyncio.sleep(0.01)
    os._exit(7)

asyncio.run(main())
"""


def killed_with_tasks(monkeypatch: pytest.MonkeyPatch, *, replies: int = 0) -> None:
    monkeypatch.setenv("KILL_AFTER_REPLIES", str(replies))
    done = subprocess.run(
        [sys.executable, "-c", KILLED_WITH_TASKS],
        capture_output=True,
        text=True,
        timeout=60,
        cwd=REPO_ROOT,
    )
    assert done.returncode == 7, done.stderr


async def start_and_stop() -> None:
    """One start of the service as `homespeaker brain` runs it. Recovery precedes the socket."""
    async with service_on_socket():
        pass


# BASK-AC11, AC 8
def test_a_task_lost_in_a_kill_is_told_once_at_the_next_start(
    claude: FakeClaude, gate: Gate, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    killed_with_tasks(monkeypatch)
    assert left() == []

    asyncio.run(start_and_stop())
    told_after_the_kill = sorted(left())
    assert told_after_the_kill == [
        not_finished("alpha"),
        not_finished("beta"),
        not_finished("gamma", "chat-2"),
    ]
    asyncio.run(start_and_stop())
    assert sorted(left()) == told_after_the_kill

    # One stopped in order tells of its tasks itself, and leaves none for the next start.
    claude.script = chat_and_tasks

    async def stopped_in_order() -> None:
        async with service(tmp_path) as running:
            hold_tasks(gate)
            await running.handle(asked("start:delta", "chat-3"))
            await tasks_at_work(gate, 1)
            await running.close(grace=0.1)

    asyncio.run(stopped_in_order())
    told_at_the_stop = sorted(left())
    assert told_at_the_stop == sorted([*told_after_the_kill, not_finished("delta", "chat-3")])
    asyncio.run(start_and_stop())
    assert sorted(left()) == told_at_the_stop


@pytest.mark.parametrize("end", ["stop", "kill"])
# BTASK-AC11, AC 8
def test_a_task_that_was_cut_off_is_not_begun_again(
    claude: FakeClaude,
    gate: Gate,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    end: str,
) -> None:
    claude.script = calling({"working": use("list_background_tasks", call="list")})

    async def stopped_in_order() -> None:
        async with service(tmp_path) as running:
            hold_tasks(gate)
            await running.handle(asked("start:alpha start:beta"))
            await running.handle(asked("start:gamma"))  # it waits
            await tasks_at_work(gate, 2)
            await running.close(grace=0.1)

    if end == "stop":
        asyncio.run(stopped_in_order())
    else:
        killed_with_tasks(monkeypatch)
    gate.open()
    before = len(gate.asked)

    async def started_again() -> None:
        async with service_on_socket():
            await ask(Incoming("What are you working on?", "chat-1", Source.TELEGRAM))

    asyncio.run(started_again())

    assert not [body for body in gate.asked[before:] if of_task()(body)]
    assert told(claude.bodies[-1]) == ("[]", False)


# BASK-AC12
def test_a_stop_gives_tasks_the_same_time_to_end(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    claude.script = chat_and_tasks
    asked_for: list[Body] = []  # every request, the held ones too
    matching: dict[str, Callable[[Body], bool]] = {
        "alpha": of_task("alpha"),
        "beta": of_task("beta"),
        "late": lambda body: "late:" in json.dumps(body["messages"][0]),
    }
    released: dict[str, asyncio.Event] = {}
    answer = httpx2.AsyncHTTPTransport.handle_async_request

    async def held(transport: object, request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content)
        asked_for.append(body)
        for word, event in released.items():
            if matching[word](body):
                await event.wait()
        return await answer(transport, request)  # type: ignore[arg-type]

    monkeypatch.setattr(httpx2.AsyncHTTPTransport, "handle_async_request", held)

    async def scenario() -> None:
        forward = moving_clock(monkeypatch)
        released.update({word: asyncio.Event() for word in matching})
        async with brain(tmp_path) as home:
            running = BrainService(home.assistant)
            await running.handle(asked("start:alpha start:beta"))
            late = await arrives(running, asked("late: start:gamma", "chat-2"))
            async with asyncio.timeout(10):
                # Both tasks have a request under way, and so has the late message.
                while not all(any(map(match, asked_for)) for match in matching.values()):
                    await asyncio.sleep(0.01)
            closing = asyncio.create_task(running.close())  # with the grace of a real stop
            await asyncio.sleep(0)  # the stop has been asked
            released["late"].set()  # it starts a task during the grace
            assert (await late).text == "I have started it."
            forward(5)  # within the 10 seconds
            await asyncio.sleep(0.1)  # a run whose time is up ends now
            released["alpha"].set()
            await outbox_holds(1)
            assert left() == [(about("alpha"), "chat-1")]
            forward(6)  # 11 seconds in all: the grace is over
            async with asyncio.timeout(5):  # so what is left is cut now, not later
                await closing

    asyncio.run(scenario())

    assert sorted(left()) == sorted(
        [(about("alpha"), "chat-1"), not_finished("beta"), not_finished("gamma", "chat-2")]
    )
    assert not [body for body in asked_for if of_task("gamma")(body)]


# BASK-AC13, AC 6
def test_what_cannot_be_put_in_the_outbox_is_dropped_with_a_warning(
    claude: FakeClaude, gate: Gate, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    folder = blocked("outbox")

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            running = BrainService(home.assistant)
            gate.hold = holding("slow")
            assert (await running.handle(asked("slow", "chat-2", wait=0.05))).pending
            gate.open()
            await running.close()
            folder.unlink()  # the folder takes files from here on
            next_start = BrainService(home.assistant)
            await next_start.recover_tasks()
            await next_start.close()

    asyncio.run(scenario())

    assert left() == []
    warnings = [r.getMessage() for r in caplog.records if "cannot be sent" in r.getMessage()]
    assert len(warnings) == 1
    assert "answer" not in warnings[0]


# BASK-AC11, AC 6
def test_a_start_tells_of_a_task_whose_end_the_kept_tasks_did_not_take(
    claude: FakeClaude, gate: Gate, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    claude.script = chat_and_tasks
    disk, tried = Disk(monkeypatch), sending(monkeypatch)

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            running = BrainService(home.assistant)
            hold_tasks(gate)
            await running.handle(asked("start:alpha"))
            await tasks_at_work(gate, 1)
            disk.takes = "reads"
            folder = blocked("outbox")
            gate.open()
            async with asyncio.timeout(10):
                while not tried:  # the run has ended
                    await asyncio.sleep(0.01)
            await running.close()
            disk.takes = "everything"
            folder.unlink()
            next_start = BrainService(home.assistant)
            await next_start.recover_tasks()
            await next_start.close()

    asyncio.run(scenario())

    assert left() == [not_finished("alpha")]
