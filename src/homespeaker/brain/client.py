"""How the bot and the voice gateway ask the smart agent.

    reply = await ask(Incoming("What's on this week?", "chat-1", Source.TELEGRAM))

`python -m homespeaker.brain.client` is the health check of the agent's service.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from homespeaker.brain.messages import (
    NOT_REACHED,
    Failure,
    Incoming,
    Reply,
    Request,
    Source,
    failed,
    reply_from_line,
    request_to_line,
)

# What a program needs to ask the agent: it imports all of it from here.
__all__ = ["Failure", "Incoming", "Reply", "Source", "ask"]

# Beside the gateway's socket, whatever the data folder is.
SOCKET_PATH = "~/.local/share/homespeaker/run/brain.sock"
LINE_BYTES = 4 * 1024 * 1024
HEALTH_SECONDS = 5.0
# How long after the wait of a question the client still waits for the reply.
MARGIN_SECONDS = 15.0
# Sent before the connection is closed, so that the agent knows the client gave up
# and leaves the question to the caller's journal.
GIVEN_UP = b"\0"


def socket_path() -> Path:
    return Path(SOCKET_PATH).expanduser()


async def ask(
    incoming: Incoming, *, wait_seconds: float | None = None, path: Path | None = None
) -> Reply:
    """Send a message to the agent and return its reply.

    With `wait_seconds`, a reply that takes longer comes back as `pending`, and
    the agent sends the result by itself. Cancelling the call stops the work,
    unless it was pending already. Never raises for a failed run or an agent
    that is not there: `Reply.failure` says so. With `wait_seconds`, an agent
    that has not replied `MARGIN_SECONDS` after that wait counts as not there.
    """
    return await _send(Request(incoming, wait_seconds), path)


async def ask_from_terminal(text: str) -> Reply:
    """Ask in the terminal's own conversation and wait for the answer, however long.

    The service's limits end a run, so the client sets none. Never raises, as `ask`.
    """
    incoming = Incoming(text, "terminal", Source.TELEGRAM)
    return await _send(Request(incoming, terminal=True), None)


async def _send(request: Request, path: Path | None) -> Reply:
    wait = request.wait_seconds
    try:
        async with asyncio.timeout(None if wait is None else wait + MARGIN_SECONDS) as limit:
            reader, writer = await asyncio.open_unix_connection(
                path or socket_path(), limit=LINE_BYTES
            )
            try:
                writer.write(request_to_line(request))
                await writer.drain()
                return reply_from_line(await reader.readline())
            finally:
                if limit.expired():
                    _give_up(writer)
                else:
                    writer.close()
    # pydantic's error is a `ValueError`, and `TimeoutError` is an `OSError`.
    except (OSError, ValueError) as error:
        return failed(NOT_REACHED, "connection", type(error).__name__)


def _give_up(writer: asyncio.StreamWriter) -> None:
    """Close the connection of a service that did not reply in time, without waiting for it."""
    if writer.transport.get_write_buffer_size():
        # It never had the whole request, and closing would wait until it has.
        writer.transport.abort()
    else:
        writer.write(GIVEN_UP)
        writer.close()


async def _healthy() -> bool:
    try:
        async with asyncio.timeout(HEALTH_SECONDS):
            reply = await _send(Request(), None)
    except TimeoutError:
        return False
    return reply.failure is None


if __name__ == "__main__":
    sys.exit(0 if asyncio.run(_healthy()) else 1)
