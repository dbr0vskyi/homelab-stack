"""The cases in the data folder (case-store.spec.md).

Each case is one file, so the gateway, the bot and `homespeaker unanswered`
share the folder without a lock.
"""

from __future__ import annotations

import logging
import os
import re
import secrets
import tempfile
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from datetime import UTC, datetime
from pathlib import Path

from pydantic import ValidationError

from homespeaker.clock import utc_now
from homespeaker.redaction import redact
from homespeaker.settings import Settings
from homespeaker.unanswered.cases import Ability, Case, Cause, WayIn

FOLDER = "unanswered"
# How often a running program looks for cases that are too old (STORE-B4).
TIDY_SECONDS = 3600.0
ID_PATTERN = re.compile(r"\d{8}-\d{6}-[0-9a-f]{8}")
_DAY_SECONDS = 24 * 60 * 60

logger = logging.getLogger(__name__)


def new_case_id(at: datetime) -> str:
    """A new id for a case of this time: the time in UTC and a random part."""
    return f"{at.astimezone(UTC):%Y%m%d-%H%M%S}-{secrets.token_hex(4)}"


class CaseStore:
    """The cases kept for `SPEAKER_CASE_DAYS` days."""

    def __init__(self, settings: Settings, *, now: Callable[[], datetime] = utc_now) -> None:
        self._settings = settings
        self._folder = settings.data_dir / FOLDER
        self._now = now
        self._warned = False

    def add(
        self,
        *,
        way_in: WayIn,
        cause: Cause,
        question: str | None = None,
        answer: str | None = None,
        ability: Ability | None = None,
        explanation: str | None = None,
        stage: str | None = None,
        kind: str | None = None,
        message_kind: str | None = None,
        case_id: str | None = None,
    ) -> None:
        """Keep one case, keys masked. It blocks on the disk, and never raises `OSError`.

        A case with the `case_id` of a kept one replaces it.
        """
        at = self._now()

        def masked(text: str | None) -> str | None:
            return None if text is None else redact(text, self._settings)

        case = Case(
            id=case_id or new_case_id(at),
            at=at,
            way_in=way_in,
            cause=cause,
            question=masked(question),
            answer=masked(answer),
            ability=ability,
            explanation=masked(explanation),
            stage=masked(stage),
            kind=masked(kind),
            message_kind=masked(message_kind),
        )
        try:
            self._write(case)
        except OSError as error:
            if not self._warned:
                self._warned = True
                # The type only: the message of an OSError holds a path.
                logger.warning("A case cannot be written: %s", type(error).__name__)

    def kept(self) -> list[Case]:
        """The cases of the kept days that can be read, the oldest first."""
        cases = []
        for file in self._folder.glob("*.json"):
            case = _read(file)
            if case is not None and not self._too_old(case.at.timestamp()):
                cases.append(case)
        return sorted(cases, key=lambda case: (case.at, case.id))

    def has(self, case_id: str) -> bool:
        """Whether the case with this id is kept. It blocks on the disk."""
        if not ID_PATTERN.fullmatch(case_id):
            return False
        case = _read(self._folder / f"{case_id}.json")
        return case is not None and not self._too_old(case.at.timestamp())

    def delete(self, case_id: str) -> bool:
        """Delete one case, and say whether there was one with this id."""
        # Only an id names a file: `../x` must not reach outside the folder.
        if not ID_PATTERN.fullmatch(case_id):
            return False
        file = self._folder / f"{case_id}.json"
        existed = file.exists()
        file.unlink(missing_ok=True)
        return existed

    def delete_all(self) -> int:
        """Delete every case, and what an interrupted write left. Returns the number of cases."""
        cases = list(self._folder.glob("*.json"))
        for file in [*cases, *self._folder.glob("*.tmp")]:
            file.unlink(missing_ok=True)
        return len(cases)

    def tidy(self) -> None:
        """Delete what is older than the kept days; with 0 days, everything. Never raises."""
        if self._settings.case_days == 0:
            with suppress(OSError):
                self.delete_all()
            return
        with suppress(OSError):
            for file in [*self._folder.glob("*.json"), *self._folder.glob("*.tmp")]:
                # One file that cannot be deleted must not keep the others.
                with suppress(OSError):
                    case = _read(file) if file.suffix == ".json" else None
                    since = case.at.timestamp() if case else file.stat().st_mtime
                    if self._too_old(since):
                        file.unlink(missing_ok=True)

    def _too_old(self, since: float) -> bool:
        return self._now().timestamp() - since > self._settings.case_days * _DAY_SECONDS

    def _write(self, case: Case) -> None:
        write_whole(self._folder / f"{case.id}.json", case.model_dump_json(exclude_none=True))


def write_whole(file: Path, text: str) -> None:
    """Write the file so that it appears whole or not at all, for this user only."""
    file.parent.mkdir(parents=True, exist_ok=True)
    # `mkstemp` makes a file that only this user can read and write (STORE-B2).
    # The rename makes the file appear whole.
    descriptor, name = tempfile.mkstemp(dir=file.parent, suffix=".tmp")
    aside = Path(name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(text)
        aside.replace(file)
    finally:
        aside.unlink(missing_ok=True)  # gone already when the rename worked


def _read(file: Path) -> Case | None:
    """The case of a file, or `None` when it is gone or cannot be read."""
    try:
        return Case.model_validate_json(file.read_bytes())
    except OSError, ValidationError:
        return None


@contextmanager
def tidied(settings: Settings) -> Iterator[None]:
    """Tidy the cases now, and every `TIDY_SECONDS` while the `with` block runs."""
    store = CaseStore(settings)
    store.tidy()
    stopped = threading.Event()

    def repeat() -> None:
        while not stopped.wait(TIDY_SECONDS):
            store.tidy()

    thread = threading.Thread(target=repeat, daemon=True)
    thread.start()
    try:
        yield
    finally:
        stopped.set()
        thread.join()
