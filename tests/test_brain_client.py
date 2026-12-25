"""The way in to the smart agent: its client, its socket and `homespeaker think`."""

from __future__ import annotations

import asyncio
import json
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from homespeaker import cli
from homespeaker.brain import client, server
from homespeaker.brain.client import (
    Failure,
    Incoming,
    Reply,
    Source,
    ask,
    ask_from_terminal,
    socket_path,
)
from homespeaker.brain.messages import Request, reply_from_line
from homespeaker.conversation import Exchange
from tests.fake_claude_brain import moving_clock

HELLO = Incoming("What day is it?", "chat-1", Source.TELEGRAM)


@pytest.fixture(autouse=True)
def home(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """A home folder whose path is short enough for a Unix socket."""
    folder = Path(tempfile.mkdtemp(prefix="hs-", dir="/tmp"))
    monkeypatch.setenv("HOME", str(folder))
    yield folder
    shutil.rmtree(folder, ignore_errors=True)


@contextmanager
def serving(handler: server.Handler) -> Iterator[None]:
    """Serve the socket with `handler`, in a thread, as `think` runs its own event loop."""
    loop = asyncio.new_event_loop()
    thread = threading.Thread(target=loop.run_forever)
    thread.start()
    try:
        listening = asyncio.run_coroutine_threadsafe(
            server.serve(handler, socket_path()), loop
        ).result(timeout=5)
        yield
        loop.call_soon_threadsafe(listening.close)
    finally:
        loop.call_soon_threadsafe(loop.stop)
        thread.join()
        loop.close()


class Recording:
    """A handler that keeps what it gets and gives one reply."""

    def __init__(self, reply: Reply) -> None:
        self.reply = reply
        self.requests: list[Request] = []

    async def __call__(self, request: Request) -> Reply:
        self.requests.append(request)
        return self.reply


# BASK-AC1
def test_a_message_arrives_as_given_and_its_reply_comes_back() -> None:
    earlier = (Exchange("First?", "One."), Exchange("Second?", "Two."))
    incoming = Incoming("And the third?", "chat-1", Source.VOICE, earlier)
    handler = Recording(Reply(text="The full answer.", spoken="Short."))

    with serving(handler):
        reply = asyncio.run(ask(incoming))

    assert [request.incoming for request in handler.requests] == [incoming]
    assert reply == handler.reply
    assert reply.pending is False
    assert reply.failure is None


# BASK-AC1, AC 10
def test_a_trace_context_and_a_session_name_arrive_as_given_and_stay_out_of_repr() -> None:
    context = "00-" + "ab" * 16 + "-" + "cd" * 8 + "-01"
    name = "ef" * 16
    incoming = Incoming("Hi?", "chat-1", Source.VOICE, trace_context=context, session_name=name)
    handler = Recording(Reply(text="Hello."))

    with serving(handler):
        asyncio.run(ask(incoming))

    [received] = [request.incoming for request in handler.requests]
    assert received is not None
    assert (received.trace_context, received.session_name) == (context, name)
    assert context not in repr(received)
    assert name not in repr(received)


# BASK-AC24
def test_a_reply_brings_its_trace_and_whether_earlier_exchanges_were_cut() -> None:
    handler = Recording(Reply(text="Hello.", trace_id="ab" * 16, earlier_cut=True))

    with serving(handler):
        reply = asyncio.run(ask(HELLO))

    assert (reply.trace_id, reply.earlier_cut) == ("ab" * 16, True)
    # A service from before these fields sends neither.
    older = reply_from_line(b'{"text": "Hello."}\n')
    assert (older.trace_id, older.earlier_cut) == (None, False)


def answered_to_line(line: bytes) -> tuple[bytes, list[Request]]:
    """Write a raw request line to the socket; return the reply line and what arrived."""
    handler = Recording(Reply(text="Hello."))

    async def write() -> bytes:
        reader, writer = await asyncio.open_unix_connection(socket_path())
        try:
            writer.write(line)
            await writer.drain()
            return await reader.readline()
        finally:
            writer.close()

    with serving(handler):
        answer = asyncio.run(write())
    return answer, handler.requests


PLAIN = b'{"incoming": {"text": "Hi?", "conversation": "chat-1", "source": "telegram"}}\n'


# BASK-AC16, AC 10
def test_a_value_the_brain_does_not_know_is_ignored() -> None:
    unknown = (
        b'{"newer": 1, "incoming": {"text": "Hi?", "conversation": "chat-1",'
        b' "source": "telegram", "newer": {"a": [1]}}}\n'
    )

    assert answered_to_line(unknown) == answered_to_line(PLAIN)


# BASK-AC17, AC 10
def test_a_request_of_an_older_program_is_answered() -> None:
    answer, requests = answered_to_line(PLAIN)

    assert b"Hello." in answer
    assert [request.incoming for request in requests] == [
        Incoming("Hi?", "chat-1", Source.TELEGRAM)
    ]


# BASK-AC2
def test_only_the_services_user_may_open_the_socket() -> None:
    with serving(Recording(Reply(text="ready"))):
        mode = stat.S_IMODE(socket_path().stat().st_mode)

    assert mode == 0o600


# BASK-AC7, AC 9
def test_no_service_and_a_cancelled_handler_are_a_reply_and_no_error() -> None:
    async def cancelled(request: Request) -> Reply:
        raise asyncio.CancelledError

    absent = asyncio.run(ask(HELLO))
    with serving(cancelled):
        dropped = asyncio.run(ask(HELLO))

    assert absent.text
    assert absent.failure is not None
    assert absent.failure.stage
    assert absent.failure.kind
    assert dropped.text == absent.text
    assert dropped.failure is not None


@pytest.mark.parametrize(
    "parts",
    [
        {},
        {
            "tool_calls": [],
            "every_tool_call": True,
            "earlier": {"question": "First?", "answer": "One."},
            "a_part_of_a_later_version": {"x": 1},
        },
    ],
    ids=["fewer parts", "more parts"],
)
# BASK-AC19, AC 1
def test_a_reply_of_a_service_of_another_version_is_read(parts: dict[str, object]) -> None:
    line = json.dumps({"text": "The answer.", **parts}).encode() + b"\n"

    async def scenario() -> Reply:
        async def answer(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
            await reader.readline()
            writer.write(line)
            await writer.drain()
            writer.close()

        socket_path().parent.mkdir(parents=True)
        async with await asyncio.start_unix_server(answer, socket_path()):
            return await ask(HELLO)

    reply = asyncio.run(scenario())

    assert reply.text == "The answer."
    assert reply.failure is None
    if not parts:
        assert reply.tool_calls == ()
        assert reply.every_tool_call is False
        assert reply.earlier is None
    else:
        assert reply.every_tool_call is True
        assert reply.earlier == Exchange("First?", "One.")


# BASK-AC8, AC 14
def test_think_prints_the_answer_of_a_terminal_request(
    capsys: pytest.CaptureFixture[str],
) -> None:
    handler = Recording(Reply(text="It is Tuesday."))

    with serving(handler):
        code = cli.main(["think", "What day is it?"])

    assert code == 0
    assert capsys.readouterr().out == "It is Tuesday.\n"
    [request] = handler.requests
    assert request.incoming == Incoming("What day is it?", "terminal", Source.TELEGRAM)
    assert request.terminal is True
    assert request.wait_seconds is None


# BASK-AC8
def test_think_tells_a_failed_run_on_standard_error(capsys: pytest.CaptureFixture[str]) -> None:
    failed = Reply(text="Sorry, I could not answer.", failure=Failure("brain", "ValueError"))

    with serving(Recording(failed)):
        code = cli.main(["think", "What day is it?"])

    output = capsys.readouterr()
    assert code == 1
    assert output.out == ""
    assert failed.text in output.err


# BASK-AC8
def test_think_without_a_service_says_so_and_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    unreached = asyncio.run(ask(HELLO))

    code = cli.main(["think", "What day is it?"])

    output = capsys.readouterr()
    assert code == 1
    assert output.out == ""
    assert unreached.text in output.err


def test_think_refuses_a_blank_question(capsys: pytest.CaptureFixture[str]) -> None:
    handler = Recording(Reply(text="Never."))

    with serving(handler):
        code = cli.main(["think", "  "])

    assert code == 2
    assert capsys.readouterr().err
    assert handler.requests == []


@pytest.mark.parametrize("service", ["never answers", "never reads", "sends part of a line"])
# BASK-AC20, AC 9
def test_the_client_gives_up_on_a_service_that_hangs(
    monkeypatch: pytest.MonkeyPatch, service: str
) -> None:
    assert client.MARGIN_SECONDS == 15
    monkeypatch.setattr(client, "MARGIN_SECONDS", 1.0)
    # A request of a few megabytes does not fit into the socket of a service that does not read.
    text = "x" * 3_000_000 if service == "never reads" else HELLO.text

    async def scenario() -> None:
        forward = moving_clock(monkeypatch)
        absent = await ask(HELLO)
        under_way, returned = asyncio.Event(), asyncio.Event()
        rest: asyncio.Future[bytes] = asyncio.get_running_loop().create_future()

        async def hang(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
            if service == "never reads":
                await reader.readexactly(1)  # the client is sending
                under_way.set()
                await returned.wait()
            else:
                await reader.readline()
                if service == "sends part of a line":
                    writer.write(b'{"text": "Hal')
                under_way.set()
            rest.set_result(await reader.read())  # ends when the connection is closed
            writer.close()

        socket_path().parent.mkdir(parents=True)
        async with await asyncio.start_unix_server(hang, socket_path()):
            asking = asyncio.create_task(
                ask(Incoming(text, "chat-1", Source.TELEGRAM), wait_seconds=1000)
            )
            async with asyncio.timeout(30):
                await under_way.wait()
            forward(1002)  # past the wait and the margin
            async with asyncio.timeout(30):
                result = await asking
                returned.set()
                received = await rest

        assert (result.text, result.spoken) == (absent.text, absent.spoken)
        assert result.failure == Failure("connection", "TimeoutError")
        assert not result.pending
        if service == "never reads":
            assert not received.endswith(b"\n")  # the request never arrived whole

    asyncio.run(scenario())


async def answered_late(
    monkeypatch: pytest.MonkeyPatch, asking: Callable[[], Awaitable[Reply]], seconds: float
) -> Reply:
    """Ask a service that replies only after `seconds` have passed on the clock."""
    forward = moving_clock(monkeypatch)
    under_way, release = asyncio.Event(), asyncio.Event()

    async def late(request: Request) -> Reply:
        under_way.set()
        await release.wait()
        return Reply(text="Late, but here.")

    async with await server.serve(late, socket_path()):
        waiting = asyncio.ensure_future(asking())
        async with asyncio.timeout(30):
            await under_way.wait()
        forward(seconds)
        for _ in range(10):  # a limit that is over ends the wait now
            await asyncio.sleep(0)
        release.set()
        async with asyncio.timeout(30):
            return await waiting


# BASK-AC21, AC 10
def test_a_reply_within_the_margin_is_returned_as_it_is(monkeypatch: pytest.MonkeyPatch) -> None:
    result = asyncio.run(
        answered_late(monkeypatch, lambda: ask(HELLO, wait_seconds=1000), seconds=1010)
    )

    assert result == Reply(text="Late, but here.")


@pytest.mark.parametrize(
    "asking",
    [lambda: ask(HELLO), lambda: ask_from_terminal("What day is it?")],
    ids=["no wait", "think"],
)
# BASK-AC22, AC 11
def test_without_a_wait_the_client_waits_for_hours(
    monkeypatch: pytest.MonkeyPatch, asking: Callable[[], Awaitable[Reply]]
) -> None:
    result = asyncio.run(answered_late(monkeypatch, asking, seconds=5 * 3600))

    assert result == Reply(text="Late, but here.")


# Every command that may not load the agent's libraries, with what it imports when it
# runs. `brain` loads them, and so may `eval` and `eval-check` for a suite of the brain.
EVERY_OTHER_PROGRAM = """
import sys

from homespeaker import cli

assert cli.main(["think", "hello"]) == 1
assert cli.main(["eval-accept", "no-such-suite"]) == 2

import homespeaker.agent
import homespeaker.agent_evaluation
import homespeaker.brain.client
import homespeaker.evaluation.cases
import homespeaker.evaluation.report
import homespeaker.evaluation.runner
import homespeaker.evaluation_in_phoenix
import homespeaker.logs
import homespeaker.tracing

homespeaker.logs.forward_loguru()

import homespeaker.gateway.control
import homespeaker.gateway.say
import homespeaker.gateway.service
import homespeaker.telegram.bot
import homespeaker.trams
import homespeaker.voice.audio
import homespeaker.voice.check

libraries = ("langchain", "langchain_core", "langgraph", "deepagents")
print("loaded:", [name for name in libraries if name in sys.modules])
"""


# BSVC-AC6, AC 13
def test_no_other_program_loads_the_agents_libraries() -> None:
    # A process of its own: the tests of the agent load the libraries into this one.
    done = subprocess.run(
        [sys.executable, "-c", EVERY_OTHER_PROGRAM],
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert done.returncode == 0, done.stderr
    assert done.stdout.splitlines()[-1] == "loaded: []"
