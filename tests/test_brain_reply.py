"""What a reply of the brain holds of the answer's basis: tool calls and the previous exchange."""

from __future__ import annotations

import asyncio
import shutil
import tempfile
import threading
from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx2
import pytest

from homespeaker.brain.client import LINE_BYTES, ask
from homespeaker.brain.messages import Incoming, Reply, Source, reply_to_line
from homespeaker.brain.service import BrainService
from homespeaker.conversation import Exchange
from homespeaker.records import ToolCall
from homespeaker.tools import ToolRegistry
from tests.fake_claude_brain import (
    Block,
    Body,
    FakeClaude,
    brain,
    found,
    moving_clock,
    refused_use,
    reply,
    role,
    search,
    service_on_socket,
    task,
    tool_results,
    use,
)
from tests.test_brain_service import NOTE, Gate, arrives, asked, outbox_holds, service
from tests.test_brain_tasks import start

SECRET = "sk-ant-fake-secret-0123456789"
MASKED = "**********"
CUT = 2000
PAGE = "https://example.org/fetched"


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
    monkeypatch.setenv("ANTHROPIC_API_KEY", SECRET)
    return FakeClaude(monkeypatch)


@pytest.fixture
def gate(claude: FakeClaude, monkeypatch: pytest.MonkeyPatch) -> Gate:
    return Gate(claude, monkeypatch)


def page_read(call: str = "2") -> list[Block]:
    asked_for: Block = {
        "type": "server_tool_use",
        "id": f"srvtoolu_{call}",
        "name": "web_fetch",
        "input": {"url": PAGE},
    }
    result: Block = {
        "type": "web_fetch_tool_result",
        "tool_use_id": f"srvtoolu_{call}",
        "content": {
            "type": "web_fetch_result",
            "url": PAGE,
            "content": {
                "type": "document",
                "source": {"type": "text", "media_type": "text/plain", "data": "PAGEWORDS"},
            },
            "retrieved_at": None,
        },
    }
    return [asked_for, result]


def refused_request() -> httpx2.Response:
    error = {"type": "invalid_request_error", "message": "refused"}
    return httpx2.Response(400, json={"type": "error", "error": error})


def names(answered: Reply) -> list[str]:
    return [call.name for call in answered.tool_calls]


def the_call(answered: Reply, name: str) -> ToolCall:
    [call] = [call for call in answered.tool_calls if call.name == name]
    return call


