"""What `homespeaker judge` does and prints (model-judge.spec.md).

`cli.py` reads the settings and makes the client; the rest is here.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

import anthropic
from pydantic import ValidationError

from homespeaker.agent_evaluation import PRICES
from homespeaker.costs import calls_cost
from homespeaker.evaluation import judge
from homespeaker.evaluation.judge_report import (
    is_answered,
    replace_file,
    set_judge_scores,
    to_judge,
)
from homespeaker.evaluation.report import read_report
from homespeaker.journal import Usage
from homespeaker.settings import Settings

EXIT_OK = 0
EXIT_FAILED = 1  # a call or a write failed
EXIT_BAD_INPUT = 2


def judge_file(settings: Settings, client: anthropic.Anthropic, path: Path) -> int:
    """Score every answered run of the report at `path` and write it back there."""
    try:
        report = read_report(path)
    except ValidationError as error:
        # Without the input: the path may name a file that holds a key.
        cause = error.errors(include_input=False, include_url=False)[0]["msg"]
        print(f"Cannot read the report {path}: {cause}", file=sys.stderr)
        return EXIT_BAD_INPUT
    except (OSError, UnicodeDecodeError) as error:
        print(f"Cannot read the report {path}: {error}", file=sys.stderr)
        return EXIT_BAD_INPUT
    # All three before the first call, so that one that cannot be read costs nothing.
    try:
        rubrics = judge.load_prompts()
    except (OSError, UnicodeDecodeError) as error:
        print(f"Cannot read a prompt of the judge: {error}", file=sys.stderr)
        return EXIT_BAD_INPUT

    model = settings.judge_model
    answered = sum(is_answered(run) for case in report.cases for run in case.runs)
    # `flush` so that this is read before the calls, which take a while, begin.
    print(
        f"Judge model: {model}. Calls to make: {answered * len(judge.QUALITIES)}.",
        flush=True,
    )
    outcomes: list[judge.Outcome] = []
    for case in report.cases:
        for run in case.runs:
            of_run: list[judge.Outcome] = []
            if is_answered(run):
                what = to_judge(report, case, run)
                of_run = [
                    judge.ask(client, model, quality, rubrics[quality], what)
                    for quality in judge.QUALITIES
                ]
            set_judge_scores(run, [judge.score_of(outcome) for outcome in of_run])
            outcomes += of_run
    print(_cost_line(model, outcomes))

    exit_code = EXIT_OK
    try:
        # `exclude_unset`: an older report gains no field that it did not have.
        replace_file(path, report.model_dump_json(indent=2, exclude_unset=True))
    except OSError as error:
        print(f"Cannot write the report {path}: {error}", file=sys.stderr)
        exit_code = EXIT_FAILED
    failed = sum(outcome.error is not None for outcome in outcomes)
    if failed:
        print(f"{failed} of {len(outcomes)} calls failed.")
        exit_code = EXIT_FAILED
    return exit_code


def _cost_line(model: str, outcomes: Sequence[judge.Outcome]) -> str:
    """What the replies cost at the held prices. A call with no reply has no tokens."""
    if model not in PRICES:
        return f"Cost: not known (no price is held for {model})"
    used = [
        Usage(
            model=model,
            input_tokens=outcome.tokens.input_tokens,
            output_tokens=outcome.tokens.output_tokens,
        )
        for outcome in outcomes
        if outcome.tokens is not None
    ]
    return f"Cost: ${calls_cost(used):.4f}"
