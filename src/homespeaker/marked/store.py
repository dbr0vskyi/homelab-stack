"""The kept answers in the data folder (marked-answers.spec.md).

Each answer is one file, so the bot and `homespeaker marked` share the folder.
The methods block on the disk.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from datetime import datetime, timedelta
from pathlib import Path

from pydantic import ValidationError

from homespeaker.clock import utc_now
from homespeaker.marked.answers import Details, KeptAnswer, Reason, Signal, Verdict
from homespeaker.redaction import redact
from homespeaker.settings import Settings
from homespeaker.unanswered.store import ID_PATTERN, new_case_id, write_whole

FOLDER = "marked"
# How often a running program looks for answers that are too old (MARK-B18).
TIDY_SECONDS = 3600.0
# How long an answer that is not marked stays, from its keeping and from a take-back.
UNMARKED_KEPT = timedelta(hours=48)
AFTER_TAKE_BACK = timedelta(hours=24)

logger = logging.getLogger(__name__)

# Held over each read-then-write of a mark and each read-then-unlink, so that
# tidying cannot delete an answer that is being marked.
_lock = threading.Lock()


class AnswerStore:
    """The answers that were kept for a mark."""

    def __init__(self, settings: Settings, *, now: Callable[[], datetime] = utc_now) -> None:
        self._settings = settings
        self._folder = settings.data_dir / FOLDER
        self._now = now

    def keep(
        self, details: Details, *, answer: str, chat: str, answer_id: str | None = None
    ) -> str | None:
        """Keep a sent answer, keys masked, and give its id.

        With `answer_id` the answer of an earlier try is written again under that id,
        unless it was marked meanwhile: then it stays as it is.
        `None` when nothing is kept: with 0 days, and when it cannot be written.
        """
        if self._settings.case_days == 0:
            return None
        at = self._now()
        texts = {**details.model_dump(mode="json"), "answer": answer}
        kept = KeptAnswer.model_validate(
            {
                **{name: _masked(value, self._settings) for name, value in texts.items()},
                "id": answer_id or new_case_id(at),
                "chat": chat,
                "kept_at": at,
            }
        )
        try:
            with _lock:
                file = None if answer_id is None else self._file(answer_id)
                before = None if file is None else _read(file)
                if before is None or before.verdict is None:
                    self._write(kept)
        except OSError as error:
            # The type only: the message of an OSError holds a path.
            logger.warning("An answer cannot be kept: %s", type(error).__name__)
            return None
        return kept.id

    def holds(self, answer_id: str) -> bool:
        """Whether an answer of this id is kept and can be read."""
        try:
            return self.get(answer_id) is not None
        except OSError:
            return False

    def discard(self, answer_id: str) -> None:
        """Delete an answer that was kept and then not sent. Never raises `OSError`."""
        file = self._file(answer_id)
        if file is not None:
            # What is left here is unmarked, so tidying removes it later.
            with suppress(OSError):
                file.unlink(missing_ok=True)

    def get(self, answer_id: str) -> KeptAnswer | None:
        """The kept answer of this id, or `None` when there is none that can be read."""
        file = self._file(answer_id)
        return None if file is None else _read(file)

    def mark(self, answer_id: str, verdict: Verdict) -> KeptAnswer | None:
        """Mark an answer, and give it as it is kept now. `None` when it is not held."""

        def marked(answer: KeptAnswer) -> KeptAnswer:
            if answer.verdict is verdict:
                return answer
            return answer.model_copy(
                update={
                    "verdict": verdict,
                    "marked_at": self._now(),
                    "signal": Signal.BUTTON,
                    "reasons": [],
                    "taken_back_at": None,
                }
            )

        return self._change(answer_id, marked)

    def toggle_reason(self, answer_id: str, reason: Reason) -> KeptAnswer | None:
        """Add a reason to a bad mark, or take it away. `None` when it is not held."""

        def toggled(answer: KeptAnswer) -> KeptAnswer:
            if answer.verdict is not Verdict.BAD:
                return answer
            chosen = set(answer.reasons) ^ {reason}  # in one of the two, not in both
            return answer.model_copy(
                update={"reasons": [word for word in Reason if word in chosen]}
            )

        return self._change(answer_id, toggled)

    def take_back(self, answer_id: str) -> KeptAnswer | None:
        """Remove the mark. `None` when the answer is not held, or is deleted by this."""

        def unmarked(answer: KeptAnswer) -> KeptAnswer | None:
            if answer.verdict is None:
                return answer
            if self._settings.case_days == 0:
                return None
            return answer.model_copy(
                update={
                    "verdict": None,
                    "marked_at": None,
                    "signal": None,
                    "reasons": [],
                    "taken_back_at": self._now(),
                }
            )

        return self._change(answer_id, unmarked)

    def marked(self) -> list[KeptAnswer]:
        """The marked answers that can be read, the one asked first at the top."""
        found = []
        for file in self._folder.glob("*.json"):
            with suppress(OSError):
                answer = _read(file)
                if answer is not None and answer.verdict is not None:
                    found.append(answer)
        return sorted(found, key=lambda answer: (answer.asked_at, answer.id))

    def delete_marked(self, answer_id: str) -> bool:
        """Delete one marked answer, and say whether there was one with this id."""
        with _lock:
            file = self._file(answer_id)
            answer = None if file is None else _read(file)
            if file is None or answer is None or answer.verdict is None:
                return False
            file.unlink(missing_ok=True)
            return True

    def delete_all_marked(self) -> int:
        """Delete every marked answer and what an interrupted write left.

        Returns the number of answers.
        """
        answers = self.marked()
        deleted = sum(self.delete_marked(answer.id) for answer in answers)
        for file in self._folder.glob("*.tmp"):
            file.unlink(missing_ok=True)
        return deleted

    def tidy(self) -> None:
        """Delete what nobody marked and is too old, with 0 days all of it. Never raises."""
        with suppress(OSError):
            for file in [*self._folder.glob("*.json"), *self._folder.glob("*.tmp")]:
                # One file that cannot be deleted must not keep the others.
                with suppress(OSError), _lock:
                    if self._is_due(file):
                        file.unlink(missing_ok=True)

    def _is_due(self, file: Path) -> bool:
        now = self._now()
        off = self._settings.case_days == 0
        if file.suffix == ".tmp":
            return off or now.timestamp() - file.stat().st_mtime > UNMARKED_KEPT.total_seconds()
        answer = _read(file)
        if answer is None or answer.verdict is not None:
            return False
        if off:
            return True
        taken_back = answer.taken_back_at
        return now - answer.kept_at > UNMARKED_KEPT and (
            taken_back is None or now - taken_back > AFTER_TAKE_BACK
        )

    def _change(
        self, answer_id: str, change: Callable[[KeptAnswer], KeptAnswer | None]
    ) -> KeptAnswer | None:
        """Read an answer, change it and write it. A change to `None` deletes it."""
        file = self._file(answer_id)
        if file is None:
            return None
        try:
            with _lock:
                answer = _read(file)
                if answer is None:
                    return None
                changed = change(answer)
                if changed is None:
                    file.unlink(missing_ok=True)
                elif changed != answer:
                    self._write(changed)
                return changed
        except OSError as error:
            logger.warning("An answer's mark cannot be kept: %s", type(error).__name__)
            raise

    def _file(self, answer_id: str) -> Path | None:
        # Only an id names a file: `../x` must not reach outside the folder.
        if not ID_PATTERN.fullmatch(answer_id):
            return None
        return self._folder / f"{answer_id}.json"

    def _write(self, answer: KeptAnswer) -> None:
        write_whole(self._folder / f"{answer.id}.json", answer.model_dump_json())


def _masked(value: object, settings: Settings) -> object:
    """The JSON value with every key of a setting masked, in names and values alike."""
    match value:
        case str():
            return redact(value, settings)
        case list():
            return [_masked(item, settings) for item in value]
        case dict():
            return {
                _masked(name, settings): _masked(item, settings) for name, item in value.items()
            }
        case _:
            return value


def _read(file: Path) -> KeptAnswer | None:
    """The answer of a file, or `None` when it is gone or does not hold one."""
    try:
        return KeptAnswer.model_validate_json(file.read_bytes())
    except FileNotFoundError, ValidationError:
        return None


@contextmanager
def tidied(settings: Settings) -> Iterator[None]:
    """Tidy the answers every `TIDY_SECONDS` while the `with` block runs.

    At a start the bot deletes old answers itself, once the presses that waited at
    Telegram are done (MARK-B35). The first pass here, after `TIDY_SECONDS`, needs no
    Telegram (MARK-B36). Only 0 days also tidies at once (MARK-B21).
    """
    store = AnswerStore(settings)
    if settings.case_days == 0:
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
