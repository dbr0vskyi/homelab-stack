"""The departure board: the next trams from a stop, with live times where known."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta

from homespeaker.settings import Settings
from homespeaker.trams.live import (
    LiveCall,
    LiveFeed,
    TripUpdate,
    apply_update,
    fetch_live,
    run_date,
)
from homespeaker.trams.stops import find_stop
from homespeaker.trams.timetable import WARSAW, Call, Timetable, instant, load

WINDOW = timedelta(minutes=60)


@dataclass(frozen=True)
class Departure:
    """One tram leaving the stop."""

    line: str
    headsign: str
    stop_name: str
    departure_time: datetime  # Europe/Warsaw
    minutes_from_now: int
    live: bool  # False: the timetable's time


@dataclass(frozen=True)
class LineNeverStops:
    """The asked line never stops at the stop: what leaves there instead."""

    stop_name: str  # as the timetable writes it
    other_departures: tuple[Departure, ...]  # of every line, as with no line given


@dataclass(frozen=True)
class DepartureBoard:
    """The departures of the next 60 minutes, soonest first, and what to warn about."""

    departures: tuple[Departure, ...]
    live_data_unavailable: bool
    timetable_may_be_out_of_date: bool
    # Whether the live feed was used, why not, and how long it took: for the log.
    live_feed_report: str = field(default="", compare=False)
    # Set only when a line was asked for that never stops at the stop.
    line_never_stops: LineNeverStops | None = None


def utc_now() -> datetime:
    """The clock. Tests replace it."""
    return datetime.now(UTC)


def line_key(line: str) -> str:
    """The form in which line numbers are compared: case and outer spaces do not count."""
    return line.strip().casefold()


def next_departures(stop: str, line: str | None = None) -> DepartureBoard:
    """The trams that leave a Kraków stop in the next 60 minutes.

    Args:
        stop: The stop's name, or a part of it that only one stop name contains.
            Case and Polish diacritics do not matter. Every platform of the
            stop is included.
        line: A line number such as "4", to list only that line.

    Returns:
        The departures, soonest first; none when no tram leaves in that time.
        Each has its line, headsign, stop name, departure time (Warsaw time),
        minutes from now and whether the time is live or from the timetable.
        `live_data_unavailable` says that every time is the timetable's because
        the live feed could not be used. `timetable_may_be_out_of_date` says
        that today's timetable could not be downloaded and an older one answered.
        `line_never_stops` is set when no trip of `line` calls at the stop on any
        date the timetable covers: it holds the stop's name and the departures of
        every line, as a call with no line gives them.

    Raises:
        UnknownStopError: `stop` selects no single stop. Its `stop_names` holds
            up to 5 names to choose from.
        TimetableUnavailableError: No timetable is cached and none could be
            downloaded.
    """
    data_dir = Settings().data_dir
    timetable = load(data_dir, utc_now().astimezone(WARSAW).date(), clock=utc_now)
    names = dict(timetable.stops())
    platforms = set(find_stop(stop, names.items()))
    # Read the clock again: the first query of a day spends a while in load(),
    # downloading, and the departures count from the time after that.
    now = utc_now()
    feed, report = fetch_live(now)

    # Yesterday's trips run past 24:00, and the 60 minutes may reach tomorrow.
    today = now.astimezone(WARSAW).date()
    days = [today + timedelta(days=offset) for offset in (-1, 0, 1)]
    active = {day: timetable.active_services(day) for day in days}
    # The calls of every line: a line that never stops here gets the others' trams.
    calls = _calls_to_list(timetable, platforms, set().union(*active.values()))

    found: list[tuple[datetime, Departure]] = []
    for day, run, live in _runs(timetable, feed, calls, active):
        at_stop = [
            (item, seconds)
            for item in live
            if item.call.stop_id in platforms
            and not item.skipped
            and (seconds := _seconds(item.call)) is not None
        ]
        if not at_stop:
            continue
        # A trip is listed once: at its last departure from the stop.
        last, seconds = max(at_stop, key=lambda pair: pair[0].call.stop_sequence)
        departs = instant(day, seconds) + (last.delay or timedelta())
        if now <= departs <= now + WINDOW:
            departure = Departure(
                line=run.line,
                headsign=run.headsign,
                stop_name=names[last.call.stop_id],
                departure_time=departs.astimezone(WARSAW),
                minutes_from_now=(departs - now) // timedelta(minutes=1),
                live=last.delay is not None,
            )
            found.append((departs, departure))

    # Sorted by the UTC time: wall-clock times repeat when the clocks go back.
    found.sort(key=lambda pair: (pair[0], pair[1].line, pair[1].headsign))
    departures = tuple(departure for _, departure in found)
    never_stops = None
    if line is not None:
        wanted = line_key(line)
        of_the_line = tuple(each for each in departures if line_key(each.line) == wanted)
        # No departure in the next 60 minutes: does the line stop here at all?
        if not of_the_line:
            services = {
                service
                for number, service in timetable.lines_at(platforms)
                if line_key(number) == wanted
            }
            if not timetable.runs_on_some_date(services):
                stop_name = min(names[platform] for platform in platforms)
                never_stops = LineNeverStops(stop_name, departures)
        departures = of_the_line
    return DepartureBoard(
        departures=departures,
        live_data_unavailable=feed is None,
        timetable_may_be_out_of_date=timetable.may_be_out_of_date,
        live_feed_report=report,
        line_never_stops=never_stops,
    )


def _calls_to_list(
    timetable: Timetable, platforms: set[str], services: set[str]
) -> dict[str, list[Call]]:
    """The calls at the stop, by trip, of the trips that could be listed."""
    calls = timetable.calls_at(platforms, services)
    # A trip that ends at the stop takes nobody anywhere.
    ending = {call.trip_id for call in calls if call.stop_sequence == call.last_sequence}
    by_trip: dict[str, list[Call]] = {}
    for call in calls:
        if call.trip_id in ending:
            continue
        by_trip.setdefault(call.trip_id, []).append(call)
    return by_trip


def _runs(
    timetable: Timetable,
    feed: LiveFeed | None,
    calls: dict[str, list[Call]],
    active: dict[date, set[str]],
) -> list[tuple[date, Call, Sequence[LiveCall]]]:
    """Each trip on each date it runs, cancelled runs left out, with its live data.

    A run is returned as its date, one of its calls (for line and headsign) and
    its calls: all of them when the feed has an update, else those at the stop.
    """
    updated = [trip_id for trip_id in calls if feed is not None and trip_id in feed.trips]
    full: dict[str, list[Call]] = {}
    # Only a trip with an update needs all its calls, to carry delays to the stop.
    for call in timetable.trip_calls(updated):
        full.setdefault(call.trip_id, []).append(call)

    runs: list[tuple[date, Call, Sequence[LiveCall]]] = []
    for trip_id, at_stop in calls.items():
        service = at_stop[0].service_id
        dates = [day for day, services in active.items() if service in services]
        updates: dict[date, TripUpdate] = {}
        if feed is not None:
            for update in feed.trips.get(trip_id, ()):
                about = run_date(update, full[trip_id], dates, feed.timestamp)
                if about is not None:
                    updates[about] = update
        for day in dates:
            found = updates.get(day)
            if found is None:
                runs.append((day, at_stop[0], [LiveCall(call, None, False) for call in at_stop]))
            elif not found.cancelled:
                runs.append((day, at_stop[0], apply_update(full[trip_id], found, day)))
    return runs


def _seconds(call: Call) -> int | None:
    """When the call leaves, by the timetable; its arrival when it gives no departure."""
    return call.departure if call.departure is not None else call.arrival
