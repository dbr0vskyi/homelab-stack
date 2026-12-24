"""The cached timetable: download, fallback and queries (`homespeaker.trams.timetable`)."""

from __future__ import annotations

import asyncio
import io
import logging
import os
import sqlite3
import threading
import urllib.error
import zipfile
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from homespeaker.cli import EXIT_NO_TIMETABLE, EXIT_OK, main
from homespeaker.trams import next_departures
from homespeaker.trams.board import busiest_stops
from homespeaker.trams.live import LIVE_URL
from homespeaker.trams.timetable import (
    FILE_NAME,
    TIMETABLE_URL,
    WARSAW,
    Timetable,
    TimetableUnavailableError,
    held_back,
    instant,
    is_cached,
    load,
)
from tests.fake_feeds import FakeWeb, Reply, live_feed, timetable_zip
from tests.test_gateway_timetable_ahead import FakeTime, lines, running

YESTERDAY = date(2026, 12, 21)
TODAY = date(2026, 12, 22)  # a Tuesday
# Yesterday's trip t1, timetabled at 25:11, leaves in 11 minutes.
NOW = datetime(2026, 12, 22, 1, 0, tzinfo=WARSAW)
NOT_AVAILABLE = "The timetable is not available.\n"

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


def marked(field: int, value: int) -> bytes:
    """A good zip with one 2-byte field of its first file's directory entry changed."""
    data = bytearray(archive())
    start = data.index(b"PK\x01\x02") + field  # the first entry of the zip's directory
    data[start : start + 2] = value.to_bytes(2, "little")
    return bytes(data)


def damaged(method: int) -> bytes:
    """A good zip, packed with `method`, whose first file is then overwritten."""
    buffer = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(archive())) as good,
        zipfile.ZipFile(buffer, "w", method) as packed,
    ):
        for name in good.namelist():
            packed.writestr(name, good.read(name))
    with zipfile.ZipFile(buffer) as packed:
        first = packed.infolist()[0]
    data = bytearray(buffer.getvalue())
    # A file's data follows its 30-byte header and its name. LZMA data opens with
    # 9 bytes of its own, which stay: without them nothing is decompressed at all.
    header = 9 if method == zipfile.ZIP_LZMA else 0
    start = first.header_offset + 30 + len(first.filename)
    end = start + first.compress_size
    data[start + header : end] = b"\xff" * (end - start - header)
    return bytes(data)


@pytest.fixture
def web(monkeypatch: pytest.MonkeyPatch) -> FakeWeb:
    fake = FakeWeb(monkeypatch)
    fake.answers[TIMETABLE_URL] = archive()
    return fake


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    return tmp_path / "data" / "homespeaker"


@pytest.fixture
def set_clock(
    web: FakeWeb, folder: Path, clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> Callable[[datetime], None]:
    """Make queries use `folder`, an empty live feed and the clock at `NOW` or later."""
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(folder))

    def set_to(now: datetime) -> None:
        monkeypatch.setattr("homespeaker.trams.board.utc_now", lambda: now)
        web.answers[LIVE_URL] = live_feed(timestamp=now)

    set_to(NOW)
    return set_to


def trams_next(capsys: pytest.CaptureFixture[str]) -> tuple[int, list[str], str]:
    """The exit code, the lines on stdout and the text on stderr of the command."""
    code = main(["trams", "next", "Rondo Mogilskie"])
    output = capsys.readouterr()
    return code, output.out.splitlines(), output.err


def files(folder: Path) -> list[str]:
    return sorted(path.name for path in folder.iterdir())


def stop_names(timetable: Timetable) -> set[str]:
    return {name for _, name in timetable.stops()}


@pytest.mark.parametrize("exists", [False, True], ids=["missing", "empty"])
# TRAM-B27: a missing folder and an empty one.
def test_first_load_downloads_into_the_folder(web: FakeWeb, folder: Path, exists: bool) -> None:
    if exists:
        folder.mkdir(parents=True)

    timetable = load(folder, TODAY)

    assert web.requests == [TIMETABLE_URL]
    assert files(folder) == ["trams.sqlite3"]
    assert timetable.path == folder / "trams.sqlite3"
    assert not timetable.may_be_out_of_date
    assert "Bronowice" in stop_names(timetable)


