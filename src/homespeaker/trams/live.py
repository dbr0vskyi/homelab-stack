"""The live feed: what ZTP Kraków says about today's trips, matched to the timetable.

The feed is GTFS-Realtime. It is read into small dataclasses first, so that the
rest of the program never handles protobuf messages.
"""

from __future__ import annotations

import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from google.protobuf.message import DecodeError
from google.transit import gtfs_realtime_pb2

from homespeaker.trams.timetable import Call, instant
from homespeaker.trams.web import FetchError, fetch_usable

LIVE_URL = "https://gtfs.ztp.krakow.pl/TripUpdates_T.pb"
LIVE_SECONDS = 3
MAX_AGE = timedelta(minutes=5)


@dataclass(frozen=True)
class Event:
    """An arrival or a departure of a stop update: a time, a delay, or both."""

    time: datetime | None
    delay: timedelta | None


@dataclass(frozen=True)
class StopUpdate:
    """What the feed says about one call of a trip."""

    stop_id: str  # empty when the feed gives only a sequence
    stop_sequence: int | None
    skipped: bool
    no_data: bool
    arrival: Event | None
    departure: Event | None


@dataclass(frozen=True)
class TripUpdate:
    """What the feed says about one run of a trip."""

    start_date: date | None
    cancelled: bool
    stops: tuple[StopUpdate, ...]


@dataclass(frozen=True)
class LiveFeed:
    """A feed that is recent enough to use, its updates grouped by trip."""

    timestamp: datetime
    trips: Mapping[str, Sequence[TripUpdate]]


@dataclass(frozen=True)
class LiveCall:
    """A call of the timetable with the live data that applies to it."""

    call: Call
    delay: timedelta | None  # None: no live data, the time is the scheduled one
    skipped: bool


def fetch_live(now: datetime) -> tuple[LiveFeed | None, str]:
    """The live feed and a report on it, which holds nothing of the question.

    There is no feed when it could not be used: it did not arrive within the time
    allowed, cannot be read, has no timestamp of its own, or is older than
    5 minutes by that timestamp.
    """
    started = time.monotonic()
    try:
        # ZTP writes the feed over the old one, so a request can meet half a file.
        feed, parsing = fetch_usable(LIVE_URL, LIVE_SECONDS, _read_timed)
    except FetchError as error:
        return None, f"not used after {time.monotonic() - started:.2f} s: {error}"
    downloading = time.monotonic() - started - parsing
    age = now - feed.timestamp
    facts = (
        f"download {downloading:.2f} s, parsing {parsing:.2f} s, age {age.total_seconds():.0f} s"
    )
    if age > MAX_AGE:
        return None, f"not used, it is too old: {facts}"
    return feed, f"used: {facts}"


def _read_timed(body: bytes) -> tuple[LiveFeed, float]:
    """The feed in `body` and the seconds it took to read it."""
    started = time.monotonic()
    feed = _read(body)
    return feed, time.monotonic() - started


def _read(body: bytes) -> LiveFeed:
    """The feed in `body`; `FetchError` when it is unreadable or has no timestamp."""
    try:
        message = gtfs_realtime_pb2.FeedMessage()
        message.ParseFromString(body)
        if not message.header.HasField("timestamp"):
            msg = "the live feed has no timestamp"
            raise FetchError(msg)
        trips: dict[str, list[TripUpdate]] = {}
        for entity in message.entity:
            if entity.HasField("trip_update"):
                trip_id = str(entity.trip_update.trip.trip_id)
                trips.setdefault(trip_id, []).append(_trip_update(entity.trip_update))
        return LiveFeed(_moment(message.header.timestamp), trips)
    # A time or date out of range is a ValueError, OverflowError or OSError.
    except (DecodeError, ValueError, OverflowError, OSError) as error:
        msg = f"the live feed cannot be read: {error}"
        raise FetchError(msg) from error


def run_date(
    update: TripUpdate, calls: Sequence[Call], dates: Sequence[date], feed_time: datetime
) -> date | None:
    """The service date of the run that an update is about.

    `calls` are the trip's calls in order and `dates` the service dates it is
    active on. An update that names no start date belongs to the run nearest in
    time to its first absolute time, or else to the feed's own timestamp.
    """
    if update.start_date is not None:
        return update.start_date
    moment = next(
        (
            event.time
            for stop in update.stops
            for event in (stop.arrival, stop.departure)
            if event is not None and event.time is not None
        ),
        feed_time,
    )
    seconds = [time for call in calls if (time := _departure_or_arrival(call)) is not None]
    if not seconds:
        return None

    def distance(day: date) -> timedelta:
        first, last = instant(day, seconds[0]), instant(day, seconds[-1])
        # Zero while the run is under way.
        return max(first - moment, moment - last, timedelta())

    # min() keeps the first of equals, so sorting makes the earlier date win.
    return min(sorted(dates), key=distance, default=None)


