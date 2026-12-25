"""What was judged of the real answers, and what a limit left out (answer-judging.spec.md).

One file for each answer in `judging/answers`, named by the answer's key, with no
word of anybody. The brain and the rejudging command both write here, so both
count the same day and month. Whoever judges holds `locked` meanwhile. The
functions block on the disk, and a file that cannot be read raises: without the
whole ledger nothing can be counted, so nothing may be judged.
"""

from __future__ import annotations

import fcntl
import os
from collections.abc import Collection, Iterable, Iterator
from contextlib import contextmanager, suppress
from datetime import date, datetime, timedelta
from enum import StrEnum
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import AwareDatetime, BaseModel, Field, TypeAdapter

from homespeaker.evaluation.judge import Quality, Verdict
from homespeaker.judging.waiting import ChosenFor, name_of
from homespeaker.marked.answers import KeptAnswer
from homespeaker.settings import Settings
from homespeaker.unanswered.cases import WayIn
from homespeaker.unanswered.store import write_whole

FOLDER = "judging/answers"
# The marks and findings that were there before judging began.
BASELINE = "judging/baseline.json"
LOCK = "judging/lock"
# How many answers the brain judges on a day, and what a month's calls may cost.
DAY_ANSWERS = 10
MONTH_DOLLARS = 7.50
# Longer than the two months and the trace that may still need an entry.
_KEPT = timedelta(days=40)
_MARKERS = TypeAdapter(set[str])


class Limit(StrEnum):
    DAY = "day"
    MONTH = "month"


class Result(BaseModel):
    """What the judge gave for one quality, and what the call cost."""

    quality: Quality
    model: str
    prompt_version: str
    verdict: Verdict | None  # None: the call failed
    cost: float  # US dollars
    at: AwareDatetime


class LeftOut(BaseModel):
    limit: Limit
    at: AwareDatetime


class Entry(BaseModel):
    """Everything about the judging of one answer."""

    asked_at: AwareDatetime
    way_in: WayIn
    trace_id: str | None = None
    chosen_for: ChosenFor | None = None
    # When the brain first judged it: it counts towards that day. `None` for an
    # answer that only the command judged.
    brain_started_at: AwareDatetime | None = None
    done: bool = False
    results: list[Result] = Field(default_factory=list)
    left_out: list[LeftOut] = Field(default_factory=list)
    # The marks and findings that have chosen it already (see `markers`).
    seen: list[str] = Field(default_factory=list)

    @property
    def name(self) -> str:
        return name_of(self.asked_at, self.way_in)

    @property
    def unfinished(self) -> bool:
        """Whether the brain began to judge it and did not end."""
        return self.brain_started_at is not None and not self.done


def markers(answer: KeptAnswer) -> dict[str, bool]:
    """What names each mark and finding of an answer, and whether it is a bad sign."""
    found = {}
    if answer.marked_at is not None:
        found[f"thumb:{answer.marked_at.isoformat()}"] = answer.verdict == "bad"
    if answer.finding is not None:
        found[f"finding:{answer.finding.read_at.isoformat()}"] = answer.finding.verdict == "bad"
    return found


@contextmanager
def locked(settings: Settings) -> Iterator[None]:
    """Let one program at a time count and judge. It is not reentrant."""
    file = settings.data_dir / LOCK
    file.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(file, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        os.close(descriptor)  # this releases the lock


def read_all(settings: Settings) -> dict[str, Entry]:
    """Every entry by its name. Raises `OSError` or `ValueError` for one it cannot read."""
    entries = {}
    for file in (settings.data_dir / FOLDER).glob("*.json"):
        entry = Entry.model_validate_json(file.read_bytes())
        entries[entry.name] = entry
    return entries


def write(settings: Settings, entry: Entry) -> None:
    write_whole(_file(settings, entry.name), entry.model_dump_json())


def chosen_for(settings: Settings, asked_at: datetime, way_in: WayIn) -> ChosenFor | None:
    """Why the answer was judged, or `None` where that is not known."""
    with suppress(OSError, ValueError):
        file = _file(settings, name_of(asked_at, way_in))
        return Entry.model_validate_json(file.read_bytes()).chosen_for
    return None


def of_trace(entries: Iterable[Entry], trace_id: str) -> Entry | None:
    return next((entry for entry in entries if entry.trace_id == trace_id), None)


def _day(settings: Settings, at: datetime) -> date:
    return at.astimezone(ZoneInfo(settings.timezone)).date()


def _in_month(settings: Settings, at: datetime, now: datetime) -> bool:
    day, today = _day(settings, at), _day(settings, now)
    return (day.year, day.month) == (today.year, today.month)


def started_on(settings: Settings, entry: Entry, now: datetime) -> bool:
    """Whether the entry counts towards the day of `now`."""
    began = entry.brain_started_at
    return began is not None and _day(settings, began) == _day(settings, now)


def day_count(settings: Settings, entries: Iterable[Entry], now: datetime) -> int:
    """How many answers the brain has judged on this day."""
    return sum(started_on(settings, entry, now) for entry in entries)


def month_cost(settings: Settings, entries: Iterable[Entry], now: datetime) -> float:
    """What the judge's calls of this month cost, in US dollars."""
    return sum(
        result.cost
        for entry in entries
        for result in entry.results
        if _in_month(settings, result.at, now)
    )


def left_out_count(
    settings: Settings, entries: Iterable[Entry], limit: Limit, now: datetime
) -> int:
    """How often this limit has left an answer out on this day or in this month."""
    return sum(
        left.limit is limit
        and (
            _day(settings, left.at) == _day(settings, now)
            if limit is Limit.DAY
            else _in_month(settings, left.at, now)
        )
        for entry in entries
        for left in entry.left_out
    )


def read_baseline(settings: Settings) -> set[str] | None:
    """The markers that were there before judging began, or `None` before it has."""
    try:
        return _MARKERS.validate_json((settings.data_dir / BASELINE).read_bytes())
    except FileNotFoundError:
        return None


def write_baseline(settings: Settings, found: set[str]) -> None:
    write_whole(settings.data_dir / BASELINE, _MARKERS.dump_json(found).decode())


def prune(settings: Settings, kept: Collection[str], now: datetime) -> None:
    """Delete the entries that are over 40 days old and whose answer is not kept."""
    oldest = now - _KEPT
    for name, entry in read_all(settings).items():
        times = [entry.asked_at, entry.brain_started_at or entry.asked_at]
        times += [result.at for result in entry.results]
        times += [left.at for left in entry.left_out]
        if name not in kept and max(times) < oldest:
            _file(settings, name).unlink(missing_ok=True)


def _file(settings: Settings, name: str) -> Path:
    return settings.data_dir / FOLDER / f"{name}.json"