# TRAM-B28
def test_second_load_on_the_date_makes_no_request(web: FakeWeb, folder: Path) -> None:
    load(folder, TODAY)

    timetable = load(folder, TODAY)

    assert len(web.requests) == 1
    assert not timetable.may_be_out_of_date


# TRAM-B27: yesterday's copy is not today's.
def test_copy_of_yesterday_is_requested_again(web: FakeWeb, folder: Path) -> None:
    load(folder, YESTERDAY)
    web.answers[TIMETABLE_URL] = archive("Nowa Huta")

    timetable = load(folder, TODAY)

    assert len(web.requests) == 2
    assert "Nowa Huta" in stop_names(timetable)
    assert files(folder) == ["trams.sqlite3"]


@pytest.mark.parametrize(
    ("setting", "copy_of"),
    [(True, None), (True, YESTERDAY), (False, None)],
    ids=["no copy", "yesterday's copy", "default folder"],
)
def test_a_query_keeps_the_timetable_in_the_data_folder(
    web: FakeWeb,
    folder: Path,
    set_clock: Callable[[datetime], None],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    setting: bool,
    copy_of: date | None,
) -> None:
    # TRAM-AC33, TRAM-AC34, AC 8
    if not setting:
        monkeypatch.delenv("SPEAKER_DATA_DIR")
    data = folder if setting else Path.home() / ".local" / "share" / "homespeaker"
    if copy_of:
        load(data, copy_of)
        web.requests.clear()

    trams_next(capsys)
    trams_next(capsys)

    assert web.requests.count(TIMETABLE_URL) == 1
    assert files(data) == ["trams.sqlite3"]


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
    "empty-calendars": timetable_zip(
        stops=STOPS,
        routes=ROUTES,
        trips=TRIPS,
        stop_times=STOP_TIMES,
        calendar=[],
        calendar_dates=[],
    ),
    "bad-time": timetable_zip(
        stops=STOPS,
        routes=ROUTES,
        trips=TRIPS,
        stop_times=[("t1", "noon", "noon", "s1", 1)],
        calendar=CALENDAR,
    ),
    "absurd-time": timetable_zip(
        stops=STOPS,
        routes=ROUTES,
        trips=TRIPS,
        stop_times=[("t1", "9999999999:00:00", "9999999999:00:00", "s1", 1)],
        calendar=CALENDAR,
    ),
    "number-too-large": timetable_zip(
        stops=STOPS,
        routes=ROUTES,
        trips=TRIPS,
        stop_times=[("t1", "10:00:00", "10:00:00", "s1", 10**20)],
        calendar=CALENDAR,
    ),
    "encrypted": marked(8, 1),  # the flags: bit 0 says encrypted
    "unsupported-method": marked(10, 99),  # the compression method
    "damaged-deflate": damaged(zipfile.ZIP_DEFLATED),
    "damaged-bzip2": damaged(zipfile.ZIP_BZIP2),
    "damaged-lzma": damaged(zipfile.ZIP_LZMA),
    "damaged-zstandard": damaged(zipfile.ZIP_ZSTANDARD),
}


def after(minutes: float) -> Callable[[], datetime]:
    """A clock that shows `minutes` past `NOW`."""
    return lambda: NOW + timedelta(minutes=minutes)


@pytest.mark.parametrize("bad", BAD_DOWNLOADS.values(), ids=BAD_DOWNLOADS.keys())
# TRAM-B29: the earlier copy answers, is kept, and may be out of date.
# TRAM-AC33, AC 5
def test_bad_download_falls_back_to_the_earlier_copy(
    web: FakeWeb, folder: Path, bad: bytes | Reply
) -> None:
    load(folder, YESTERDAY)
    web.answers[TIMETABLE_URL] = bad

    timetable = load(folder, TODAY, clock=after(0))

    assert timetable.may_be_out_of_date
    assert "Bronowice" in stop_names(timetable)
    assert files(folder) == ["timetable-failed.txt", "trams.sqlite3"]

    # TRAM-B27: 10 minutes after the failure it is requested again.
    web.answers[TIMETABLE_URL] = archive()
    assert not load(folder, TODAY, clock=after(10)).may_be_out_of_date
    assert len(web.requests) == 3


