"""Tests of how the brain notes late results (docs/specs/question-cases.spec.md).

The brain's model and the model of a check are two fakes. A check that must still be
under way is held by an event that the test releases. A crash is set up as the rows
it would have left in the file of tasks.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, closing
from dataclasses import replace
from pathlib import Path
from typing import NoReturn

import httpx2
import pytest

from homespeaker.brain.messages import Request
from homespeaker.brain.service import BrainService, data_folder
from homespeaker.brain.tasks import TaskNote, TaskStore
from homespeaker.clock import utc_now
from homespeaker.conversation import Exchange
from homespeaker.settings import Settings
from homespeaker.unanswered import Notes, WayIn
from homespeaker.unanswered.cases import Ability, Case, Cause
from homespeaker.unanswered.store import CaseStore, new_case_id
from tests.fake_claude_brain import (
    Body,
    FakeClaude,
    brain,
    reply,
    role,
    tool_results,
    use,
)
from tests.test_agent import FakeClaude as CheckClaude
from tests.test_brain_limits import keeps_asking
from tests.test_brain_service import arrives, asked, journal, left, outbox_holds
from tests.test_brain_tasks import (
    NOW,
    Disk,
    Gate,
    about,
    add,
    calling,
    cancel,
    chat_and_tasks,
    current,
    has_result,
    of_task,
    start,
    tasks_kept,
    tried_again,
    until,
)
from tests.test_unanswered_notes import Held, given, verdict

pytestmark = pytest.mark.usefixtures("noting")

# Made-up words that must not show up anywhere but in a case and the check's call.
EXPLANATION = "No Narwhal data."
NOT_ANSWERED = verdict(False, "could not help", "weather", EXPLANATION)


@pytest.fixture
def claude(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> FakeClaude:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-fake")
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(clean_env / "data"))
    monkeypatch.setenv("TELEGRAM_ACCOUNTS", "1001")
    fake = FakeClaude(monkeypatch)
    fake.script = chat_and_tasks
    return fake


@pytest.fixture
def gate(claude: FakeClaude, monkeypatch: pytest.MonkeyPatch) -> Gate:
    return Gate(monkeypatch)


@asynccontextmanager
async def service(
    folder: Path, check: CheckClaude, *, voice_seconds: float = 120.0
) -> AsyncIterator[BrainService]:
    async with brain(folder) as home:
        running = BrainService(home.assistant, voice_seconds=voice_seconds, client=check.client)
        try:
            yield running
        finally:
            await running.close(grace=1)


def pending(
    text: str,
    conversation: str = "chat-1",
    *,
    voice: bool = False,
    terminal: bool = False,
    earlier: tuple[Exchange, ...] = (),
) -> Request:
    """A request whose caller does not wait, so that it is told `pending`."""
    return asked(text, conversation, wait=0, voice=voice, terminal=terminal, earlier=earlier)


def cases() -> list[Case]:
    return CaseStore(Settings()).kept()


def store() -> TaskStore:
    return TaskStore(data_folder(Settings()) / "tasks.sqlite")


def questions(check: CheckClaude) -> list[str]:
    return [given(request)["question"] for request in check.requests]


async def noted_all(tasks: TaskStore) -> None:
    """Every task has been noted, and what is said about it is sent."""
    await until(lambda: not tasks.all() and not tasks.noted())


# CASE-AC24, AC 1
def test_a_pending_run_that_fails_is_a_case_without_a_check(
    claude: FakeClaude, gate: Gate, tmp_path: Path
) -> None:
    claude.script = lambda body: reply("half", stop="max_tokens")
    check = CheckClaude()

    async def scenario() -> None:
        gate.hold(lambda body: role(body) == "voice")  # never released: it takes its limit
        async with service(tmp_path, check, voice_seconds=0.2) as running:
            assert (await running.handle(pending("written question"))).pending
            await until(lambda: len(cases()) == 1)
            assert (await running.handle(pending("spoken question", voice=True))).pending
            await until(lambda: len(cases()) == 2)

    asyncio.run(scenario())

    written, spoken = cases()
    assert (written.way_in, written.question) == (WayIn.TELEGRAM, "written question")
    assert (spoken.way_in, spoken.question) == (WayIn.SPEAKER, "spoken question")
    assert spoken.kind == "TimeoutError"
    for case, entry in zip((written, spoken), journal(), strict=True):
        assert (case.cause, case.stage, case.kind) == (Cause.FAILED, "brain", entry.cause)
        assert case.answer is None
    assert check.requests == []


@pytest.mark.parametrize("voice", [True, False], ids=["voice", "telegram"])
# CASE-AC24, AC 1
def test_a_pending_answer_is_checked_once(claude: FakeClaude, tmp_path: Path, voice: bool) -> None:
    def script(body: Body) -> Body:
        if not tool_results(body):
            return reply(use("current_date_and_time"))
        return reply("Short.\n\nThe full answer." if voice else "The full answer.")

    claude.script = script
    check = CheckClaude(NOT_ANSWERED)
    earlier = (Exchange("older?", "Older."), Exchange("latest?", "Latest."))

    async def scenario() -> None:
        async with service(tmp_path, check) as running:
            await running.handle(pending("the question", voice=voice, earlier=earlier))
            await until(cases)

    asyncio.run(scenario())

    [request] = check.requests
    sent = given(request)
    assert (sent["question"], sent["answer"]) == ("the question", "The full answer.")
    assert [tool["name"] for tool in sent["tools"]] == ["current_date_and_time"]
    assert sent["earlier"] == ({"question": "latest?", "answer": "Latest."} if voice else None)
    [case] = cases()
    assert case.way_in is (WayIn.SPEAKER if voice else WayIn.TELEGRAM)
    assert (case.question, case.answer) == ("the question", "The full answer.")


# CASE-AC29, CASE-AC18, AC 1
def test_nothing_is_noted_of_a_reply_that_was_waited_for_or_never_pending(
    claude: FakeClaude, gate: Gate, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        if "fails" in json.dumps(body["messages"][-1]):
            return reply("half", stop="max_tokens")
        return reply("An answer.")

    claude.script = script
    check = CheckClaude(verdict())

    async def scenario() -> None:
        gate.hold(current("held"))
        async with service(tmp_path, check) as running:
            await running.handle(asked("waited", "chat-1"))
            await running.handle(asked("waited fails", "chat-2"))
            await running.handle(asked("spoken fails", voice=True))
            await running.handle(pending("thought", "chat-3", terminal=True))
            await running.handle(pending("thought fails", "chat-4", terminal=True))
            await outbox_holds(2)
            lost = await arrives(running, asked("held and lost", "chat-5"))
            await until(lambda: gate.of(current("held and lost")))
            lost.cancel()
            await asyncio.gather(lost, return_exceptions=True)
            # Checks run one at a time: a wrong one would be asked before this one.
            await running.handle(pending("the control", "chat-6"))
            await until(lambda: check.requests)
            cut = await arrives(running, asked("held and cut", "chat-7"))
            await until(lambda: gate.of(current("held and cut")))
            await running.close(grace=0)
            failure = (await cut).failure  # the one who waited notes the question
            assert failure is not None
            assert failure.kind == "CancelledError"

    asyncio.run(scenario())

    assert questions(check) == ["the control"]
    assert cases() == []


# CASE-AC25, AC 10
def test_a_task_is_noted_with_the_request_line_of_its_message(
    claude: FakeClaude, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    requests = {name: f"tell me about {name},\n" + "and more " * 40 for name in ("x", "y")}
    lines = {name: " ".join(text.split())[:200] for name, text in requests.items()}

    def script(body: Body) -> Body:
        if role(body) == "background":
            if "about x" in json.dumps(body["messages"][0]):
                return reply("half", stop="max_tokens")
            return reply("Nothing found.")
        if has_result(body["messages"][-1]):
            return reply("Started.")
        name = "x" if "start:x" in json.dumps(body["messages"][-1]) else "y"
        return reply(start(name, requests[name]))

    claude.script = script
    check = CheckClaude(NOT_ANSWERED, NOT_ANSWERED)

    async def scenario() -> None:
        async with service(tmp_path, check) as running:
            await running.handle(asked("start:x"))
            await running.handle(pending("start:y", "chat-2"))
            await until(lambda: len(cases()) == 3)

    asyncio.run(scenario())

    kept = {case.question: case for case in cases()}
    assert set(kept) == {lines["x"], lines["y"], "start:y"}
    failed, found = kept[lines["x"]], kept[lines["y"]]
    assert (failed.way_in, failed.cause, failed.stage) == (WayIn.TELEGRAM, Cause.FAILED, "brain")
    assert failed.kind in [entry.cause for entry in journal() if entry.failed_stage]
    assert failed.answer is None
    assert (found.way_in, found.answer) == (WayIn.TELEGRAM, "Nothing found.")
    assert sorted(questions(check)) == sorted([lines["y"], "start:y"])
    assert "Question answered:" not in caplog.text


# CASE-AC28, AC 10
def test_work_cancelled_or_cut_short_is_no_case(
    claude: FakeClaude, gate: Gate, tmp_path: Path
) -> None:
    claude.script = calling({"drop-running": cancel(1), "drop-waiting": cancel(3)})
    check = CheckClaude(verdict())

    async def scenario() -> None:
        gate.hold(of_task())
        gate.hold(current("slow question"))
        async with service(tmp_path, check) as running:
            await running.handle(asked("start:one start:two"))
            await running.handle(asked("start:three"))
            await running.handle(asked("drop-waiting"))
            await running.handle(asked("drop-running"))
            assert (await running.handle(pending("slow question", "chat-2"))).pending
            await until(lambda: gate.of(current("slow question")) and gate.of(of_task("two")))
            await running.close(grace=0)
        tasks = store()
        assert tasks.begin(add(tasks, name="running"), NOW)
        add(tasks, name="waiting")
        async with service(tmp_path, check) as running:  # as after a crash
            await running.recover_tasks()
            # Checks run one at a time: a wrong one would be asked before this one.
            await running.handle(pending("the control", "chat-3"))
            await until(lambda: check.requests)

    asyncio.run(scenario())

    assert questions(check) == ["the control"]
    assert cases() == []
    assert store().noted() == []


def held_note(
    tasks: TaskStore,
    name: str,
    *,
    failed: str | None = None,
    at_limit: bool = False,
) -> tuple[int, str]:
    """An ended task with its note, as a kill leaves it. Return its number and case id."""
    number = add(tasks, "chat-1", name)
    assert tasks.begin(number, NOW)
    case_id = new_case_id(utc_now())
    answer = None if failed else f"All about {name}."
    note = TaskNote(case_id, f"tell me about {name}", answer, failed, at_limit)
    assert tasks.end(number, about(name), failed, note=note)
    return number, case_id


# CASE-AC26, AC 2
def test_a_check_is_told_of_a_limit(claude: FakeClaude, tmp_path: Path) -> None:
    def script(body: Body) -> Body:
        if role(body) == "text" and "limit" in json.dumps(body["messages"]):
            return keeps_asking(body)
        if role(body) == "background":
            return keeps_asking(body)
        return chat_and_tasks(body)

    claude.script = script
    check = CheckClaude(verdict(), verdict(), verdict(), verdict())

    async def scenario() -> None:
        async with service(tmp_path, check) as running:
            await running.handle(pending("reach the limit"))
            await until(lambda: len(check.requests) == 1)
            await running.handle(pending("plain", "chat-2"))
            await until(lambda: len(check.requests) == 2)
            await running.handle(asked("start:boats", "chat-3"))
            await until(lambda: len(check.requests) == 3)
        held_note(store(), "trains", at_limit=True)
        async with service(tmp_path, check) as running:  # after a restart
            await running.recover_tasks()
            await until(lambda: len(check.requests) == 4)

    asyncio.run(scenario())

    told = {given(r)["question"]: given(r).get("limit_reached", False) for r in check.requests}
    assert told == {
        "reach the limit": True,
        "plain": False,
        "tell me about boats": True,
        "tell me about trains": True,
    }


# CASE-AC27, AC 3
def test_results_reach_the_outbox_before_their_checks_end(
    claude: FakeClaude, tmp_path: Path
) -> None:
    check = CheckClaude(verdict(), verdict(), verdict())
    held = Held(check)

    async def scenario() -> None:
        async with service(tmp_path, check) as running:
            await running.handle(pending("slow"))
            await held.call(0)
            # The held call gives up after 10 seconds. The two waits end sooner together,
            # so a message that waits for a check cannot arrive in time.
            await outbox_holds(1, seconds=5)
            await running.handle(asked("start:boats", "chat-2"))
            await outbox_holds(2, seconds=3)
            held.release(0)
            await held.call(1)
            held.release(1)
            await until(lambda: not store().noted())
            await running.handle(pending("cut off", "chat-3"))
            await held.call(2)
            await running.close(grace=1)
            held.release(2)

    asyncio.run(scenario())

    assert sorted(left()) == [
        ("An answer.", "chat-1"),
        ("An answer.", "chat-3"),
        (about("boats"), "chat-2"),
    ]


# CASE-AC27, AC 3
def test_a_failing_check_changes_no_message_of_a_task(claude: FakeClaude, tmp_path: Path) -> None:
    check = CheckClaude(httpx2.ConnectError("no route"))

    async def scenario() -> None:
        async with service(tmp_path, check) as running:
            await running.handle(asked("start:boats"))
            await until(lambda: check.requests)
            await noted_all(store())

    asyncio.run(scenario())

    assert left() == [(about("boats"), "chat-1")]
    assert cases() == []


# CASE-AC15, AC 3
def test_close_does_not_wait_for_the_checks_of_late_results(
    claude: FakeClaude, tmp_path: Path
) -> None:
    check = CheckClaude(NOT_ANSWERED)
    held = Held(check)

    async def scenario() -> None:
        async with service(tmp_path, check) as running:
            await running.handle(pending("slow"))
            await held.call(0)
            await running.handle(asked("start:boats", "chat-2"))
            await outbox_holds(2)
            await until(lambda: not tasks_kept())
            async with asyncio.timeout(5):
                await running.close(grace=1)
            assert cases() == []
        held.release(0)
        async with service(tmp_path, check) as running:  # after a restart
            await running.recover_tasks()

    asyncio.run(scenario())

    assert cases() == []
    assert store().noted() == []
    assert len(check.requests) == 1


# CASE-AC30, AC 10
def test_a_task_whose_noting_a_crash_cut_off_has_one_case(
    claude: FakeClaude, tmp_path: Path
) -> None:
    check = CheckClaude(NOT_ANSWERED, NOT_ANSWERED)

    async def scenario() -> None:
        tasks = store()
        # Killed during the check: the task is settled and its row is gone.
        number, during = held_note(tasks, "boats")
        tasks.mark_journalled(number)
        tasks.delete(number)
        # Killed after the journal entry of a failed task, before its case.
        number, failed = held_note(tasks, "trains", failed="ValueError")
        tasks.mark_journalled(number)
        # Killed after the case was kept.
        number, kept = held_note(tasks, "planes")
        tasks.mark_journalled(number)
        CaseStore(Settings()).add(
            way_in=WayIn.TELEGRAM,
            cause=Cause.LACKED,
            question="tell me about planes",
            answer="All about planes.",
            ability=Ability.WEATHER,
            explanation=EXPLANATION,
            case_id=kept,
        )
        # Killed before the journal entry.
        _, early = held_note(tasks, "ships")
        async with service(tmp_path, check) as running:
            await running.recover_tasks()
            await noted_all(tasks)
        assert sorted(case.id for case in cases()) == sorted([during, failed, kept, early])

    asyncio.run(scenario())

    assert sorted(questions(check)) == ["tell me about boats", "tell me about ships"]
    assert len([entry for entry in journal() if not entry.check]) == 1


# CASE-AC30, BTASK-AC17
@pytest.mark.parametrize("answered", [True, False], ids=["answered", "failed"])
def test_a_task_whose_end_could_not_be_kept_at_first_has_one_case(
    claude: FakeClaude,
    gate: Gate,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    answered: bool,
) -> None:
    if not answered:
        claude.script = lambda body: (
            reply("half", stop="max_tokens") if role(body) == "background" else chat_and_tasks(body)
        )
    check = CheckClaude(NOT_ANSWERED)
    disk = Disk(monkeypatch)

    async def scenario() -> None:
        work = gate.hold(of_task())
        async with service(tmp_path, check) as running:
            await running.handle(asked("start:boats"))
            await until(lambda: gate.of(of_task()))
            disk.takes = "nothing"
            work.set()
            await outbox_holds(1)
            disk.takes = "everything"
            await tried_again(running, lambda: not tasks_kept())
            await until(lambda: len(cases()) == 1)
            await noted_all(store())
        async with service(tmp_path, check) as running:  # after a restart
            await running.recover_tasks()

    asyncio.run(scenario())

    assert len(left()) == 1
    assert len(cases()) == 1
    assert len(check.requests) == (1 if answered else 0)


def test_with_no_days_at_the_start_a_held_note_is_dropped(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    held_note(store(), "boats")
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")
    check = CheckClaude()

    async def scenario() -> None:
        async with service(tmp_path, check) as running:
            await running.recover_tasks()
            await noted_all(store())

    asyncio.run(scenario())

    assert check.requests == []
    assert cases() == []


# CASE-AC31, AC 10, AC 3
def test_a_task_checked_after_a_restart_is_given_no_tool_result(
    claude: FakeClaude, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        if role(body) == "background" and not tool_results(body):
            return reply(use("current_date_and_time"))
        return chat_and_tasks(body)

    claude.script = script
    check = CheckClaude(verdict())
    killed_at_the_check: list[object] = []

    async def killed(*args: object) -> NoReturn:
        killed_at_the_check.append(args)
        raise asyncio.CancelledError  # as a kill: the noting never returns

    async def scenario() -> None:
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(Notes, "note_late", killed)
            async with service(tmp_path, check) as running:
                await running.handle(asked("start:boats"))
                await until(lambda: killed_at_the_check and not tasks_kept())
        async with service(tmp_path, check) as running:
            await running.recover_tasks()
            await noted_all(store())

    asyncio.run(scenario())

    [request] = check.requests
    sent = given(request)
    assert (sent["question"], sent["answer"]) == ("tell me about boats", "All about boats.")
    assert (sent["tools"], sent["tools_incomplete"]) == (None, True)


# CHK-AC3, AC 2
def test_a_late_result_is_checked_with_the_exchange_before_its_question(
    claude: FakeClaude, tmp_path: Path
) -> None:
    long = "sk-ant-fake " + "x" * 3000

    def script(body: Body) -> Body:
        return reply(long if "first question" in json.dumps(body["messages"][-1]) else "Short.")

    claude.script = script
    check = CheckClaude(verdict(), verdict(), verdict())
    given_with_it = (Exchange("older?", "Older."), Exchange("latest?", "Latest."))

    async def scenario() -> None:
        async with service(tmp_path, check) as running:
            await running.handle(pending("first question sk-ant-fake"))
            await until(lambda: len(check.requests) == 1)
            await running.handle(pending("second question"))
            await until(lambda: len(check.requests) == 2)
            await running.handle(pending("spoken question", voice=True, earlier=given_with_it))
            await until(lambda: len(check.requests) == 3)

    asyncio.run(scenario())

    first, second, spoken = [given(request) for request in check.requests]
    assert first["earlier"] is None
    assert second["earlier"] == {
        "question": "first question **********",
        "answer": ("********** " + "x" * 3000)[:2000],
    }
    assert spoken["earlier"] == {"question": "latest?", "answer": "Latest."}
    assert not any("tools_incomplete" in sent for sent in (first, second, spoken))


# CHK-AC4, AC 2
def test_a_task_is_checked_without_the_exchange_of_its_chat(
    claude: FakeClaude, tmp_path: Path
) -> None:
    check = CheckClaude(verdict())

    async def scenario() -> None:
        async with service(tmp_path, check) as running:
            await running.handle(asked("one question"))
            await running.handle(asked("another question"))
            await running.handle(asked("start:boats"))
            await until(lambda: check.requests)

    asyncio.run(scenario())

    [request] = check.requests
    sent = given(request)
    assert (sent["question"], sent["earlier"]) == ("tell me about boats", None)


# CASE-AC27, CASE-AC21, AC 7
def test_the_basis_of_a_late_result_goes_to_its_check_and_to_nobody_else(
    claude: FakeClaude,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "INFO")
    caplog.set_level(logging.INFO)

    def script(body: Body) -> Body:
        if "Zanzibar" in json.dumps(body["messages"][-1]):
            return reply("Narwhal.")
        done = len(tool_results(body))
        if done == 0:
            due = "2099-01-31T08:30:00"
            return reply(use("set_reminder", {"text": "Quagga.", "at": due}))
        if done == 1:
            return reply(use("list_reminders", call="2"))
        return reply("Done.")

    claude.script = script
    check = CheckClaude(NOT_ANSWERED)
    held = Held(check)

    async def scenario() -> None:
        async with service(tmp_path, check) as running:
            await running.handle(asked("Zanzibar?"))
            await running.handle(pending("remind me"))
            await held.call(0)
            # The held call gives up after 10 seconds. This wait ends sooner,
            # so a message that waits for its check cannot arrive in time.
            await outbox_holds(1, seconds=5)
            held.release(0)
            await until(cases)

    asyncio.run(scenario())

    [request] = check.requests
    sent = given(request)
    assert sent["earlier"] == {"question": "Zanzibar?", "answer": "Narwhal."}
    assert "Quagga" in sent["tools"][-1]["result"]
    assert left() == [("Done.", "chat-1")]
    files = (Settings().data_dir / "journal").glob("*.jsonl")
    written = "".join(file.read_text(encoding="utf-8") for file in files)
    logged = "\n".join(r.getMessage() for r in caplog.records if r.levelno > logging.DEBUG)
    for word in ("Zanzibar", "Quagga", "Narwhal"):
        assert word not in written
        assert word not in logged


# CASE-AC21, AC 5
def test_no_word_of_a_late_result_is_logged_or_journalled(
    claude: FakeClaude,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "INFO")
    caplog.set_level(logging.INFO)

    def script(body: Body) -> Body:
        if role(body) == "text" and not has_result(body["messages"][-1]):
            if "start:Zanzibar" in json.dumps(body["messages"][-1]):
                return reply(start("Zanzibar"))
            return reply("The Quagga answer.")
        return reply("The Quagga answer.")

    claude.script = script
    check = CheckClaude(
        NOT_ANSWERED, NOT_ANSWERED, httpx2.ConnectError("cannot send Zanzibar Quagga")
    )

    async def scenario() -> None:
        async with service(tmp_path, check) as running:
            await running.handle(pending("Will Zanzibar get rain?"))
            await until(lambda: len(cases()) == 1)
            await running.handle(asked("start:Zanzibar", "chat-2"))
            await until(lambda: len(cases()) == 2)
            await running.handle(pending("And Zanzibar tomorrow?", "chat-3"))
            await until(lambda: "A check failed" in caplog.text)

    asyncio.run(scenario())

    files = (Settings().data_dir / "journal").glob("*.jsonl")
    written = "".join(file.read_text(encoding="utf-8") for file in files)
    logged = "\n".join(r.getMessage() for r in caplog.records if r.levelno >= logging.INFO)
    for word in ("Zanzibar", "Quagga", "Narwhal"):
        assert word not in written
        assert word not in logged


def test_the_store_holds_a_note_until_it_is_deleted(tmp_path: Path) -> None:
    path = tmp_path / "tasks.sqlite"
    tasks = TaskStore(path)
    ended, cancelled = add(tasks), add(tasks)
    assert tasks.begin(ended, NOW)
    assert tasks.begin(cancelled, NOW)
    assert tasks.cancel("chat-a", cancelled) is not None
    note = TaskNote("an-id", "a question", "an answer", None, at_limit=True)

    assert tasks.end(ended, about("boats"), None, note=note)
    assert not tasks.end(cancelled, about("boats"), None, note=note)
    tasks.delete(ended)

    tasks = TaskStore(path)  # as after a restart
    assert tasks.noted() == [ended]
    assert tasks.note_of(ended) == note
    assert tasks.note_of(cancelled) is None
    failure = replace(note, answer=None, failed="ValueError", at_limit=False)
    other = add(tasks)
    assert tasks.end(other, about("boats"), "ValueError", note=failure)
    assert tasks.note_of(other) == failure

    tasks.delete_note(ended)

    assert tasks.noted() == [other]
    assert tasks.note_of(ended) is None


def test_a_file_without_notes_gains_them_and_keeps_its_tasks(tmp_path: Path) -> None:
    path = tmp_path / "tasks.sqlite"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(
            "CREATE TABLE tasks (number INTEGER PRIMARY KEY AUTOINCREMENT,"
            " conversation TEXT NOT NULL, name TEXT NOT NULL, request TEXT NOT NULL,"
            " text TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'waiting', started REAL,"
            " message TEXT, failed TEXT, journalled INTEGER NOT NULL DEFAULT 0,"
            " sent INTEGER NOT NULL DEFAULT 0)"
        )
        db.execute("CREATE TABLE calls (task INTEGER NOT NULL, call TEXT NOT NULL)")
        db.execute("INSERT INTO tasks (conversation, name, request, text) VALUES ('c','n','r','t')")
        db.execute("PRAGMA user_version = 1")

    tasks = TaskStore(path)

    assert [task.name for task in tasks.all()] == ["n"]
    assert tasks.noted() == []
    assert [file.name for file in tmp_path.iterdir()] == ["tasks.sqlite"]
