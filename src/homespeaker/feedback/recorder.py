"""The brain's recording of marks and findings (feedback-recording.spec.md).

The bot, the gateway and the commands change the kept answers. This compares them
with what it saw last, in `feedback/seen.json`, and records each difference: a
line of the history and an annotation on the answer's trace. It runs in a thread
of its own, so that nothing waits for Phoenix.
"""

from __future__ import annotations

import logging
import math
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from datetime import datetime, timedelta
from functools import partial

from pydantic import AwareDatetime, BaseModel, TypeAdapter

from homespeaker.feedback import annotations as trace_annotations
from homespeaker.feedback import history
from homespeaker.judging import ledger
from homespeaker.judging.waiting import ChosenFor
from homespeaker.marked import store
from homespeaker.marked.answers import KeptAnswer, Reason, SignKind, Verdict
from homespeaker.settings import Settings
from homespeaker.unanswered.cases import WayIn
from homespeaker.unanswered.store import write_whole

SEEN = "feedback/seen.json"
PASS_SECONDS = 5.0
PRUNE_SECONDS = 3600.0
# Longer than a trace is kept, so that no removal can still need the mark.
_DELETION_KEPT = timedelta(days=40)
# A stop waits this long for the thread: a request under way stays pending.
_STOP_SECONDS = 0.1

logger = logging.getLogger(__name__)

# Why the answer of a question was chosen for judging, where that is known.
Lookup = Callable[[datetime, WayIn], ChosenFor | None]


class _Finding(BaseModel):
    verdict: Verdict
    kind: SignKind
    read_at: AwareDatetime


class _Seen(BaseModel):
    """What was last seen of one kept answer: no words."""

    asked_at: AwareDatetime
    way_in: WayIn
    trace_id: str | None
    prompts: dict[str, str]
    models: list[str]
    verdict: Verdict | None
    reasons: list[Reason]
    finding: _Finding | None


_STATE = TypeAdapter(dict[str, _Seen])


def pass_once(settings: Settings, chosen_for: Lookup | None = None) -> None:
    """Record what changed since the last pass. It blocks on the disk.

    The first pass records nothing: what was there before is left out. Why an
    answer was chosen comes from the ledger of the judging, unless `chosen_for` is given.
    """
    chosen_for = chosen_for or partial(ledger.chosen_for, settings)
    kept = {answer.id: answer for answer in store.AnswerStore(settings).all()}
    file = settings.data_dir / SEEN
    try:
        before = _STATE.validate_json(file.read_bytes())
    except FileNotFoundError:
        before = None
    after = {answer_id: _seen(answer) for answer_id, answer in kept.items()}
    if before is not None:
        # An answer that is there and cannot be read stays as it was seen.
        for answer_id, seen in before.items():
            if answer_id not in after and not _is_gone(settings, answer_id):
                after[answer_id] = seen
        for answer_id in sorted(before.keys() | after.keys()):
            old, new = before.get(answer_id), after.get(answer_id)
            if old != new:
                _record_mark(settings, old, new, chosen_for)
                _record_finding(settings, answer_id, old, new, kept.get(answer_id), chosen_for)
    if after != before:
        write_whole(file, _STATE.dump_json(after).decode())


def _seen(answer: KeptAnswer) -> _Seen:
    finding = answer.finding
    return _Seen(
        asked_at=answer.asked_at,
        way_in=answer.way_in,
        trace_id=answer.trace_id,
        prompts=answer.prompts,
        models=answer.models,
        verdict=answer.verdict,
        reasons=answer.reasons,
        finding=None
        if finding is None
        else _Finding(verdict=finding.verdict, kind=finding.kind, read_at=finding.read_at),
    )


def _is_gone(settings: Settings, answer_id: str) -> bool:
    try:
        (settings.data_dir / store.FOLDER / f"{answer_id}.json").stat()
    except FileNotFoundError:
        return True
    except OSError:
        return False
    return False


def _record_mark(
    settings: Settings, old: _Seen | None, new: _Seen | None, chosen_for: Lookup
) -> None:
    before = (None, []) if old is None else (old.verdict, old.reasons)
    now = (None, []) if new is None else (new.verdict, new.reasons)
    seen = new or old
    if before == now or seen is None:
        return
    verdict, reasons = now
    if verdict is None:
        trace_annotations.remove(settings, seen.trace_id, "thumb", seen.asked_at)
    else:
        annotation = trace_annotations.thumb(seen.trace_id, verdict, reasons)
        trace_annotations.record(settings, annotation, seen.asked_at)
    history.add(
        settings,
        _line(seen, chosen_for, name="thumb", verdict=verdict, reasons=reasons),
    )


def _record_finding(
    settings: Settings,
    answer_id: str,
    old: _Seen | None,
    new: _Seen | None,
    answer: KeptAnswer | None,
    chosen_for: Lookup,
) -> None:
    before = None if old is None else old.finding
    now = None if new is None else new.finding
    if before == now:
        return
    if new is not None and answer is not None and answer.finding is not None:
        finding = answer.finding
        annotation = trace_annotations.reaction(new.trace_id, finding, settings)
        trace_annotations.record(settings, annotation, new.asked_at)
        history.add(
            settings,
            _line(
                new,
                chosen_for,
                name="reaction",
                verdict=finding.verdict,
                reasons=finding.reasons,
                kind=finding.kind,
            ),
        )
    # Gone. Only what the owner deleted takes its annotation: by age it stays.
    elif old is not None and (settings.data_dir / store.DELETED_FINDINGS / answer_id).exists():
        trace_annotations.remove(settings, old.trace_id, "reaction", old.asked_at)


def _line(
    seen: _Seen,
    chosen_for: Lookup,
    *,
    name: str,
    verdict: Verdict | None,
    reasons: list[Reason],
    kind: SignKind | None = None,
) -> history.Line:
    return history.Line(
        asked_at=seen.asked_at,
        way_in=seen.way_in,
        name=name,
        verdict=verdict,
        reasons=reasons,
        kind=kind,
        chosen_for=chosen_for(seen.asked_at, seen.way_in),
        prompts=seen.prompts,
        models=seen.models,
    )


def _prune(settings: Settings) -> None:
    history.prune(settings)
    oldest = time.time() - _DELETION_KEPT.total_seconds()
    for file in (settings.data_dir / store.DELETED_FINDINGS).glob("*"):
        with suppress(OSError):
            if file.stat().st_mtime < oldest:
                file.unlink()


@contextmanager
def recording(settings: Settings, chosen_for: Lookup | None = None) -> Iterator[None]:
    """Record and send every `PASS_SECONDS` in a thread while the `with` block runs."""
    stopped = threading.Event()

    def repeat() -> None:
        sender = trace_annotations.Sender(settings)
        pruned = -math.inf
        failing = False
        while not stopped.is_set():
            try:
                if time.monotonic() - pruned >= PRUNE_SECONDS:
                    _prune(settings)
                    pruned = time.monotonic()
                pass_once(settings, chosen_for)
                sender.send(stopped)
                failing = False
            except Exception as error:
                # The type only: a message can hold a path or words. Once, not every pass.
                if not failing:
                    logger.warning("Recording failed: %s", type(error).__name__)
                failing = True
            stopped.wait(PASS_SECONDS)

    thread = threading.Thread(target=repeat, daemon=True)
    thread.start()
    try:
        yield
    finally:
        stopped.set()
        thread.join(_STOP_SECONDS)