@pytest.mark.parametrize("bad", BAD_DOWNLOADS.values(), ids=BAD_DOWNLOADS.keys())
# TRAM-B30: with no copy there is nothing to answer from.
def test_bad_download_with_no_copy_is_unavailable(
    web: FakeWeb, folder: Path, bad: bytes | Reply
) -> None:
    web.answers[TIMETABLE_URL] = bad

    with pytest.raises(TimetableUnavailableError):
        load(folder, TODAY)

    assert files(folder) == ["timetable-failed.txt"]


@pytest.mark.parametrize("bad", BAD_DOWNLOADS.values(), ids=BAD_DOWNLOADS.keys())
def test_the_command_on_a_bad_download(
    web: FakeWeb,
    folder: Path,
    set_clock: Callable[[datetime], None],
    capsys: pytest.CaptureFixture[str],
    bad: bytes | Reply,
) -> None:
    # TRAM-AC35, TRAM-AC36, AC 15: without a cached timetable, then with one.
    web.answers[TIMETABLE_URL] = bad
    assert trams_next(capsys) == (EXIT_NO_TIMETABLE, [], NOT_AVAILABLE)

    web.answers[TIMETABLE_URL] = archive()
    load(folder, YESTERDAY, clock=after(10))  # TRAM-AC33, AC 5
    web.answers[TIMETABLE_URL] = bad

    assert trams_next(capsys) == (
        EXIT_OK,
        ["  4  Bronowice  11 min  scheduled", "The timetable may be out of date."],
        "",
    )


def _damage(path: Path) -> None:
    path.write_bytes(b"not a database" * 100)


def _other_schema(path: Path) -> None:
    with closing(sqlite3.connect(path)) as database, database:
        database.execute("UPDATE meta SET schema = schema + 1")


@pytest.mark.parametrize("spoil", [_damage, _other_schema], ids=["damaged", "other-schema"])
# TRAM-AC36: a damaged copy, or one of another program version, is no copy.
def test_unusable_copy_counts_as_none(
    web: FakeWeb,
    folder: Path,
    set_clock: Callable[[datetime], None],
    capsys: pytest.CaptureFixture[str],
    spoil: Callable[[Path], None],
) -> None:
    load(folder, TODAY)
    spoil(folder / "trams.sqlite3")
    web.answers[TIMETABLE_URL] = BAD_DOWNLOADS["failing"]

    assert trams_next(capsys) == (EXIT_NO_TIMETABLE, [], NOT_AVAILABLE)
    with pytest.raises(TimetableUnavailableError):
        load(folder, TODAY, clock=after(10))  # TRAM-AC33, AC 5

    web.answers[TIMETABLE_URL] = archive()
    assert "Bronowice" in stop_names(load(folder, TODAY, clock=after(20)))


@pytest.mark.parametrize(
    "bad",
    [BAD_DOWNLOADS["failing"], BAD_DOWNLOADS["not-a-zip"]],
    ids=["failing", "not-a-zip"],
)
# TRAM-AC44, TRAM-AC33, AC 5: no request for 10 minutes, then one.
def test_a_failed_download_holds_back_further_ones(
    web: FakeWeb, folder: Path, bad: bytes | Reply
) -> None:
    load(folder, YESTERDAY)
    web.answers[TIMETABLE_URL] = bad
    load(folder, TODAY, clock=after(0))
    web.answers[TIMETABLE_URL] = archive()

    assert load(folder, TODAY, clock=after(9)).may_be_out_of_date
    assert len(web.requests) == 2

    assert not load(folder, TODAY, clock=after(10)).may_be_out_of_date
    assert len(web.requests) == 3
    assert files(folder) == ["trams.sqlite3"]  # a success ends the record


