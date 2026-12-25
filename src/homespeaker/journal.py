"""What each question cost and what failed, kept for the Telegram bot's alerts.

The voice gateway and the Telegram bot are two processes. Each adds one line of
JSON per question to a file in the data folder that both share
(question-journal.spec.md), and the bot reads it for its daily summary and its
spending alerts (owner-alerts.spec.md). A line holds a time, where the question
was asked, the model's name with its tokens, and the stage and kind of a
failure: never a word of a question or an answer (JRN-B1).
"""

from __future__ import annotations

import fcntl
import logging
import os
import time
from collections.abc import Callable, Sequence
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import AwareDatetime, BaseModel, ConfigDict, ValidationError

from homespeaker.clock import utc_now
from homespeaker.records import ModelCall
from homespeaker.settings import Settings

FOLDER = "journal"
# A file is about one month. Nothing reads further back than the month before.
MONTHS_KEPT = 3
# Some 20,000 questions: no real month reaches it, a program gone wrong might.
MAX_FILE_BYTES = 5_000_000
# A writer holds the file's lock over one look and one write, so a lock held this
# long is a journal that cannot be written.
LOCK_WAIT_SECONDS = 5.0
LOCK_RETRY_SECONDS = 0.01

logger = logging.getLogger(__name__)


class Usage(BaseModel):
    """What one model call is billed for, as `records.ModelCall` names it."""

    model_config = ConfigDict(frozen=True)

    model: str
    input_tokens: int
    output_tokens: int
    # The defaults let a line written without these be read.
    cache_read_tokens: int = 0
    cache_write_5m_tokens: int = 0
    cache_write_1h_tokens: int = 0
    web_searches: int = 0


class Entry(BaseModel):
    """One question: where it was asked, what it used and, if it failed, why."""

    model_config = ConfigDict(frozen=True)

    at: AwareDatetime
    source: str
    usage: tuple[Usage, ...] = ()
    # The stage that failed and the kind of failure, such as "TimeoutError".
    failed_stage: str | None = None
    cause: str | None = None
    # True for the model call that checks an answer: it costs money, but it is
    # not a question of its own.
    check: bool | None = None
    # True for the model call that reads a finished conversation: like a check, it
    # costs money and is not a question of its own.
    reading: bool | None = None
    # True for a call of the judge about a real answer: it costs money and is not a
    # question of its own.
    judge: bool | None = None
    # Of a background task only: when its turn came. With the source it tells
    # whether the task's entry is there already.
    task_began: AwareDatetime | None = None


