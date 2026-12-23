"""Send one request to Phoenix, and say why one failed.

Everything that goes to Phoenix goes through here, so that it goes to the host
it names and no other (AGT-B49, AGT-B50).
"""

from __future__ import annotations

import urllib.error
import urllib.request
from http.client import HTTPMessage
from typing import IO


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Follow no redirect: it could lead the data and its key elsewhere (AGT-B50)."""

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: HTTPMessage,
        newurl: str,
    ) -> None:
        """Make no new request, so the redirect is raised as an `HTTPError`."""


def send_once(request: urllib.request.Request, *, timeout: float) -> bytes:
    """Send `request` to the host it names and no other; give back the answer's body.

    Raises if the sending fails. `urlopen` is not used: it follows redirects and
    takes a proxy from the environment (AGT-B49). The empty `ProxyHandler` turns
    proxies off.
    """
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    # The opener raises for any status that is not a success.
    with opener.open(request, timeout=timeout) as answer:
        body: bytes = answer.read()
    return body


def failure_reason(error: Exception) -> str:
    """Say why something was not sent to Phoenix (AGT-B47).

    An error's message and a reply's body can hold the key or what was sent, so
    only fixed text, an HTTP status and the error's type name are used.
    """
    # `HTTPError` is a kind of `URLError`, so it is checked first.
    if isinstance(error, urllib.error.HTTPError):
        match error.code:
            case 301 | 302 | 303 | 307 | 308:
                text = "Phoenix answered with a redirect"
                return f"{text} (HTTP {error.code}), which is not followed"
            case 401 | 403:
                text = "Phoenix refused the key"
            case 503:
                text = "Phoenix is too busy"
            case 507:
                text = "Phoenix's storage is full"
            case _:
                text = "Phoenix answered with an error"
        return f"{text} (HTTP {error.code})"
    # A time-out while connecting arrives wrapped in a `URLError`, a later one bare.
    cause = error.reason if isinstance(error, urllib.error.URLError) else error
    if isinstance(cause, TimeoutError):
        return "no answer from Phoenix in time"
    if isinstance(error, urllib.error.URLError):
        return "Phoenix could not be reached"
    return type(error).__name__
