"""Reminders set in a conversation and sent when due (reminders.spec.md)."""

from __future__ import annotations

import asyncio
import json
import shutil
import tempfile
import threading
from collections.abc import Awaitable, Callable, Iterator
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from homespeaker import outbox
from homespeaker.brain.client import ask
from homespeaker.brain.messages import Incoming, Request, Source
from homespeaker.brain.reminders import ReminderStore
from homespeaker.brain.service import BrainService
from homespeaker.settings import Settings
from tests.fake_claude_brain import (
    Body,
    Brain,
    FakeClaude,
    brain,
    reply,
    sent,
    service_on_socket,
    tool_results,
    use,
)

SOON = "Water the plants."


@pytest.fixture(autouse=True)
def home(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A home folder whose path is short enough for a Unix socket."""
    folder = Path(tempfile.mkdtemp(prefix="hs-", dir="/tmp"))
    monkeypatch.setenv("HOME", str(folder))
    yield folder
    shutil.rmtree(folder, ignore_errors=True)


@pytest.fixture
def claude(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> FakeClaude:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-fake")
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(clean_env / "data"))
    monkeypatch.setenv("SPEAKER_TIMEZONE", "Europe/Warsaw")
    return FakeClaude(monkeypatch)


def left() -> list[tuple[str, str | None]]:
    return [(message.text, message.conversation) for _, message in outbox.waiting(Settings())]


def with_service(folder: Path, steps: Callable[[Brain, BrainService], Awaitable[object]]) -> None:
    async def scenario() -> None:
        async with brain(folder) as home:
            running = BrainService(home.assistant)
            try:
                await steps(home, running)
            finally:
                await running.close()

    asyncio.run(scenario())


def calls(name: str, **arguments: object) -> Callable[[Body], Body]:
    """The model uses one tool and then answers."""

    def script(body: Body) -> Body:
        if '"tool_result"' in json.dumps(body["messages"][-1]):
            return reply("Done.")
        return reply(use(name, arguments, call=str(len(body["messages"]))))

    return script


def last_result(claude: FakeClaude) -> str:
    return json.dumps(tool_results(claude.bodies[-1])[-1])


async def say(running: BrainService, text: str, conversation: str = "chat-1") -> None:
    request = Request(Incoming(text, conversation, Source.TELEGRAM))
    assert (await running.handle(request)).failure is None


def future() -> datetime:
    return datetime.now(UTC) + timedelta(days=30)


# REM-AC1, REM-AC2
def test_a_reminder_is_listed_and_cancelled_in_its_own_conversation_only(
    claude: FakeClaude, tmp_path: Path
) -> None:
    async def steps(home: Brain, running: BrainService) -> None:
        claude.script = calls("set_reminder", text=SOON, at=future().isoformat())
        await say(running, "Remind me.")
        claude.script = calls("list_reminders")
        await say(running, "Which reminders?", "chat-2")
        assert SOON not in last_result(claude)
        await say(running, "Which reminders?")
        assert SOON in last_result(claude)
        claude.script = calls("cancel_reminder", number=1)
        await say(running, "Cancel 1.", "chat-2")
        assert "no reminder" in last_result(claude)
        claude.script = calls("list_reminders")
        await say(running, "Which reminders?")
        assert SOON in last_result(claude)
        claude.script = calls("cancel_reminder", number=1)
        await say(running, "Cancel 1.")
        assert "cancelled" in last_result(claude)
        await running.send_due_reminders(future() + timedelta(days=1))

    with_service(tmp_path, steps)

    assert left() == []


# REM-AC3
def test_a_past_time_is_refused_and_a_time_without_a_zone_is_the_homes(
    claude: FakeClaude, tmp_path: Path
) -> None:
    async def steps(home: Brain, running: BrainService) -> None:
        claude.script = calls("set_reminder", text="Too late.", at="2020-06-01T08:00:00")
        await say(running, "Remind me.")
        assert "passed" in last_result(claude)
        claude.script = calls("set_reminder", text=SOON, at="2099-06-01T08:00:00")
        await say(running, "Remind me.")
        await running.send_due_reminders(datetime(2099, 6, 1, 5, 59, tzinfo=UTC))
        assert left() == []
        await running.send_due_reminders(datetime(2099, 6, 1, 6, 0, tzinfo=UTC))

    with_service(tmp_path, steps)

    assert left() == [(f"Reminder: {SOON}", "chat-1")]


# REM-AC8
def test_a_time_from_now_is_counted_to_the_second_and_takes_the_place_of_a_time(
    claude: FakeClaude, tmp_path: Path
) -> None:
    moment = datetime(2099, 6, 1, 12, 0, 59, tzinfo=UTC)

    async def steps(home: Brain, running: BrainService) -> None:
        fixed = BrainService(replace(home.assistant, now=lambda: moment))
        both = {"at": "2099-07-01T08:00:00", "in_minutes": 2}
        for times in (both, {}):
            claude.script = calls("set_reminder", text="Never.", **times)
            await say(fixed, "Remind me.")
            assert "`at` or `in_minutes`" in last_result(claude)
            assert home.assistant.reminders.of("chat-1") == []
        claude.script = calls("set_reminder", text=SOON, in_minutes=2)
        await say(fixed, "Remind me in 2 minutes.")
        await fixed.send_due_reminders(moment + timedelta(seconds=119))
        assert left() == []
        await fixed.send_due_reminders(moment + timedelta(seconds=120))
        await fixed.close()

    with_service(tmp_path, steps)

    assert left() == [(f"Reminder: {SOON}", "chat-1")]


# REM-AC4, AC 3
def test_due_reminders_reach_the_outbox_within_10_seconds(claude: FakeClaude) -> None:
    async def holds(number: int) -> None:
        async with asyncio.timeout(10):
            while len(left()) < number:
                await asyncio.sleep(0.05)

    async def tell(message: str, conversation: str, name: str, **arguments: object) -> None:
        """Ask the service something that the model answers with one reminder tool."""
        claude.script = calls(name, **arguments)
        answer = await ask(Incoming(message, conversation, Source.TELEGRAM))
        assert answer.failure is None

    def in_seconds(seconds: float) -> str:
        return (datetime.now(UTC) + timedelta(seconds=seconds)).isoformat()

    async def scenario() -> None:
        passes = datetime.now(UTC) + timedelta(seconds=3)
        async with service_on_socket():
            await tell("Remind me.", "chat-1", "set_reminder", text="Passed.", at=in_seconds(3))
        assert left() == []
        # The time passes while no service runs.
        await asyncio.sleep((passes - datetime.now(UTC)).total_seconds() + 0.5)
        async with service_on_socket():
            await holds(1)
            running = "While running."
            await tell("Remind me.", "chat-2", "set_reminder", text=running, at=in_seconds(2))
            await holds(2)
            await tell("Remind me.", "chat-1", "set_reminder", text="Never.", at=in_seconds(3600))
            await tell("Which reminders?", "chat-1", "list_reminders")
            assert "Never." in last_result(claude)
            await tell("Cancel it.", "chat-1", "cancel_reminder", number=3)
            assert "cancelled" in last_result(claude)
            later = in_seconds(3600)
            await tell("Again in an hour.", "chat-1", "set_reminder", text="Passed.", at=later)
            # What was sent is in the memory, so that "again" can be understood.
            assert "Reminder: Passed." in sent(claude.bodies[-1])

    asyncio.run(scenario())

    assert left() == [("Reminder: Passed.", "chat-1"), ("Reminder: While running.", "chat-2")]


def test_a_reminder_that_is_being_sent_is_not_reported_as_cancelled(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    send = outbox.send
    sending, go_on = threading.Event(), threading.Event()

    def held(settings: Settings, text: str, *, conversation: str | None = None) -> None:
        sending.set()
        go_on.wait(5)
        send(settings, text, conversation=conversation)

    async def steps(home: Brain, running: BrainService) -> None:
        number = home.assistant.reminders.add("chat-1", SOON, datetime.now(UTC))
        monkeypatch.setattr(outbox, "send", held)
        claude.script = calls("cancel_reminder", number=number)
        due = asyncio.create_task(running.send_due_reminders(datetime.now(UTC)))
        await asyncio.to_thread(sending.wait, 5)
        cancelling = asyncio.create_task(say(running, "Cancel it."))
        await asyncio.sleep(0.5)  # the cancel arrives while the reminder is being sent
        go_on.set()
        await asyncio.gather(due, cancelling)
        assert "no reminder" in last_result(claude)

    with_service(tmp_path, steps)

    assert left() == [(f"Reminder: {SOON}", "chat-1")]


def test_a_reminder_cancelled_after_it_was_read_as_due_is_not_sent(tmp_path: Path) -> None:
    store = ReminderStore(tmp_path / "reminders.sqlite")
    store.add("chat-1", SOON, datetime.now(UTC))
    [read] = store.due(datetime.now(UTC))
    store.remove("chat-1", read.number)
    told: list[str] = []

    assert store.send_if_due(read.number, lambda: told.append(SOON)) is False
    assert told == []


# REM-AC5
def test_a_reminder_that_cannot_be_left_in_the_outbox_is_kept(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    send = outbox.send

    def full(*arguments: object, **keywords: object) -> None:
        raise OSError("no space")

    async def steps(home: Brain, running: BrainService) -> None:
        home.assistant.reminders.add("chat-1", SOON, datetime.now(UTC))
        monkeypatch.setattr(outbox, "send", full)
        await running.send_due_reminders(datetime.now(UTC))
        assert left() == []
        monkeypatch.setattr(outbox, "send", send)

    with_service(tmp_path, steps)

    async def later(home: Brain, running: BrainService) -> None:
        # A new service, as after a kill before the reminder was in the outbox.
        await running.send_due_reminders(datetime.now(UTC))

    with_service(tmp_path, later)

    assert left() == [(f"Reminder: {SOON}", "chat-1")]


@pytest.mark.parametrize("killed", [False, True], ids=["running", "killed before remembering"])
# REM-AC6
def test_a_sent_reminder_is_in_memory_before_the_next_message(
    claude: FakeClaude, tmp_path: Path, killed: bool
) -> None:
    async def steps(home: Brain, running: BrainService) -> None:
        await say(running, "Hello.")
        home.assistant.reminders.add("chat-1", SOON, datetime.now(UTC))
        if killed:
            # As a kill leaves it: in the outbox, marked sent, not yet in memory.
            [reminder] = home.assistant.reminders.due(datetime.now(UTC))
            outbox.send(Settings(), f"Reminder: {SOON}", conversation="chat-1")
            home.assistant.reminders.mark_sent(reminder.number)
            await running.remember_sent_reminders()
        else:
            await running.send_due_reminders(datetime.now(UTC))
        await say(running, "Move that to the evening.")

    with_service(tmp_path, steps)

    later = sent(claude.bodies[-1])
    assert later.index(f"Reminder: {SOON}") < later.index("Move that to the evening.")
    assert len(left()) == 1
