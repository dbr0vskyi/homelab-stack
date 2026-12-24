"""Tram departures: the next trams from a Kraków stop (tram-departures.spec.md).

The timetable and the live feed are ZTP Kraków's public GTFS feeds.
"""

from homespeaker.trams.board import (
    Departure,
    DepartureBoard,
    LineAbsent,
    LineNeverStops,
    next_departures,
)
from homespeaker.trams.stops import UnknownStopError
from homespeaker.trams.timetable import TimetableUnavailableError

__all__ = [
    "Departure",
    "DepartureBoard",
    "LineAbsent",
    "LineNeverStops",
    "TimetableUnavailableError",
    "UnknownStopError",
    "next_departures",
]