# TRAM-AC44, AC 5: one record for the function and the command.
def test_the_command_is_held_back_by_a_failure_in_the_function(
    web: FakeWeb,
    set_clock: Callable[[datetime], None],
    capsys: pytest.CaptureFixture[str],
) -> None:
    web.answers[TIMETABLE_URL] = BAD_DOWNLOADS["failing"]
    with pytest.raises(TimetableUnavailableError):
        next_departures("Rondo Mogilskie")
    web.answers[TIMETABLE_URL] = archive()

    set_clock(NOW + timedelta(minutes=9))
    assert trams_next(capsys) == (EXIT_NO_TIMETABLE, [], NOT_AVAILABLE)
    assert web.requests.count(TIMETABLE_URL) == 1

    set_clock(NOW + timedelta(minutes=10))
    assert trams_next(capsys)[0] == EXIT_OK
    assert web.requests.count(TIMETABLE_URL) == 2


@pytest.mark.parametrize(
    ("record", "minutes"),
    [
        (None, -1),
        (b"garbage", 1),
        (b"\xff\xfe", 1),
        (b"2026-12-22T01:00:00", 1),
    ],
    ids=["clock-set-back", "not-a-time", "not-text", "no-time-zone"],
)
# TRAM-B36: these hold nothing back.
def test_a_record_that_cannot_be_trusted_holds_nothing_back(
    web: FakeWeb, folder: Path, record: bytes | None, minutes: int
) -> None:
    web.answers[TIMETABLE_URL] = BAD_DOWNLOADS["failing"]
    with pytest.raises(TimetableUnavailableError):
        load(folder, TODAY, clock=after(0))
    if record is not None:
        (folder / "timetable-failed.txt").write_bytes(record)
    web.answers[TIMETABLE_URL] = archive()

    assert not load(folder, TODAY, clock=after(minutes)).may_be_out_of_date


# TRAM-B36: the answer does not depend on the record.
def test_a_record_that_cannot_be_written_or_removed_changes_no_answer(
    web: FakeWeb, folder: Path
) -> None:
    load(folder, YESTERDAY)
    (folder / "timetable-failed.txt").mkdir()  # no file can be written or removed here

    web.answers[TIMETABLE_URL] = BAD_DOWNLOADS["failing"]
    assert load(folder, TODAY).may_be_out_of_date
    web.answers[TIMETABLE_URL] = archive()
    assert not load(folder, TODAY).may_be_out_of_date


# TRAM-B36: a download whose failure could not be recorded is not made.
def test_a_folder_that_takes_no_new_file_gets_no_request(web: FakeWeb, folder: Path) -> None:
    load(folder, YESTERDAY)
    folder.chmod(0o500)
    try:
        timetable = load(folder, TODAY)
    finally:
        folder.chmod(0o700)

    assert timetable.may_be_out_of_date
    assert len(web.requests) == 1


# TRAM-AC45, AC 5: held back with an earlier copy.
def test_a_held_back_download_answers_from_the_earlier_copy(web: FakeWeb, folder: Path) -> None:
    load(folder, YESTERDAY)
    web.answers[TIMETABLE_URL] = BAD_DOWNLOADS["failing"]
    load(folder, TODAY, clock=after(0))

    timetable = load(folder, TODAY, clock=after(5))

    assert timetable.may_be_out_of_date
    assert "Bronowice" in stop_names(timetable)
    assert len(web.requests) == 2


# TRAM-AC45, AC 5: held back with no copy.
def test_a_held_back_download_with_no_copy_is_unavailable(
    web: FakeWeb,
    folder: Path,
    set_clock: Callable[[datetime], None],
    capsys: pytest.CaptureFixture[str],
) -> None:
    web.answers[TIMETABLE_URL] = BAD_DOWNLOADS["failing"]
    with pytest.raises(TimetableUnavailableError):
        load(folder, TODAY, clock=after(0))
    web.answers[TIMETABLE_URL] = archive()
    set_clock(NOW + timedelta(minutes=5))

    with pytest.raises(TimetableUnavailableError):
        load(folder, TODAY, clock=after(5))
    assert trams_next(capsys) == (EXIT_NO_TIMETABLE, [], NOT_AVAILABLE)
    assert len(web.requests) == 1