class Journal:
    """The journal in the data folder. Dates and months are those of the home's time zone."""

    def __init__(self, settings: Settings, *, now: Callable[[], datetime] = utc_now) -> None:
        self._folder = settings.data_dir / FOLDER
        self._zone = ZoneInfo(settings.timezone)
        self._now = now
        self._warned = False

    def record(
        self,
        source: str,
        model_calls: Sequence[ModelCall] = (),
        *,
        failed_stage: str | None = None,
        cause: str | None = None,
        check: bool = False,
        reading: bool = False,
        judge: bool = False,
        task_began: datetime | None = None,
    ) -> bool:
        """Add one question, check, reading or judge call. It never raises.

        It blocks on the disk, and on the file's lock while another writer holds it.

        A caller on an event loop runs it in a thread. `False` says that the write failed and
        may be tried again. `True` says that nothing is left to try: the entry is written, or
        its month's file is full.

        The entry of a background task gives when the task's turn came, as `task_began`.
        Nothing is added where the journal already holds an entry of this source and such
        a time, so a task that is tried again, also after a restart, is recorded once.
        """
        entry = Entry(
            at=self._now(),
            source=source,
            usage=tuple(
                Usage(
                    model=call.model,
                    input_tokens=call.input_tokens,
                    output_tokens=call.output_tokens,
                    cache_read_tokens=call.cache_read_tokens,
                    cache_write_5m_tokens=call.cache_write_5m_tokens,
                    cache_write_1h_tokens=call.cache_write_1h_tokens,
                    web_searches=call.web_searches,
                )
                for call in model_calls
            ),
            failed_stage=failed_stage,
            cause=cause,
            check=True if check else None,  # None is left out of the line
            reading=True if reading else None,
            judge=True if judge else None,
            task_began=task_began,
        )
        try:
            if (task_began is not None and self._holds(source, task_began)) or self._append(entry):
                return True
        except OSError as error:
            self._warn(error)
            return False
        self._warn(OSError("the journal is full"))
        return True

    def _warn(self, error: OSError) -> None:
        """Say once that an entry was not written, by the type of the error only."""
        if not self._warned:
            self._warned = True
            logger.warning("The journal cannot be written: %s", type(error).__name__)

    def read(self, first: date, last: date) -> list[Entry]:
        """The questions of the days `first` to `last`, both included, in the order written."""
        return [
            entry
            for month in sorted({_month(first), _month(last)})
            for entry in self._entries(self._file(month))
            if first <= entry.at.astimezone(self._zone).date() <= last
        ]

    def _entries(self, file: Path) -> list[Entry]:
        """The entries of one month's file, in the order written; none where there is no file."""
        try:
            # A damaged byte, as of a failing card, harms only its own line.
            lines = file.read_text(encoding="utf-8", errors="replace").splitlines()
        except FileNotFoundError:
            return []
        entries: list[Entry] = []
        for line in lines:
            try:
                entries.append(Entry.model_validate_json(line))
            except ValidationError:  # cut short by a full disk or a power cut
                continue
        return entries

    def _holds(self, source: str, task_began: datetime) -> bool:
        """Whether the entry of a task is in a kept month, from that of `task_began` on.

        It may have been written in a later month than the task began.
        """
        first = _month(task_began.astimezone(self._zone).date())
        # The names sort by date.
        return any(
            (entry.source, entry.task_began) == (source, task_began)
            for file in self._folder.glob("????-??.jsonl")
            if file.stem >= first
            for entry in self._entries(file)
        )

    def _append(self, entry: Entry) -> bool:
        """Write the line of `entry`. `False` where its month's file is full."""
        day = entry.at.astimezone(self._zone).date()
        file = self._file(_month(day))
        if not file.exists():
            self._folder.mkdir(parents=True, exist_ok=True)
            self._remove_old(day)
        elif file.stat().st_size > MAX_FILE_BYTES:
            return False
        # Lines of two writers never mix: each holds an exclusive lock on the file
        # from the look at its end to its one write. Closing the file releases it.
        line = f"{entry.model_dump_json(exclude_none=True)}\n".encode()
        descriptor = os.open(file, os.O_RDWR | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            _lock(descriptor)
            # A line torn by a full disk or a power cut is ended first, so that it
            # does not take this one with it.
            size = os.fstat(descriptor).st_size
            if size and os.pread(descriptor, 1, size - 1) != b"\n":
                line = b"\n" + line
            if os.write(descriptor, line) < len(line):
                msg = "the entry was written only in part"
                raise OSError(msg)
        finally:
            os.close(descriptor)
        return True

    def _remove_old(self, today: date) -> None:
        """Delete the files of the months before those kept, `today`'s month being one."""
        # Months counted from year 0, so that going back crosses a year's end.
        year, month = divmod(today.year * 12 + today.month - 1 - (MONTHS_KEPT - 1), 12)
        oldest = _month(date(year, month + 1, 1))
        # The names sort by date.
        for file in self._folder.glob("????-??.jsonl"):
            if file.stem < oldest:
                file.unlink(missing_ok=True)

    def _file(self, month: str) -> Path:
        return self._folder / f"{month}.jsonl"


def _lock(descriptor: int) -> None:
    """Take the exclusive lock on an open file, or raise `TimeoutError` if it stays held."""
    deadline = time.monotonic() + LOCK_WAIT_SECONDS
    # `flock` has no time limit of its own, so it is asked not to block, again and again.
    while True:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return
        except BlockingIOError:
            if time.monotonic() >= deadline:
                msg = "the journal stays locked"
                raise TimeoutError(msg) from None
            time.sleep(LOCK_RETRY_SECONDS)


def _month(day: date) -> str:
    return day.strftime("%Y-%m")
