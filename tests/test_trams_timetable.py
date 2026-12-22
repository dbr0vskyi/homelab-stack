"""The cached timetable: download, fallback and queries (`homespeaker.trams.timetable`)."""

from __future__ import annotations

import sqlite3
import urllib.error
from collections.abc import Callable
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from homespeaker.trams.timetable import (
    TIMETABLE_URL,
    WARSAW,
    Timetable,
    TimetableUnavailableError,
    instant,
    load,
)
from tests.fake_feeds import FakeWeb, Reply, timetable_zip

YESTERDAY = date(2026, 12, 21)
TODAY = date(2026, 12, 22)  # a Tuesday

STOPS = [("s1", "Rondo Mogilskie"), ("s2", "Rondo Mogilskie"), ("s3", "Bronowice")]
ROUTES = [("r4", "4")]
TRIPS = [("t1", "r4", "weekdays", "Bronowice"), ("t2", "r4", "weekend", "Bronowice")]
STOP_TIMES = [
    ("t1", "25:10:00", "25:11:00", "s1", 1),
    ("t1", "", "", "s3", 2),
    ("t2", "9:05:00", "9:05:00", "s2", 1),
    ("t2", "9:15:00", "9:15:00", "s3", 2),
]
CALENDAR = [
    ("weekdays", "1111100", "20260101", "20261231"),
    ("weekend", "0000011", "20260101", "20261231"),
]


def archive(stop_name: str = "Bronowice") -> bytes:
    return timetable_zip(
        stops=[("s1", "Rondo Mogilskie"), ("s2", "Rondo Mogilskie"), ("s3", stop_name)],
        routes=ROUTES,
        trips=TRIPS,
        stop_times=STOP_TIMES,
        calendar=CALENDAR,
    )


@pytest.fixture
def web(monkeypatch: pytest.MonkeyPatch) -> FakeWeb:
    fake = FakeWeb(monkeypatch)
    fake.answers[TIMETABLE_URL] = archive()
    return fake


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    return tmp_path / "data" / "homespeaker"


def files(folder: Path) -> list[str]:
    return sorted(path.name for path in folder.iterdir())


def stop_names(timetable: Timetable) -> set[str]:
    return {name for _, name in timetable.stops()}


# TRAM-AC33, AC 8: a missing folder and an empty one.
@pytest.mark.parametrize("exists", [False, True], ids=["missing", "empty"])
def test_first_load_downloads_into_the_folder(web: FakeWeb, folder: Path, exists: bool) -> None:
    if exists:
        folder.mkdir(parents=True)

    timetable = load(folder, TODAY)

    assert web.requests == [TIMETABLE_URL]
    assert files(folder) == ["trams.sqlite3"]
    assert timetable.path == folder / "trams.sqlite3"
    assert not timetable.may_be_out_of_date
    assert "Bronowice" in stop_names(timetable)


# TRAM-AC34, AC 8
def test_second_load_on_the_date_makes_no_request(web: FakeWeb, folder: Path) -> None:
    load(folder, TODAY)

    timetable = load(folder, TODAY)

    assert len(web.requests) == 1
    assert not timetable.may_be_out_of_date


# TRAM-AC33: yesterday's copy is not today's.
def test_copy_of_yesterday_is_requested_again(web: FakeWeb, folder: Path) -> None:
    load(folder, YESTERDAY)
    web.answers[TIMETABLE_URL] = archive("Nowa Huta")

    timetable = load(folder, TODAY)

    assert len(web.requests) == 2
    assert "Nowa Huta" in stop_names(timetable)
    assert files(folder) == ["trams.sqlite3"]


BAD_DOWNLOADS: dict[str, bytes | Reply] = {
    "failing": Reply(error=urllib.error.URLError("down")),
    "cut-short": archive()[:100],
    "not-a-zip": b"<html>maintenance</html>",
    "empty-tables": timetable_zip(),
    "no-calendar": timetable_zip(
        stops=STOPS,
        routes=ROUTES,
        trips=TRIPS,
        stop_times=STOP_TIMES,
        calendar=None,
        calendar_dates=None,
    ),
    "bad-time": timetable_zip(
        stops=STOPS,
        routes=ROUTES,
        trips=TRIPS,
        stop_times=[("t1", "noon", "noon", "s1", 1)],
        calendar=CALENDAR,
    ),
}


# TRAM-AC35, AC 15: the earlier copy answers, is kept, and may be out of date.
@pytest.mark.parametrize("bad", BAD_DOWNLOADS.values(), ids=BAD_DOWNLOADS.keys())
def test_bad_download_falls_back_to_the_earlier_copy(
    web: FakeWeb, folder: Path, bad: bytes | Reply
) -> None:
    load(folder, YESTERDAY)
    web.answers[TIMETABLE_URL] = bad

    timetable = load(folder, TODAY)

    assert timetable.may_be_out_of_date
    assert "Bronowice" in stop_names(timetable)
    assert files(folder) == ["trams.sqlite3"]

    # AC 8: a download that failed earlier today is requested again.
    web.answers[TIMETABLE_URL] = archive()
    assert not load(folder, TODAY).may_be_out_of_date
    assert len(web.requests) == 3


# TRAM-AC36, AC 15: with no copy there is nothing to answer from.
@pytest.mark.parametrize("bad", BAD_DOWNLOADS.values(), ids=BAD_DOWNLOADS.keys())
def test_bad_download_with_no_copy_is_unavailable(
    web: FakeWeb, folder: Path, bad: bytes | Reply
) -> None:
    web.answers[TIMETABLE_URL] = bad

    with pytest.raises(TimetableUnavailableError):
        load(folder, TODAY)

    assert files(folder) == []


