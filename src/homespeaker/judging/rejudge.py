"""`homespeaker rejudge`: judge the real answers that Phoenix holds (answer-judging.spec.md).

The answers of a time are read from their traces. The command says how many calls
it would make and what they cost at most, asks, and then judges one answer after
another until the month's limit. It writes the same ledger as the brain, but its
answers count towards no day. Everything blocks.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime

import anthropic

from homespeaker import prompts
from homespeaker.agent_evaluation import PRICES
from homespeaker.clock import utc_now
from homespeaker.costs import calls_cost
from homespeaker.evaluation import judge
from homespeaker.feedback import annotations as trace_annotations
from homespeaker.journal import Usage
from homespeaker.judging import ledger, traces
from homespeaker.judging.answer import judge_one
from homespeaker.judging.waiting import ChosenFor, name_of
from homespeaker.marked.answers import Details, KeptAnswer
from homespeaker.marked.store import AnswerStore
from homespeaker.phoenix_http import failure_reason
from homespeaker.settings import Settings

EXIT_OK = 0
EXIT_FAILED = 1  # Phoenix or the ledger cannot be used, or a call failed
EXIT_BAD_SETTINGS = 2
# Added to the bytes of a call's texts, for what the API puts around them.
_SPARE_TOKENS = 1000

_Rubrics = Mapping[judge.Quality, prompts.Prompt]


@dataclass(frozen=True)
class _Found:
    """One answer of a trace, with the qualities that are still to be asked."""

    answer: traces.Answer
    qualities: list[judge.Quality]


def run(
    settings: Settings,
    client: anthropic.Anthropic,
    start: datetime,
    end: datetime,
    *,
    yes: bool,
) -> int:
    """Judge the real answers of the traces from `start` to before `end`."""
    if settings.case_days == 0:
        print("No answer is judged while SPEAKER_CASE_DAYS is 0.", file=sys.stderr)
        return EXIT_BAD_SETTINGS
    model = settings.judge_model
    if model not in PRICES:
        print(f"No answer is judged: the price of {model} is not known.", file=sys.stderr)
        return EXIT_BAD_SETTINGS
    try:
        rubrics = judge.load_prompts()
    except (OSError, UnicodeDecodeError) as error:
        print(f"Cannot read a prompt of the judge: {error}", file=sys.stderr)
        return EXIT_BAD_SETTINGS
    try:
        answers = traces.answers(settings, start, end)
    except Exception as error:
        # Never the message: it can hold the key or what the traces hold.
        print(f"Cannot read the traces: {failure_reason(error)}", file=sys.stderr)
        return EXIT_FAILED
    try:
        entries = ledger.read_all(settings)
    except (OSError, ValueError) as error:
        print(f"Cannot read what was judged: {type(error).__name__}", file=sys.stderr)
        return EXIT_FAILED
    kept = {one.trace_id: one for one in AnswerStore(settings).all() if one.trace_id is not None}
    found = []
    for answer in sorted(answers, key=lambda one: one.asked_at):
        entry = _entry_of(entries, kept.get(answer.trace_id), answer)
        if qualities := _missing(model, rubrics, entry):
            found.append(_Found(answer, qualities))
    if not found:
        print("No answer to judge.")
        return EXIT_OK

    calls = sum(len(one.qualities) for one in found)
    print(f"Judge model: {model}. Answers to judge: {len(found)}. Calls to make: {calls}.")
    # `flush` so that this is read before the question and the calls.
    print(f"At most ${_most(model, rubrics, found):.2f}.", flush=True)
    if not yes and not _agreed():
        print("Nothing was judged.")
        return EXIT_OK
    return _judge(settings, client, rubrics, found, kept)


def _judge(
    settings: Settings,
    client: anthropic.Anthropic,
    rubrics: _Rubrics,
    found: Sequence[_Found],
    kept: Mapping[str, KeptAnswer],
) -> int:
    """Judge the answers found, one at a time under the lock of the ledger."""
    model = settings.judge_model
    results: list[ledger.Result] = []
    exit_code = EXIT_OK
    for number, one in enumerate(found):
        answer = one.answer
        try:
            with ledger.locked(settings):
                # Read again: the brain may have judged meanwhile.
                entries = ledger.read_all(settings)
                if ledger.month_cost(settings, entries.values(), utc_now()) >= ledger.MONTH_DOLLARS:
                    print(f"The month's limit is reached. Answers left: {len(found) - number}.")
                    break
                known = kept.get(answer.trace_id)
                entry = _entry_of(entries, known, answer)
                qualities = _missing(model, rubrics, entry)
                if not qualities:
                    continue
                if entry is None:
                    asked_at = answer.asked_at if known is None else known.asked_at
                    entry = ledger.Entry(asked_at=asked_at, way_in=answer.way_in)
                entry.trace_id = answer.trace_id
                before = len(entry.results)
                chosen_for = (entry.chosen_for if before else None) or ChosenFor.REJUDGED
                judge_one(
                    settings,
                    client,
                    entry,
                    _details(entry, answer),
                    answer.answer,
                    rubrics,
                    qualities,
                    chosen_for=chosen_for,
                    # Fewer than all earlier exchanges unless the trace says that the
                    # assistant was given none: a background task never had any, and
                    # an older trace holds no number.
                    fewer_earlier=not answer.background
                    and (answer.earlier is None or answer.earlier > 0),
                    given=_to_judge(answer),
                )
                results += entry.results[before:]
        except (OSError, ValueError) as error:
            print(f"Cannot keep what is judged: {type(error).__name__}", file=sys.stderr)
            exit_code = EXIT_FAILED
            break
    # Once: what Phoenix does not take now, the brain sends later.
    trace_annotations.Sender(settings).send()
    print(f"Cost: ${sum(result.cost for result in results):.4f}")
    failed = sum(result.verdict is None for result in results)
    if failed:
        print(f"{failed} of {len(results)} calls failed.")
        exit_code = EXIT_FAILED
    return exit_code


def _entry_of(
    entries: Mapping[str, ledger.Entry], known: KeptAnswer | None, answer: traces.Answer
) -> ledger.Entry | None:
    """The ledger entry of an answer: by its trace, else by the key of its kept answer."""
    entry = ledger.of_trace(entries.values(), answer.trace_id)
    if entry is None and known is not None:
        entry = entries.get(name_of(known.asked_at, known.way_in))
    return entry


def _missing(model: str, rubrics: _Rubrics, entry: ledger.Entry | None) -> list[judge.Quality]:
    """The qualities with no verdict from this model and prompt version."""
    judged = {
        result.quality
        for result in ([] if entry is None else entry.results)
        if result.verdict is not None
        and result.model == model
        and result.prompt_version == rubrics[result.quality].version
    }
    return [quality for quality in judge.QUALITIES if quality not in judged]


def _details(entry: ledger.Entry, answer: traces.Answer) -> Details:
    """What the history and the annotations take of an answer."""
    return Details(
        asked_at=entry.asked_at,
        way_in=answer.way_in,
        question=answer.question,
        tool_calls=None,
        prompts=answer.prompts,
        models=answer.models,
        trace_id=answer.trace_id,
    )


def _to_judge(answer: traces.Answer) -> judge.ToJudge:
    """What the judge is given of an answer: what its trace holds."""
    return judge.ToJudge(
        question=answer.question,
        answer=answer.answer,
        spoken=answer.spoken,
        earlier=None,
        asked_at=answer.asked_at,
        tool_calls=answer.tool_calls,
    )


def _most(model: str, rubrics: _Rubrics, found: Sequence[_Found]) -> float:
    """The most the calls can cost, in US dollars.

    A token holds at least one byte, so the bytes of what a call sends are more
    than its input tokens, and no reply is longer than `MAX_TOKENS`.
    """
    schema = json.dumps(judge.Judgement.model_json_schema())
    usage = []
    for one in found:
        what = _to_judge(one.answer)
        for quality in one.qualities:
            # The judge's own function, so that the count is of exactly what is sent.
            data = judge._data(quality, what)
            sent = (rubrics[quality].text + data + schema).encode()
            usage.append(
                Usage(
                    model=model,
                    input_tokens=len(sent) + _SPARE_TOKENS,
                    output_tokens=judge.MAX_TOKENS,
                )
            )
    return calls_cost(usage)


def _agreed() -> bool:
    try:
        return input("Go on? [y/N] ") in ("y", "yes")
    except EOFError:
        return False
