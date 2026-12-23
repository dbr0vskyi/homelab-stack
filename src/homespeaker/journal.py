"""What each question cost and what failed, kept for the Telegram bot's alerts.

The voice gateway and the Telegram bot are two processes. Each adds one line of
JSON per question to a file in the data folder that both share
(question-journal.spec.md), and the bot reads it for its daily summary and its
spending alerts (owner-alerts.spec.md). A line holds a time, where the question
was asked, the model's name with its tokens, and the stage and kind of a
failure: never a word of a question or an answer (JRN-B1).
"""

from __future__ import annotations

import logging
import os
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
    ) -> None:
        """Add one question, or one check of an answer. It blocks on the disk, and never raises.

        A caller on an event loop runs it in a thread.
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
        )
        try:
            self._append(entry)
        except OSError as error:
            if not self._warned:
                self._warned = True
                logger.warning("The journal cannot be written: %s", type(error).__name__)

    def read(self, first: date, last: date) -> list[Entry]:
        """The questions of the days `first` to `last`, both included, in the order written."""
        entries: list[Entry] = []
        for month in sorted({_month(first), _month(last)}):
            try:
                lines = self._file(month).read_text(encoding="utf-8").splitlines()
            except FileNotFoundError:
                continue
            for line in lines:
                try:
                    entry = Entry.model_validate_json(line)
                except ValidationError:  # cut short by a full disk or a power cut
                    continue
                if first <= entry.at.astimezone(self._zone).date() <= last:
                    entries.append(entry)
        return entries

    def _append(self, entry: Entry) -> None:
        day = entry.at.astimezone(self._zone).date()
        file = self._file(_month(day))
        if not file.exists():
            self._folder.mkdir(parents=True, exist_ok=True)
            self._remove_old(day)
        elif file.stat().st_size > MAX_FILE_BYTES:
            msg = "the journal is full"
            raise OSError(msg)
        # O_APPEND and one write: lines of two processes never mix.
        line = f"{entry.model_dump_json(exclude_none=True)}\n".encode()
        descriptor = os.open(file, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.write(descriptor, line)
        finally:
            os.close(descriptor)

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


def _month(day: date) -> str:
    return day.strftime("%Y-%m")
