"""Fetching a feed within a time limit (`homespeaker.trams.web`)."""

from __future__ import annotations

import http.client
import time
import urllib.error
from email.message import Message

import pytest

from homespeaker.trams.web import FetchError, fetch
from tests.fake_feeds import FakeWeb, Reply

URL = "https://example.invalid/feed"


@pytest.fixture
def web(monkeypatch: pytest.MonkeyPatch) -> FakeWeb:
    return FakeWeb(monkeypatch)


def test_returns_the_body(web: FakeWeb) -> None:
    web.answers[URL] = b"feed bytes"

    assert fetch(URL, 5) == b"feed bytes"


# TRAM-AC35, AC 15: a download that fails or is cut short is one error.
@pytest.mark.parametrize(
    "reply",
    [
        Reply(error=urllib.error.URLError("no route to host")),
        Reply(error=urllib.error.HTTPError(URL, 503, "Unavailable", Message(), None)),
        Reply(error=http.client.IncompleteRead(b"half"), on_read=True),
    ],
    ids=["url-error", "http-error", "cut-short"],
)
def test_failed_fetch_raises_fetch_error(web: FakeWeb, reply: Reply) -> None:
    web.answers[URL] = reply

    with pytest.raises(FetchError):
        fetch(URL, 5)


# TRAM-AC23, AC 7: the limit is for the whole fetch.
@pytest.mark.parametrize("on_read", [False, True], ids=["slow-answer", "slow-body"])
def test_slow_response_raises_within_the_limit(web: FakeWeb, on_read: bool) -> None:
    web.answers[URL] = Reply(body=b"late", delay=2.0, on_read=on_read)
    started = time.monotonic()

    with pytest.raises(FetchError):
        fetch(URL, 0.1)

    assert time.monotonic() - started < 1.0


def test_other_errors_are_raised_unchanged() -> None:
    # No fake web: the autouse fake's AssertionError must still fail a test.
    with pytest.raises(AssertionError, match="without a fake feed"):
        fetch(URL, 5)