# BREC-AC1, BREC-AC31, AC 1
def test_the_reply_of_a_researched_message_holds_every_call_of_its_run(
    claude: FakeClaude, gate: Gate, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        if role(body) == "background":
            return reply(search("bg"), found("bg", "TASKPAGE"), "All done.")
        if role(body) == "research":
            return reply(search(), found(text="FOUNDPAGE"), *page_read(), "THE REPORT")
        if not tool_results(body):
            return reply(start("alpha"))
        results = str(tool_results(body))
        return reply("Done.") if "THE REPORT" in results else reply(task("Find the hours."))

    claude.script = script

    async def scenario() -> Reply:
        async with service(tmp_path) as running:
            # The message's second request waits until the background task has ended.
            gate.hold = lambda body: role(body) == "text" and bool(tool_results(body))
            asking = await arrives(running, asked("research this"))
            await outbox_holds(1)  # the task's result
            gate.open()
            return await asking

    answered = asyncio.run(scenario())

    assert names(answered) == ["start_background_task", "task", "web_search", "web_fetch"]
    assert "Find the hours." in str(the_call(answered, "task").arguments)
    assert "THE REPORT" in the_call(answered, "task").output
    assert "a query" in str(the_call(answered, "web_search").arguments)
    assert the_call(answered, "web_search").output == "FOUNDPAGE https://example.org/page"
    assert PAGE in str(the_call(answered, "web_fetch").arguments)
    assert the_call(answered, "web_fetch").output == PAGE
    assert "TASKPAGE" not in str(answered.tool_calls)
    assert answered.every_tool_call is True
    # Three requests of the answering model and one of the researcher, not the background task's.
    assert sorted(bool(call.task_id) for call in answered.model_calls) == [False] * 3 + [True]


# BREC-AC11, AC 1
def test_a_reply_holds_of_a_search_and_a_page_read_no_words_of_a_page(
    claude: FakeClaude, tmp_path: Path
) -> None:
    claude.script = lambda body: reply(
        search(),
        found(text="Title"),
        *page_read(),
        search("3"),
        refused_use("3"),
        "An answer.",
    )

    async def scenario() -> Reply:
        async with service(tmp_path) as running:
            return await running.handle(asked("look it up"))

    answered = asyncio.run(scenario())

    assert [(call.output, call.failed) for call in answered.tool_calls] == [
        ("Title https://example.org/page", False),
        (PAGE, False),
        ("max_uses_exceeded", True),
    ]
    assert "PAGEWORDS" not in str(answered.tool_calls)


# BREC-AC31, BREC-AC27, BREC-AC30, AC 1
def test_a_failed_runs_reply_holds_its_calls_and_says_which_have_no_result(
    claude: FakeClaude, tmp_path: Path
) -> None:
    def script(body: Body) -> Body | httpx2.Response:
        if len(claude.bodies) == 1:
            return reply(use("no_such_tool", {"word": "teal"}))
        if len(claude.bodies) == 2:
            return reply(search("3"), stop="pause_turn")  # its result never comes
        return refused_request()

    claude.script = script

    async def scenario() -> Reply:
        async with service(tmp_path) as running:
            return await running.handle(asked("try it"))

    answered = asyncio.run(scenario())

    assert answered.failure is not None
    assert names(answered) == ["no_such_tool", "web_search"]
    assert the_call(answered, "no_such_tool").output == "not run"
    assert "teal" in str(the_call(answered, "no_such_tool").arguments)
    assert the_call(answered, "web_search").output == "no result"
    assert answered.every_tool_call is True


# BREC-AC27, AC 1
def test_a_research_task_refused_for_money_is_not_run(claude: FakeClaude, tmp_path: Path) -> None:
    dear = {"input_tokens": 100, "output_tokens": 96_000}  # 0.96 of a message's dollars
    # The request after the dear one is the closing one: not even a task's closing one fits.
    claude.script = lambda body: (
        reply("From what I have.")
        if tool_results(body)
        else reply(task("Find the hours."), usage=dear)
    )

    async def scenario() -> Reply:
        async with service(tmp_path) as running:
            return await running.handle(asked("research this"))

    answered = asyncio.run(scenario())

    assert not claude.of("research")
    assert names(answered) == ["task"]
    refused = the_call(answered, "task")
    assert refused.output == "not run"
    assert refused.failed is True
    assert "Find the hours." in str(refused.arguments)
    assert answered.every_tool_call is True


# BREC-AC27, AC 1
@pytest.mark.parametrize("at_work", ["current_date_and_time", "task"])
def test_a_call_that_the_time_limit_cuts_off_says_that_there_is_no_result(
    claude: FakeClaude,
    gate: Gate,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    at_work: str,
) -> None:
    started, release = threading.Event(), threading.Event()

    def tool(registry: object, name: str, arguments: dict[str, object]) -> tuple[str, bool]:
        started.set()
        release.wait(10)
        return "late", False

    monkeypatch.setattr(ToolRegistry, "run", tool)
    claude.script = lambda body: reply(task() if at_work == "task" else use(at_work))
    # A research task is at work for as long as its researcher's request is held.
    gate.hold = lambda body: role(body) == "research"

    async def scenario() -> Reply:
        forward = moving_clock(monkeypatch)
        async with service(tmp_path) as running:
            asking = await arrives(running, asked("slow"))
            if at_work == "task":
                await gate.requests(2)
            else:
                assert await asyncio.to_thread(started.wait, 10)
            forward(301)  # over the 300 seconds of a text message
            answered = await asking
            release.set()
            return answered

    answered = asyncio.run(scenario())

    assert answered.failure is not None
    assert answered.failure.kind == "TimeoutError"
    assert names(answered) == [at_work]
    cut_off = the_call(answered, at_work)
    assert cut_off.output == "no result"
    assert cut_off.failed is True
    assert answered.every_tool_call is True


# BREC-AC30, AC 1
def test_an_answer_without_a_tool_says_that_the_empty_list_holds_every_call(
    claude: FakeClaude, tmp_path: Path
) -> None:
    async def scenario() -> Reply:
        async with service(tmp_path) as running:
            return await running.handle(asked("hello"))

    answered = asyncio.run(scenario())

    assert answered.tool_calls == ()
    assert answered.every_tool_call is True


# BREC-AC1, AC 1
def test_a_pending_reply_holds_no_call_and_does_not_say_that_it_holds_every_one(
    claude: FakeClaude, gate: Gate, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    claude.script = lambda body: reply(use("current_date_and_time"))

    async def scenario() -> Reply:
        forward = moving_clock(monkeypatch)
        async with service(tmp_path) as running:
            gate.hold = lambda body: bool(tool_results(body))
            asking = await arrives(running, asked("slow", wait=30))
            await gate.requests(2)  # one request answered and its tool run
            forward(31)
            answered = await asking
            claude.script = lambda body: reply("Done.")
            gate.open()
            return answered

    answered = asyncio.run(scenario())

    assert answered.pending is True
    assert answered.model_calls == ()
    assert answered.tool_calls == ()
    assert answered.every_tool_call is False


# BREC-AC30, AC 1
@pytest.mark.parametrize("end", ["stopped", "too late"])
def test_the_reply_of_a_voice_question_cut_short_holds_the_runs_calls(
    claude: FakeClaude,
    gate: Gate,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    end: str,
) -> None:
    claude.script = lambda body: reply(use("current_date_and_time"))

    async def scenario() -> Reply:
        forward = moving_clock(monkeypatch)
        async with brain(tmp_path) as home:
            running = BrainService(home.assistant)
            gate.hold = lambda body: bool(tool_results(body))
            asking = await arrives(running, asked("slow", voice=True, wait=30))
            await gate.requests(2)
            if end == "stopped":
                await running.close(grace=0)
                return await asking
            forward(31)
            answered = await asking
            await running.close(grace=0)
            return answered

    answered = asyncio.run(scenario())

    assert answered.failure is not None
    assert names(answered) == ["current_date_and_time"]
    assert answered.every_tool_call is True


# BREC-AC28, AC 1
def test_a_long_argument_result_and_memory_text_are_cut_and_short_ones_are_whole(
    claude: FakeClaude, tmp_path: Path
) -> None:
    long_text = "a" * CUT + "OVER"

    def script(body: Body) -> Body:
        if role(body) == "research":
            return reply("r" * CUT + "OVER")
        if "second" not in str(body["messages"][-1]) and not tool_results(body):
            return reply(long_text)
        if len(tool_results(body)) == 0:
            return reply(
                use("no_such_tool", {"long": long_text}),
                task(call="2"),
                use("other_tool", {"word": "teal"}, call="3"),
            )
        return reply("Done.")

    claude.script = script

    async def scenario() -> tuple[Reply, Reply]:
        async with service(tmp_path) as running:
            await running.handle(asked("first " + "q" * CUT))
            second = await running.handle(asked("second"))
            return second, await running.handle(asked("third"))

    answered, after = asyncio.run(scenario())

    [value] = the_call(answered, "no_such_tool").arguments.values()
    assert value == str({"long": long_text})[:CUT]
    assert the_call(answered, "task").output == "r" * CUT
    assert answered.earlier == Exchange(("first " + "q" * CUT)[:CUT], "a" * CUT)
    # Shorter ones are whole: an argument, a result and both texts of the memory.
    short = the_call(answered, "other_tool")
    assert list(short.arguments.values()) == ["{'word': 'teal'}"]
    assert short.output == "not run"
    assert after.earlier == Exchange("second", "Done.")


# BREC-AC29, AC 1
def test_no_reply_holds_a_key_or_a_part_of_one(claude: FakeClaude, tmp_path: Path) -> None:
    def script(body: Body) -> Body:
        if role(body) == "research":
            # The key stands across the place of the cut.
            return reply("x" * (CUT - 8) + SECRET)
        if "second" not in str(body["messages"][-1]) and not tool_results(body):
            return reply(f"The key is {SECRET}.")
        if not tool_results(body):
            return reply(use(f"tool_{SECRET}", {"word": SECRET}), task(call="2"))
        return reply("Done.")

    claude.script = script

    async def scenario() -> Reply:
        async with service(tmp_path) as running:
            await running.handle(asked("first"))
            return await running.handle(asked("second"))

    answered = asyncio.run(scenario())

    assert SECRET[:8] not in str((answered.tool_calls, answered.earlier))
    assert SECRET[:8] not in reply_to_line(answered).decode()
    refused = the_call(answered, f"tool_{MASKED}")
    assert MASKED in str(refused.arguments)
    assert the_call(answered, "task").output == "x" * (CUT - 8) + MASKED[:8]
    assert answered.earlier == Exchange("first", f"The key is {MASKED}.")


# BASK-AC18, BREC-AC30, AC 1
@pytest.mark.parametrize(("count", "all_fit"), [(3000, False), (3, True)])
def test_a_reply_with_more_calls_than_a_line_holds_still_reaches_the_program(
    claude: FakeClaude, count: int, all_fit: bool
) -> None:
    # A researcher's searches: its report alone goes on to the answering model,
    # so that the run stays within its limits however many there are.
    blocks: list[Block] = []
    for number in range(count):
        call = str(number)
        blocks += [search(call), found(call, f"{number} " + "w" * CUT)]
    # The results alone pass the line limit when there are 3000 searches.
    assert all_fit or count * CUT > LINE_BYTES

    def script(body: Body) -> Body:
        if role(body) == "research":
            return reply(*blocks, "A report.", stop="end_turn")
        return reply("The whole answer.") if tool_results(body) else reply(task())

    claude.script = script

    async def scenario() -> Reply:
        async with service_on_socket():
            return await ask(Incoming("do it all", "chat-1", Source.TELEGRAM))

    answered = asyncio.run(scenario())

    assert answered.failure is None
    assert answered.text == "The whole answer."
    assert answered.every_tool_call is all_fit
    research, *searches = answered.tool_calls
    assert research.name == "task"
    assert len(searches) == count if all_fit else 0 < len(searches) < count
    # The first calls of the run are the ones kept.
    assert all(call.output.startswith(f"{number} ") for number, call in enumerate(searches))


# BRAIN-AC27
def test_the_model_gets_each_message_with_the_time_of_the_homes_zone(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SPEAKER_TIMEZONE", "Asia/Tokyo")
    evening_in_utc = datetime(2026, 6, 1, 21, 30, tzinfo=UTC)

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            running = BrainService(replace(home.assistant, now=lambda: evening_in_utc))
            await running.handle(asked("written words"))
            await running.handle(asked("spoken words", voice=True, wait=30))
            await running.close()

    asyncio.run(scenario())

    written, spoken = (str(body["messages"][-1]["content"]) for body in claude.bodies)
    assert "[Tuesday, 02 June 2026, 06:30] written words" in written
    assert "[Tuesday, 02 June 2026, 06:30] spoken words" in spoken


# BRAIN-AC28, AC 2
def test_the_reply_to_a_text_message_holds_the_latest_exchange_of_its_chat(
    claude: FakeClaude, gate: Gate, tmp_path: Path
) -> None:
    claude.script = lambda body: reply("An answer.")

    async def scenario() -> list[Reply]:
        replies = []
        async with service(tmp_path) as running:
            claude.script = lambda body: reply("Noted: teal.")
            await running.handle(asked("my colour is teal"))
            claude.script = lambda body: reply("Elsewhere.")
            # A chat's first message while another chat has a memory.
            replies.append(await running.handle(asked("first of the other", "chat-2")))
            replies.append(await running.handle(asked("spoken", voice=True, wait=30)))

            claude.script = lambda body: reply("Late answer.")
            gate.hold = lambda body: "slow one" in str(body["messages"][-1])
            replies.append(await running.handle(asked("slow one", wait=0.05)))
            gate.open()
            replies.append(await running.handle(asked("after the late one")))

            claude.script = lambda body: refused_request()
            replies.append(await running.handle(asked("failing one")))
            claude.script = lambda body: reply("Fine.")
            replies.append(await running.handle(asked("after the failed one")))
        return replies

    other, spoken, pending, late, failing, unfinished = asyncio.run(scenario())

    assert other.earlier is None
    assert spoken.earlier is None
    assert pending.pending is True
    assert pending.earlier is None
    assert late.earlier == Exchange("slow one", "Late answer.")
    assert failing.earlier == Exchange("after the late one", "Late answer.")
    assert unfinished.earlier == Exchange("failing one", NOTE)


# BRAIN-AC28, AC 2
@pytest.mark.parametrize("sent_unasked", ["reminder", "task"])
def test_a_memory_that_ends_with_a_message_sent_unasked_gives_no_exchange(
    claude: FakeClaude, tmp_path: Path, sent_unasked: str
) -> None:
    async def scenario() -> Reply:
        async with brain(tmp_path) as home:
            running = BrainService(home.assistant)
            await running.handle(asked("hello"))
            if sent_unasked == "reminder":
                due = datetime.now(UTC) - timedelta(minutes=1)
                home.assistant.reminders.add("chat-1", "Feed the heron", due)
                await running.send_due_reminders(datetime.now(UTC))
                await running.close()  # it waits until the reminder is remembered
            else:
                await home.assistant.remember_sent("chat-1", "Your request: x\n\nAll about x.")
            running = BrainService(home.assistant)
            answered = await running.handle(asked("again"))
            await running.close()
            return answered

    assert asyncio.run(scenario()).earlier is None


# BRAIN-AC28, AC 2
def test_a_shortened_chat_still_gives_its_latest_real_exchange(
    claude: FakeClaude, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        if role(body) == "summary":
            return reply("SUMMARY OF EARLIER")
        return reply("Fine.")

    claude.script = script

    async def scenario() -> Reply:
        async with service(tmp_path) as running:
            for number in range(14):
                await running.handle(asked(f"note-{number} " + "word " * 3_000))
            assert claude.of("summary")
            return await running.handle(asked("and now"))

    answered = asyncio.run(scenario())

    assert answered.earlier == Exchange(("note-13 " + "word " * 3_000)[:CUT], "Fine.")