def apply_update(calls: Sequence[Call], update: TripUpdate, day: date) -> list[LiveCall]:
    """Every call of one run with its delay: a delay carries on to later calls."""
    matched = _match(calls, update, day)
    live: list[LiveCall] = []
    delay: timedelta | None = None
    for index, call in enumerate(calls):
        stop = matched.get(index)
        skipped = False
        if stop is not None:
            if stop.no_data:
                delay = None
            elif stop.skipped:
                skipped = True  # the delay goes on past a skipped stop
            else:
                delay = _delay(call, stop, day, delay)
        live.append(LiveCall(call, delay, skipped))
    return live


def _match(calls: Sequence[Call], update: TripUpdate, day: date) -> dict[int, StopUpdate]:
    """Which call, by position, each stop update is about. Both come in trip order."""
    matched: dict[int, StopUpdate] = {}
    last = -1
    for stop in update.stops:
        if stop.stop_sequence is not None:
            found = [i for i, call in enumerate(calls) if call.stop_sequence == stop.stop_sequence]
        else:
            found = [i for i in range(last + 1, len(calls)) if calls[i].stop_id == stop.stop_id]
        if not found:
            continue
        # A trip may pass a platform more than once: take the visit nearest in time.
        last = min(found, key=lambda i: _time_apart(calls[i], stop, day))
        matched[last] = stop
    return matched


def _time_apart(call: Call, stop: StopUpdate, day: date) -> timedelta:
    """How far the update's time is from the call's; zero when either has none."""
    seconds = _departure_or_arrival(call)
    for event in (stop.departure, stop.arrival):
        if event is not None and event.time is not None and seconds is not None:
            return abs(event.time - instant(day, seconds))
    return timedelta()


def _delay(call: Call, stop: StopUpdate, day: date, current: timedelta | None) -> timedelta | None:
    """The delay from a stop update's departure, else its arrival, else `current`."""
    for event, seconds in ((stop.departure, call.departure), (stop.arrival, call.arrival)):
        if event is None:
            continue
        # A time wins over a delay.
        if event.time is not None and seconds is not None:
            return event.time - instant(day, seconds)
        if event.delay is not None:
            return event.delay
    return current


def _departure_or_arrival(call: Call) -> int | None:
    return call.departure if call.departure is not None else call.arrival


def _moment(posix_time: int) -> datetime:
    return datetime.fromtimestamp(int(posix_time), UTC)


# The protobuf classes have no type hints: mypy sees the messages as `Any`.
def _trip_update(message: gtfs_realtime_pb2.TripUpdate) -> TripUpdate:
    trip = message.trip
    start = str(trip.start_date)
    cancelled = (
        gtfs_realtime_pb2.TripDescriptor.CANCELED,
        gtfs_realtime_pb2.TripDescriptor.DELETED,
    )
    return TripUpdate(
        start_date=date.fromisoformat(start) if start else None,
        cancelled=trip.schedule_relationship in cancelled,
        stops=tuple(_stop_update(stop) for stop in message.stop_time_update),
    )


def _stop_update(message: gtfs_realtime_pb2.TripUpdate.StopTimeUpdate) -> StopUpdate:
    relationships = gtfs_realtime_pb2.TripUpdate.StopTimeUpdate
    return StopUpdate(
        stop_id=str(message.stop_id),
        stop_sequence=int(message.stop_sequence) if message.HasField("stop_sequence") else None,
        skipped=message.schedule_relationship == relationships.SKIPPED,
        no_data=message.schedule_relationship == relationships.NO_DATA,
        arrival=_event(message.arrival) if message.HasField("arrival") else None,
        departure=_event(message.departure) if message.HasField("departure") else None,
    )


def _event(message: gtfs_realtime_pb2.TripUpdate.StopTimeEvent) -> Event:
    return Event(
        time=_moment(message.time) if message.HasField("time") else None,
        delay=timedelta(seconds=int(message.delay)) if message.HasField("delay") else None,
    )
