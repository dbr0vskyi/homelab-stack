"""The kept answers in the data folder (marked-answers.spec.md, answer-findings.spec.md).

Each answer is one file, so the gateway, the bot, `homespeaker marked` and
`homespeaker findings` share the folder. The methods block on the disk.
"""

from __future__ import annotations

import fcntl
import logging
import os
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from datetime import datetime, timedelta
from pathlib import Path

from pydantic import ValidationError

from homespeaker.clock import utc_now
from homespeaker.marked.answers import Details, Finding, KeptAnswer, Reason, Signal, Verdict
from homespeaker.redaction import redact
from homespeaker.settings import Settings
from homespeaker.unanswered.store import ID_PATTERN, new_case_id, write_whole

FOLDER = "marked"
# An empty file for each finding that the owner deleted, named by the answer's id:
# the brain's recording then takes its annotation away (FREC-B10).
DELETED_FINDINGS = "feedback/deleted-findings"
# How often a running program looks for answers that are too old (MARK-B18).
TIDY_SECONDS = 3600.0
# How long an answer that is not marked stays, from its keeping and from a take-back.
UNMARKED_KEPT = timedelta(hours=48)
AFTER_TAKE_BACK = timedelta(hours=24)
# How long an unmarked answer with a finding stays, from the reading (FIND-B8).
FINDING_KEPT = timedelta(days=30)

logger = logging.getLogger(__name__)