@pytest.mark.parametrize("copy_of", [YESTERDAY, None], ids=["earlier copy", "no copy"])
# AHEAD-AC12, AC 7
def test_load_reports_the_error_of_each_failed_download(
    web: FakeWeb, folder: Path, caplog: pytest.LogCaptureFixture, copy_of: date | None
) -> None:
    errors: list[Exception] = []
    if copy_of:
        load(folder, copy_of, on_failure=errors.append)
    assert errors == []  # a success reports nothing
    web.answers[TIMETABLE_URL] = BAD_DOWNLOADS["not-a-zip"]

    # The second call is held back: the answer is the same, with nothing reported.
    for minutes in (0, 5):
        if copy_of:
            timetable = load(folder, TODAY, clock=after(minutes), on_failure=errors.append)
            assert timetable.may_be_out_of_date
        else:
            with pytest.raises(TimetableUnavailableError):
                load(folder, TODAY, clock=after(minutes), on_failure=errors.append)

    assert [type(error) for error in errors] == [zipfile.BadZipFile]

    # The background download warns of its failure, and not while it is held back.
    async def background() -> None:
        fake = FakeTime(after(5)())
        async with running(folder, fake):
            assert lines(caplog, logging.WARNING) == []
            await fake.move_to(after(10)())
            [warning] = lines(caplog, logging.WARNING)
            assert "BadZipFile" in warning

    asyncio.run(background())


