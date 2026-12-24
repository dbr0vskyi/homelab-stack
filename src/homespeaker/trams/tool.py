"""The tram departures tool (tram-departures-tool.spec.md).

The tool turns what `next_departures` returns or raises into a result the model
can read. Each result is a normal one, so the turn goes on.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from datetime import date

from homespeaker.trams.board import Departure, DepartureBoard, next_departures
from homespeaker.trams.stops import UnknownStopError
from homespeaker.trams.timetable import TimetableUnavailableError

# A busy stop has a hundred departures in an hour. The model reads all it is given
# before it answers, so only the soonest are given in full.
IN_FULL = 5

# When the tool answers for the closest stop instead of asking (TTOOL-B1). In a
# try made before this was built, 32 of 40 misheard spellings had the right stop
# at a likeness of 0.8 or more and 0.1 ahead of the next, and none had a wrong
# one there. Wrong stops came nearly always from names of two letters or from
# what was left of a short name, so those are never matched this way.
CLOSEST_LIKENESS = 0.8
CLOSEST_LEAD = 0.1
FEWEST_LETTERS = 4

INSTRUCTION = (
    "No stop has the name asked for. These are the departures of the stop with the "
    "closest name. Name that stop in the answer. If it is clearly another place, say "
    "instead that no tram stop has the name asked for."
)
# Told only that no single stop has the name, the model chose a name of the list itself
# in 7 of 10 tries with a list of one, and never when told to ask.
WHICH_STOP = (
    "No single stop has the name asked for. Ask which of these stops is meant, "
    "and do not choose one yourself:"
)
# For names that are only like the one asked for, which may be another place.
NAMES_LIKE = (
    "No stop has the name asked for. Say so and ask whether one of the stops in stop_names "
    "is meant, and do not choose one yourself. If the name asked for is clearly another "
    "place, say only that no tram stop has it."
)
# Final on purpose: told only that there is no such stop, the model tried other names.
NO_SUCH_STOP = (
    "No tram stop in the current timetable has this name or a similar one. "
    "The timetable holds only stops that trams serve now, so do not try another name."
)
# For a line that no trip brings to the stop (TTOOL-B5, TTOOL-B6). In a try made before
# this was built, the model named the next tram in all of 60 runs with these words.
NEVER_STOPS = (
    "Line {line} never stops at {stop}, and the line may have been misheard. These are the "
    "next trams of the other lines there. Say in one short sentence that line {line} does "
    "not stop there, and in another which tram leaves next, with its line, headsign and "
    "minutes."
)
NEVER_STOPS_NO_TRAM = (
    "Line {line} never stops at {stop}, and the line may have been misheard. "
    "No tram leaves that stop in the next 60 minutes."
)
# For a line that no trip runs on any date the timetable covers (ABSENT-B3, ABSENT-B4).
ABSENT = (
    "The current timetable, for {first} to {last}, has no line {line} at any stop. This tool "
    "does not know why, and the number may also have been misheard. These are the next trams "
    "of the other lines at {stop}. Say in one short sentence, with no stop in it, that line "
    "{line} is not in the current timetable at all, and in another which tram leaves {stop} "
    "next, with its line, headsign and minutes."
)
ABSENT_NO_TRAM = (
    "The current timetable, for {first} to {last}, has no line {line} at any stop. This tool "
    "does not know why, and the number may also have been misheard. No tram leaves {stop} in "
    "the next 60 minutes. Say in one short sentence, with no stop in it, that line {line} is "
    "not in the current timetable at all, and in another that no tram leaves {stop} in that "
    "time."
)
# With no departure, up to this many directions are given to be named (TTOOL-B15);
# more would make the spoken answer too long, so they are summed up (TTOOL-B17).
MOST_DIRECTIONS = 3
SAY_DIRECTIONS = "Say so for the directions given, which are where such trams run at other times."
ANY_DIRECTION = "That holds for every direction, so say 'in any direction'."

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

        A result with stop_used is for another stop, because no stop has the name
        asked for: name the stop_used stop in the answer, or, when the name asked
        for is clearly another place, say instead that no tram stop has it. When
        a result holds stop_names instead of departures, ask which of them is
        meant, and do not choose one yourself. When no stop has the name and it is
        clearly another place, say only that no tram stop has it. When a result
        says that no tram stop has the name or a similar one, do not call this
        tool with another name.

        When a line never stops at the stop, the result's message says so and the
        departures are those of the other lines.
        """
        taken: dict[str, object] = {}  # what to say when another stop is answered for
        try:
            try:
                board = departures(stop, line)
            except UnknownStopError as error:
                closest = _clearly_closest(error)
                if closest is None:
                    return _no_single_stop(error)
                board = departures(closest, line)
                taken = {
                    "name_asked_for": stop,
                    "stop_used": closest,
                    "instruction": INSTRUCTION,
                }
        except TimetableUnavailableError:
            return {"message": "The timetable is not available."}

        if board.live_feed_report:
            logger.info("Live tram feed %s", board.live_feed_report)

        never_stops = board.line_never_stops
        # A line that never stops there has no departure: the other lines' are given.
        given = board.departures if never_stops is None else never_stops.other_departures
        result: dict[str, object] = {
            **taken,
            "stop": board.stop_name,
            "departures": [_facts(departure) for departure in given[:IN_FULL]],
            **_later(given[IN_FULL:]),
            "live_data_unavailable": board.live_data_unavailable,
            "timetable_may_be_out_of_date": board.timetable_may_be_out_of_date,
        }
        absent = board.line_absent
        if never_stops is not None and absent is not None:
            # An absent line never stops there either; this says more about it.
            said = ABSENT if given else ABSENT_NO_TRAM
            result["message"] = said.format(
                line=line,
                stop=never_stops.stop_name,
                first=_date_in_words(absent.first_date),
                last=_date_in_words(absent.last_date),
            )
        elif never_stops is not None:
            said = NEVER_STOPS if given else NEVER_STOPS_NO_TRAM
            result["message"] = said.format(line=line, stop=never_stops.stop_name)
        elif not given:
            result["message"] = (
                "No tram leaves in the next 60 minutes."
                if line is None
                # Other lines may leave the stop, so the line is named.
                else f"No tram of line {line} leaves this stop in the next 60 minutes."
            )
        # The board gives directions only with no departure, so a message is set.
        if board.directions:
            few = len(board.directions) <= MOST_DIRECTIONS
            result["message"] = f"{result['message']} {SAY_DIRECTIONS if few else ANY_DIRECTION}"
            if few:
                result["directions"] = list(board.directions)
        return result

    return tram_departures


