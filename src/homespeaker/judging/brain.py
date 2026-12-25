"""The brain's judging of real answers, in a thread of its own (answer-judging.spec.md).

A pass collects the answers to be judged: what the brain began and did not end,
kept answers with a new thumbs-down or bad finding, and the waiting files. It
judges them one after another within the limits of a day and a month. Nothing
waits for the thread, so no reply and no stop waits for the judge.
"""

from __future__ import annotations

import logging
import math
import threading
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager, suppress
from dataclasses import dataclass

import anthropic

from homespeaker import prompts
from homespeaker.agent_evaluation import PRICES
from homespeaker.clock import utc_now
from homespeaker.evaluation import judge
from homespeaker.judging import ledger, waiting
from homespeaker.judging.answer import judge_one
from homespeaker.judging.waiting import ChosenFor, Waiting, name_of
from homespeaker.marked.answers import Details, KeptAnswer
from homespeaker.marked.store import AnswerStore
from homespeaker.settings import Settings

PASS_SECONDS = 5.0
TIDY_SECONDS = 3600.0
# A stop waits this long for the thread: a call under way is not waited for.
_STOP_SECONDS = 0.1

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class _Candidate:
    """An answer that a pass may judge."""

    name: str
    details: Details
    answer: str
    chosen_for: ChosenFor
    markers: tuple[str, ...]  # of the kept answer's mark and finding


def pass_once(
    settings: Settings, client: anthropic.Anthropic, stopped: threading.Event | None = None
) -> None:
    """Judge what is to be judged now. It blocks for as long as the calls take.

    The first pass on a data folder notes the marks and findings that are there, and
    they choose nothing. Raises `OSError` or `ValueError` where the ledger cannot be
    read, before any call.
    """
    kept = _kept(settings)
    baseline = ledger.read_baseline(settings)
    if baseline is None:
        baseline = {marker for answer in kept.values() for marker in ledger.markers(answer)}
        ledger.write_baseline(settings, baseline)
    candidates, gone = _collect(settings, kept, baseline)
    for name in gone:
        _finish_gone(settings, name)
    if not candidates:
        return
    rubrics = judge.load_prompts()
    # Bad signs before random picks, each the oldest first.
    for candidate in sorted(
        candidates,
        key=lambda one: (one.chosen_for is ChosenFor.RANDOM, one.details.asked_at),
    ):
        if stopped is not None and stopped.is_set():
            return
        _take(settings, client, rubrics, candidate, stopped)


def _kept(settings: Settings) -> dict[str, KeptAnswer]:
    return {name_of(one.asked_at, one.way_in): one for one in AnswerStore(settings).all()}


def _waiting(settings: Settings) -> dict[str, Waiting]:
    found = {}
    for file in (settings.data_dir / waiting.FOLDER).glob("*.json"):
        # One that cannot be read is left to be deleted by its age.
        with suppress(OSError, ValueError):
            found[file.stem] = Waiting.model_validate_json(file.read_bytes())
    return found


def _collect(
    settings: Settings, kept: Mapping[str, KeptAnswer], baseline: set[str]
) -> tuple[list[_Candidate], list[str]]:
    """The answers to judge, and the names of unfinished entries whose words are gone."""
    entries = ledger.read_all(settings)
    files = _waiting(settings)

    def candidate(name: str, chosen_for: ChosenFor) -> _Candidate | None:
        """The answer of this name, with its words from wherever they are still held."""
        source: Waiting | KeptAnswer | None = files.get(name) or kept.get(name)
        if source is None:
            return None
        return _Candidate(
            name=name,
            details=Details.model_validate(source.model_dump(include=set(Details.model_fields))),
            answer=source.answer,
            chosen_for=chosen_for,
            markers=tuple(ledger.markers(kept[name])) if name in kept else (),
        )

    found: dict[str, _Candidate] = {}
    gone: list[str] = []
    for name, entry in entries.items():
        if not entry.unfinished:
            continue
        if one := candidate(name, entry.chosen_for or ChosenFor.BAD_SIGN):
            found[name] = one
        else:  # its words are gone, so it cannot be finished
            gone.append(name)

    judged = {name for name, entry in entries.items() if entry.results and not entry.unfinished}
    for name in judged & files.keys():
        _delete_waiting(settings, name)

    seen = baseline.union(*(entry.seen for entry in entries.values()))
    for name, answer in kept.items():
        new = any(bad and marker not in seen for marker, bad in ledger.markers(answer).items())
        if new and name not in found and name not in judged:
            # A waiting file's `chosen_for` wins: a random pick stays `random`.
            chosen = files[name].chosen_for if name in files else ChosenFor.BAD_SIGN
            if one := candidate(name, chosen):
                found[name] = one

    for name, file in files.items():
        if name not in found and name not in judged and (one := candidate(name, file.chosen_for)):
            found[name] = one
    return list(found.values()), gone


