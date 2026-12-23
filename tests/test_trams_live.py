"""The live feed and its matching to the timetable (`homespeaker.trams.live`)."""

from __future__ import annotations

import http.client
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from homespeaker.trams import next_departures
from homespeaker.trams.live import (
    LIVE_URL,
    LiveCall,
    LiveFeed,
    TripUpdate,
    apply_update,
    fetch_live,
    run_date,
)
from homespeaker.trams.timetable import TIMETABLE_URL, WARSAW, Call
from tests.fake_feeds import FakeWeb, LiveStop, LiveTrip, Reply, live_feed, timetable_zip

TODAY = date(2026, 12, 22)
YESTERDAY = date(2026, 12, 21)
TOMORROW = date(2026, 12, 23)
DAYS = [YESTERDAY, TODAY, TOMORROW]
NOW = datetime(2026, 12, 22, 10, 0, tzinfo=WARSAW)


@pytest.fixture
def web(monkeypatch: pytest.MonkeyPatch) -> FakeWeb:
    return FakeWeb(monkeypatch)


def at(hour: int, minute: int, day: date = TODAY) -> datetime:
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=WARSAW)


def calls(*visits: tuple[str, int]) -> list[Call]:
    """A trip that calls at each `(stop_id, minute past 10:00)`, sequences from 1."""
    return [
        Call(
            trip_id="t1",
            stop_id=stop_id,
            stop_sequence=sequence,
            arrival=36000 + minute * 60,
            departure=36000 + minute * 60,
            service_id="daily",
            line="4",
            headsign="Bronowice",
            last_sequence=len(visits),
        )
        for sequence, (stop_id, minute) in enumerate(visits, start=1)
    ]


LINE = calls(("a", 0), ("b", 5), ("c", 10), ("d", 15))


def fetched(web: FakeWeb, *trips: LiveTrip) -> LiveFeed:
    web.answers[LIVE_URL] = live_feed(trips, timestamp=NOW)
    feed = fetch_live(NOW)[0]
    assert feed is not None
    return feed


def update_of(web: FakeWeb, *stops: LiveStop, start_date: str | None = None) -> TripUpdate:
    return fetched(web, LiveTrip("t1", stops, start_date=start_date)).trips["t1"][0]


