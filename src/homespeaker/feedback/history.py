"""The history of feedback about real answers, without words (feedback-recording.spec.md).

One line of JSON for each result, thumb and finding, in `feedback/history.jsonl` in
the data folder. No field can hold a word of a question or an answer, an account
number or a trace id. A line's age is that of its answer's question. The functions
block on the disk.
"""

from __future__ import annotations

import fcntl
import logging
import os
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError

from homespeaker.clock import utc_now
from homespeaker.judging.waiting import ChosenFor
from homespeaker.marked.answers import Reason, SignKind
from homespeaker.settings import Settings
from homespeaker.unanswered.cases import WayIn
from homespeaker.unanswered.store import write_whole

FOLDER = "feedback"
KEPT = timedelta(days=365)

logger = logging.getLogger(__name__)


class Line(BaseModel):
    """One result, thumb or finding about one answer."""

    model_config = ConfigDict(frozen=True)

    asked_at: AwareDatetime
    way_in: WayIn
    # A quality, `thumb` or `reaction`.
    name: str
    # `None`: a mark that went.
    verdict: str | None
    reasons: list[Reason] = Field(default_factory=list)
    kind: SignKind | None = None
    chosen_for: ChosenFor | None = None
    judge_model: str | None = None
    prompt_version: str | None = None
    # The prompt versions and models of the answer.
    prompts: dict[str, str] = Field(default_factory=dict)
    models: list[str] = Field(default_factory=list)
    # Whether the judge got fewer earlier exchanges than the assistant.
    fewer_earlier: bool = False


@contextmanager
def locked(settings: Settings) -> Iterator[None]:
    """Keep every other writer of the feedback folder out, in all threads and programs.

    The lock is on a file of its own: the history is replaced when it is pruned. It
    is not reentrant.
    """
    folder = settings.data_dir / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(folder / "lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        os.close(descriptor)  # this releases the lock


def add(settings: Settings, line: Line) -> None:
    """Add a line. Never raises `OSError`."""
    data = f"{line.model_dump_json()}\n".encode()
    try:
        with locked(settings):
            descriptor = os.open(_file(settings), os.O_RDWR | os.O_CREAT | os.O_APPEND, 0o600)
            try:
                # A line torn by a power cut is ended first, so that it does not
                # take this one with it.
                size = os.fstat(descriptor).st_size
                if size and os.pread(descriptor, 1, size - 1) != b"\n":
                    data = b"\n" + data
                if os.write(descriptor, data) < len(data):
                    msg = "the line was written only in part"
                    raise OSError(msg)
            finally:
                os.close(descriptor)
    except OSError as error:
        _warn(error)


def read(settings: Settings) -> list[Line]:
    """The lines that can be read, in the order written; none where there is no file."""
    try:
        text = _file(settings).read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return []
    lines = []
    for line in text.splitlines():
        try:
            lines.append(Line.model_validate_json(line))
        except ValidationError:  # cut short by a full disk or a power cut
            continue
    return lines


def prune(settings: Settings, *, now: Callable[[], datetime] = utc_now) -> None:
    """Delete the lines that are older than 365 days. Never raises `OSError`."""
    oldest = now() - KEPT
    try:
        with locked(settings):
            lines = read(settings)
            kept = [line for line in lines if line.asked_at >= oldest]
            if len(kept) < len(lines):
                text = "".join(f"{line.model_dump_json()}\n" for line in kept)
                write_whole(_file(settings), text)
    except OSError as error:
        _warn(error)


def _file(settings: Settings) -> Path:
    return settings.data_dir / FOLDER / "history.jsonl"


def _warn(error: OSError) -> None:
    # The type only: the message of an OSError holds a path.
    logger.warning("The history cannot be written: %s", type(error).__name__)
