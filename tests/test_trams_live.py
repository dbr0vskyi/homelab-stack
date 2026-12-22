"""The live feed and its matching to the timetable (`homespeaker.trams.live`)."""

from __future__ import annotations

import urllib.error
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
    feed = fetch_live(NOW)
    assert feed is not None
    return feed


def update_of(web: FakeWeb, *stops: LiveStop, start_date: str | None = None) -> TripUpdate:
    return fetched(web, LiveTrip("t1", stops, start_date=start_date)).trips["t1"][0]


def delays(live: list[LiveCall]) -> list[int | None]:
    """Each call's delay in minutes, `None` for a scheduled one."""
    return [None if call.delay is None else call.delay // timedelta(minutes=1) for call in live]


# TRAM-AC23, AC 7: the limit is 3 seconds.
def test_a_slow_feed_is_unavailable(web: FakeWeb) -> None:
    web.answers[LIVE_URL] = Reply(body=live_feed(timestamp=NOW), delay=3.5)

    assert fetch_live(NOW) is None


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
    # TRAM-AC24, AC 7, AC 14
    web.answers[LIVE_URL] = answer

    assert fetch_live(NOW) is None


# TRAM-B18, AC 14: the other side of the 5 minutes, and a clock ahead of ours.
@pytest.mark.parametrize("age", [timedelta(minutes=4), timedelta(minutes=-2)])
def test_a_recent_feed_is_used(web: FakeWeb, age: timedelta) -> None:
    web.answers[LIVE_URL] = live_feed([LiveTrip("t1")], timestamp=NOW - age)

    feed = fetch_live(NOW)

    assert feed is not None
    assert list(feed.trips) == ["t1"]


# TRAM-B17, AC 14: the mark that keeps a trip off the departure board.
@pytest.mark.parametrize(
    ("relationship", "cancelled"), [("CANCELED", True), ("DELETED", True), (None, False)]
)
def test_cancelled_and_deleted_trips_are_marked(
    web: FakeWeb, relationship: str | None, cancelled: bool
) -> None:
    feed = fetched(web, LiveTrip("t1", relationship=relationship))

    assert feed.trips["t1"][0].cancelled is cancelled


# TRAM-AC22, AC 14: among several trips, with the run's date named.
def test_cancelled_and_deleted_trips_leave_the_others_listed(
    web: FakeWeb, clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(clean_env / "data"))
    monkeypatch.setattr("homespeaker.trams.board.utc_now", lambda: NOW)
    trips = [("gone", "5"), ("dropped", "10"), ("runs", "15")]  # trip_id, minute past 10:00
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
    web.answers[LIVE_URL] = live_feed(
        [
            LiveTrip("gone", start_date="20261222", relationship="CANCELED"),
            LiveTrip("dropped", start_date="20261222", relationship="DELETED"),
        ],
        timestamp=NOW,
    )

    board = next_departures("Rondo Mogilskie")

    assert [departure.minutes_from_now for departure in board.departures] == [15]


# AC 6: the run the update names.
def test_the_start_date_names_the_run(web: FakeWeb) -> None:
    update = update_of(web, LiveStop("a", departure=at(10, 1)), start_date="20261221")

    assert run_date(update, LINE, DAYS, NOW) == YESTERDAY


# AC 6: without a start date, the run nearest to the first time, else to the feed's.
@pytest.mark.parametrize(
    ("first_time", "dates", "expected"),
    [
        (at(10, 7), DAYS, TODAY),
        (at(9, 0, TOMORROW), DAYS, TOMORROW),
        (at(10, 0, TOMORROW), [YESTERDAY, TODAY], TODAY),
        (None, DAYS, TODAY),
        (None, [YESTERDAY, TOMORROW], YESTERDAY),
        (None, [], None),
    ],
)
def test_the_nearest_active_run_is_taken(
    web: FakeWeb, first_time: datetime | None, dates: list[date], expected: date | None
) -> None:
    update = update_of(web, LiveStop("a", departure=first_time, departure_delay=60))

    assert run_date(update, LINE, dates, NOW) == expected


# AC 6: as near to the end of yesterday's run as to the start of today's.
@pytest.mark.parametrize("absolute", [True, False], ids=["update's time", "feed's time"])
def test_the_earlier_date_wins_a_tie(web: FakeWeb, absolute: bool) -> None:
    halfway = at(22, 7, YESTERDAY) + timedelta(seconds=30)
    stop = LiveStop("a", departure=halfway) if absolute else LiveStop("a", departure_delay=60)
    update = update_of(web, stop)

    assert run_date(update, LINE, DAYS, NOW if absolute else halfway) == YESTERDAY


# AC 6: by sequence when given, whatever the stop id says.
def test_a_stop_update_matches_by_sequence(web: FakeWeb) -> None:
    update = update_of(web, LiveStop("a", sequence=3, departure_delay=120))

    assert delays(apply_update(LINE, update, TODAY)) == [None, None, 2, 2]


# AC 6: by stop id after the last matched call; a repeated platform by time.
def test_a_stop_update_matches_by_stop_id_in_order(web: FakeWeb) -> None:
    loop = calls(("a", 0), ("b", 5), ("a", 10), ("b", 15))
    in_order = update_of(web, LiveStop("b", departure_delay=60), LiveStop("a", departure_delay=120))
    nearest = update_of(web, LiveStop("b", departure=at(10, 18)))

    assert delays(apply_update(loop, in_order, TODAY)) == [None, 1, 2, 2]
    assert delays(apply_update(loop, nearest, TODAY)) == [None, None, None, 3]


# AC 6
def test_a_delay_is_carried_past_a_skipped_stop(web: FakeWeb) -> None:
    update = update_of(
        web, LiveStop("a", departure_delay=240), LiveStop("b", relationship="SKIPPED")
    )

    live = apply_update(LINE, update, TODAY)

    assert delays(live) == [4, 4, 4, 4]
    assert [call.skipped for call in live] == [False, True, False, False]


# AC 6
def test_no_data_ends_a_delay(web: FakeWeb) -> None:
    update = update_of(
        web,
        LiveStop("a", departure_delay=240),
        LiveStop("c", relationship="NO_DATA"),
    )

    assert delays(apply_update(LINE, update, TODAY)) == [4, 4, None, None]


# AC 6: a time wins over a delay; the arrival serves when there is no departure.
@pytest.mark.parametrize(
    ("stop", "expected"),
    [
        (LiveStop("a", departure=at(10, 3), departure_delay=600), 3),
        (LiveStop("a", arrival=at(10, 2)), 2),
        (LiveStop("a", arrival_delay=300), 5),
        (LiveStop("a", arrival_delay=300, departure_delay=60), 1),
    ],
)
def test_the_event_that_sets_the_delay(web: FakeWeb, stop: LiveStop, expected: int) -> None:
    update = update_of(web, stop)

    assert delays(apply_update(LINE, update, TODAY))[0] == expected
