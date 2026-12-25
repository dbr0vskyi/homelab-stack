"""The answers that wait in the data folder to be judged (answer-judging.spec.md).

The bot and the gateway leave an answer here, and the brain judges it. This module
imports no model library, because those two use it. Its functions block on the disk.

The brain finds that the question of a late answer is a case, but the bot sends
that answer. Each leaves an empty mark under the answer's key, and `take_cases`
brings the two together, whichever came first.
"""

from __future__ import annotations

import hashlib
import logging
import secrets
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

from pydantic import Field

from homespeaker.clock import utc_now
from homespeaker.marked.answers import Details
from homespeaker.marked.store import AnswerStore, masked
from homespeaker.settings import Settings
from homespeaker.unanswered.cases import WayIn
from homespeaker.unanswered.store import new_case_id, write_whole

FOLDER = "waiting"
CASE_MARKS = "judging/cases"
SENT_MARKS = "judging/sent"
# How often a running program looks for files that are too old (AJUD-B16).
TIDY_SECONDS = 3600.0
_KEPT_SECONDS = 48 * 60 * 60

logger = logging.getLogger(__name__)


class ChosenFor(StrEnum):
    """Why an answer is judged."""

    RANDOM = "random"
    BAD_SIGN = "bad_sign"
    REJUDGED = "rejudged"


class Waiting(Details):
    """An answer as its waiting file holds it."""

    id: str
    answer: str = Field(repr=False)
    chosen_for: ChosenFor


def key_of(asked_at: datetime, way_in: WayIn) -> str:
    """What names one answer everywhere: when it was asked and the way in."""
    return f"{asked_at.astimezone(UTC).isoformat()}|{way_in.value}"


def name_of(asked_at: datetime, way_in: WayIn) -> str:
    """The file name of an answer's key."""
    return hashlib.sha256(key_of(asked_at, way_in).encode()).hexdigest()[:32]


def picked() -> bool:
    """Whether chance picks an answer for judging: 1 in 10 (AJUD-B5)."""
    return secrets.randbelow(10) == 0


def leave(settings: Settings, details: Details, answer: str, chosen_for: ChosenFor) -> None:
    """Leave a sent answer to be judged, keys masked. Never raises `OSError`.

    An answer that waits already stays as it is, so a random pick stays `random`.
    """
    if settings.case_days == 0:
        return
    file = settings.data_dir / FOLDER / f"{name_of(details.asked_at, details.way_in)}.json"
    texts = {**details.model_dump(mode="json"), "answer": answer}
    waiting = Waiting.model_validate(
        {
            **{name: masked(value, settings) for name, value in texts.items()},
            "id": new_case_id(utc_now()),
            "chosen_for": chosen_for,
        }
    )
    try:
        if not file.exists():
            write_whole(file, waiting.model_dump_json())
    except OSError as error:
        # The type only: the message of an OSError holds a path.
        logger.warning("An answer cannot be left to be judged: %s", type(error).__name__)


def mark_case(settings: Settings, asked_at: datetime, way_in: WayIn) -> None:
    """Note that the question of an answer is a case. Never raises `OSError`."""
    _mark(settings.data_dir / CASE_MARKS / name_of(asked_at, way_in))


def mark_sent(settings: Settings, asked_at: datetime, way_in: WayIn) -> None:
    """Note that an answer was sent. Never raises `OSError`."""
    _mark(settings.data_dir / SENT_MARKS / name_of(asked_at, way_in))


def _mark(file: Path) -> None:
    try:
        write_whole(file, "")
    except OSError as error:
        logger.warning("An answer cannot be marked for judging: %s", type(error).__name__)


def take_cases(settings: Settings, store: AnswerStore) -> None:
    """Leave as `bad_sign` each sent answer whose question is a case. Never raises `OSError`."""
    with suppress(OSError):
        cases = settings.data_dir / CASE_MARKS
        names = {file.name for file in cases.glob("*") if file.suffix != ".tmp"}
        names = {name for name in names if (settings.data_dir / SENT_MARKS / name).exists()}
        if not names:
            return
        for kept in store.all():
            name = name_of(kept.asked_at, kept.way_in)
            if name in names:
                details = Details.model_validate(kept.model_dump(include=set(Details.model_fields)))
                leave(settings, details, kept.answer, ChosenFor.BAD_SIGN)
                (cases / name).unlink(missing_ok=True)


def tidy(settings: Settings) -> None:
    """Delete the waiting files and marks that are older than 48 hours. Never raises."""
    oldest = time.time() - _KEPT_SECONDS
    for folder in (FOLDER, CASE_MARKS, SENT_MARKS):
        with suppress(OSError):
            for file in (settings.data_dir / folder).glob("*"):
                # One file that cannot be deleted must not keep the others.
                with suppress(OSError):
                    if file.stat().st_mtime < oldest:
                        file.unlink(missing_ok=True)


@contextmanager
def tidied(settings: Settings) -> Iterator[None]:
    """Tidy now, and every `TIDY_SECONDS` while the `with` block runs."""
    tidy(settings)
    stopped = threading.Event()

    def repeat() -> None:
        while not stopped.wait(TIDY_SECONDS):
            tidy(settings)

    thread = threading.Thread(target=repeat, daemon=True)
    thread.start()
    try:
        yield
    finally:
        stopped.set()
        thread.join()