class AnswerStore:
    """The answers that were kept for a mark or for a finding."""

    def __init__(self, settings: Settings, *, now: Callable[[], datetime] = utc_now) -> None:
        self._settings = settings
        self._folder = settings.data_dir / FOLDER
        self._now = now

    def keep(
        self, details: Details, *, answer: str, chat: str, answer_id: str | None = None
    ) -> str | None:
        """Keep a sent answer, keys masked, and give its id.

        With `answer_id` the answer of an earlier try is written again under that id,
        with the finding it has, unless it was marked meanwhile: then it stays as it is.
        `None` when nothing is kept: with 0 days, and when it cannot be written.
        """
        if self._settings.case_days == 0:
            return None
        kept = self._new(details, answer=answer, chat=chat, answer_id=answer_id)
        try:
            with self._new_or_locked():
                file = None if answer_id is None else self._file(answer_id)
                before = None if file is None else _read(file)
                if before is None:
                    self._write(kept)
                elif before.verdict is None:
                    self._write(kept.model_copy(update={"finding": before.finding}))
        except OSError as error:
            # The type only: the message of an OSError holds a path.
            logger.warning("An answer cannot be kept: %s", type(error).__name__)
            return None
        return kept.id

    def keep_finding(self, details: Details, *, answer: str, finding: Finding) -> None:
        """Keep a spoken answer that got a finding, keys masked and with no chat.

        Nothing is kept with 0 days. Never raises `OSError`.
        """
        if self._settings.case_days == 0:
            return
        kept = self._new(details, answer=answer, chat=None, answer_id=None)
        try:
            with self._new_or_locked():
                self._write(kept.model_copy(update={"finding": self._masked_finding(finding)}))
        except OSError as error:
            logger.warning("An answer cannot be kept: %s", type(error).__name__)

    def add_finding(self, answer_id: str, finding: Finding) -> None:
        """Write a finding into a kept answer. It is dropped when the answer is not held.

        Never raises `OSError`.
        """
        file = self._file(answer_id)
        if file is None:
            return
        try:
            with _locked(self._folder):
                answer = _read(file)
                if answer is not None:
                    update = {"finding": self._masked_finding(finding)}
                    self._write(answer.model_copy(update=update))
        except OSError as error:
            logger.warning("A finding cannot be kept: %s", type(error).__name__)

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
            # With 0 days a finding still keeps the answer until a start (FIND-B11).
            if self._settings.case_days == 0 and answer.finding is None:
                return None
            return _without_mark(answer, taken_back_at=self._now())

        return self._change(answer_id, unmarked)

    def marked(self) -> list[KeptAnswer]:
        """The marked answers that can be read, the one asked first at the top."""
        return self._listed(lambda answer: answer.verdict is not None)

    def with_findings(self) -> list[KeptAnswer]:
        """The answers with a finding that can be read, the one asked first at the top."""
        return self._listed(lambda answer: answer.finding is not None)

    def all(self) -> list[KeptAnswer]:
        """Every kept answer that can be read, the one asked first at the top."""
        return self._listed(lambda answer: True)

    def delete_marked(self, answer_id: str) -> bool:
        """Delete one marked answer, and say whether there was one with this id.

        An answer with a finding loses its mark only (MARK-B42).
        """
        found = False

        def deleted(answer: KeptAnswer) -> KeptAnswer | None:
            nonlocal found
            if answer.verdict is None:
                return answer
            found = True
            if answer.finding is None:
                return None
            # Not a take-back: it does not start the 24 hours of one.
            return _without_mark(answer, taken_back_at=answer.taken_back_at)

        self._change(answer_id, deleted)
        return found

    def delete_all_marked(self) -> int:
        """Delete every marked answer and what an interrupted write left.

        Returns the number of answers.
        """
        answers = self.marked()
        deleted = sum(self.delete_marked(answer.id) for answer in answers)
        for file in self._folder.glob("*.tmp"):
            file.unlink(missing_ok=True)
        return deleted

    def delete_finding(self, answer_id: str) -> bool:
        """Delete one finding, and say whether there was one with this id.

        An unmarked answer goes with its finding, a marked one stays with its mark.
        """
        found = False

        def deleted(answer: KeptAnswer) -> KeptAnswer | None:
            nonlocal found
            if answer.finding is None:
                return answer
            found = True
            # Before the deletion, so that a finding is never gone without it.
            write_whole(self._settings.data_dir / DELETED_FINDINGS / answer_id, "")
            if answer.verdict is None:
                return None
            return answer.model_copy(update={"finding": None})

        self._change(answer_id, deleted)
        return found

    def delete_all_findings(self) -> int:
        """Delete every finding, and give their number."""
        return sum(self.delete_finding(answer.id) for answer in self.with_findings())

    def tidy(self, *, at_start: bool = False) -> None:
        """Delete what nobody marked and is too old. Never raises. This is the bot's pass.

        With 0 days every unmarked answer without a finding goes, and `at_start`
        those with a finding too.
        """
        with suppress(OSError):
            for file in [*self._folder.glob("*.json"), *self._folder.glob("*.tmp")]:
                # One file that cannot be deleted must not keep the others.
                with suppress(OSError), _locked(self._folder):
                    if self._is_due(file, at_start=at_start):
                        file.unlink(missing_ok=True)

    def tidy_findings(self, *, at_start: bool = False) -> None:
        """As `tidy`, but only for answers with a finding. This is the gateway's pass."""
        with suppress(OSError):
            for file in self._folder.glob("*.json"):
                with suppress(OSError), _locked(self._folder):
                    answer = _read(file)
                    if answer is not None and self._finding_is_due(answer, at_start=at_start):
                        file.unlink(missing_ok=True)

    def _is_due(self, file: Path, *, at_start: bool) -> bool:
        now = self._now()
        off = self._settings.case_days == 0
        if file.suffix == ".tmp":
            return off or now.timestamp() - file.stat().st_mtime > UNMARKED_KEPT.total_seconds()
        answer = _read(file)
        if answer is None or answer.verdict is not None:
            return False
        if answer.finding is not None:
            return self._finding_is_due(answer, at_start=at_start)
        if off:
            return True
        return now - answer.kept_at > UNMARKED_KEPT and self._take_back_is_over(answer)

    def _finding_is_due(self, answer: KeptAnswer, *, at_start: bool) -> bool:
        if answer.verdict is not None or answer.finding is None:
            return False
        if at_start and self._settings.case_days == 0:
            return True
        age = self._now() - answer.finding.read_at
        return age > FINDING_KEPT and self._take_back_is_over(answer)

    def _take_back_is_over(self, answer: KeptAnswer) -> bool:
        taken_back = answer.taken_back_at
        return taken_back is None or self._now() - taken_back > AFTER_TAKE_BACK

    def _new(
        self, details: Details, *, answer: str, chat: str | None, answer_id: str | None
    ) -> KeptAnswer:
        """The answer as it is written for the first time, keys masked."""
        at = self._now()
        texts = {**details.model_dump(mode="json"), "answer": answer}
        return KeptAnswer.model_validate(
            {
                **{name: masked(value, self._settings) for name, value in texts.items()},
                "id": answer_id or new_case_id(at),
                "chat": chat,
                "kept_at": at,
            }
        )

    def _masked_finding(self, finding: Finding) -> Finding:
        return finding.model_copy(update={"sentence": redact(finding.sentence, self._settings)})

    def _listed(self, wanted: Callable[[KeptAnswer], bool]) -> list[KeptAnswer]:
        found = []
        for file in self._folder.glob("*.json"):
            with suppress(OSError):
                answer = _read(file)
                if answer is not None and wanted(answer):
                    found.append(answer)
        return sorted(found, key=lambda answer: (answer.asked_at, answer.id))

    def _change(
        self, answer_id: str, change: Callable[[KeptAnswer], KeptAnswer | None]
    ) -> KeptAnswer | None:
        """Read an answer, change it and write it. A change to `None` deletes it."""
        file = self._file(answer_id)
        if file is None:
            return None
        try:
            with _locked(self._folder):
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
            logger.warning("A change to an answer cannot be kept: %s", type(error).__name__)
            raise

    def _file(self, answer_id: str) -> Path | None:
        # Only an id names a file: `../x` must not reach outside the folder.
        if not ID_PATTERN.fullmatch(answer_id):
            return None
        return self._folder / f"{answer_id}.json"

    @contextmanager
    def _new_or_locked(self) -> Iterator[None]:
        """The lock of the folder, which is made first: a new file may be the first."""
        self._folder.mkdir(parents=True, exist_ok=True)
        with _locked(self._folder):
            yield

    def _write(self, answer: KeptAnswer) -> None:
        # No `finding` key when there is none, so that an older program reads the file.
        left_out = {"finding"} if answer.finding is None else None
        write_whole(self._folder / f"{answer.id}.json", answer.model_dump_json(exclude=left_out))


