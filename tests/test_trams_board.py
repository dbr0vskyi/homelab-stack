"""The departure board and its Python function (`homespeaker.trams.next_departures`)."""

from __future__ import annotations

import urllib.error
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from homespeaker.settings import Settings
from homespeaker.trams import (
    Departure,
    DepartureBoard,
    LineAbsent,
    LineNeverStops,
    TimetableUnavailableError,
    UnknownStopError,
    next_departures,
)
from homespeaker.trams.board import busiest_stops
from homespeaker.trams.live import LIVE_URL
from homespeaker.trams.timetable import TIMETABLE_URL, WARSAW, Timetable, load
from tests.fake_feeds import (
    Calendar,
    CalendarDate,
    FakeWeb,
    LiveStop,
    LiveTrip,
    Reply,
    live_feed,
    timetable_zip,
)

TODAY = date(2026, 12, 22)  # a Tuesday
NOW = datetime(2026, 12, 22, 10, 0, tzinfo=WARSAW)

STOPS = [
    ("a1", "Rondo Mogilskie"),
    ("a2", "Rondo Mogilskie"),
    ("b", "Bronowice"),
    ("c", "Wawel"),
    ("d", "Bronowice Małe"),
]
CALENDAR = [
    ("daily", "1111111", "20260101", "20271231"),
    ("weekend", "0000011", "20260101", "20271231"),
]


@dataclass(frozen=True)
class Run:
    """A trip of the fake timetable: the stops it calls at, with their times."""

    trip_id: str
    calls: Sequence[tuple[str, str]]  # stop_id, "H:MM:SS"
    line: str = "4"
    headsign: str = "Wawel"
    service: str = "daily"


def to_wawel(trip_id: str, time: str, line: str = "4", service: str = "daily") -> Run:
    """A trip that leaves platform `a1` at `time` and ends elsewhere."""
    return Run(trip_id, [("a1", time), ("c", "30:00:00")], line=line, service=service)


