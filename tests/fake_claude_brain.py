"""A fake of the Claude API for the brain, at the HTTP level.

It replaces the transport of the client that `ChatAnthropic` builds, so a test
reads every request body exactly as the API would get it. A test gives a
script: a function from a request body to the reply.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx2
import pytest
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from homespeaker.brain.assistant import Assistant, make_model
from homespeaker.brain.client import socket_path
from homespeaker.brain.messages import Incoming, Source
from homespeaker.brain.recorder import RunRecorder
from homespeaker.brain.reminders import ReminderStore
from homespeaker.brain.service import run
from homespeaker.conversation import Exchange
from homespeaker.settings import Settings

Body = dict[str, Any]
Block = dict[str, Any]
Script = Callable[[Body], "Body | httpx2.Response"]

# What the decision record counts as read again between a request's own tool uses,
# as tokens read from the cache at 0.10 dollars a million.
READ_AGAIN_TOKENS = {"research": 1_100_000, "voice": 300_000}
SEARCH_TOKENS = 10_000

# How long an answer is held for the other requests that have to be under way with it.
HOLD_SECONDS = 30


def words(text: str) -> Block:
    return {"type": "text", "text": text}


def use(name: str, arguments: dict[str, object] | None = None, *, call: str = "1") -> Block:
    return {"type": "tool_use", "id": f"toolu_{call}", "name": name, "input": arguments or {}}


def task(description: str = "Look it up.", *, call: str = "1") -> Block:
    return use("task", {"description": description, "subagent_type": "researcher"}, call=call)


def search(call: str = "1") -> Block:
    return {
        "type": "server_tool_use",
        "id": f"srvtoolu_{call}",
        "name": "web_search",
        "input": {"query": "a query"},
    }


def found(call: str = "1", text: str = "a found page") -> Block:
    result = {
        "type": "web_search_result",
        "url": "https://example.org/page",
        "title": text,
        "encrypted_content": "abc",
        "page_age": None,
    }
    return {
        "type": "web_search_tool_result",
        "tool_use_id": f"srvtoolu_{call}",
        "content": [result],
    }


def refused_use(call: str = "1") -> Block:
    """A search over the limit: an error block inside a successful reply."""
    return {
        "type": "web_search_tool_result",
        "tool_use_id": f"srvtoolu_{call}",
        "content": {"type": "web_search_tool_result_error", "error_code": "max_uses_exceeded"},
    }


def refused_read(call: str = "1") -> list[Block]:
    """A page read whose address has not appeared: the use and its error block."""
    asked: Block = {
        "type": "server_tool_use",
        "id": f"srvtoolu_{call}",
        "name": "web_fetch",
        "input": {"url": "https://example.org/unseen"},
    }
    result: Block = {
        "type": "web_fetch_tool_result",
        "tool_use_id": f"srvtoolu_{call}",
        "content": {
            "type": "web_fetch_tool_result_error",
            "error_code": "url_not_in_prior_context",
        },
    }
    return [asked, result]


def reply(*blocks: Block | str, stop: str | None = None, usage: Body | None = None) -> Body:
    content = [words(block) if isinstance(block, str) else block for block in blocks]
    if stop is None:
        stop = "tool_use" if any(b["type"] == "tool_use" for b in content) else "end_turn"
    return {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "claude-sonnet-5-6",
        "content": content,
        "stop_reason": stop,
        "stop_sequence": None,
        "usage": usage or {"input_tokens": 100, "output_tokens": 20},
    }


def role(body: Body) -> str:
    """Who is asking: the text model, a background task, the researcher, voice or a summary."""
    names = tool_names(body)
    if not names:
        return "summary"
    # A background task hands work to the researcher too, so its instructions tell it apart.
    if "You work on one background task" in system_text(body):
        return "background"
    if "task" in names:
        return "text"
    return "voice" if "current_date_and_time" in names else "research"


def tool_names(body: Body) -> list[str]:
    return [tool["name"] for tool in body.get("tools", [])]


def closing(body: Body) -> bool:
    return bool(body.get("tool_choice") == {"type": "none"})


def system_text(body: Body) -> str:
    system = body.get("system", "")
    return system if isinstance(system, str) else " ".join(b["text"] for b in system)


def sent(body: Body) -> str:
    """Everything the model was sent besides its tools, as one text to search."""
    return json.dumps([body.get("system"), body["messages"]])


def tool_results(body: Body) -> list[Block]:
    return [
        block
        for message in body["messages"]
        if isinstance(message["content"], list)
        for block in message["content"]
        if block["type"] == "tool_result"
    ]


def counted_tokens(body: Body) -> int:
    """The input of a request, by its words alone: never more than the brain counts."""

    def length(value: object) -> int:
        if isinstance(value, str):
            return len(value)
        if isinstance(value, list):
            return sum(length(item) for item in value)
        if isinstance(value, dict):
            return sum(length(value[key]) for key in ("text", "content") if key in value)
        return 0

    return (length(body.get("system", "")) + length(body["messages"])) // 4


def billed_most(body: Body, answer: Body) -> Body:
    """Bill a request at the most it can cost: every web use and its whole output."""
    searches = pages = page_tokens = 0
    if not closing(body):
        for tool in body.get("tools", []):
            if tool["name"] == "web_search":
                searches = tool["max_uses"]
            if tool["name"] == "web_fetch":
                pages, page_tokens = tool["max_uses"], tool["max_content_tokens"]
    written = counted_tokens(body) + searches * SEARCH_TOKENS + pages * page_tokens
    read = READ_AGAIN_TOKENS.get(role(body), 0) if searches else 0
    usage = {
        "input_tokens": 0,
        "output_tokens": body["max_tokens"],
        "cache_read_input_tokens": read,
        "cache_creation_input_tokens": written,
        "cache_creation": {
            "ephemeral_5m_input_tokens": written,
            "ephemeral_1h_input_tokens": 0,
        },
        "server_tool_use": {"web_search_requests": searches, "web_fetch_requests": pages},
    }
    return {**answer, "usage": usage}


def text_behind_an_open_web_call(body: Body) -> bool:
    """Whether the real API would refuse the body: it takes no words of ours there.

    A search or a page read without its result still has to run. Until its result
    has come, only results of our own tools may follow it, whatever `tool_choice`
    says.
    """
    open_calls: set[str] = set()
    for message in body["messages"]:
        content = message["content"]
        blocks = content if isinstance(content, list) else [{"type": "text"}]
        if message["role"] == "user":
            if open_calls and any(block["type"] != "tool_result" for block in blocks):
                return True
            continue
        for block in blocks:
            if block["type"] == "server_tool_use":
                open_calls.add(block["id"])
            elif "tool_use_id" in block:
                open_calls.discard(block["tool_use_id"])
    return False


class FakeClaude:
    """Answers every request of the brain by its script and keeps the bodies.

    What the real API would refuse for an open web call, it refuses too.
    """

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.bodies: list[Body] = []
        self.script: Script = lambda body: reply("An answer.")
        # A run calls this while a request is under way, to show overlaps.
        self.under_way = 0
        self.most_under_way = 0
        # An answer that comes at once leaves it to chance whether requests
        # overlap, so a test about that sets one of these.
        self.linger = 0.0  # seconds that an answer takes, for a second request to arrive
        self.together: asyncio.Barrier | None = None  # holds answers until all have arrived
        self.held: Callable[[Body], bool] = lambda body: True  # which requests `together` holds
        self.held_alone = ""  # why `together` gave up, for the test to show

        async def handle(transport: object, request: httpx2.Request) -> httpx2.Response:
            body = json.loads(request.content)
            self.bodies.append(body)
            if text_behind_an_open_web_call(body):
                error = {"type": "invalid_request_error", "message": "a web call is still open"}
                return httpx2.Response(400, json={"type": "error", "error": error}, request=request)
            self.under_way += 1
            self.most_under_way = max(self.most_under_way, self.under_way)
            try:
                await self._hold(body)
                answer = self.script(body)
            finally:
                self.under_way -= 1
            if isinstance(answer, httpx2.Response):
                return answer
            return httpx2.Response(200, json=answer, request=request)

        monkeypatch.setattr(httpx2.AsyncHTTPTransport, "handle_async_request", handle)

    async def _hold(self, body: Body) -> None:
        """Keep an answer back while other requests arrive."""
        if self.together is None or not self.held(body):
            for _ in range(20):  # let anything else that is ready run
                await asyncio.sleep(0)
            await asyncio.sleep(self.linger)
            return
        try:
            async with asyncio.timeout(HOLD_SECONDS):
                await self.together.wait()
        except TimeoutError:
            # Raising here would reach the brain as a lost connection and be retried.
            self.held_alone = (
                f"after {HOLD_SECONDS} s only {self.under_way} of "
                f"{self.together.parties} requests were under way"
            )
            await self.together.abort()  # holds nothing from now on
        except asyncio.BrokenBarrierError:
            pass  # given up already, and `held_alone` says why

    def of(self, who: str) -> list[Body]:
        return [body for body in self.bodies if role(body) == who]


class Brain:
    """An assistant with real memory and reminders in a folder of the test's own."""

    def __init__(self, assistant: Assistant) -> None:
        self.assistant = assistant
        self.recorder = RunRecorder(assistant.settings)

    async def text(
        self,
        text: str,
        conversation: str = "chat-1",
        *,
        deadline: float | None = None,
        terminal: bool = False,
    ) -> str:
        incoming = Incoming(text, conversation, Source.TELEGRAM)
        self.recorder = RunRecorder(self.assistant.settings)
        return await self.assistant.run(
            incoming, self.recorder, deadline=deadline, terminal=terminal
        )

    async def voice(
        self, text: str, *, earlier: tuple[Exchange, ...] = (), deadline: float | None = None
    ) -> str:
        incoming = Incoming(text, "chat-1", Source.VOICE, earlier)
        self.recorder = RunRecorder(self.assistant.settings)
        return await self.assistant.run(incoming, self.recorder, deadline=deadline)


