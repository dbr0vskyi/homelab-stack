"""The agent's Unix socket: one line of JSON in, one line back.

It listens on no port. Only the user who runs the agent may open it (mode 600).
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Awaitable, Callable
from pathlib import Path

from homespeaker.brain.client import GIVEN_UP, LINE_BYTES
from homespeaker.brain.messages import Reply, Request, reply_to_line, request_from_line

Handler = Callable[[Request], Awaitable[Reply]]
# The message of a handler's cancellation when its client gave up waiting.
CLIENT_GAVE_UP = "the client gave up"

logger = logging.getLogger(__name__)


class AlreadyRunningError(Exception):
    """Another agent answers on the socket."""


async def ensure_free(path: Path) -> None:
    """Raise `AlreadyRunningError` if an agent answers on the socket.

    A socket that nothing answers on is removed.
    """
    if not path.exists():
        return
    try:
        _reader, writer = await asyncio.open_unix_connection(path)
    except ConnectionRefusedError:  # left behind by an agent that was killed
        path.unlink(missing_ok=True)
    else:
        writer.close()
        raise AlreadyRunningError


async def serve(handler: Handler, path: Path) -> asyncio.Server:
    """Answer requests on the socket. A handler is cancelled when its client goes away."""
    path.parent.mkdir(parents=True, exist_ok=True)
    await ensure_free(path)

    async def answer(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            await _answer(handler, reader, writer)
        except (OSError, ValueError) as error:
            # The type only: pydantic's message would quote what was said.
            logger.warning("A request was not answered: %s", type(error).__name__)
        finally:
            writer.close()

    server = await asyncio.start_unix_server(answer, path, limit=LINE_BYTES)
    path.chmod(0o600)
    return server


async def _answer(
    handler: Handler, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
) -> None:
    line = await reader.readline()
    if not line.endswith(b"\n"):  # nothing, or a request that was cut off
        return
    work = asyncio.ensure_future(handler(request_from_line(line)))
    # After its request a client sends only the byte that says it gave up, so this
    # ends when the client goes away.
    gone = asyncio.create_task(reader.read(1))
    try:
        await asyncio.wait([work, gone], return_when=asyncio.FIRST_COMPLETED)
        # A cancelled run has no reply. The closed connection tells the client.
        if work.done() and not work.cancelled():
            writer.write(reply_to_line(work.result()))
            await writer.drain()
    finally:
        gave_up = (
            gone.done()
            and not gone.cancelled()
            and gone.exception() is None
            and gone.result() == GIVEN_UP
        )
        # Cancelled once: a second cancel would replace the message of the first.
        work.cancel(CLIENT_GAVE_UP if gave_up else None)
        gone.cancel()
        with contextlib.suppress(asyncio.CancelledError, OSError):
            await gone
