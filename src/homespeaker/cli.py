"""The `homespeaker` command line."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from pydantic import ValidationError

from homespeaker.agent import ModelCallError, default_tools, make_client, run_turn
from homespeaker.records import FailedTurn, TurnResult
from homespeaker.redaction import redacted_logs
from homespeaker.settings import Settings, describe
from homespeaker.tracing import send_trace

EXIT_OK = 0
EXIT_MODEL_FAILED = 1
EXIT_BAD_SETTINGS = 2  # also wrong arguments, as argparse uses 2 for those


def _load_settings() -> Settings | None:
    """Read the settings, or print what is wrong with them and return `None`."""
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


def _ask(args: argparse.Namespace) -> int:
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="homespeaker", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    config = commands.add_parser("config", help="show the settings, secrets masked")
    config.set_defaults(handler=_config)
    ask = commands.add_parser("ask", help="answer a question with the text agent")
    ask.add_argument("question", help="the question, in quotes")
    ask.set_defaults(handler=_ask)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    result: int = args.handler(args)
    return result


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
