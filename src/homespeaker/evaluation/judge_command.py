"""What `homespeaker judge` and `homespeaker judge-check` do and print.

See model-judge.spec.md and judge-check.spec.md. `cli.py` reads the settings and
makes the client; the rest is here.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

import anthropic
from pydantic import ValidationError

from homespeaker.agent_evaluation import PRICES
from homespeaker.costs import calls_cost
from homespeaker.evaluation import judge, judge_check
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
EXIT_FAILED = 1  # a call or a write failed, or a made-up case was judged wrong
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


def check_judge(
    settings: Settings, client: anthropic.Anthropic, *, kept_aside: bool, twice: bool
) -> int:
    """Measure the judge on one part of the rated answers and show how it did.

    The tuning part, the default, is judged with the made-up cases and shows each
    disagreement. The part kept aside shows totals only, and they are stored, so
    that one rubric is measured on it once. A stored result belongs to the answers,
    the model and the rubric it was measured with.
    """
    model = settings.judge_model
    part: judge_check.Part = "kept aside" if kept_aside else "tuning"
    # Everything is read before the first call, so that a mistake costs nothing.
    try:
        answers = judge_check.load_all_answers()
        cases = judge_check.load_cases()
        ratings = judge_check.load_ratings(answers)
        rubrics = judge.load_prompts()
        stored = judge_check.read_stored() if kept_aside else ()
        of_part = [answer for answer in answers if answer.part == part]
        fingerprint = judge_check.fingerprint(of_part)
        found = {
            quality: judge_check.stored_for(
                stored, quality, model, rubrics[quality].version, fingerprint
            )
            for quality in judge_check.RATED_QUALITIES
        }
        to_be_judged = [quality for quality, result in found.items() if result is None]
        # Not needed when all is stored: nothing is compared with the ratings then.
        if to_be_judged:
            judge_check.require_ratings(of_part, ratings)
    except judge_check.CheckFileError as error:
        print(error, file=sys.stderr)
        return EXIT_BAD_INPUT
    except (OSError, UnicodeDecodeError) as error:
        print(f"Cannot read a prompt of the judge: {error}", file=sys.stderr)
        return EXIT_BAD_INPUT

    items = judge_check.answer_items(of_part, ratings, to_be_judged)
    if not kept_aside:
        items += judge_check.case_items(cases)
    print(f"Judge model: {model}. Calls to make: {len(items) * (2 if twice else 1)}.", flush=True)
    judged: list[judge_check.Judged] = []
    for item in items:
        ask = (client, model, item.quality, rubrics[item.quality], item.what)
        first = judge.ask(*ask)
        judged.append(judge_check.Judged(item, first, judge.ask(*ask) if twice else None))
    outcomes = [one for pair in judged for one in (pair.first, pair.second) if one is not None]

    added: list[judge_check.QualityTotals] = []
    for quality, result in found.items():
        source = "stored result"
        if result is None:
            source = "judged now"
            result = judge_check.totals_of(
                quality,
                model,
                rubrics[quality].version,
                fingerprint,
                [ratings[answer.id] for answer in of_part],
                judged,
            )
            # A quality with no call, all of it `unsure`, has nothing to keep.
            if any(one.item.quality == quality for one in judged):
                added.append(result)
        _print_totals(result, source)

    wrong = judge_check.wrong_cases(judged)
    if not kept_aside:  # a line about one answer is shown for the tuning part only
        _print_disagreements(judge_check.disagreements(judged))
        _print_wrong_cases(wrong)
    if twice and judged:
        changed, pairs = judge_check.changed_pairs(judged)
        print(f"Changed verdicts: {changed} of {pairs}")
    print(_cost_line(model, outcomes))
    failed = sum(outcome.error is not None for outcome in outcomes)
    if failed:
        print(f"{failed} of {len(outcomes)} calls failed.")

    exit_code = EXIT_FAILED if failed or wrong else EXIT_OK
    # Only a run with no failed call is stored, so that it can be asked anew.
    if kept_aside and added and not failed:
        path = judge_check.KEPT_ASIDE_PATH
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            # Read again: another run may have stored its result during the calls.
            replace_file(path, judge_check.store_text(judge_check.read_stored(), added))
        except (OSError, judge_check.CheckFileError) as error:
            print(f"Cannot store the result {path}: {error}", file=sys.stderr)
            exit_code = EXIT_FAILED
    return exit_code


def _print_totals(totals: judge_check.QualityTotals, source: str) -> None:
    print(f"{totals.quality} ({source}, {totals.model}, prompt {totals.prompt_version})")
    print(_share_line("accepted passed", totals.accepted))
    print(_share_line("rejected failed", totals.rejected))
    print(f"  unsure: {totals.unsure}")


def _share_line(name: str, group: judge_check.Group) -> str:
    """`unknown` and `error` are verdicts that are neither, so they are not in the share."""
    total = group.agreed + group.disagreed
    share = ""
    if total:
        low, high = judge_check.wilson_interval(group.agreed, total)
        share = f", share {group.agreed / total:.2f}, 95% interval {low:.2f} to {high:.2f}"
    counts = f"{group.agreed} of {total}"
    return f"  {name}: {counts}{share}; unknown {group.unknown}, error {group.error}"


def _print_disagreements(listed: Sequence[judge_check.Judged]) -> None:
    print("Disagreements:")
    for one in listed:
        opinion = one.item.opinion
        if opinion is None:  # a made-up case, which no disagreement is about
            continue
        item = one.item
        print(f"  {item.id} {item.quality}: got {one.first.verdict}, rated {opinion.rating}")
        if opinion.reason is not None:
            print(f"    your reason: {opinion.reason}")
        print(f"    the judge: {one.first.explanation}")
    if not listed:
        print("  none")


def _print_wrong_cases(wrong: Sequence[judge_check.Judged]) -> None:
    print("Made-up cases got wrong:")
    for one in wrong:
        got = one.first.verdict or f"no verdict ({one.first.error})"
        print(f"  {one.item.id}: expected {one.item.expect}, got {got}")
    if not wrong:
        print("  none")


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
