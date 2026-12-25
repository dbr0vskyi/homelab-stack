"""The tram timetable: downloaded once a day and kept as one SQLite file.

The timetable holds far too many stop times to parse on every query, so a
download is turned into a database once, and queries read it through indexes.
"""

from __future__ import annotations

import csv
import io
import json
import lzma
import shutil
import sqlite3
import tempfile
import zipfile
import zlib
from collections.abc import Callable, Iterable, Iterator
from compression import zstd
from contextlib import closing, suppress
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from homespeaker.trams.web import FetchError, fetch

TIMETABLE_URL = "https://gtfs.ztp.krakow.pl/GTFS_KRK_T.zip"
DOWNLOAD_SECONDS = 30
# A silence this long ends a download, when an earlier copy can answer instead.
SILENT_SECONDS = 5
# After a failed download no other one is started for this long. The time of
# the failure is kept in a file, so that the next run of the program sees it.
PAUSE = timedelta(minutes=10)
FAILED_NAME = "timetable-failed.txt"
# A download is built in a folder of this name. One older than `LEFT_OVER` belongs
# to a program that was killed: a download takes far less.
BUILD_PREFIX = "timetable-build-"
LEFT_OVER = timedelta(hours=1)
WARSAW = ZoneInfo("Europe/Warsaw")
# Raise this when the tables change, so that an older program's file is rebuilt.
SCHEMA = 1
FILE_NAME = "trams.sqlite3"

_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")

_TABLES = """
CREATE TABLE meta (schema INTEGER NOT NULL, downloaded_on TEXT NOT NULL);
CREATE TABLE stops (stop_id TEXT NOT NULL PRIMARY KEY, stop_name TEXT NOT NULL);
CREATE TABLE trips (
    trip_id TEXT NOT NULL PRIMARY KEY,
    service_id TEXT NOT NULL,
    line TEXT NOT NULL,
    headsign TEXT NOT NULL,
    last_sequence INTEGER
);
CREATE TABLE stop_times (
    trip_id TEXT NOT NULL,
    stop_id TEXT NOT NULL,
    stop_sequence INTEGER NOT NULL,
    arrival INTEGER,
    departure INTEGER
);
CREATE TABLE calendar (
    service_id TEXT NOT NULL,
    weekdays TEXT NOT NULL,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL
);
CREATE TABLE calendar_dates (
    service_id TEXT NOT NULL,
    date TEXT NOT NULL,
    exception_type INTEGER NOT NULL
);
"""

# Made after the rows are in: that is faster than updating them row by row.
_INDEXES = """
CREATE INDEX stop_times_by_stop ON stop_times (stop_id);
CREATE INDEX stop_times_by_trip ON stop_times (trip_id, stop_sequence);
"""


class TimetableUnavailableError(Exception):
    """No timetable is cached and none could be downloaded."""


@dataclass(frozen=True)
class Call:
    """One stop time of a trip, with what the timetable says about the trip."""

    trip_id: str
    stop_id: str
    stop_sequence: int
    arrival: int | None  # seconds from the start of the service date, see instant()
    departure: int | None
    service_id: str
    line: str
    headsign: str
    last_sequence: int  # of the trip's last call