def moving_clock(monkeypatch: pytest.MonkeyPatch) -> Callable[[float], None]:
    """Return how to move the running event loop's clock forward.

    A wait then ends when the test says, after what it had to see, and not after
    a short real time that a busy machine can use up first.
    """
    loop = asyncio.get_running_loop()
    real_time, passed = loop.time, [0.0]
    monkeypatch.setattr(loop, "time", lambda: real_time() + passed[0])

    def forward(seconds: float) -> None:
        passed[0] += seconds

    return forward


async def serving() -> None:
    """Wait until the service answers on its socket."""
    async with asyncio.timeout(10):
        while True:
            try:
                _reader, writer = await asyncio.open_unix_connection(socket_path())
            except OSError:
                await asyncio.sleep(0.01)
            else:
                writer.close()
                return


@asynccontextmanager
async def service_on_socket() -> AsyncIterator[None]:
    """The service as `homespeaker brain` runs it, to be asked over its socket.

    `HOME` must be a short folder: a Unix socket's path has a length limit.
    """
    running = asyncio.create_task(run(Settings()))
    try:
        await serving()
        yield
    finally:
        running.cancel()
        await asyncio.gather(running, return_exceptions=True)


@asynccontextmanager
async def brain(folder: Path) -> AsyncIterator[Brain]:
    settings = Settings()
    async with AsyncSqliteSaver.from_conn_string(str(folder / "memory.sqlite")) as memory:
        reminders = ReminderStore(folder / "reminders.sqlite")
        yield Brain(Assistant(settings, make_model(settings), reminders, memory))
