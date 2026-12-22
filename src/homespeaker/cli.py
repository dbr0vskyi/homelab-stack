"""The `homespeaker` command line."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from pydantic import ValidationError

from homespeaker.logs import configure_logging
from homespeaker.records import FailedTurn, TurnResult
from homespeaker.redaction import redacted_logs
from homespeaker.settings import Settings, describe
from homespeaker.trams import TimetableUnavailableError, UnknownStopError, next_departures

EXIT_OK = 0
EXIT_MODEL_FAILED = 1
EXIT_EVALUATION_FAILED = 1
EXIT_NO_TIMETABLE = 1
EXIT_BAD_SETTINGS = 2  # also wrong arguments, as argparse uses 2 for those
EXIT_UNKNOWN_STOP = 2


def _load_settings() -> Settings | None:
    """Read the settings, or name the variables that are not valid and return `None`."""
    try:
        settings = Settings()
    except ValidationError as error:
        # CFG-B4 and CFG-B5: name each bad variable, never echo its value.
        # `error.errors()` holds the input value, so only `loc` and `msg` are used.
        print("Invalid settings:", file=sys.stderr)
        for problem in error.errors(include_input=False, include_url=False):
            variable = ".".join(str(part) for part in problem["loc"])
            print(f"  {variable}: {problem['msg']}", file=sys.stderr)
        return None
    configure_logging(settings.log_level)
    return settings


def _config(_: argparse.Namespace) -> int:
    settings = _load_settings()
    if settings is None:
        return EXIT_BAD_SETTINGS
    for line in describe(settings):
        print(line)
    return EXIT_OK


def _ask(args: argparse.Namespace) -> int:
    # Imported here: the Claude SDK and OpenTelemetry take about 0.6 seconds to load,
    # and `trams next` has to end within half a second (TRAM-B31).
    from homespeaker.agent import ModelCallError, default_tools, make_client, run_turn
    from homespeaker.tracing import send_trace

    settings = _load_settings()
    if settings is None:
        return EXIT_BAD_SETTINGS
    if settings.anthropic_api_key is None:
        print("Missing setting: ANTHROPIC_API_KEY", file=sys.stderr)
        return EXIT_BAD_SETTINGS
    question: str = args.question
    if not question.strip():
        print("The question is empty.", file=sys.stderr)
        return EXIT_BAD_SETTINGS
    # CFG-B5: a library or a tool may log a line that holds a key.
    with redacted_logs(settings):
        turn: TurnResult | FailedTurn
        try:
            turn = run_turn(
                question,
                settings=settings,
                client=make_client(settings),
                tools=default_tools(settings),
            )
        except ModelCallError as error:
            turn = error.turn
            print(f"Model call failed: {error}", file=sys.stderr, flush=True)
            exit_code = EXIT_MODEL_FAILED
        else:
            # Without `flush`, text for a pipe stays in a buffer until the program ends.
            print(turn.answer, flush=True)
            exit_code = EXIT_OK
        # AGT-B24: last, because sending may take seconds and nobody should wait for it.
        send_trace(question, turn, settings)
    return exit_code


def _eval(args: argparse.Namespace) -> int:
    # Imported here for the same reason as in `_ask` (TRAM-B31).
    from homespeaker.agent import INSTRUCTIONS_PATH, make_client
    from homespeaker.agent_evaluation import (
        CASES_PATH,
        REPORT_PATH,
        answer_function,
        comparison_to_text,
    )
    from homespeaker.evaluation.cases import CaseFileError, load_cases
    from homespeaker.evaluation.report import compare, passes, read_report, to_text, write_report
    from homespeaker.evaluation.runner import run_cases

    settings = _load_settings()
    if settings is None:
        return EXIT_BAD_SETTINGS
    if settings.anthropic_api_key is None:
        print("Missing setting: ANTHROPIC_API_KEY", file=sys.stderr)
        return EXIT_BAD_SETTINGS

    # Read before anything is run or written: the path may name the report file
    # that this evaluation writes over.
    earlier_path: Path | None = args.compare
    earlier = None
    if earlier_path is not None:
        try:
            earlier = read_report(earlier_path)
        except ValidationError as error:
            # Without the input: the path may name a file that holds a key.
            cause = error.errors(include_input=False, include_url=False)[0]["msg"]
            print(f"Cannot read the report {earlier_path}: {cause}", file=sys.stderr)
            return EXIT_BAD_SETTINGS
        except (OSError, UnicodeDecodeError) as error:
            print(f"Cannot read the report {earlier_path}: {error}", file=sys.stderr)
            return EXIT_BAD_SETTINGS
    try:
        cases = load_cases(CASES_PATH)
    except (OSError, CaseFileError) as error:
        print(f"Cannot load the case file {CASES_PATH}: {error}", file=sys.stderr)
        return EXIT_BAD_SETTINGS
    try:
        REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        print(f"Cannot make the reports folder {REPORT_PATH.parent}: {error}", file=sys.stderr)
        return EXIT_BAD_SETTINGS
    instructions = INSTRUCTIONS_PATH.read_text(encoding="utf-8")

    with redacted_logs(settings):
        report = run_cases(
            cases,
            answer_function(settings, make_client(settings)),
            model=settings.llm_model,
            instructions=instructions,
        )
    print(to_text(report), end="")
    comparison = None
    if earlier is not None and earlier_path is not None:
        comparison = compare(earlier, report)
        print(comparison_to_text(comparison, earlier_path), end="")
    # So that the report is out before a message about the file (stderr).
    sys.stdout.flush()
    try:
        write_report(report, REPORT_PATH)
    except OSError as error:
        print(f"Cannot write the report {REPORT_PATH}: {error}", file=sys.stderr)
    # AEV-B10: every case has to pass.
    passed = passes(report, threshold=1, comparison=comparison)
    return EXIT_OK if passed else EXIT_EVALUATION_FAILED


def _voice_check(args: argparse.Namespace) -> int:
    settings = _load_settings()
    if settings is None:
        return EXIT_BAD_SETTINGS
    if settings.anthropic_api_key is None:
        print("Missing setting: ANTHROPIC_API_KEY", file=sys.stderr)
        return EXIT_BAD_SETTINGS
    # Imported here for the same reason as in `_ask` (TRAM-B31). Pipecat logs with
    # loguru as soon as it is imported, so loguru is redirected first.
    from homespeaker.logs import forward_loguru

    forward_loguru()
    from homespeaker.voice.audio import AudioFileError
    from homespeaker.voice.check import Outcome, check_recording

    with redacted_logs(settings):
        try:
            outcome = check_recording(args.file, settings)
        except AudioFileError as error:
            print(f"{error}", file=sys.stderr)
            return EXIT_BAD_SETTINGS
    return EXIT_OK if outcome is Outcome.ANSWERED else EXIT_MODEL_FAILED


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
    ask = commands.add_parser("ask", help="answer a question with the text agent")
    ask.add_argument("question", help="the question, in quotes")
    ask.set_defaults(handler=_ask)
    evaluate = commands.add_parser("eval", help="measure the text agent on the golden cases")
    evaluate.add_argument(
        "--compare", type=Path, metavar="PATH", help="also compare with an earlier JSON report"
    )
    evaluate.set_defaults(handler=_eval)
    voice_check = commands.add_parser(
        "voice-check", help="run a recording through speech-to-text, the agent and speech"
    )
    voice_check.add_argument("file", type=Path, help="a 16-bit PCM WAV file of a question")
    voice_check.set_defaults(handler=_voice_check)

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