def _finish_gone(settings: Settings, name: str) -> None:
    """End an entry whose words are gone, from the entry read under the lock."""
    with ledger.locked(settings):
        # Read again: the rejudging command may have written a result meanwhile.
        entry = ledger.read_all(settings).get(name)
        if entry is None or not entry.unfinished:
            return
        entry.done = True
        ledger.write(settings, entry)


def _take(
    settings: Settings,
    client: anthropic.Anthropic,
    rubrics: Mapping[judge.Quality, prompts.Prompt],
    candidate: _Candidate,
    stopped: threading.Event | None,
) -> None:
    """Judge one candidate, or leave it out where a limit is reached."""
    with ledger.locked(settings):
        # Read again: the rejudging command may have judged meanwhile.
        entries = ledger.read_all(settings)
        entry = entries.get(candidate.name) or ledger.Entry(
            asked_at=candidate.details.asked_at,
            way_in=candidate.details.way_in,
            trace_id=candidate.details.trace_id,
        )
        if entry.results and not entry.unfinished:
            _delete_waiting(settings, candidate.name)
            return
        asked = {result.quality for result in entry.results}
        missing = [quality for quality in judge.QUALITIES if quality not in asked]
        if missing:
            now = utc_now()
            entry.seen = list(dict.fromkeys([*entry.seen, *candidate.markers]))
            limit = None
            # An answer that began today is counted already.
            if (
                not ledger.started_on(settings, entry, now)
                and ledger.day_count(settings, entries.values(), now) >= ledger.DAY_ANSWERS
            ):
                limit = ledger.Limit.DAY
            elif ledger.month_cost(settings, entries.values(), now) >= ledger.MONTH_DOLLARS:
                limit = ledger.Limit.MONTH
            if limit is not None:
                _leave_out(settings, entries, entry, limit)
                return
            entry.brain_started_at = entry.brain_started_at or now
            entry.done = False
            judge_one(
                settings,
                client,
                entry,
                candidate.details,
                candidate.answer,
                rubrics,
                missing,
                chosen_for=candidate.chosen_for,
                fewer_earlier=candidate.details.earlier_cut,
                stopped=stopped,
            )
            if len(entry.results) < len(judge.QUALITIES):
                return  # a stop cut it short: the next start finishes it
        entry.done = True
        ledger.write(settings, entry)
        _delete_waiting(settings, candidate.name)


def _leave_out(
    settings: Settings,
    entries: Mapping[str, ledger.Entry],
    entry: ledger.Entry,
    limit: ledger.Limit,
) -> None:
    now = utc_now()
    entry.left_out.append(ledger.LeftOut(limit=limit, at=now))
    # One that was begun is not taken up again.
    entry.done = entry.brain_started_at is not None
    ledger.write(settings, entry)
    _delete_waiting(settings, entry.name)
    count = ledger.left_out_count(settings, {**entries, entry.name: entry}.values(), limit, now)
    if limit is ledger.Limit.DAY:
        logger.info("Not judged, the day's limit is reached: %d left out today", count)
    else:
        logger.info("Not judged, the month's limit is reached: %d left out this month", count)


def _delete_waiting(settings: Settings, name: str) -> None:
    (settings.data_dir / waiting.FOLDER / f"{name}.json").unlink(missing_ok=True)


def _empty(settings: Settings) -> None:
    """Delete everything that waits to be judged. Never raises `OSError`."""
    for folder in (waiting.FOLDER, waiting.CASE_MARKS, waiting.SENT_MARKS):
        with suppress(OSError):
            for file in (settings.data_dir / folder).glob("*"):
                with suppress(OSError):
                    file.unlink(missing_ok=True)


@contextmanager
def judging(settings: Settings, client: anthropic.Anthropic) -> Iterator[None]:
    """Judge every `PASS_SECONDS` in a thread while the `with` block runs.

    With 0 case days nothing is judged and what waits is deleted. With a model that
    has no price nothing is judged, as nobody could tell what it costs.
    """
    if settings.case_days == 0:
        _empty(settings)
        yield
        return
    if settings.judge_model not in PRICES:
        logger.warning(
            "No real answer is judged: the model %s has no known price", settings.judge_model
        )
        yield
        return
    stopped = threading.Event()

    def repeat() -> None:
        tidied = -math.inf
        failing = False
        while not stopped.is_set():
            try:
                if time.monotonic() - tidied >= TIDY_SECONDS:
                    waiting.tidy(settings)
                    ledger.prune(settings, _kept(settings).keys(), utc_now())
                    tidied = time.monotonic()
                pass_once(settings, client, stopped)
                failing = False
            except Exception as error:
                # The type only: a message can hold a path or words. Once, not every pass.
                if not failing:
                    logger.warning("Judging failed: %s", type(error).__name__)
                failing = True
            stopped.wait(PASS_SECONDS)

    thread = threading.Thread(target=repeat, daemon=True)
    thread.start()
    try:
        yield
    finally:
        stopped.set()
        thread.join(_STOP_SECONDS)
