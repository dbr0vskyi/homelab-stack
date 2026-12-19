"""The `homespeaker` command line."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from pydantic import ValidationError

from homespeaker.settings import Settings, describe

EXIT_OK = 0
EXIT_BAD_SETTINGS = 2


def _config(_: argparse.Namespace) -> int:
    try:
        settings = Settings()
    except ValidationError as error:
        # CFG-B4 and CFG-B5: name each bad variable, never echo its value.
        # `error.errors()` holds the input value, so only `loc` and `msg` are used.
        print("Invalid settings:", file=sys.stderr)
        for problem in error.errors(include_input=False, include_url=False):
            variable = ".".join(str(part) for part in problem["loc"])
            print(f"  {variable}: {problem['msg']}", file=sys.stderr)
        return EXIT_BAD_SETTINGS
    for line in describe(settings):
        print(line)
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="homespeaker", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    config = commands.add_parser("config", help="show the settings, secrets masked")
    config.set_defaults(handler=_config)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    result: int = args.handler(args)
    return result


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
