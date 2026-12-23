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
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from homespeaker import cli
from homespeaker.brain import server
from homespeaker.brain.client import Failure, Incoming, Reply, Source, ask, socket_path
from homespeaker.brain.messages import Request
from homespeaker.conversation import Exchange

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


# Every command but `brain`, with what it imports when it runs.
EVERY_OTHER_PROGRAM = """
import sys

from homespeaker import cli

assert cli.main(["think", "hello"]) == 1

import homespeaker.agent
import homespeaker.agent_evaluation
import homespeaker.brain.client
import homespeaker.evaluation.cases
import homespeaker.evaluation.report
import homespeaker.evaluation.runner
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