class World:
    """The fake feeds and clock that a test of the board sets up."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.monkeypatch = monkeypatch
        self.web = FakeWeb(monkeypatch)
        self.now = NOW
        monkeypatch.setattr("homespeaker.trams.board.utc_now", lambda: self.now)

    def timetable(
        self,
        *runs: Run,
        calendar: Sequence[Calendar] = CALENDAR,
        calendar_dates: Sequence[CalendarDate] = (),
    ) -> None:
        lines = sorted({run.line for run in runs})
        self.web.answers[TIMETABLE_URL] = timetable_zip(
            stops=STOPS,
            routes=[(line, line) for line in lines],
            trips=[(run.trip_id, run.line, run.service, run.headsign) for run in runs],
            stop_times=[
                (run.trip_id, time, time, stop_id, sequence)
                for run in runs
                for sequence, (stop_id, time) in enumerate(run.calls, start=1)
            ],
            calendar=calendar,
            calendar_dates=calendar_dates,
        )

    def live(self, *trips: LiveTrip, age: timedelta = timedelta()) -> None:
        self.web.answers[LIVE_URL] = live_feed(trips, timestamp=self.now - age)


@pytest.fixture
def world(monkeypatch: pytest.MonkeyPatch, clean_env: Path) -> World:
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(clean_env / "data"))
    world = World(monkeypatch)
    world.live()
    return world


def at(hour: int, minute: int, day: date = TODAY) -> datetime:
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=WARSAW)


def clock(board: DepartureBoard) -> list[str]:
    return [departure.departure_time.strftime("%H:%M") for departure in board.departures]


# TRAM-AC1
def test_every_platform_of_the_name_is_listed(world: World) -> None:
    world.timetable(
        to_wawel("t1", "10:05:00"),
        Run("t2", [("a2", "10:07:00"), ("b", "10:20:00")], line="10"),
    )

    board = next_departures("rondo mogilskie")

    assert [departure.line for departure in board.departures] == ["4", "10"]


# TRAM-AC7: both edges of the 60 minutes are inside.
def test_only_the_next_60_minutes_are_listed(world: World) -> None:
    times = ["09:59:00", "10:00:00", "10:59:00", "11:00:00", "11:01:00"]
    world.timetable(*(to_wawel(f"t{n}", time) for n, time in enumerate(times)))

    board = next_departures("Rondo Mogilskie")

    assert [departure.minutes_from_now for departure in board.departures] == [0, 59, 60]


# TRAM-AC8
def test_the_next_dates_service_is_listed_before_midnight(world: World) -> None:
    world.now = at(23, 40)
    world.live()
    world.timetable(to_wawel("t1", "0:10:00"))

    board = next_departures("Rondo Mogilskie")

    assert [departure.departure_time for departure in board.departures] == [
        at(0, 10, date(2026, 12, 23))
    ]


# TRAM-AC9: by time, then line, then headsign.
def test_the_soonest_departure_comes_first(world: World) -> None:
    calls = [("a1", "10:12:00"), ("c", "10:30:00")]
    world.timetable(
        Run("t1", calls, line="4", headsign="Wawel"),
        Run("t2", calls, line="4", headsign="Bronowice"),
        Run("t3", calls, line="14"),
        to_wawel("t4", "10:03:00", line="50"),
    )

    board = next_departures("Rondo Mogilskie")

    assert [(departure.line, departure.headsign) for departure in board.departures] == [
        ("50", "Wawel"),
        ("14", "Wawel"),
        ("4", "Bronowice"),
        ("4", "Wawel"),
    ]


@pytest.mark.parametrize(
    ("asked", "expected"),
    [(None, ["04", "4", "N1"]), (" 4 ", ["4"]), ("04", ["04"]), ("n1", ["N1"]), ("99", [])],
)
# TRAM-B7, TRAM-AC56, AC 7: a line is compared without case and outer spaces; zeros count.
def test_a_line_can_be_picked(world: World, asked: str | None, expected: list[str]) -> None:
    world.timetable(
        to_wawel("t1", "10:01:00", line="04"),
        to_wawel("t2", "10:02:00", line="4"),
        to_wawel("t3", "10:03:00", line="N1"),
    )

    board = next_departures("Rondo Mogilskie", asked)

    assert [departure.line for departure in board.departures] == expected


@pytest.mark.parametrize(
    "line",
    ["2", "3", "5", "8", " n1 "],
    ids=["weekends", "one added date", "later", "ends there", "later, other case"],
)
# TRAM-AC56, TRAM-AC57, AC 2, AC 7
def test_a_line_with_no_departure_may_still_stop_there(world: World, line: str) -> None:
    world.timetable(
        to_wawel("t1", "10:05:00", line="2", service="weekend"),
        to_wawel("t2", "10:05:00", line="3", service="added"),
        to_wawel("t3", "12:00:00", line="5"),
        Run("t4", [("b", "10:02:00"), ("a1", "10:05:00")], line="8"),
        to_wawel("t5", "12:00:00", line="N1"),
        calendar_dates=[("added", "20270105", 1)],
    )

    board = next_departures("Rondo Mogilskie", line)

    assert board.departures == ()
    assert board.line_never_stops is None


@pytest.mark.parametrize(
    "line",
    ["9", "99", "05", "7", "6"],
    ids=["other stops only", "no trip", "leading zero", "no date", "only date removed"],
)
# TRAM-AC56, TRAM-AC57, TRAM-AC58, AC 2, AC 7
def test_a_line_that_never_stops_there_brings_the_other_lines(world: World, line: str) -> None:
    world.timetable(
        to_wawel("t1", "10:05:00"),
        Run("t2", [("a2", "10:07:00"), ("b", "10:20:00")], line="10"),
        Run("t3", [("b", "10:05:00"), ("d", "10:20:00")], line="9"),
        to_wawel("t4", "12:00:00", line="5"),
        to_wawel("t5", "10:05:00", line="7", service="never"),
        to_wawel("t6", "10:05:00", line="6", service="once"),
        calendar=[*CALENDAR, ("once", "0100000", "20261222", "20261222")],
        calendar_dates=[("once", "20261222", 2)],
    )
    world.live(LiveTrip("t1", [LiveStop("a1", departure_delay=60)]))

    board = next_departures("rondo mogilskie", line)
    without_a_line = next_departures("Rondo Mogilskie")

    assert [(d.line, d.live) for d in without_a_line.departures] == [("4", True), ("10", False)]
    assert board.departures == ()
    assert board.line_never_stops == LineNeverStops("Rondo Mogilskie", without_a_line.departures)


# TRAM-AC57, TRAM-AC58, AC 7
def test_a_line_can_never_stop_where_no_tram_leaves_soon(world: World) -> None:
    world.timetable(to_wawel("t1", "12:00:00"))

    board = next_departures("Rondo Mogilskie", "9")

    assert board.line_never_stops == LineNeverStops("Rondo Mogilskie", ())


# TRAM-AC57, AC 7
def test_no_line_and_a_line_with_a_departure_are_not_said_to_never_stop(world: World) -> None:
    world.timetable(to_wawel("t1", "10:05:00"))

    assert next_departures("Rondo Mogilskie").line_never_stops is None
    board = next_departures("Rondo Mogilskie", "4")
    assert clock(board) == ["10:05"]
    assert board.line_never_stops is None


@pytest.mark.parametrize(
    ("line", "absent"),
    [
        ("99", True),
        ("7", True),
        ("6", True),
        ("9", False),
        (" l5 ", False),
        ("8", False),
        ("4", False),
        (None, False),
    ],
    ids=[
        "no trip",
        "no date",
        "only date removed",
        "other stops only",
        "other stops only, other spelling",
        "one added date elsewhere",
        "stops there",
        "no line",
    ],
)
# ABSENT-AC1, AC 1
def test_a_line_that_runs_nowhere_is_absent(world: World, line: str | None, absent: bool) -> None:
    world.timetable(
        to_wawel("t1", "10:05:00"),
        Run("t2", [("b", "10:05:00"), ("d", "10:20:00")], line="9"),
        Run("t3", [("b", "10:05:00"), ("d", "10:20:00")], line="8", service="added"),
        to_wawel("t4", "10:05:00", line="7", service="never"),
        to_wawel("t5", "10:05:00", line="6", service="once"),
        Run("t6", [("b", "10:05:00"), ("d", "10:20:00")], line="L5"),
        calendar=[*CALENDAR, ("once", "0100000", "20261222", "20261222")],
        calendar_dates=[("once", "20261222", 2), ("added", "20270105", 1)],
    )

    board = next_departures("Rondo Mogilskie", line)

    expected = LineAbsent(date(2026, 1, 1), date(2027, 12, 31)) if absent else None
    assert board.line_absent == expected


# ABSENT-AC2, AC 1: a removed date counts for neither end.
def test_an_absent_line_comes_with_the_dates_covered(world: World) -> None:
    world.timetable(
        to_wawel("t1", "10:05:00"),
        calendar=[
            ("daily", "1111111", "20260301", "20270630"),
            ("weekend", "0000011", "20260405", "20270101"),
        ],
        calendar_dates=[
            ("daily", "20250101", 2),
            ("extra", "20270815", 1),
            ("daily", "20280101", 2),
        ],
    )
    expected = LineAbsent(date(2026, 3, 1), date(2027, 8, 15))

    assert next_departures("Rondo Mogilskie", "99").line_absent == expected

    # The next day's download fails: the earlier copy answers, with its dates.
    world.now = NOW + timedelta(days=1)
    world.live()
    world.web.answers[TIMETABLE_URL] = Reply(error=urllib.error.URLError("down"))

    board = next_departures("Rondo Mogilskie", "99")

    assert board.timetable_may_be_out_of_date
    assert board.line_absent == expected


# ABSENT-AC1, AC 1: only a line that never stops there is looked for in the whole timetable.
def test_the_whole_timetable_is_not_asked_about_a_line_that_stops_there(world: World) -> None:
    def fail(timetable: Timetable) -> list[tuple[str, str]]:
        raise AssertionError("every line of the timetable was asked for")

    world.monkeypatch.setattr(Timetable, "all_lines", fail)
    world.timetable(to_wawel("t1", "10:05:00"), to_wawel("t2", "12:00:00", line="5"))

    assert clock(next_departures("Rondo Mogilskie")) == ["10:05"]

    leaves_soon = next_departures("Rondo Mogilskie", "4")
    assert clock(leaves_soon) == ["10:05"]
    assert leaves_soon.line_absent is None

    leaves_later = next_departures("Rondo Mogilskie", "5")
    assert leaves_later.departures == ()
    assert leaves_later.line_absent is None


# ABSENT-AC2, AC 1: a calendar of removed dates only has no first or last date to give.
def test_a_calendar_of_removed_dates_only_still_answers(world: World) -> None:
    world.timetable(
        to_wawel("t1", "10:05:00"), calendar=[], calendar_dates=[("daily", "20261222", 2)]
    )

    board = next_departures("Rondo Mogilskie", "4")

    assert board.departures == ()
    assert board.line_absent is None


# TRAM-AC11, AC 5
def test_only_services_active_on_the_date_are_listed(world: World) -> None:
    world.timetable(
        to_wawel("t1", "10:01:00", line="1"),
        to_wawel("t2", "10:02:00", line="2", service="weekend"),
        to_wawel("t3", "10:03:00", line="3", service="added"),
        to_wawel("t4", "10:04:00", line="4", service="removed"),
        # Past 24:00: yesterday's run of this trip leaves today at 10:05.
        Run("t5", [("a1", "34:05:00"), ("c", "35:00:00")], line="5"),
        calendar_dates=[("added", "20261222", 1), ("removed", "20261222", 2)],
    )

    board = next_departures("Rondo Mogilskie")

    assert [departure.line for departure in board.departures] == ["1", "3", "5"]
    assert clock(board) == ["10:01", "10:03", "10:05"]


# TRAM-B8: with no service on any of the dates the board is empty.
def test_a_day_without_service_is_an_empty_board(world: World) -> None:
    world.timetable(to_wawel("t1", "10:01:00", service="added"))

    assert next_departures("Rondo Mogilskie") == DepartureBoard(
        departures=(),
        live_data_unavailable=False,
        timetable_may_be_out_of_date=False,
        stop_name="Rondo Mogilskie",
    )


# TRAM-AC12
def test_a_time_past_24_belongs_to_the_service_date_before(world: World) -> None:
    world.now = at(0, 50)
    world.live()
    world.timetable(to_wawel("t1", "25:10:00"))

    board = next_departures("Rondo Mogilskie")

    assert [departure.departure_time for departure in board.departures] == [at(1, 10)]
    assert board.departures[0].minutes_from_now == 20


@pytest.mark.parametrize("day", [date(2026, 10, 25), date(2027, 3, 28)])
# TRAM-AC13
def test_05_00_is_05_00_when_the_clocks_change(world: World, day: date) -> None:
    world.now = at(4, 30, day)
    world.live()
    world.timetable(to_wawel("t1", "5:00:00"))

    board = next_departures("Rondo Mogilskie")

    assert clock(board) == ["05:00"]
    assert board.departures[0].minutes_from_now == 30


# TRAM-AC14
def test_times_are_warsaw_times_in_another_zone(world: World) -> None:
    world.monkeypatch.setenv("SPEAKER_TIMEZONE", "Asia/Tokyo")
    world.timetable(to_wawel("t1", "10:10:00"))

    board = next_departures("Rondo Mogilskie")

    assert clock(board) == ["10:10"]
    assert board.departures[0].departure_time.utcoffset() == timedelta(hours=1)


@pytest.mark.parametrize(
    ("skipped", "expected"), [(None, ["10:04"]), ("a2", ["10:02"]), ("a1", ["10:04"])]
)
def test_a_trip_is_listed_once(world: World, skipped: str | None, expected: list[str]) -> None:
    # TRAM-AC15, AC 12: the last platform, or the one before when that is skipped.
    world.timetable(Run("t1", [("a1", "10:02:00"), ("a2", "10:04:00"), ("c", "10:20:00")]))
    if skipped:
        world.live(LiveTrip("t1", [LiveStop(skipped, relationship="SKIPPED")]))

    assert clock(next_departures("Rondo Mogilskie")) == expected


@pytest.mark.parametrize(
    "calls",
    [
        [("b", "10:02:00"), ("a1", "10:04:00")],
        [("b", "10:02:00"), ("a1", "10:04:00"), ("a2", "10:06:00")],
        [("a1", "10:02:00"), ("b", "10:04:00"), ("a2", "10:06:00")],
    ],
    ids=["ends", "two platforms at the end", "loop"],
)
def test_a_trip_that_ends_at_the_stop_is_not_listed(
    world: World, calls: list[tuple[str, str]]
) -> None:
    # TRAM-AC16, AC 13
    world.timetable(Run("t1", calls))

    assert next_departures("Rondo Mogilskie").departures == ()


# TRAM-AC17
def test_a_trip_only_in_the_live_feed_is_not_listed(world: World) -> None:
    world.timetable(to_wawel("t1", "10:10:00"))
    world.live(LiveTrip("extra", [LiveStop("a1", departure=at(10, 5))]))

    assert clock(next_departures("Rondo Mogilskie")) == ["10:10"]


@pytest.mark.parametrize(
    ("timetabled", "updated", "expected"),
    [
        ("09:58:00", at(10, 3), [(3, True)]),
        ("10:55:00", at(11, 5), []),
        ("11:05:00", at(10, 55), [(55, True)]),
    ],
)
def test_a_live_update_sets_the_time(
    world: World, timetabled: str, updated: datetime, expected: list[tuple[int, bool]]
) -> None:
    # TRAM-AC18, AC 6: the window is counted to the updated time.
    world.timetable(to_wawel("t1", timetabled))
    world.live(LiveTrip("t1", [LiveStop("a1", departure=updated)]))

    board = next_departures("Rondo Mogilskie")

    assert [(d.minutes_from_now, d.live) for d in board.departures] == expected


@pytest.mark.parametrize(
    ("stops", "expected"),
    [
        ([LiveStop("b", departure_delay=240)], [("10:14", True)]),
        (
            [LiveStop("b", departure_delay=240), LiveStop("d", relationship="SKIPPED")],
            [("10:14", True)],
        ),
        (
            [LiveStop("b", departure_delay=240), LiveStop("d", relationship="NO_DATA")],
            [("10:10", False)],
        ),
        ([LiveStop("c", departure_delay=240)], [("10:10", False)]),
        ([LiveStop("a1", relationship="SKIPPED")], []),
    ],
    ids=["earlier delay", "past skipped", "after no data", "later delay", "skipped"],
)
# TRAM-AC19, TRAM-AC20, TRAM-AC21, AC 6
def test_live_data_of_other_stops(
    world: World, stops: list[LiveStop], expected: list[tuple[str, bool]]
) -> None:
    calls = [("b", "10:00:00"), ("d", "10:05:00"), ("a1", "10:10:00"), ("c", "10:20:00")]
    world.timetable(Run("t1", calls))
    world.live(LiveTrip("t1", stops))

    board = next_departures("Rondo Mogilskie")

    assert [(d.departure_time.strftime("%H:%M"), d.live) for d in board.departures] == expected


# TRAM-B13, AC 6: an update moves only the run of its date.
def test_an_update_applies_to_one_run(world: World) -> None:
    world.now = at(23, 40)
    world.timetable(to_wawel("t1", "23:50:00"), to_wawel("t2", "0:10:00"))
    world.live(LiveTrip("t2", [LiveStop("a1", departure_delay=60)], start_date="20261223"))

    board = next_departures("Rondo Mogilskie")

    assert [(d.minutes_from_now, d.live) for d in board.departures] == [(10, False), (31, True)]


@pytest.mark.parametrize(
    ("relationship", "age", "expected", "unavailable"),
    [
        ("CANCELED", 0, [], False),
        ("DELETED", 0, [], False),
        ("CANCELED", 6, ["10:05"], True),
    ],
)
def test_cancelled_trips(
    world: World, relationship: str, age: int, expected: list[str], unavailable: bool
) -> None:
    # TRAM-AC22, AC 14: a stale feed cancels nothing.
    world.timetable(to_wawel("t1", "10:05:00"))
    world.live(LiveTrip("t1", relationship=relationship), age=timedelta(minutes=age))

    board = next_departures("Rondo Mogilskie")

    assert clock(board) == expected
    assert board.live_data_unavailable is unavailable


# A trip update that would make the departure of `t1` live, were its feed used.
LATE = [LiveTrip("t1", [LiveStop("a1", departure_delay=60)])]


@pytest.mark.parametrize(
    "answer",
    [
        Reply(body=live_feed(LATE, timestamp=NOW), delay=3.5),
        Reply(body=b"\xff\xff\xff not a feed"),
        Reply(body=live_feed(LATE, timestamp=NOW - timedelta(minutes=6))),
    ],
    ids=["slow", "unreadable", "6 minutes old"],
)
def test_without_live_data_departures_are_scheduled(world: World, answer: Reply) -> None:
    # TRAM-AC23, TRAM-AC24, AC 7
    world.timetable(to_wawel("t1", "10:05:00"))
    world.web.answers[LIVE_URL] = answer

    board = next_departures("Rondo Mogilskie")

    assert board.live_data_unavailable
    assert [(d.minutes_from_now, d.live) for d in board.departures] == [(5, False)]


# TRAM-AC30: each notice off with both feeds fine, then on as each feed fails.
def test_the_result_says_when_the_timetable_may_be_out_of_date(world: World) -> None:
    world.timetable(to_wawel("t1", "10:05:00"))
    first = next_departures("Rondo Mogilskie")
    assert not first.timetable_may_be_out_of_date
    assert not first.live_data_unavailable
    world.now = NOW + timedelta(days=1)
    world.live()
    world.web.answers[TIMETABLE_URL] = Reply(error=urllib.error.URLError("down"))

    board = next_departures("Rondo Mogilskie")

    assert board.timetable_may_be_out_of_date
    assert not board.live_data_unavailable
    assert clock(board) == ["10:05"]

    world.web.answers[LIVE_URL] = Reply(error=urllib.error.URLError("down"))
    assert next_departures("Rondo Mogilskie").live_data_unavailable


# TRAM-AC29, AC 9: every field, with the minutes rounded down.
def test_a_record_holds_the_departure(world: World) -> None:
    world.now = NOW + timedelta(seconds=30)
    world.live()
    world.timetable(to_wawel("t1", "10:05:00"))

    board = next_departures("rondo mogilskie")

    assert board.departures == (
        Departure(
            line="4",
            headsign="Wawel",
            stop_name="Rondo Mogilskie",
            departure_time=at(10, 5),
            minutes_from_now=4,
            live=False,
        ),
    )


# TRAM-AC34
def test_a_second_query_of_the_day_uses_the_cached_timetable(world: World) -> None:
    world.timetable(to_wawel("t1", "23:58:00"))
    world.now = at(0, 5)
    world.live()
    next_departures("Rondo Mogilskie")
    world.now = at(23, 55)
    world.live()

    board = next_departures("Rondo Mogilskie")

    assert clock(board) == ["23:58"]
    assert world.web.requests.count(TIMETABLE_URL) == 1


# TRAM-B5, TRAM-B18: the board is as of the end of the download, not its start.
def test_time_spent_downloading_the_timetable_has_passed(world: World) -> None:
    times = ["10:00:10", "10:05:00", "11:00:20"]
    world.timetable(*(to_wawel(f"t{n}", time) for n, time in enumerate(times)))
    # 4:45 old when the query starts, and 5:15 old when the download is done.
    world.live(age=timedelta(minutes=4, seconds=45))
    serve = urllib.request.urlopen  # the fake web

    def slow_download(url: str, timeout: float | None = None) -> object:
        if url == TIMETABLE_URL:
            world.now += timedelta(seconds=30)
        return serve(url, timeout=timeout)

    world.monkeypatch.setattr(urllib.request, "urlopen", slow_download)

    board = next_departures("Rondo Mogilskie")

    assert clock(board) == ["10:05", "11:00"]
    assert [departure.minutes_from_now for departure in board.departures] == [4, 59]
    assert board.live_data_unavailable


def towards(
    trip_id: str, headsign: str, time: str = "12:00:00", line: str = "4", service: str = "daily"
) -> Run:
    """A trip to `headsign` that leaves platform `a1` at `time`."""
    return Run(trip_id, [("a1", time), ("c", "30:00:00")], line, headsign, service)


# TRAM-AC59, AC 1, AC 2, AC 3, AC 5: directions come with no departure, and only then.
def test_directions_are_given_only_when_no_departure_is(world: World) -> None:
    # Line 4 leaves in 5 minutes, line 10 much later, line 9 never stops here.
    world.timetable(
        towards("t1", "Wawel", "10:05:00"),
        towards("t2", "Bronowice", line="10"),
        Run("t3", [("b", "10:05:00"), ("d", "10:20:00")], line="9"),
    )

    assert next_departures("Rondo Mogilskie", "10").directions
    for line in (None, "4", "9"):
        assert next_departures("Rondo Mogilskie", line).directions == ()

    # An hour later no tram leaves at all.
    world.now = at(10, 30)
    world.live()

    for line in (None, "9"):
        assert next_departures("Rondo Mogilskie", line).directions


# TRAM-AC60, AC 1, AC 2, AC 3: the line asked for limits them, if it stops there.
def test_directions_are_of_the_trips_that_leave_the_stop(world: World) -> None:
    runs = [
        towards("t1", "Alfa", line="4"),
        towards("t2", "Beta", line="10"),
        Run("t3", [("b", "11:50:00"), ("a1", "12:00:00")], line="4", headsign="Koniec"),
        Run("t4", [("b", "12:00:00"), ("d", "12:20:00")], line="9", headsign="Gamma"),
    ]
    world.timetable(*runs)

    assert next_departures("Rondo Mogilskie").directions == ("Alfa", "Beta")
    assert next_departures("Rondo Mogilskie", "9").directions == ("Alfa", "Beta")
    assert next_departures("Rondo Mogilskie", " 4 ").directions == ("Alfa",)

    world.timetable(*runs, towards("t5", "Beta", "10:05:00", line="10"))
    world.now = NOW + timedelta(days=1)  # the new timetable is downloaded
    world.live()

    assert next_departures("Rondo Mogilskie", "4").directions == ("Alfa",)


# TRAM-AC61, AC 1: directions are the timetable's, whatever the live feed holds.
def test_the_live_feed_changes_no_direction(world: World) -> None:
    world.timetable(towards("t1", "Alfa"), towards("t2", "Beta"))
    world.live(
        LiveTrip("t1", relationship="CANCELED"),
        LiveTrip("t2", [LiveStop("a1", relationship="SKIPPED")]),
    )

    assert next_departures("Rondo Mogilskie").directions == ("Alfa", "Beta")


# The services of TRAM-AC62, each running on one date.
ONE_DATE = [
    ("yesterday", "20261221", 1),
    ("today", "20261222", 1),
    ("tomorrow", "20261223", 1),
    ("later", "20270105", 1),
]
OTHER_DATES = [
    towards("t1", "Wczoraj", service="yesterday"),
    towards("t2", "Potem", service="later"),
]


@pytest.mark.parametrize(
    ("runs", "line", "expected"),
    [
        (
            [*OTHER_DATES, towards("t3", "Jutro", service="tomorrow")],
            None,
            ("Jutro",),
        ),
        (OTHER_DATES, None, ("Potem", "Wczoraj")),
        (
            [towards("t3", "Dzisiaj"), towards("t4", "Weekend", line="8", service="weekend")],
            "8",
            ("Weekend",),
        ),
        ([*OTHER_DATES, towards("t3", "", service="today")], None, ()),
    ],
    ids=["tomorrow", "only other dates", "weekend line", "today with no headsign"],
)
# TRAM-AC62, AC 1, AC 4: today's and tomorrow's trips come before those of other dates.
def test_directions_are_of_today_and_tomorrow_first(
    world: World, runs: list[Run], line: str | None, expected: tuple[str, ...]
) -> None:
    world.timetable(*runs, calendar_dates=ONE_DATE)

    assert next_departures("Rondo Mogilskie", line).directions == expected


# TRAM-AC63, AC 4
def test_no_trip_to_tell_of_gives_no_direction(world: World) -> None:
    world.timetable(
        Run("t1", [("b", "11:50:00"), ("a1", "12:00:00")], line="8"),
        towards("t2", "Alfa"),
        Run("t3", [("b", "12:00:00"), ("d", "12:20:00")], service="daily", line="9"),
    )
    assert next_departures("Rondo Mogilskie", "8").directions == ()

    world.timetable(towards("t1", "Alfa", service="never"))
    world.now = NOW + timedelta(days=1)  # the new timetable is downloaded
    world.live()

    assert next_departures("Rondo Mogilskie").directions == ()


# TRAM-AC64, AC 1
def test_each_direction_comes_once_the_one_of_the_most_trips_first(world: World) -> None:
    world.timetable(
        towards("t1", "Mistrzejowice"),
        towards("t2", "Łagiewniki"),
        towards("t3", "Nowa Huta"),
        towards("t4", "NOWA HUTA"),
        towards("t5", "Bronowice"),
        towards("t6", "Kurdwanów", service="tomorrow"),
        towards("t7", "Kurdwanów", "13:00:00", service="tomorrow"),
        towards("t8", ""),
        towards("t9", "   "),
        calendar_dates=[("tomorrow", "20261223", 1)],
    )

    assert next_departures("Rondo Mogilskie").directions == (
        "Kurdwanów",
        "Bronowice",
        "Łagiewniki",
        "Mistrzejowice",
        "NOWA HUTA",
        "Nowa Huta",
    )


# TRAM-AC31
def test_an_unknown_stop_raises_with_names(world: World) -> None:
    world.timetable(to_wawel("t1", "10:05:00"))

    with pytest.raises(UnknownStopError) as raised:
        next_departures("bronow")

    assert raised.value.stop_names == ("Bronowice", "Bronowice Małe")
    assert LIVE_URL not in world.web.requests


# TRAM-AC67, AC 11: with departures and without, the name is the timetable's.
@pytest.mark.parametrize(
    ("asked", "line", "name", "departs"),
    [
        ("rondo mogilskie", None, "Rondo Mogilskie", True),
        ("mogil", None, "Rondo Mogilskie", True),
        ("bronowice male", None, "Bronowice Małe", False),
        ("mogil", "9", "Rondo Mogilskie", False),
    ],
    ids=["whole name", "a part", "no departure", "a line that never stops there"],
)
def test_the_board_names_its_stop(
    world: World, asked: str, line: str | None, name: str, departs: bool
) -> None:
    world.timetable(to_wawel("t1", "10:05:00"))

    board = next_departures(asked, line)

    assert board.stop_name == name
    assert bool(board.departures) is departs


# TRAM-AC66, AC 2
def test_the_busiest_stops_have_the_most_calls_first(world: World) -> None:
    # Each trip is the platforms it calls at. No platform of Olszyna has as many
    # calls as Wierzbowa, and only the three spellings together have more.
    trips = [
        ("daily", ["o1", "w", "laka"]),
        ("daily", ["o1", "w", "lipa"]),
        ("weekend", ["w", "lipa", "o2"]),  # ends at Olszyna
        ("weekend", ["o3", "laka"]),
    ]
    world.web.answers[TIMETABLE_URL] = timetable_zip(
        stops=[
            ("o1", "Olszyna"),
            ("o2", "olszyna"),
            ("o3", "Ólszyna"),
            ("w", "Wierzbowa"),
            ("lipa", "Lipa"),
            ("laka", "Łąka"),
            ("none", "Brzezina"),
        ],
        routes=[("4", "4")],
        trips=[(str(n), "4", service, "Lipa") for n, (service, _) in enumerate(trips)],
        stop_times=[
            (str(n), "10:00:00", "10:00:00", stop_id, sequence)
            for n, (_, stop_ids) in enumerate(trips)
            for sequence, stop_id in enumerate(stop_ids, start=1)
        ],
        calendar=CALENDAR,
    )
    data_dir = Settings().data_dir
    load(data_dir, TODAY)

    assert busiest_stops(data_dir) == ("Olszyna", "Wierzbowa", "Łąka", "Lipa", "Brzezina")


# TRAM-AC32
def test_no_timetable_raises_its_own_error(world: World) -> None:
    world.web.answers[TIMETABLE_URL] = Reply(error=urllib.error.URLError("down"))

    with pytest.raises(TimetableUnavailableError):
        next_departures("Rondo Mogilskie")

    assert not issubclass(TimetableUnavailableError, UnknownStopError)