def _date_in_words(day: date) -> str:
    """A date as it is said, such as `5 April 2027`."""
    # The day is formatted apart: `%d` would give it a leading zero.
    return f"{day.day} {day:%B} {day.year}"


def _clearly_closest(error: UnknownStopError) -> str | None:
    """The stop to answer for in place of the name asked for, or `None`."""
    if sum(character.isalpha() for character in error.asked) < FEWEST_LETTERS:
        return None
    if not error.by_spelling:  # several names contain it
        return None
    name, best = error.by_spelling[0]
    second = error.by_spelling[1][1] if len(error.by_spelling) > 1 else 0.0
    # The tolerance is for binary floating point, in which 0.9 - 0.8 is below 0.1.
    rounding = 1e-9
    if best < CLOSEST_LIKENESS - rounding or best - second < CLOSEST_LEAD - rounding:
        return None
    return name


def _no_single_stop(error: UnknownStopError) -> dict[str, object]:
    """The result for a name that selects no stop and has no clearly closest one."""
    if not error.stop_names:
        return {"message": NO_SUCH_STOP}
    return {
        # `by_spelling` is filled only when no stop name contains the name.
        "message": NAMES_LIKE if error.by_spelling else WHICH_STOP,
        "stop_names": list(error.stop_names),
    }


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