def delays(live: list[LiveCall]) -> list[int | None]:
    """Each call's delay in minutes, `None` for a scheduled one."""
    return [None if call.delay is None else call.delay // timedelta(minutes=1) for call in live]


# TRAM-B18: the limit is 3 seconds.
def test_a_slow_feed_is_unavailable(web: FakeWeb) -> None:
    web.answers[LIVE_URL] = Reply(body=live_feed(timestamp=NOW), delay=3.5)

    assert fetch_live(NOW)[0] is None


@pytest.mark.parametrize(
    "answer",
    [
        Reply(error=urllib.error.URLError("down")),
        b"\xff\xff\xff not a feed",
        live_feed(timestamp=None),
        live_feed(timestamp=NOW - timedelta(minutes=6)),
        live_feed(
            [LiveTrip("t1", [LiveStop("a", departure=NOW)], start_date="someday")], timestamp=NOW
        ),
    ],
    ids=["error", "unreadable", "no timestamp", "6 minutes old", "bad start date"],
)
def test_an_unusable_feed_is_unavailable(web: FakeWeb, answer: bytes | Reply) -> None:
    # TRAM-B18
    web.answers[LIVE_URL] = answer

    assert fetch_live(NOW)[0] is None


# TRAM-AC41: a new request does not end the ones before it.
def test_a_slow_first_answer_is_still_used(web: FakeWeb) -> None:
    web.answers[LIVE_URL] = [
        Reply(body=live_feed(timestamp=NOW), delay=2),
        Reply(body=b"late", delay=5),
    ]

    assert fetch_live(NOW)[0] is not None


# TRAM-B33: no more than 3 requests, and no waiting once all have failed.
def test_a_feed_that_cannot_be_reached_is_given_up_early(web: FakeWeb) -> None:
    web.answers[LIVE_URL] = Reply(error=urllib.error.URLError("down"))
    started = time.monotonic()

    assert fetch_live(NOW)[0] is None

    assert web.requests == [LIVE_URL] * 3
    assert time.monotonic() - started < 2


def request_times(web: FakeWeb, monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """The `time.monotonic()` of each request for the live feed, filled in as it is made."""
    times: list[float] = []
    answer = urllib.request.urlopen  # the one `web` has put in place

    def noted(url: str, timeout: float | None = None) -> object:
        if url == LIVE_URL:
            times.append(time.monotonic())
        return answer(url, timeout=timeout)

    monkeypatch.setattr(urllib.request, "urlopen", noted)
    return times


@pytest.mark.parametrize(
    "answer",
    [
        Reply(body=live_feed(timestamp=NOW), delay=0.3),
        live_feed(timestamp=NOW - timedelta(minutes=6)),
    ],
    ids=["after 0.3 s", "6 minutes old, at once"],
)
# TRAM-AC48 (TRAM-B33), AC 1: an old feed is usable, and only then judged too old.
def test_a_usable_feed_in_time_is_requested_once(web: FakeWeb, answer: bytes | Reply) -> None:
    web.answers[LIVE_URL] = answer

    fetch_live(NOW)

    assert web.requests == [LIVE_URL]


# TRAM-AC49 (TRAM-B33), AC 1
def test_requests_that_all_stall_stop_at_3(web: FakeWeb) -> None:
    web.answers[LIVE_URL] = Reply(body=b"late", delay=5)

    assert fetch_live(NOW)[0] is None

    assert web.requests == [LIVE_URL] * 3


@pytest.mark.parametrize(
    ("refused_after", "earliest", "latest"),
    [(0.0, 0.28, 0.39), (0.2, 0.38, 0.48)],
    ids=["refused at once", "refused after 0.2 s"],
)
# TRAM-AC50 (TRAM-B39), AC 1: 0.3 s after the failure, or 0.4 s after the request.
def test_a_failed_request_is_followed_soon(
    web: FakeWeb,
    monkeypatch: pytest.MonkeyPatch,
    refused_after: float,
    earliest: float,
    latest: float,
) -> None:
    refused = Reply(error=urllib.error.URLError("down"), delay=refused_after)
    web.answers[LIVE_URL] = [refused, live_feed(timestamp=NOW)]
    times = request_times(web, monkeypatch)

    assert fetch_live(NOW)[0] is not None

    first, second = times
    assert earliest < second - first < latest


# TRAM-AC51 (TRAM-B39), AC 1: the first request is still unanswered, so no pause.
def test_a_failure_beside_an_unanswered_request_brings_no_pause(
    web: FakeWeb, monkeypatch: pytest.MonkeyPatch
) -> None:
    web.answers[LIVE_URL] = [
        Reply(body=b"late", delay=5),
        Reply(error=urllib.error.URLError("down")),
        live_feed(timestamp=NOW),
    ]
    # 1 s in place of 0.4 s: a pause would send the third 0.3 s after the second, too
    # close to 0.4 s to tell apart on a busy machine. TRAM-AC47 checks the 0.4 s.
    monkeypatch.setattr("homespeaker.trams.web.NEXT_TRY_SECONDS", 1.0)
    times = request_times(web, monkeypatch)

    assert fetch_live(NOW)[0] is not None

    _, second, third = times
    assert 0.65 < third - second < 1.35


@pytest.mark.parametrize("age", [timedelta(minutes=4), timedelta(minutes=-2)])
# TRAM-B18: the other side of the 5 minutes, and a clock ahead of ours.
def test_a_recent_feed_is_used(web: FakeWeb, age: timedelta) -> None:
    web.answers[LIVE_URL] = live_feed([LiveTrip("t1")], timestamp=NOW - age)

    feed = fetch_live(NOW)[0]

    assert feed is not None
    assert list(feed.trips) == ["t1"]


@pytest.mark.parametrize(
    ("relationship", "cancelled"), [("CANCELED", True), ("DELETED", True), (None, False)]
)
# TRAM-B17: the mark that keeps a trip off the departure board.
def test_cancelled_and_deleted_trips_are_marked(
    web: FakeWeb, relationship: str | None, cancelled: bool
) -> None:
    feed = fetched(web, LiveTrip("t1", relationship=relationship))

    assert feed.trips["t1"][0].cancelled is cancelled


@pytest.fixture
def board_web(web: FakeWeb, clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> FakeWeb:
    """The fake web for a `next_departures` call at `NOW`: trips leave `Rondo Mogilskie`."""
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(clean_env / "data"))
    monkeypatch.setattr("homespeaker.trams.board.utc_now", lambda: NOW)
    trips = [("gone", "05"), ("dropped", "10"), ("runs", "15")]  # trip_id, minute past 10:00
    web.answers[TIMETABLE_URL] = timetable_zip(
        stops=[("a", "Rondo Mogilskie"), ("b", "Bronowice")],
        routes=[("4", "4")],
        trips=[(trip_id, "4", "daily", "Bronowice") for trip_id, _ in trips],
        stop_times=[
            (trip_id, time, time, stop_id, sequence)
            for trip_id, minute in trips
            for sequence, stop_id, time in [
                (1, "a", f"10:{minute}:00"),
                (2, "b", "11:00:00"),
            ]
        ],
        calendar=[("daily", "1111111", "20260101", "20271231")],
    )
    return web


@pytest.mark.parametrize(
    ("age", "minutes", "unavailable"),
    [(0, [15], False), (6, [5, 10, 15], True)],
    ids=["fresh", "6 minutes old"],
)
# TRAM-AC22, AC 14: among several trips, with the run's date named.
def test_cancelled_and_deleted_trips_leave_the_others_listed(
    board_web: FakeWeb, age: int, minutes: list[int], unavailable: bool
) -> None:
    board_web.answers[LIVE_URL] = live_feed(
        [
            LiveTrip("gone", start_date="20261222", relationship="CANCELED"),
            LiveTrip("dropped", start_date="20261222", relationship="DELETED"),
        ],
        timestamp=NOW - timedelta(minutes=age),
    )

    board = next_departures("Rondo Mogilskie")

    assert [departure.minutes_from_now for departure in board.departures] == minutes
    assert board.live_data_unavailable is unavailable


def late_by_2_minutes(age: int = 0) -> bytes:
    """A live feed, `age` minutes old, in which the 10:15 tram leaves 2 minutes late."""
    trip = LiveTrip("runs", [LiveStop("a", departure_delay=120)])
    return live_feed([trip], timestamp=NOW - timedelta(minutes=age))


@pytest.mark.parametrize(
    ("answer", "last", "unavailable"),
    [
        (late_by_2_minutes(), (17, True), False),
        (late_by_2_minutes(age=6), (15, False), True),
        (b"\xff\xff\xff not a feed", (15, False), True),
        (Reply(body=late_by_2_minutes(), delay=3.5), (15, False), True),
    ],
    ids=["fresh", "6 minutes old", "unreadable", "slow"],
)
# TRAM-AC23, TRAM-AC24, AC 6, AC 7
def test_departures_follow_the_live_feed_when_it_can_be_used(
    board_web: FakeWeb, answer: bytes | Reply, last: tuple[int, bool], unavailable: bool
) -> None:
    board_web.answers[LIVE_URL] = answer

    board = next_departures("Rondo Mogilskie")

    assert [(d.minutes_from_now, d.live) for d in board.departures] == [
        (5, False),
        (10, False),
        last,
    ]
    assert board.live_data_unavailable is unavailable


@pytest.mark.parametrize(
    "first",
    [
        Reply(body=b"late", delay=5, on_read=True),
        b"",
        Reply(error=http.client.IncompleteRead(b"half"), on_read=True),
    ],
    ids=["stalls", "empty", "cut short"],
)
# TRAM-AC40: ZTP writes the feed over the old one, and a request can meet a half-written file.
def test_a_second_request_replaces_a_broken_first_one(
    board_web: FakeWeb, first: bytes | Reply
) -> None:
    board_web.answers[LIVE_URL] = [
        first,
        late_by_2_minutes(),
    ]

    board = next_departures("Rondo Mogilskie")

    assert not board.live_data_unavailable
    assert (board.departures[-1].minutes_from_now, board.departures[-1].live) == (17, True)
    assert board_web.requests.count(LIVE_URL) == 2


# TRAM-AC47 (TRAM-B33), AC 1
def test_a_stalled_request_is_followed_after_0_4_seconds(
    board_web: FakeWeb, monkeypatch: pytest.MonkeyPatch
) -> None:
    board_web.answers[LIVE_URL] = [Reply(body=b"late", delay=5), late_by_2_minutes()]
    times = request_times(board_web, monkeypatch)

    board = next_departures("Rondo Mogilskie")

    assert not board.live_data_unavailable
    first, second = times
    assert 0.35 < second - first < 0.6


# TRAM-B13: the run the update names.
def test_the_start_date_names_the_run(web: FakeWeb) -> None:
    update = update_of(web, LiveStop("a", departure=at(10, 1)), start_date="20261221")

    assert run_date(update, LINE, DAYS, NOW) == YESTERDAY


@pytest.mark.parametrize(
    ("first_time", "dates", "expected"),
    [
        (at(10, 7), DAYS, TODAY),
        (at(9, 0, TOMORROW), DAYS, TOMORROW),
        (at(10, 0, TOMORROW), [YESTERDAY, TODAY], TODAY),
        (None, DAYS, TODAY),
        (None, [YESTERDAY, TOMORROW], YESTERDAY),
    ],
)
# TRAM-B13: without a start date, the run nearest to the first time, else to the feed's.
def test_the_nearest_active_run_is_taken(
    web: FakeWeb, first_time: datetime | None, dates: list[date], expected: date
) -> None:
    update = update_of(web, LiveStop("a", departure=first_time, departure_delay=60))

    assert run_date(update, LINE, dates, NOW) == expected


@pytest.mark.parametrize("absolute", [True, False], ids=["update's time", "feed's time"])
# TRAM-B13: as near to the end of yesterday's run as to the start of today's.
def test_the_earlier_date_wins_a_tie(web: FakeWeb, absolute: bool) -> None:
    halfway = at(22, 7, YESTERDAY) + timedelta(seconds=30)
    stop = LiveStop("a", departure=halfway) if absolute else LiveStop("a", departure_delay=60)
    update = update_of(web, stop)

    assert run_date(update, LINE, DAYS, NOW if absolute else halfway) == YESTERDAY


# TRAM-B13: by sequence when given, whatever the stop id says.
def test_a_stop_update_matches_by_sequence(web: FakeWeb) -> None:
    update = update_of(web, LiveStop("a", sequence=3, departure_delay=120))

    assert delays(apply_update(LINE, update, TODAY)) == [None, None, 2, 2]


# TRAM-B13: by stop id after the last matched call; a repeated platform by time.
def test_a_stop_update_matches_by_stop_id_in_order(web: FakeWeb) -> None:
    loop = calls(("a", 0), ("b", 5), ("a", 10), ("b", 15))
    in_order = update_of(web, LiveStop("b", departure_delay=60), LiveStop("a", departure_delay=120))
    nearest = update_of(web, LiveStop("b", departure=at(10, 18)))

    assert delays(apply_update(loop, in_order, TODAY)) == [None, 1, 2, 2]
    assert delays(apply_update(loop, nearest, TODAY)) == [None, None, None, 3]


# TRAM-B14
def test_a_delay_is_carried_past_a_skipped_stop(web: FakeWeb) -> None:
    update = update_of(
        web, LiveStop("a", departure_delay=240), LiveStop("b", relationship="SKIPPED")
    )

    live = apply_update(LINE, update, TODAY)

    assert delays(live) == [4, 4, 4, 4]
    assert [call.skipped for call in live] == [False, True, False, False]


# TRAM-B15
def test_no_data_ends_a_delay(web: FakeWeb) -> None:
    update = update_of(
        web,
        LiveStop("a", departure_delay=240),
        LiveStop("c", relationship="NO_DATA"),
    )

    assert delays(apply_update(LINE, update, TODAY)) == [4, 4, None, None]


@pytest.mark.parametrize(
    ("stop", "expected"),
    [
        (LiveStop("a", departure=at(10, 3), departure_delay=600), 3),
        (LiveStop("a", arrival=at(10, 2)), 2),
        (LiveStop("a", arrival_delay=300), 5),
        (LiveStop("a", arrival_delay=300, departure_delay=60), 1),
    ],
)
# TRAM-B13: a time wins over a delay; the arrival serves when there is no departure.
def test_the_event_that_sets_the_delay(web: FakeWeb, stop: LiveStop, expected: int) -> None:
    update = update_of(web, stop)

    assert delays(apply_update(LINE, update, TODAY))[0] == expected
