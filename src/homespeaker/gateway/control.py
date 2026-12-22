"""The gateway's Unix socket, through which `say` and the health check reach it.

A client sends one line of JSON, such as `{"command": "health"}`, and gets one
line back, `{"answer": "ready"}`. Nothing of it leaves the computer, and only
the user who runs the gateway may open the socket (mode 600).
"""

from __future__ import annotations

import asyncio
import contextlib
import json
from collections.abc import Awaitable, Callable
from pathlib import Path

# The same for the gateway and for `say`, whatever the data folder is, so that a
# `say` on the host finds a gateway that runs in its container.
SOCKET_PATH = "~/.local/share/homespeaker/run/gateway.sock"
# The longest request: a text for `say`.
_LINE_BYTES = 1024 * 1024

# Takes a request and gives the answer.
Handler = Callable[[dict[str, object]], Awaitable[str]]


class GatewayRunningError(Exception):
    """A gateway already answers on the socket."""


class NoGatewayError(Exception):
    """Nothing listens on the socket."""


def socket_path() -> Path:
    return Path(SOCKET_PATH).expanduser()


class ControlServer:
    def __init__(self, server: asyncio.Server, path: Path) -> None:
        self._server = server
        self._path = path

    async def close(self) -> None:
        """Stop answering and remove the socket."""
        self._server.close()
        self._path.unlink(missing_ok=True)
        # An answer on its way gets a moment; an idle client is not waited for.
        with contextlib.suppress(TimeoutError):
            async with asyncio.timeout(1):
                await self._server.wait_closed()
        self._server.close_clients()


async def serve(handler: Handler, path: Path | None = None) -> ControlServer:
    """Answer requests on the socket. Raises `GatewayRunningError` if one already does."""
    path = path or socket_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        try:
            _reader, writer = await asyncio.open_unix_connection(path)
        except ConnectionRefusedError:  # left behind by a gateway that was killed
            path.unlink(missing_ok=True)
        else:
            writer.close()
            raise GatewayRunningError

    async def answer(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        # A client that goes away, or sends no JSON object, is nobody's concern.
        with contextlib.suppress(OSError, ValueError):
            line = await reader.readline()
            request = json.loads(line) if line else None
            if isinstance(request, dict):
                reply = json.dumps({"answer": await handler(request)})
                writer.write(f"{reply}\n".encode())
                await writer.drain()
        writer.close()

    server = await asyncio.start_unix_server(answer, path, limit=_LINE_BYTES)
    path.chmod(0o600)
    return ControlServer(server, path)


async def request(message: dict[str, object], path: Path | None = None) -> str:
    """Send one request to the gateway and return its answer.

    Raises `NoGatewayError` when nothing listens, and `OSError` or `ValueError`
    when a gateway is there but gives no answer.
    """
    try:
        reader, writer = await asyncio.open_unix_connection(path or socket_path())
    except (FileNotFoundError, ConnectionRefusedError) as error:
        raise NoGatewayError from error
    try:
        writer.write(f"{json.dumps(message)}\n".encode())
        await writer.drain()
        reply = json.loads(await reader.readline())
        return str(reply["answer"])
    except (KeyError, TypeError) as error:
        msg = "the gateway's answer is not understood"
        raise ValueError(msg) from error
    finally:
        writer.close()