# AHEAD-AC12, AC 7
def test_load_does_not_report_an_error_it_does_not_list(
    folder: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def broken_fetch(*_args: object) -> bytes:
        raise ZeroDivisionError

    monkeypatch.setattr("homespeaker.trams.timetable.fetch", broken_fetch)
    errors: list[Exception] = []

    with pytest.raises(ZeroDivisionError):
        load(folder, TODAY, on_failure=errors.append)

    assert errors == []

    # The background download warns of such an error too.
    async def background() -> None:
        async with running(folder, FakeTime(NOW)):
            [warning] = lines(caplog, logging.WARNING)
            assert "ZeroDivisionError" in warning

    asyncio.run(background())


# AHEAD-AC7, AC 4
def test_a_caller_can_ask_about_the_pause_and_the_cached_date(web: FakeWeb, folder: Path) -> None:
    assert not held_back(folder, after(0)())  # no failure is recorded
    assert not is_cached(folder, TODAY)  # an empty folder

    web.answers[TIMETABLE_URL] = BAD_DOWNLOADS["failing"]
    with pytest.raises(TimetableUnavailableError):
        load(folder, TODAY, clock=after(0))

    assert held_back(folder, after(9)())
    assert not held_back(folder, after(10)())
    assert not held_back(folder, after(-1)())  # the clock was set back

    web.answers[TIMETABLE_URL] = archive()

    # The background download waits for the same pause.
    async def background() -> None:
        fake = FakeTime(after(9)())
        async with running(folder, fake):
            assert len(web.requests) == 1
            await fake.move_to(after(10)())
            assert len(web.requests) == 2

    asyncio.run(background())

    assert is_cached(folder, TODAY)
    assert not is_cached(folder, TODAY + timedelta(days=1))


def test_folder_that_cannot_be_made_is_unavailable(web: FakeWeb, tmp_path: Path) -> None:
    blocker = tmp_path / "a-file"
    blocker.write_text("")

    with pytest.raises(TimetableUnavailableError):
        load(blocker / "data", TODAY)


def test_stops_lists_every_platform(web: FakeWeb, folder: Path) -> None:
    assert sorted(load(folder, TODAY).stops()) == STOPS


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
# TRAM-B8: calendar.txt and calendar_dates.txt decide together.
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


@pytest.mark.parametrize(
    ("calendar", "calendar_dates"),
    [(CALENDAR, None), (None, [("weekdays", "20261222", 1)])],
    ids=["calendar-only", "dates-only"],
)
# TRAM-B8: either calendar file may be left out.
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


def test_a_query_lists_the_trips_of_the_services_that_run(
    web: FakeWeb, set_clock: Callable[[datetime], None]
) -> None:
    # TRAM-AC11, TRAM-AC12, AC 5: it is Tuesday 01:00.
    trips = [  # line, service, time at the stop
        ("1", "weekdays", "1:05:00"),
        ("2", "weekdays", "25:10:00"),  # Monday's run leaves today at 01:10
        ("3", "weekend", "1:15:00"),
        ("4", "ended", "1:20:00"),
        ("5", "added", "1:25:00"),
        ("6", "removed", "1:30:00"),
    ]
    web.answers[TIMETABLE_URL] = timetable_zip(
        stops=STOPS,
        routes=[(line, line) for line, _, _ in trips],
        trips=[(line, line, service, "Bronowice") for line, service, _ in trips],
        stop_times=[
            call
            for line, _, time in trips
            for call in [(line, time, time, "s1", 1), (line, "30:00:00", "30:00:00", "s3", 2)]
        ],
        calendar=[
            *CALENDAR,
            ("ended", "1111111", "20260101", "20261130"),
            ("removed", "1111111", "20260101", "20261231"),
        ],
        calendar_dates=[("added", "20261222", 1), ("removed", "20261222", 2)],
    )

    board = next_departures("Rondo Mogilskie")

    assert [(d.line, d.departure_time) for d in board.departures] == [
        ("1", datetime(2026, 12, 22, 1, 5, tzinfo=WARSAW)),
        ("2", datetime(2026, 12, 22, 1, 10, tzinfo=WARSAW)),
        ("5", datetime(2026, 12, 22, 1, 25, tzinfo=WARSAW)),
    ]


@pytest.mark.parametrize("day", [date(2026, 3, 29), date(2026, 10, 25)])
def test_a_query_on_a_clock_change_date(
    web: FakeWeb, set_clock: Callable[[datetime], None], day: date
) -> None:
    # TRAM-AC13
    web.answers[TIMETABLE_URL] = timetable_zip(
        stops=STOPS,
        routes=ROUTES,
        trips=[("t1", "r4", "daily", "Bronowice")],
        stop_times=[("t1", "5:00:00", "5:00:00", "s1", 1), ("t1", "5:30:00", "5:30:00", "s3", 2)],
        calendar=[("daily", "1111111", "20260101", "20261231")],
    )
    set_clock(datetime(day.year, day.month, day.day, 4, 30, tzinfo=WARSAW))

    board = next_departures("Rondo Mogilskie")

    assert [d.departure_time for d in board.departures] == [
        datetime(day.year, day.month, day.day, 5, 0, tzinfo=WARSAW)
    ]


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


# TRAM-B9: a time past 24:00 belongs to the date before.
def test_instant_past_midnight() -> None:
    departs = instant(date(2026, 12, 21), 25 * 3600 + 600)

    assert departs.utcoffset() == timedelta(0)
    assert departs.astimezone(WARSAW) == datetime(2026, 12, 22, 1, 10, tzinfo=WARSAW)


@pytest.mark.parametrize(("day", "utc_hour"), [(date(2026, 3, 29), 3), (date(2026, 10, 25), 4)])
# TRAM-B9: both dates of 2026 on which the clocks change.
def test_instant_on_a_clock_change_date(day: date, utc_hour: int) -> None:
    departs = instant(day, 5 * 3600)

    assert departs == datetime(day.year, day.month, day.day, utc_hour, tzinfo=UTC)
    assert departs.astimezone(WARSAW).hour == 5


@pytest.mark.parametrize("content", [None, b"not a database" * 100], ids=["none", "no timetable"])
# TRAM-AC68, AC 3
def test_no_usable_copy_gives_no_busy_stop(
    web: FakeWeb, folder: Path, content: bytes | None
) -> None:
    if content is not None:
        folder.mkdir(parents=True)
        (folder / FILE_NAME).write_bytes(content)

    assert busiest_stops(folder) == ()
    assert web.requests == []


# TRAM-AC68, AC 3
def test_busy_stops_come_from_the_cached_copy_read_once(web: FakeWeb, folder: Path) -> None:
    path = load(folder, YESTERDAY).path
    web.requests.clear()

    assert busiest_stops(folder) == ("Bronowice", "Rondo Mogilskie")
    assert web.requests == []

    # A change that leaves the file's inode, time and size is not seen: the same
    # copy is not queried a second time.
    before = path.stat()
    with closing(sqlite3.connect(path)) as database, database:
        database.execute("UPDATE stops SET stop_name = 'Brzezinka' WHERE stop_id = 's3'")
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert path.stat().st_size == before.st_size
    assert busiest_stops(folder) == ("Bronowice", "Rondo Mogilskie")

    web.answers[TIMETABLE_URL] = archive("Nowa Huta")
    load(folder, TODAY)  # replaces the copy

    assert busiest_stops(folder) == ("Nowa Huta", "Rondo Mogilskie")


# TRAM-AC55, TRAM-B42, AC 13
def test_two_refreshes_at_once_never_show_a_half_written_file(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The gateway and the Telegram bot share the data folder."""
    data_dir = clean_env / "data"
    both_downloaded = threading.Barrier(2, timeout=10)

    def fetch_together(*_args: object) -> bytes:
        both_downloaded.wait()  # from here on both build and replace the file
        return archive()

    monkeypatch.setattr("homespeaker.trams.timetable.fetch", lambda *_: archive())
    load(data_dir, YESTERDAY)
    monkeypatch.setattr("homespeaker.trams.timetable.fetch", fetch_together)

    done = threading.Event()

    def read_all_the_time() -> int:
        reads = 0
        while not done.is_set():
            copy = Timetable(data_dir / FILE_NAME, may_be_out_of_date=False)
            calls = copy.trip_calls(["t1", "t2"])
            assert [(c.trip_id, c.stop_sequence) for c in calls] == [
                ("t1", 1),
                ("t1", 2),
                ("t2", 1),
                ("t2", 2),
            ]
            reads += 1
        return reads

    with ThreadPoolExecutor(3) as pool:
        reader = pool.submit(read_all_the_time)
        refreshed = [pool.submit(load, data_dir, TODAY) for _ in range(2)]
        try:
            results = [future.result(timeout=20) for future in refreshed]
        finally:
            done.set()
        assert reader.result(timeout=20) > 0
    assert not any(result.may_be_out_of_date for result in results)
    assert [path.name for path in data_dir.iterdir()] == [FILE_NAME]


# TRAM-AC69
def test_a_download_clears_away_what_a_killed_one_left(web: FakeWeb, folder: Path) -> None:
    ages = {"timetable-build-killed": 61, "timetable-build-running": 59, "tmp-of-others": 9999}
    for name, minutes in ages.items():
        (folder / name).mkdir(parents=True)
        (folder / name / FILE_NAME).write_bytes(b"half a timetable")
        begun = datetime.now(UTC).timestamp() - minutes * 60
        os.utime(folder / name, (begun, begun))

    load(folder, TODAY)

    assert files(folder) == ["timetable-build-running", "tmp-of-others", FILE_NAME]


# TRAM-AC55, AHEAD-AC15, AC 8
def test_a_reader_of_the_earlier_copy_keeps_it_whole(web: FakeWeb, folder: Path) -> None:
    load(folder, YESTERDAY)
    earlier = (folder / FILE_NAME).read_bytes()

    with (folder / FILE_NAME).open("rb") as reader:
        load(folder, TODAY)

        assert reader.read() == earlier
    assert (folder / FILE_NAME).read_bytes() != earlier
