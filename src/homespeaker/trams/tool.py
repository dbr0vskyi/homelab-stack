"""The tram departures tool (AGT-B28 to AGT-B33).

The tool turns what `next_departures` returns or raises into a result the model
can read. Each result is a normal one, so the turn goes on.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence

from homespeaker.trams.board import Departure, DepartureBoard, next_departures
from homespeaker.trams.stops import UnknownStopError
from homespeaker.trams.timetable import TimetableUnavailableError

# A busy stop has a hundred departures in an hour. The model reads all it is given
# before it answers, so only the soonest are given in full.
IN_FULL = 5

logger = logging.getLogger(__name__)


def tram_departures_tool(
    departures: Callable[[str, str | None], DepartureBoard] = next_departures,
) -> Callable[..., dict[str, object]]:
    """Make the tool. A test or an evaluation passes its own `departures`."""

    # The model sees this inner function's name and docstring.
    def tram_departures(stop: str, line: str | None = None) -> dict[str, object]:
        """Get the next trams that leave a Kraków stop in the next 60 minutes.

        Give the stop as the person said it, and a line only when one was named.
        Each departure holds its line, headsign, departure time, minutes from
        now until it leaves and whether that time is live or scheduled. At a busy
        stop only the soonest are in full: later_departures holds the minutes
        from now of all the others by line, and last_departure the last of all.
        """
        try:
            board = departures(stop, line)
        except UnknownStopError as error:
            if not error.stop_names:
                return {"message": "The timetable has no stop with this name or a similar one."}
            return {
                "message": "No single stop has the name asked for. "
                "Stop names that match or are closest:",
                "stop_names": list(error.stop_names),
            }
        except TimetableUnavailableError:
            return {"message": "The timetable is not available."}

        if board.live_feed_report:
            logger.info("Live tram feed %s", board.live_feed_report)

        result: dict[str, object] = {
            "departures": [_facts(departure) for departure in board.departures[:IN_FULL]],
            **_later(board.departures[IN_FULL:]),
            "live_data_unavailable": board.live_data_unavailable,
            "timetable_may_be_out_of_date": board.timetable_may_be_out_of_date,
        }
        if not board.departures:
            result["message"] = (
                "No tram leaves in the next 60 minutes."
                if line is None
                # Other lines may leave the stop, so the line is named.
                else f"No tram of line {line} leaves this stop in the next 60 minutes."
            )
        return result

    return tram_departures


def _later(departures: Sequence[Departure]) -> dict[str, object]:
    """The departures after the soonest ones, in few words; empty when there are none."""
    if not departures:
        return {}
    minutes: dict[tuple[str, str], list[int]] = {}
    for departure in departures:
        minutes.setdefault((departure.line, departure.headsign), []).append(
            departure.minutes_from_now
        )
    return {
        "later_departures": [
            {"line": line, "headsign": headsign, "minutes_from_now": times}
            for (line, headsign), times in minutes.items()
        ],
        "last_departure": _facts(departures[-1]),
    }


def _facts(departure: Departure) -> dict[str, object]:
    """What the model is told about one departure."""
    return {
        "line": departure.line,
        "headsign": departure.headsign,
        "departure_time": departure.departure_time.strftime("%H:%M"),
        "minutes_from_now": departure.minutes_from_now,
        "time_is": "live" if departure.live else "scheduled",
    }
