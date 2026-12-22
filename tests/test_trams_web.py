"""Fetching a feed within a time limit (`homespeaker.trams.web`)."""

from __future__ import annotations

import http.client
import time
import urllib.error
from datetime import date, datetime, timedelta
from email.message import Message
from pathlib import Path

import pytest

from homespeaker.cli import main
from homespeaker.trams import next_departures
from homespeaker.trams.live import LIVE_URL
from homespeaker.trams.timetable import TIMETABLE_URL, WARSAW, load
from homespeaker.trams.web import FetchError, fetch
from tests.fake_feeds import FakeWeb, LiveStop, LiveTrip, Reply, live_feed, timetable_zip

URL = "https://example.invalid/feed"
TODAY = date(2026, 12, 22)
NOW = datetime(2026, 12, 22, 10, 0, tzinfo=WARSAW)
TIMETABLE = timetable_zip(
    stops=[("a", "Rondo Mogilskie"), ("b", "Bronowice")],
    routes=[("4", "4")],
    trips=[("t1", "4", "daily", "Bronowice")],
    stop_times=[("t1", "10:05:00", "10:05:00", "a", 1), ("t1", "10:20:00", "10:20:00", "b", 2)],
    calendar=[("daily", "1111111", "20260101", "20271231")],
)


@pytest.fixture
def web(monkeypatch: pytest.MonkeyPatch) -> FakeWeb:
    return FakeWeb(monkeypatch)


def test_returns_the_body(web: FakeWeb) -> None:
    web.answers[URL] = b"feed bytes"

    assert fetch(URL, 5) == b"feed bytes"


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
    # TRAM-B29: a download that fails or is cut short is one error.
    web.answers[URL] = reply

    with pytest.raises(FetchError):
        fetch(URL, 5)


@pytest.mark.parametrize(
    "reply",
    [
        Reply(error=urllib.error.HTTPError(TIMETABLE_URL, 503, "Unavailable", Message(), None)),
        Reply(error=http.client.IncompleteRead(b"half"), on_read=True),
    ],
    ids=["http-error", "cut-short"],
)
def test_the_cached_timetable_answers_after_a_broken_download(
    web: FakeWeb,
    clean_env: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    reply: Reply,
) -> None:
    # TRAM-AC35, AC 15: without a cached timetable, then with one.
    data = clean_env / "data"
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(data))
    monkeypatch.setattr("homespeaker.trams.board.utc_now", lambda: NOW)
    web.answers[LIVE_URL] = live_feed(timestamp=NOW)
    web.answers[TIMETABLE_URL] = reply
    assert main(["trams", "next", "Rondo Mogilskie"]) == 1
    assert capsys.readouterr().err == "The timetable is not available.\n"

    web.answers[TIMETABLE_URL] = TIMETABLE
    load(data, TODAY - timedelta(days=1))
    web.answers[TIMETABLE_URL] = reply

    timetable = load(data, TODAY)

    assert timetable.may_be_out_of_date
    assert ("a", "Rondo Mogilskie") in timetable.stops()
    assert main(["trams", "next", "Rondo Mogilskie"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "  4  Bronowice  5 min  scheduled",
        "The timetable may be out of date.",
    ]


@pytest.mark.parametrize("on_read", [False, True], ids=["slow-answer", "slow-body"])
# TRAM-B18: the limit is for the whole fetch.
def test_slow_response_raises_within_the_limit(web: FakeWeb, on_read: bool) -> None:
    web.answers[URL] = Reply(body=b"late", delay=2.0, on_read=on_read)
    started = time.monotonic()

    with pytest.raises(FetchError):
        fetch(URL, 0.1)

    assert time.monotonic() - started < 1.0


# TRAM-AC23, AC 7: a live feed whose body is still arriving after 3 seconds.
def test_departures_are_scheduled_when_the_live_body_is_slow(
    web: FakeWeb, clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(clean_env / "data"))
    monkeypatch.setattr("homespeaker.trams.board.utc_now", lambda: NOW)
    web.answers[TIMETABLE_URL] = TIMETABLE
    late = live_feed([LiveTrip("t1", [LiveStop("a", departure_delay=120)])], timestamp=NOW)
    web.answers[LIVE_URL] = Reply(body=late, delay=3.5, on_read=True)

    board = next_departures("Rondo Mogilskie")

    assert board.live_data_unavailable
    assert [(d.minutes_from_now, d.live) for d in board.departures] == [(5, False)]


def test_other_errors_are_raised_unchanged() -> None:
    # No fake web: the autouse fake's AssertionError must still fail a test.
    with pytest.raises(AssertionError, match="without a fake feed"):
        fetch(URL, 5)
