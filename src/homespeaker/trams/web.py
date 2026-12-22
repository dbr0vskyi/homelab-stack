"""Fetching a feed from the web, with a limit on the whole fetch."""

from __future__ import annotations

import http.client
import queue
import socket
import threading
import time
import urllib.request
from collections.abc import Callable
from urllib.parse import urlsplit

TRIES = 3
NEXT_TRY_SECONDS = 1.0  # a request still unanswered after this gets company
PAUSE_SECONDS = 0.3  # between a failed request and the next one


class FetchError(Exception):
    """A URL brought nothing usable in the time allowed."""


def look_up(url: str) -> None:
    """Ask for the address of the server of `url`. Tests replace it."""
    socket.getaddrinfo(urlsplit(url).hostname, 443)


def fetch(url: str, seconds: float, silent_seconds: float | None = None) -> bytes:
    """The body at `url`, or `FetchError` when it has not all arrived in `seconds`.

    The timeout of `urlopen` limits each read of the socket, not the whole
    download, so the download runs in a thread that is waited for no longer
    than `seconds`. It is a daemon thread: a late one does not keep the program
    from exiting, as a thread of an executor would.

    `silent_seconds` also limits each wait in which nothing is received. The
    timeout of `urlopen` does that for the socket but not for the name lookup,
    so the name is looked up first and that wait is limited here.
    """
    bodies: list[bytes] = []
    errors: list[BaseException] = []
    looked_up = threading.Event()

    def download() -> None:
        try:
            if silent_seconds is not None:
                try:
                    look_up(url)
                finally:
                    looked_up.set()
            # S310: the URLs are constants of this package, never user input.
            timeout = silent_seconds or seconds
            with urllib.request.urlopen(url, timeout=timeout) as response:  # noqa: S310
                bodies.append(response.read())
        except BaseException as error:  # handed to the caller below
            errors.append(error)

    deadline = time.monotonic() + seconds
    thread = threading.Thread(target=download, daemon=True)
    thread.start()
    if silent_seconds is not None and not looked_up.wait(min(silent_seconds, seconds)):
        msg = f"the server of {url} was not found within {silent_seconds} seconds"
        raise FetchError(msg)
    thread.join(max(0.0, deadline - time.monotonic()))

    if thread.is_alive():
        msg = f"{url} did not arrive within {seconds} seconds"
        raise FetchError(msg)
    if errors:
        # OSError covers URLError, HTTPError and timeouts; HTTPException covers
        # a body cut short. Anything else is a fault in the program.
        if isinstance(errors[0], OSError | http.client.HTTPException):
            msg = f"{url} could not be fetched: {errors[0]}"
            raise FetchError(msg) from errors[0]
        raise errors[0]
    return bodies[0]


def fetch_usable[T](url: str, seconds: float, read: Callable[[bytes], T]) -> T:
    """What `read` makes of the body at `url`, asked for up to 3 times in `seconds`.

    `read` raises `FetchError` for a body it cannot use. A server that writes a
    file over the old one can answer with a stalled or an empty body, while the
    next request gets a whole one. A slow request is left running beside the next
    one, because it may still be the first to bring a usable body.
    """
    outcomes: queue.SimpleQueue[tuple[T] | BaseException] = queue.SimpleQueue()
    deadline = time.monotonic() + seconds

    def attempt() -> None:
        try:
            outcomes.put((read(fetch(url, deadline - time.monotonic())),))
        except BaseException as error:  # handed to the caller below
            outcomes.put(error)

    started = failed = 0
    next_start = time.monotonic()
    while (now := time.monotonic()) < deadline:
        if started < TRIES and now >= next_start:
            threading.Thread(target=attempt, daemon=True).start()
            started += 1
            next_start = now + NEXT_TRY_SECONDS
        until = min(next_start, deadline) if started < TRIES else deadline
        try:
            outcome = outcomes.get(timeout=max(0.0, until - time.monotonic()))
        except queue.Empty:
            continue
        if isinstance(outcome, tuple):
            return outcome[0]
        failed += 1
        if failed == TRIES or not isinstance(outcome, FetchError):
            raise outcome
        if failed == started:
            next_start = min(next_start, time.monotonic() + PAUSE_SECONDS)
    msg = f"{url} brought nothing usable within {seconds} seconds"
    raise FetchError(msg)