@contextmanager
def _locked(folder: Path) -> Iterator[None]:
    """Keep every other writer of the folder out, in this program and in others.

    It is held over each read-then-write and read-then-unlink, so that tidying
    cannot delete an answer that is being marked. The lock is on the folder
    itself, so no file is added to it. It is not reentrant.
    """
    try:
        descriptor = os.open(folder, os.O_RDONLY)
    except FileNotFoundError:
        # No folder, so no file that another writer could change.
        yield
        return
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        os.close(descriptor)  # this releases the lock


def _without_mark(answer: KeptAnswer, *, taken_back_at: datetime | None) -> KeptAnswer:
    return answer.model_copy(
        update={
            "verdict": None,
            "marked_at": None,
            "signal": None,
            "reasons": [],
            "taken_back_at": taken_back_at,
        }
    )


def masked(value: object, settings: Settings) -> object:
    """The JSON value with every key of a setting masked, in names and values alike."""
    match value:
        case str():
            return redact(value, settings)
        case list():
            return [masked(item, settings) for item in value]
        case dict():
            return {masked(name, settings): masked(item, settings) for name, item in value.items()}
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
    Telegram (MARK-B36). Only 0 days also tidies at once (MARK-B21, FIND-B10).
    """
    store = AnswerStore(settings)
    if settings.case_days == 0:
        store.tidy(at_start=True)
    with _repeated(store.tidy):
        yield


@contextmanager
def findings_tidied(settings: Settings) -> Iterator[None]:
    """Delete old findings now, and every `TIDY_SECONDS` while the `with` block runs."""
    store = AnswerStore(settings)
    store.tidy_findings(at_start=True)
    with _repeated(store.tidy_findings):
        yield


@contextmanager
def _repeated(tidy: Callable[[], None]) -> Iterator[None]:
    """Call `tidy` every `TIDY_SECONDS`, in a thread, while the `with` block runs."""
    stopped = threading.Event()

    def repeat() -> None:
        while not stopped.wait(TIDY_SECONDS):
            tidy()

    thread = threading.Thread(target=repeat, daemon=True)
    thread.start()
    try:
        yield
    finally:
        stopped.set()
        thread.join()