@dataclass(frozen=True)
class Timetable:
    """A cached timetable file and the questions it answers."""

    path: Path
    may_be_out_of_date: bool

    def stops(self) -> list[tuple[str, str]]:
        """`(stop_id, stop_name)` of every platform."""
        return [(row[0], row[1]) for row in self._rows("SELECT stop_id, stop_name FROM stops")]

    def calls_by_stop_name(self) -> list[tuple[str, int]]:
        """`(stop_name, calls)` of every stop name, over its platforms and every date."""
        # LEFT JOIN keeps a stop with no call; count() of its empty column is 0.
        rows = self._rows(
            """
            SELECT s.stop_name, count(t.stop_id)
            FROM stops AS s LEFT JOIN stop_times AS t ON t.stop_id = s.stop_id
            GROUP BY s.stop_name
            """
        )
        return [(row[0], row[1]) for row in rows]

    def active_services(self, day: date) -> set[str]:
        """The services that run on `day`, by `calendar` and `calendar_dates` together."""
        stamp = _stamp(day)
        rows = self._rows(
            """
            SELECT service_id FROM calendar
                WHERE substr(weekdays, ?, 1) = '1' AND ? BETWEEN start_date AND end_date
            UNION
            SELECT service_id FROM calendar_dates WHERE date = ? AND exception_type = 1
            EXCEPT
            SELECT service_id FROM calendar_dates WHERE date = ? AND exception_type = 2
            """,
            # substr() counts from 1, and so does isoweekday(): Monday is 1.
            (day.isoweekday(), stamp, stamp, stamp),
        )
        return {row[0] for row in rows}

    def lines_at(self, stop_ids: Iterable[str]) -> list[tuple[str, str]]:
        """`(line, service_id)` of the trips that call at any of the platforms.

        Every service counts, whatever date it is, and so does a trip's last call.
        """
        rows = self._rows(
            """
            SELECT DISTINCT t.line, t.service_id
            FROM stop_times AS s JOIN trips AS t ON t.trip_id = s.trip_id
            WHERE s.stop_id IN (SELECT value FROM json_each(?))
            """,
            (json.dumps(list(stop_ids)),),
        )
        return [(row[0], row[1]) for row in rows]

    def all_lines(self) -> list[tuple[str, str]]:
        """`(line, service_id)` of every trip, at whatever stop it calls."""
        rows = self._rows("SELECT DISTINCT line, service_id FROM trips")
        return [(row[0], row[1]) for row in rows]

    def dates_covered(self) -> tuple[date, date] | None:
        """The first and the last date of the service calendar.

        Start dates, end dates and added dates count; removed dates do not.
        `None` when the calendar has none of those.
        """
        # An aggregate with no rows still answers one row, of two NULLs.
        first, last = self._rows(
            """
            SELECT min(day), max(day) FROM (
                SELECT start_date AS day FROM calendar
                UNION ALL SELECT end_date FROM calendar
                UNION ALL SELECT date FROM calendar_dates WHERE exception_type = 1
            )
            """
        )[0]
        if first is None:
            return None
        return date.fromisoformat(first), date.fromisoformat(last)

    def runs_on_some_date(self, service_ids: Iterable[str]) -> bool:
        """Whether any of the services runs on any date that the timetable covers."""
        services = json.dumps(list(service_ids))
        # A date that `calendar_dates` adds and does not also remove is enough.
        added = self._rows(
            """
            SELECT service_id, date FROM calendar_dates
                WHERE exception_type = 1 AND service_id IN (SELECT value FROM json_each(?))
            EXCEPT
            SELECT service_id, date FROM calendar_dates WHERE exception_type = 2
            """,
            (services,),
        )
        if added:
            return True
        removed = set(
            self._rows(
                """
                SELECT service_id, date FROM calendar_dates
                    WHERE exception_type = 2 AND service_id IN (SELECT value FROM json_each(?))
                """,
                (services,),
            )
        )
        calendar = self._rows(
            """
            SELECT service_id, weekdays, start_date, end_date FROM calendar
                WHERE service_id IN (SELECT value FROM json_each(?))
            """,
            (services,),
        )
        for service, weekdays, start, end in calendar:
            if "1" not in weekdays:
                continue
            day = date.fromisoformat(start)
            while day <= date.fromisoformat(end):
                # weekday() is 0 for Monday, the first character of `weekdays`.
                if weekdays[day.weekday()] == "1" and (service, _stamp(day)) not in removed:
                    return True
                day += timedelta(days=1)
        return False

    def calls_at(self, stop_ids: Iterable[str], service_ids: Iterable[str]) -> list[Call]:
        """The calls at any of the platforms by trips of any of the services."""
        rows = self._rows(
            """
            SELECT s.trip_id, s.stop_id, s.stop_sequence, s.arrival, s.departure,
                   t.service_id, t.line, t.headsign, t.last_sequence
            FROM stop_times AS s JOIN trips AS t ON t.trip_id = s.trip_id
            WHERE s.stop_id IN (SELECT value FROM json_each(?))
              AND t.service_id IN (SELECT value FROM json_each(?))
            """,
            # A list goes in as one JSON parameter, so no SQL is built from strings.
            (json.dumps(list(stop_ids)), json.dumps(list(service_ids))),
        )
        return [Call(*row) for row in rows]

    def trip_calls(self, trip_ids: Iterable[str]) -> list[Call]:
        """Every call of the trips, each trip's calls in the order it makes them."""
        rows = self._rows(
            """
            SELECT s.trip_id, s.stop_id, s.stop_sequence, s.arrival, s.departure,
                   t.service_id, t.line, t.headsign, t.last_sequence
            FROM stop_times AS s JOIN trips AS t ON t.trip_id = s.trip_id
            WHERE s.trip_id IN (SELECT value FROM json_each(?))
            ORDER BY s.trip_id, s.stop_sequence
            """,
            (json.dumps(list(trip_ids)),),
        )
        return [Call(*row) for row in rows]

    def _rows(self, query: str, parameters: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        # `with` on a connection only commits; closing() is what closes it.
        with closing(sqlite3.connect(self.path)) as database:
            return database.execute(query, parameters).fetchall()


def _utc_now() -> datetime:
    return datetime.now(UTC)


def load(
    data_dir: Path,
    today: date,
    clock: Callable[[], datetime] = _utc_now,
    *,
    on_failure: Callable[[Exception], None] | None = None,
) -> Timetable:
    """Today's timetable, downloaded when the cached one is from another date.

    When the download fails, an earlier copy answers, marked as one that may be
    out of date. With no usable copy: `TimetableUnavailableError`. For `PAUSE`
    after a failure the answer is the same, with no download. `clock` tells the
    time for that pause. `on_failure` is given the error of a download that
    failed, since the answer may not show it.
    """
    path = data_dir / FILE_NAME
    failed = data_dir / FAILED_NAME
    downloaded_on = _downloaded_on(path)
    if downloaded_on == today:
        return Timetable(path, may_be_out_of_date=False)
    if held_back(data_dir, clock()):
        return _earlier_copy(path, downloaded_on)
    try:
        _download(path, today, None if downloaded_on is None else SILENT_SECONDS)
    # Every way a download or its reading can fail, named one by one: catching
    # `Exception` would also hide mistakes in this program.
    except (
        FetchError,
        OSError,  # also a damaged bzip2 file in the zip
        zipfile.BadZipFile,
        zlib.error,  # damaged deflate data
        lzma.LZMAError,
        zstd.ZstdError,
        EOFError,
        KeyError,
        TypeError,
        ValueError,
        # An encrypted file in the zip; its subclass NotImplementedError is what
        # an unsupported compression method raises.
        RuntimeError,
        OverflowError,  # a number too large for SQLite
        csv.Error,
        sqlite3.Error,
    ) as error:
        # A record that cannot be written must not change the answer.
        with suppress(OSError):
            failed.write_text(clock().isoformat())
        if on_failure is not None:
            on_failure(error)
        return _earlier_copy(path, downloaded_on, error)
    with suppress(OSError):
        failed.unlink(missing_ok=True)
    return Timetable(path, may_be_out_of_date=False)


def cached(data_dir: Path) -> Timetable | None:
    """The cached timetable, however old, or `None` when there is no usable copy.

    It never downloads and writes nothing. The copy is marked as one that may be
    out of date, since its date is not compared with today's.
    """
    path = data_dir / FILE_NAME
    if _downloaded_on(path) is None:
        return None
    return Timetable(path, may_be_out_of_date=True)


def is_cached(data_dir: Path, day: date) -> bool:
    """Whether the usable cached copy was downloaded on `day`."""
    return _downloaded_on(data_dir / FILE_NAME) == day


def _earlier_copy(
    path: Path, downloaded_on: date | None, error: Exception | None = None
) -> Timetable:
    """The answer without today's download: the earlier copy, when there is one."""
    if downloaded_on is None:
        msg = "the timetable is not available"
        raise TimetableUnavailableError(msg) from error
    return Timetable(path, may_be_out_of_date=True)


def held_back(data_dir: Path, now: datetime) -> bool:
    """Whether a download failed less than `PAUSE` before `now`, so none is started."""
    try:
        failed_at = datetime.fromisoformat((data_dir / FAILED_NAME).read_text())
        # A time after `now` means the clock was set back: that holds nothing back.
        return timedelta() <= now - failed_at < PAUSE
    # TypeError: a time without a zone. ValueError: not a time, or not text.
    except OSError, TypeError, ValueError:
        return False


def instant(day: date, seconds: int) -> datetime:
    """The moment, in UTC, of a timetable time of the service date `day`.

    GTFS counts times from "noon minus 12 hours", which is midnight except on
    the dates the clocks change. The sum is done in UTC because Python adds
    wall-clock time to a time that has a zone such as Europe/Warsaw.
    """
    noon = datetime.combine(day, time(12), tzinfo=WARSAW)
    return noon.astimezone(UTC) - timedelta(hours=12) + timedelta(seconds=seconds)


def _stamp(day: date) -> str:
    """A date as GTFS writes it."""
    return day.strftime("%Y%m%d")


def _downloaded_on(path: Path) -> date | None:
    """The date the file was downloaded, or `None` when it is not a usable copy."""
    if not path.is_file():
        return None
    try:
        with closing(sqlite3.connect(path)) as database:
            row = database.execute("SELECT schema, downloaded_on FROM meta").fetchone()
        if row is None or row[0] != SCHEMA:
            return None
        return date.fromisoformat(row[1])
    except sqlite3.Error, TypeError, ValueError:  # no brackets needed since Python 3.14
        return None


def _download(path: Path, today: date, silent_seconds: float | None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Built aside, then moved over the old file in one step: nothing half-written
    # is ever read, and two queries at once cannot mix their files. The folder is
    # made before the request: where nothing can be written, a failure could not
    # be recorded either, so no request is made.
    _clear_left_overs(path.parent)
    with tempfile.TemporaryDirectory(prefix=BUILD_PREFIX, dir=path.parent) as folder:
        archive = fetch(TIMETABLE_URL, DOWNLOAD_SECONDS, silent_seconds)
        built = Path(folder) / path.name
        _build(archive, built, today)
        built.replace(path)


def _clear_left_overs(data_dir: Path) -> None:
    """Delete the build folders that killed programs left behind."""
    oldest = _utc_now().timestamp() - LEFT_OVER.total_seconds()
    for folder in data_dir.glob(f"{BUILD_PREFIX}*"):
        # Another program may delete it at the same moment.
        with suppress(OSError):
            if folder.stat().st_mtime < oldest:
                shutil.rmtree(folder)


def _build(archive: bytes, path: Path, today: date) -> None:
    """Turn the downloaded zip into a database at `path`, one row at a time."""
    with (
        zipfile.ZipFile(io.BytesIO(archive)) as feed,
        closing(sqlite3.connect(path)) as database,
        database,  # commits at the end of the block
    ):
        database.executescript(_TABLES)
        database.execute("INSERT INTO meta VALUES (?, ?)", (SCHEMA, today.isoformat()))
        database.executemany(
            "INSERT INTO stops VALUES (?, ?)",
            ((row["stop_id"], row["stop_name"]) for row in _read(feed, "stops.txt")),
        )
        lines = {row["route_id"]: row["route_short_name"] for row in _read(feed, "routes.txt")}
        database.executemany(
            "INSERT INTO trips VALUES (?, ?, ?, ?, NULL)",
            (
                (row["trip_id"], row["service_id"], lines[row["route_id"]], row["trip_headsign"])
                for row in _read(feed, "trips.txt")
            ),
        )
        database.executemany(
            "INSERT INTO stop_times VALUES (?, ?, ?, ?, ?)",
            (
                (
                    row["trip_id"],
                    row["stop_id"],
                    int(row["stop_sequence"]),
                    _seconds(row["arrival_time"]),
                    _seconds(row["departure_time"]),
                )
                for row in _read(feed, "stop_times.txt")
            ),
        )
        _build_calendars(feed, database)
        database.executescript(_INDEXES)
        database.execute(
            "UPDATE trips SET last_sequence = "
            "(SELECT max(stop_sequence) FROM stop_times WHERE stop_times.trip_id = trips.trip_id)"
        )
        for count in (
            "SELECT count(*) FROM stops",
            "SELECT count(*) FROM trips",
            "SELECT count(*) FROM stop_times",
            "SELECT (SELECT count(*) FROM calendar) + (SELECT count(*) FROM calendar_dates)",
        ):
            if database.execute(count).fetchone()[0] == 0:
                msg = "the timetable has no stop, trip, stop time or service"
                raise ValueError(msg)


def _build_calendars(feed: zipfile.ZipFile, database: sqlite3.Connection) -> None:
    """A feed may describe its service dates with either calendar file, or both."""
    names = feed.namelist()
    if "calendar.txt" not in names and "calendar_dates.txt" not in names:
        msg = "the timetable has no calendar"
        raise ValueError(msg)
    if "calendar.txt" in names:
        database.executemany(
            "INSERT INTO calendar VALUES (?, ?, ?, ?)",
            (
                (
                    row["service_id"],
                    "".join(row[weekday] for weekday in _WEEKDAYS),
                    row["start_date"],
                    row["end_date"],
                )
                for row in _read(feed, "calendar.txt")
            ),
        )
    if "calendar_dates.txt" in names:
        database.executemany(
            "INSERT INTO calendar_dates VALUES (?, ?, ?)",
            (
                (row["service_id"], row["date"], int(row["exception_type"]))
                for row in _read(feed, "calendar_dates.txt")
            ),
        )


def _read(feed: zipfile.ZipFile, name: str) -> Iterator[dict[str, str]]:
    """The rows of one CSV file of the zip, read as they are asked for."""
    # utf-8-sig drops the byte order mark that some publishers write.
    with feed.open(name) as raw, io.TextIOWrapper(raw, encoding="utf-8-sig", newline="") as text:
        yield from csv.DictReader(text)


def _seconds(text: str) -> int | None:
    """`H:MM:SS` as seconds; hours go past 23. An empty time is `None`."""
    if not text or text.isspace():
        return None
    hours, minutes, seconds = text.split(":")
    # No trip runs for weeks. A huge number would be stored, and only fail when a
    # query turns it into a date: refuse it here, while the old copy is still kept.
    if int(hours) >= 1000:
        msg = "the timetable has a time out of range"
        raise ValueError(msg)
    return int(hours) * 3600 + int(minutes) * 60 + int(seconds)