def _damage(path: Path) -> None:
    path.write_bytes(b"not a database" * 100)


def _other_schema(path: Path) -> None:
    with closing(sqlite3.connect(path)) as database, database:
        database.execute("UPDATE meta SET schema = schema + 1")


# TRAM-AC36: a damaged copy, or one of another program version, is no copy.
@pytest.mark.parametrize("spoil", [_damage, _other_schema], ids=["damaged", "other-schema"])
def test_unusable_copy_counts_as_none(
    web: FakeWeb, folder: Path, spoil: Callable[[Path], None]
) -> None:
    load(folder, TODAY)
    spoil(folder / "trams.sqlite3")
    web.answers[TIMETABLE_URL] = BAD_DOWNLOADS["failing"]

    with pytest.raises(TimetableUnavailableError):
        load(folder, TODAY)

    web.answers[TIMETABLE_URL] = archive()
    assert "Bronowice" in stop_names(load(folder, TODAY))


def test_folder_that_cannot_be_made_is_unavailable(web: FakeWeb, tmp_path: Path) -> None:
    blocker = tmp_path / "a-file"
    blocker.write_text("")

    with pytest.raises(TimetableUnavailableError):
        load(blocker / "data", TODAY)


def test_stops_lists_every_platform(web: FakeWeb, folder: Path) -> None:
    assert sorted(load(folder, TODAY).stops()) == STOPS


# TRAM-AC11, AC 5: calendar.txt and calendar_dates.txt decide together.
@pytest.mark.parametrize(
    ("day", "active"),
    [
        (date(2026, 12, 22), {"weekdays", "extra"}),  # a Tuesday, with an added service
        (date(2026, 12, 23), set()),  # a Wednesday, the weekday service removed
        (date(2026, 12, 26), {"weekend"}),  # a Saturday
        (date(2026, 12, 31), {"weekdays"}),  # the last date of the range
        (date(2027, 1, 1), set()),  # after it
        (date(2025, 12, 31), set()),  # before it
    ],
)
def test_active_services(web: FakeWeb, folder: Path, day: date, active: set[str]) -> None:
    web.answers[TIMETABLE_URL] = timetable_zip(
        stops=STOPS,
        routes=ROUTES,
        trips=TRIPS,
        stop_times=STOP_TIMES,
        calendar=CALENDAR,
        calendar_dates=[("extra", "20261222", 1), ("weekdays", "20261223", 2)],
    )

    assert load(folder, TODAY).active_services(day) == active


# TRAM-AC11: either calendar file may be left out.
@pytest.mark.parametrize(
    ("calendar", "calendar_dates"),
    [(CALENDAR, None), (None, [("weekdays", "20261222", 1)])],
    ids=["calendar-only", "dates-only"],
)
def test_one_calendar_file_is_enough(
    web: FakeWeb,
    folder: Path,
    calendar: list[tuple[str, str, str, str]] | None,
    calendar_dates: list[tuple[str, str, int]] | None,
) -> None:
    web.answers[TIMETABLE_URL] = timetable_zip(
        stops=STOPS,
        routes=ROUTES,
        trips=TRIPS,
        stop_times=STOP_TIMES,
        calendar=calendar,
        calendar_dates=calendar_dates,
    )

    assert load(folder, TODAY).active_services(TODAY) == {"weekdays"}


def test_calls_at_gives_the_calls_of_active_trips(web: FakeWeb, folder: Path) -> None:
    calls = load(folder, TODAY).calls_at(["s1", "s2"], ["weekdays"])

    assert len(calls) == 1
    call = calls[0]
    assert (call.trip_id, call.stop_id, call.stop_sequence) == ("t1", "s1", 1)
    assert (call.arrival, call.departure) == (25 * 3600 + 600, 25 * 3600 + 660)
    assert (call.service_id, call.line, call.headsign) == ("weekdays", "4", "Bronowice")
    assert call.last_sequence == 2


def test_trip_calls_gives_each_trip_in_order(web: FakeWeb, folder: Path) -> None:
    calls = load(folder, TODAY).trip_calls(["t2", "t1"])

    assert [(c.trip_id, c.stop_sequence, c.departure) for c in calls] == [
        ("t1", 1, 90660),
        ("t1", 2, None),  # an empty time
        ("t2", 1, 9 * 3600 + 300),
        ("t2", 2, 9 * 3600 + 900),
    ]


# TRAM-AC12, AC 5: a time past 24:00 belongs to the date before.
def test_instant_past_midnight() -> None:
    departs = instant(date(2026, 12, 21), 25 * 3600 + 600)

    assert departs.utcoffset() == timedelta(0)
    assert departs.astimezone(WARSAW) == datetime(2026, 12, 22, 1, 10, tzinfo=WARSAW)


# TRAM-AC13, AC 5: both dates of 2026 on which the clocks change.
@pytest.mark.parametrize(("day", "utc_hour"), [(date(2026, 3, 29), 3), (date(2026, 10, 25), 4)])
def test_instant_on_a_clock_change_date(day: date, utc_hour: int) -> None:
    departs = instant(day, 5 * 3600)

    assert departs == datetime(day.year, day.month, day.day, utc_hour, tzinfo=UTC)
    assert departs.astimezone(WARSAW).hour == 5
