"""Fetching a feed from the web, with a limit on the whole fetch."""

from __future__ import annotations

import http.client
import threading
import urllib.request


class FetchError(Exception):
    """A URL could not be fetched in the time allowed."""


def fetch(url: str, seconds: float) -> bytes:
    """The body at `url`, or `FetchError` when it has not all arrived in `seconds`.

    The timeout of `urlopen` limits each read of the socket, not the whole
    download, so the download runs in a thread that is waited for no longer
    than `seconds`. It is a daemon thread: a late one does not keep the program
    from exiting, as a thread of an executor would.
    """
    bodies: list[bytes] = []
    errors: list[BaseException] = []

    def download() -> None:
        try:
            # S310: the URLs are constants of this package, never user input.
            with urllib.request.urlopen(url, timeout=seconds) as response:  # noqa: S310
                bodies.append(response.read())
        except BaseException as error:  # handed to the caller below
            errors.append(error)

    thread = threading.Thread(target=download, daemon=True)
    thread.start()
    thread.join(seconds)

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
