"""The `homespeaker` command line."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from pydantic import ValidationError

from homespeaker.settings import Settings, describe
from homespeaker.trams import TimetableUnavailableError, UnknownStopError, next_departures

EXIT_OK = 0
EXIT_NO_TIMETABLE = 1
EXIT_BAD_SETTINGS = 2
EXIT_UNKNOWN_STOP = 2  # argparse uses 2 for usage errors too


def _load_settings() -> Settings | None:
    """The settings, or `None` after naming the variables that are not valid."""
    try:
        return Settings()
    except ValidationError as error:
        # CFG-B4 and CFG-B5: name each bad variable, never echo its value.
        # `error.errors()` holds the input value, so only `loc` and `msg` are used.
        print("Invalid settings:", file=sys.stderr)
        for problem in error.errors(include_input=False, include_url=False):
            variable = ".".join(str(part) for part in problem["loc"])
            print(f"  {variable}: {problem['msg']}", file=sys.stderr)
        return None


def _config(_: argparse.Namespace) -> int:
    settings = _load_settings()
    if settings is None:
        return EXIT_BAD_SETTINGS
    for line in describe(settings):
        print(line)
    return EXIT_OK


def _trams_next(args: argparse.Namespace) -> int:
    # Report a bad setting here, before the function reads the settings itself.
    if _load_settings() is None:
        return EXIT_BAD_SETTINGS
    try:
        board = next_departures(args.stop, args.line)
    except UnknownStopError as error:
        print(
            f"Unknown stop: {error.asked}. Stop names that match or are closest:",
            file=sys.stderr,
        )
        for name in error.stop_names:
            print(f"  {name}", file=sys.stderr)
        return EXIT_UNKNOWN_STOP
    except TimetableUnavailableError:
        print("The timetable is not available.", file=sys.stderr)
        return EXIT_NO_TIMETABLE

    for departure in board.departures:
        source = "live" if departure.live else "scheduled"
        print(
            f"{departure.line:>3}  {departure.headsign}  {departure.minutes_from_now} min  {source}"
        )
    if not board.departures:
        print("No departure in the next 60 minutes.")
    if board.live_data_unavailable:
        print("Live data is unavailable.")
    if board.timetable_may_be_out_of_date:
        print("The timetable may be out of date.")
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="homespeaker", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    config = commands.add_parser("config", help="show the settings, secrets masked")
    config.set_defaults(handler=_config)

    trams = commands.add_parser("trams", help="Kraków tram departures")
    tram_commands = trams.add_subparsers(dest="trams_command", required=True)
    upcoming = tram_commands.add_parser("next", help="the next trams from a stop")
    upcoming.add_argument("stop", help='stop name; quote a name with spaces, as "Rondo Mogilskie"')
    upcoming.add_argument("--line", help="list only this line")
    upcoming.set_defaults(handler=_trams_next)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    result: int = args.handler(args)
    return result


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
