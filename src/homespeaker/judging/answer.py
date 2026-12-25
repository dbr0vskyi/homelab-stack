"""The judging of one real answer (answer-judging.spec.md, feedback-recording.spec.md).

The brain and the rejudging command both come here: each quality is one call of
the judge, whose result goes into the ledger, the journal, the history and onto
the answer's trace. Everything blocks, the call for as long as the model takes.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Mapping, Sequence

import anthropic

from homespeaker import prompts
from homespeaker.clock import utc_now
from homespeaker.conversation import Exchange
from homespeaker.costs import calls_cost
from homespeaker.evaluation import judge
from homespeaker.evaluation.interface import ToolCall
from homespeaker.feedback import annotations as trace_annotations
from homespeaker.feedback import history
from homespeaker.journal import Journal
from homespeaker.judging import ledger
from homespeaker.judging.waiting import ChosenFor
from homespeaker.marked.answers import Details
from homespeaker.records import ModelCall
from homespeaker.settings import Settings


def to_judge(details: Details, answer: str) -> judge.ToJudge:
    """What the judge is given of an answer: nothing of how the person reacted."""
    # An answer that was read aloud is judged by the words read, or whole where
    # no sentence of it was sent whole.
    spoken = details.spoken is not None
    return judge.ToJudge(
        question=details.question,
        answer=details.spoken or answer,
        spoken=spoken,
        earlier=[Exchange(one.question, one.answer) for one in details.earlier],
        asked_at=details.asked_at,
        tool_calls=None
        if details.tool_calls is None
        else [
            ToolCall(call.name, call.arguments, None if call.result_cut else call.result)
            for call in details.tool_calls
        ],
    )


def judge_one(
    settings: Settings,
    client: anthropic.Anthropic,
    entry: ledger.Entry,
    details: Details,
    answer: str,
    rubrics: Mapping[judge.Quality, prompts.Prompt],
    qualities: Sequence[judge.Quality],
    *,
    chosen_for: ChosenFor,
    fewer_earlier: bool,
    stopped: threading.Event | None = None,
    given: judge.ToJudge | None = None,
) -> None:
    """Ask the judge about each of `qualities` and record what it gives.

    The judge gets what `to_judge` makes of the details, or `given` in its place:
    a trace knows less of an answer than its details say. The entry is written
    before the first call: where it cannot be (`OSError`), no call is made, so
    that nothing is paid for that is not counted.
    """
    entry.chosen_for = chosen_for
    ledger.write(settings, entry)
    what = to_judge(details, answer) if given is None else given
    journal = Journal(settings)
    for quality in qualities:
        if stopped is not None and stopped.is_set():
            return
        started = time.time_ns()
        outcome = judge.ask(client, settings.judge_model, quality, rubrics[quality], what)
        calls = []
        if outcome.tokens is not None:  # else no reply came, and nothing is billed
            calls = [
                ModelCall(
                    outcome.model,
                    outcome.tokens.input_tokens,
                    outcome.tokens.output_tokens,
                    started,
                    time.time_ns(),
                )
            ]
        entry.results.append(
            ledger.Result(
                quality=quality,
                model=outcome.model,
                prompt_version=outcome.prompt_version,
                verdict=outcome.verdict,
                cost=calls_cost(calls),
                at=utc_now(),
            )
        )
        ledger.write(settings, entry)
        journal.record(details.way_in.value, calls, judge=True)
        history.add(
            settings,
            history.Line(
                asked_at=details.asked_at,
                way_in=details.way_in,
                name=quality,
                verdict=outcome.verdict or "error",
                chosen_for=chosen_for,
                judge_model=outcome.model,
                prompt_version=outcome.prompt_version,
                prompts=details.prompts,
                models=details.models,
                fewer_earlier=fewer_earlier,
            ),
        )
        annotation = trace_annotations.result(
            details.trace_id,
            outcome,
            chosen_for=chosen_for,
            fewer_earlier=fewer_earlier,
            settings=settings,
        )
        trace_annotations.record(settings, annotation, details.asked_at)
