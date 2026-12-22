"""Fake tram feeds built in the tests, and a fake web that serves them (DEV-B7).

Every value here is made up. Dates are strings in the GTFS form `YYYYMMDD`.
"""

from __future__ import annotations

import csv
import io
import time
import urllib.request
import zipfile
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

import pytest
from google.transit import gtfs_realtime_pb2

WEEKDAY_COLUMNS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")

Stop = tuple[str, str]  # stop_id, stop_name
Route = tuple[str, str]  # route_id, route_short_name
Trip = tuple[str, str, str, str]  # trip_id, route_id, service_id, trip_headsign
StopTime = tuple[str, str, str, str, int]  # trip_id, arrival, departure, stop_id, sequence
Calendar = tuple[str, str, str, str]  # service_id, "1111100" from Monday, start, end
CalendarDate = tuple[str, str, int]  # service_id, date, exception_type


def timetable_zip(
    *,
    stops: Sequence[Stop] = (),
    routes: Sequence[Route] = (),
    trips: Sequence[Trip] = (),
    stop_times: Sequence[StopTime] = (),
    calendar: Sequence[Calendar] | None = (),
    calendar_dates: Sequence[CalendarDate] | None = (),
) -> bytes:
    """A GTFS Schedule zip. `None` for a calendar file leaves that file out."""
    files: dict[str, tuple[Sequence[str], Sequence[Sequence[object]]]] = {
        "stops.txt": (("stop_id", "stop_name"), stops),
        "routes.txt": (("route_id", "route_short_name"), routes),
        "trips.txt": (("trip_id", "route_id", "service_id", "trip_headsign"), trips),
        "stop_times.txt": (
            ("trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence"),
            stop_times,
        ),
    }
    if calendar is not None:
        files["calendar.txt"] = (
            ("service_id", *WEEKDAY_COLUMNS, "start_date", "end_date"),
            [(service, *weekdays, start, end) for service, weekdays, start, end in calendar],
        )
    if calendar_dates is not None:
        files["calendar_dates.txt"] = (("service_id", "date", "exception_type"), calendar_dates)

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, (header, rows) in files.items():
            text = io.StringIO()
            writer = csv.writer(text)
            writer.writerow(header)
            writer.writerows(rows)
            # With a byte order mark, as some GTFS publishers write it.
            archive.writestr(name, text.getvalue().encode("utf-8-sig"))
    return buffer.getvalue()


@dataclass(frozen=True)
class LiveStop:
    """One stop update of a live trip. Times are aware datetimes, delays are seconds."""

    stop_id: str = ""
    sequence: int | None = None
    relationship: str | None = None  # "SKIPPED" or "NO_DATA"
    arrival: datetime | None = None
    arrival_delay: int | None = None
    departure: datetime | None = None
    departure_delay: int | None = None


@dataclass(frozen=True)
class LiveTrip:
    """One trip update of the live feed."""

    trip_id: str
    stops: Sequence[LiveStop] = ()
    start_date: str | None = None
    relationship: str | None = None  # "CANCELED" or "DELETED"


def live_feed(trips: Sequence[LiveTrip] = (), *, timestamp: datetime | None) -> bytes:
    """A GTFS-Realtime feed. A `timestamp` of `None` leaves the header's out."""
    feed = gtfs_realtime_pb2.FeedMessage()
    feed.header.gtfs_realtime_version = "2.0"
    if timestamp is not None:
        feed.header.timestamp = int(timestamp.timestamp())
    for number, trip in enumerate(trips):
        entity = feed.entity.add()
        entity.id = str(number)
        update = entity.trip_update
        update.trip.trip_id = trip.trip_id
        if trip.start_date is not None:
            update.trip.start_date = trip.start_date
        if trip.relationship is not None:
            update.trip.schedule_relationship = getattr(
                gtfs_realtime_pb2.TripDescriptor, trip.relationship
            )
        for stop in trip.stops:
            _add_stop(update.stop_time_update.add(), stop)
    return bytes(feed.SerializeToString())


def _add_stop(message: gtfs_realtime_pb2.TripUpdate.StopTimeUpdate, stop: LiveStop) -> None:
    if stop.stop_id:
        message.stop_id = stop.stop_id
    if stop.sequence is not None:
        message.stop_sequence = stop.sequence
    if stop.relationship is not None:
        message.schedule_relationship = getattr(
            gtfs_realtime_pb2.TripUpdate.StopTimeUpdate, stop.relationship
        )
    if stop.arrival is not None:
        message.arrival.time = int(stop.arrival.timestamp())
    if stop.arrival_delay is not None:
        message.arrival.delay = stop.arrival_delay
    if stop.departure is not None:
        message.departure.time = int(stop.departure.timestamp())
    if stop.departure_delay is not None:
        message.departure.delay = stop.departure_delay


@dataclass(frozen=True)
class Reply:
    """How the fake web answers one URL, when plain bytes are not enough."""

    body: bytes = b""
    error: Exception | None = None
    delay: float = 0.0
    on_read: bool = False  # the delay and the error happen in read(), not in urlopen()
    # The waits before each part of the body: the first in urlopen(), the rest
    # in read(). The timeout given to urlopen() limits each of them.
    silences: tuple[float, ...] = ()


class _Response(io.BytesIO):
    def __init__(self, reply: Reply, timeout: float | None) -> None:
        super().__init__(reply.body)
        self._reply = reply
        self._timeout = timeout

    def read(self, size: int | None = -1) -> bytes:
        for silence in self._reply.silences[1:]:
            _wait(silence, self._timeout)
        if self._reply.on_read:
            _play(self._reply)
        return super().read(size)


def _play(reply: Reply) -> None:
    time.sleep(reply.delay)
    if reply.error is not None:
        raise reply.error


def _wait(silence: float, timeout: float | None) -> None:
    """Keep silent as a server does: a socket gives up after `timeout` seconds."""
    if timeout is not None and silence > timeout:
        time.sleep(timeout)
        msg = "timed out"
        raise TimeoutError(msg)
    time.sleep(silence)


class FakeWeb:
    """Replaces `urllib.request.urlopen`: URL to bytes or `Reply`, requests recorded.

    A list answers one request with each of its items, and the last item answers
    every request after that.

    It also replaces the name lookup of `homespeaker.trams.web`, which takes
    `lookup_delay` seconds.
    """

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.answers: dict[str, bytes | Reply | list[bytes | Reply]] = {}
        self.requests: list[str] = []
        self.timeouts: list[float | None] = []  # one for each request
        self.lookups: list[str] = []
        self.lookup_delay = 0.0
        monkeypatch.setattr(urllib.request, "urlopen", self._urlopen)
        monkeypatch.setattr("homespeaker.trams.web.look_up", self._look_up)

    def _look_up(self, url: str) -> None:
        self.lookups.append(url)
        time.sleep(self.lookup_delay)

    def _urlopen(self, url: str, timeout: float | None = None) -> io.BytesIO:
        self.requests.append(url)
        self.timeouts.append(timeout)
        if url not in self.answers:
            msg = f"a test gave no fake feed for {url}"
            raise AssertionError(msg)
        answer = self.answers[url]
        if isinstance(answer, list):
            answer = answer.pop(0) if len(answer) > 1 else answer[0]
        reply = answer if isinstance(answer, Reply) else Reply(body=answer)
        if reply.silences:
            _wait(reply.silences[0], timeout)
        if not reply.on_read:
            _play(reply)
        return _Response(reply, timeout)
