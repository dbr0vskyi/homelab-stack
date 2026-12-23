"""Tests for sending evaluations to Phoenix (evaluation-in-phoenix.spec.md).

The tests of the sender replace `socket.create_connection`, so they count the
connections it opens and read what it would send. All data is made up.
"""

from __future__ import annotations

import socket
import urllib.error
import urllib.request

import pytest

from homespeaker import phoenix_http
from tests.test_tracing import FakeSocket

KEY = "phoenix-fake-key-0123456789"  # gitleaks:allow
HOST = "http://phoenix.example:6006"
REPLY_BODY = b"body-of-the-answer"


def _reply(status: int, headers: str = "", body: bytes = b"") -> bytes:
    head = (
        f"HTTP/1.1 {status} Reason\r\n{headers}"
        f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n"
    )
    return head.encode() + body


def _request() -> urllib.request.Request:
    return urllib.request.Request(  # noqa: S310
        f"{HOST}/v1/datasets",
        data=b"{}",
        headers={"Authorization": f"Bearer {KEY}"},
        method="POST",
    )


def _connect_with(
    monkeypatch: pytest.MonkeyPatch, outcome: bytes | OSError
) -> list[tuple[tuple[str, int], FakeSocket]]:
    """Answer every connection with `outcome`; give back the connections opened."""
    opened: list[tuple[tuple[str, int], FakeSocket]] = []

    def connect(address: tuple[str, int], *_args: object, **_kwargs: object) -> FakeSocket:
        if isinstance(outcome, OSError):
            raise outcome
        opened.append((address, FakeSocket(outcome)))
        return opened[-1][1]

    monkeypatch.setattr(socket, "create_connection", connect)
    # A proxy that must not be used (AGT-B49).
    monkeypatch.setenv("HTTP_PROXY", "http://proxy.example:3128")
    monkeypatch.setenv("http_proxy", "http://proxy.example:3128")
    monkeypatch.delenv("NO_PROXY", raising=False)
    monkeypatch.delenv("no_proxy", raising=False)
    return opened


def test_the_sender_gives_back_the_body_of_the_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    # AGT-AC48
    opened = _connect_with(monkeypatch, _reply(200, body=REPLY_BODY))

    assert phoenix_http.send_once(_request(), timeout=30) == REPLY_BODY

    [(address, connection)] = opened
    assert address == ("phoenix.example", 6006)
    assert connection.sent.startswith(b"POST /v1/datasets HTTP/1.1\r\n")


@pytest.mark.parametrize(
    "location",
    ["http://elsewhere.example/v1/datasets", f"{HOST}/other"],
    ids=["other host", "same host"],
)
@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
def test_the_sender_follows_no_redirect_and_uses_no_proxy(
    monkeypatch: pytest.MonkeyPatch, status: int, location: str
) -> None:
    # AGT-AC48
    reply = _reply(status, f"Location: {location}\r\n", REPLY_BODY)
    opened = _connect_with(monkeypatch, reply)

    with pytest.raises(urllib.error.HTTPError) as raised:
        phoenix_http.send_once(_request(), timeout=30)

    [(address, connection)] = opened
    assert address == ("phoenix.example", 6006)
    assert connection.sent.count(b"POST ") == 1
    assert phoenix_http.failure_reason(raised.value) == (
        f"Phoenix answered with a redirect (HTTP {status}), which is not followed"
    )


@pytest.mark.parametrize(
    ("outcome", "reason"),
    [
        (_reply(401, body=REPLY_BODY), "Phoenix refused the key (HTTP 401)"),
        (_reply(507, body=REPLY_BODY), "Phoenix's storage is full (HTTP 507)"),
        (ConnectionRefusedError(KEY), "Phoenix could not be reached"),
        (TimeoutError(KEY), "no answer from Phoenix in time"),
    ],
    ids=["401", "507", "unreachable", "time-out"],
)
def test_a_failed_sending_is_worded_without_the_key_or_the_answer(
    monkeypatch: pytest.MonkeyPatch, outcome: bytes | OSError, reason: str
) -> None:
    # AGT-AC48
    _connect_with(monkeypatch, outcome)

    with pytest.raises(urllib.error.URLError) as raised:
        phoenix_http.send_once(_request(), timeout=30)

    assert phoenix_http.failure_reason(raised.value) == reason
