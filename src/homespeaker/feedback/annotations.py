"""Annotations on the traces of real answers (feedback-recording.spec.md).

`record` and `remove` only write down a wish, one file for each annotation in
`feedback/pending`, so that the newest wish replaces an older one and nothing is
lost by a restart. A `Sender` sends what waits and deletes what Phoenix took.
The functions block on the disk, and a `Sender` on the network.
"""

from __future__ import annotations

import hashlib
import json
import logging
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Literal

from pydantic import AwareDatetime, BaseModel, ValidationError

from homespeaker.clock import utc_now
from homespeaker.evaluation.judge import Outcome, score_of
from homespeaker.feedback import history
from homespeaker.judging.waiting import ChosenFor
from homespeaker.marked.answers import Finding, Reason, Verdict
from homespeaker.phoenix_http import failure_reason, send_once
from homespeaker.redaction import redact
from homespeaker.settings import Settings
from homespeaker.unanswered.store import write_whole

PENDING = "feedback/pending"
# There while an outage lasts that was warned about, so that a restart is silent.
OUTAGE = "feedback/outage"
TIMEOUT_SECONDS = 5.0
# A trace is kept for 30 days and deleted weekly, so after this it is gone (TRC-B16).
GIVEN_UP = timedelta(days=37)
FIRST_PAUSE_SECONDS = 10.0
LONGEST_PAUSE_SECONDS = 3600.0
_PROJECT = "homespeaker"

logger = logging.getLogger(__name__)

# An annotation as Phoenix takes it.
Annotation = dict[str, Any]


class _Pending(BaseModel):
    """What one file says is to be done with one annotation."""

    method: Literal["record", "remove"]
    asked_at: AwareDatetime
    name: str
    identifier: str
    annotation: Annotation | None = None


def thumb(trace_id: str | None, verdict: Verdict, reasons: list[Reason]) -> Annotation | None:
    """The mark of a person, or `None` for an answer without a trace."""
    return _annotation(
        trace_id,
        "thumb",
        kind="HUMAN",
        result={"label": verdict.value, "score": _score(verdict)},
        metadata={"reasons": [reason.value for reason in reasons]},
    )


def reaction(trace_id: str | None, finding: Finding, settings: Settings) -> Annotation | None:
    """The finding of a conversation, or `None` for an answer without a trace."""
    return _annotation(
        trace_id,
        "reaction",
        kind="LLM",
        result={
            "label": finding.verdict.value,
            "score": _score(finding.verdict),
            "explanation": redact(finding.sentence, settings),
        },
        metadata={
            "kind": finding.kind.value,
            "reasons": [reason.value for reason in finding.reasons],
        },
    )


def result(
    trace_id: str | None,
    outcome: Outcome,
    *,
    chosen_for: ChosenFor,
    fewer_earlier: bool,
    settings: Settings,
) -> Annotation | None:
    """What a judge call gave, or `None` for an answer without a trace.

    Its identifier names the judge, so that the results of another one stay.
    """
    score = score_of(outcome)
    given = score.model_dump(include={"score", "label", "explanation"}, exclude_none=True)
    if "explanation" in given:
        given["explanation"] = redact(given["explanation"], settings)
    return _annotation(
        trace_id,
        outcome.quality,
        identifier=f"{trace_id}:{outcome.model}:{outcome.prompt_version}",
        kind="LLM",
        result=given,
        metadata={
            **score.metadata,
            "chosen_for": chosen_for.value,
            "fewer_earlier_exchanges": fewer_earlier,
        },
    )


def record(settings: Settings, annotation: Annotation | None, asked_at: datetime) -> None:
    """Write down that an annotation is to be on its trace. Never raises `OSError`."""
    if annotation is None:
        return
    _wish(
        settings,
        _Pending(
            method="record",
            asked_at=asked_at,
            name=annotation["name"],
            identifier=annotation["identifier"],
            annotation=annotation,
        ),
    )


def remove(settings: Settings, trace_id: str | None, name: str, asked_at: datetime) -> None:
    """Write down that the trace is to lose its annotation `name`. Never raises `OSError`."""
    if trace_id is None:
        return
    identifier = f"{trace_id}:{name}"
    _wish(settings, _Pending(method="remove", asked_at=asked_at, name=name, identifier=identifier))


def _wish(settings: Settings, pending: _Pending) -> None:
    if settings.phoenix_api_key is None:
        return
    # A name and an identifier stand for one annotation, so for one file.
    digest = hashlib.sha256(f"{pending.name}|{pending.identifier}".encode()).hexdigest()[:32]
    try:
        with history.locked(settings):
            write_whole(settings.data_dir / PENDING / f"{digest}.json", pending.model_dump_json())
    except OSError as error:
        logger.warning("An annotation cannot be kept: %s", type(error).__name__)


def _annotation(
    trace_id: str | None,
    name: str,
    *,
    kind: str,
    result: dict[str, Any],
    metadata: dict[str, Any],
    identifier: str | None = None,
) -> Annotation | None:
    if trace_id is None:
        return None
    return {
        "trace_id": trace_id,
        "name": name,
        "identifier": identifier or f"{trace_id}:{name}",
        "annotator_kind": kind,
        "result": result,
        "metadata": metadata,
    }


def _score(verdict: Verdict) -> int:
    return 1 if verdict is Verdict.GOOD else 0


@dataclass(frozen=True)
class _Pause:
    until: float
    seconds: float


class Sender:
    """Sends what waits. It holds the pauses in memory, so a new one forgets them.

    An outage pauses all sending. Any other refusal, such as that of a trace that
    has not arrived, pauses that one item. A pause starts at 10 seconds and doubles
    up to an hour.
    """

    def __init__(
        self,
        settings: Settings,
        *,
        clock: Callable[[], float] = time.monotonic,
        now: Callable[[], datetime] = utc_now,
    ) -> None:
        self._settings = settings
        self._clock = clock
        self._now = now
        self._all: _Pause | None = None
        self._items: dict[str, _Pause] = {}
        self._warned = False

    def send(self, stopped: threading.Event | None = None) -> None:
        """Send one round of what waits and is not paused, until `stopped` is set."""
        key = self._settings.phoenix_api_key
        if key is None:
            return
        waiting = self._waiting()
        if self._paused(self._all):
            return
        for file, content, pending in waiting:
            if stopped is not None and stopped.is_set():
                return
            if self._paused(self._items.get(file.name)):
                continue
            try:
                send_once(self._request(pending, key.get_secret_value()), timeout=TIMEOUT_SECONDS)
            except Exception as error:
                if _is_outage(error):
                    self._all = self._longer(self._all)
                    self._warn(error)
                    return
                self._answered()
                self._items[file.name] = self._longer(self._items.get(file.name))
                continue
            self._answered()
            self._items.pop(file.name, None)
            self._done(file, content)

    def _waiting(self) -> list[tuple[Path, bytes, _Pending]]:
        """What waits, once what is for a trace that is gone by now is dropped."""
        waiting = []
        for file in sorted((self._settings.data_dir / PENDING).glob("*.json")):
            with suppress(OSError, ValidationError):
                content = file.read_bytes()
                pending = _Pending.model_validate_json(content)
                if self._now() - pending.asked_at > GIVEN_UP:
                    self._items.pop(file.name, None)
                    self._done(file, content)
                else:
                    waiting.append((file, content, pending))
        return waiting

    def _request(self, pending: _Pending, key: str) -> urllib.request.Request:
        url = str(self._settings.phoenix_url).rstrip("/")
        headers = {"Authorization": f"Bearer {key}"}
        if pending.method == "remove":
            query = urllib.parse.urlencode(
                {"name": pending.name, "identifier": pending.identifier, "delete_all": "true"}
            )
            path = f"/v1/projects/{_PROJECT}/trace_annotations?{query}"
            return urllib.request.Request(  # noqa: S310 - the URL is an HttpUrl
                f"{url}{path}", headers=headers, method="DELETE"
            )
        # `sync=true`: only then does Phoenix say that a trace has not arrived.
        return urllib.request.Request(  # noqa: S310
            f"{url}/v1/trace_annotations?sync=true",
            data=json.dumps({"data": [pending.annotation]}).encode(),
            headers={**headers, "Content-Type": "application/json"},
            method="POST",
        )

    def _done(self, file: Path, content: bytes) -> None:
        """Delete a file, unless a newer wish replaced it meanwhile."""
        with suppress(OSError), history.locked(self._settings):
            if file.read_bytes() == content:
                file.unlink()

    def _paused(self, pause: _Pause | None) -> bool:
        return pause is not None and self._clock() < pause.until

    def _longer(self, before: _Pause | None) -> _Pause:
        seconds = FIRST_PAUSE_SECONDS
        if before is not None:
            seconds = min(before.seconds * 2, LONGEST_PAUSE_SECONDS)
        return _Pause(self._clock() + seconds, seconds)

    def _warn(self, error: Exception) -> None:
        """Warn once for the whole of an outage."""
        marker = self._settings.data_dir / OUTAGE
        if self._warned or marker.exists():
            return
        self._warned = True
        logger.warning("Nothing can be recorded on traces: %s", failure_reason(error))
        with suppress(OSError):
            write_whole(marker, "")

    def _answered(self) -> None:
        """Phoenix answered, so an outage is over."""
        self._all = None
        self._warned = False
        with suppress(OSError):
            (self._settings.data_dir / OUTAGE).unlink(missing_ok=True)


def _is_outage(error: Exception) -> bool:
    """Whether Phoenix gave no answer, or one that would refuse everything else too."""
    if isinstance(error, urllib.error.HTTPError):
        return error.code in (401, 403, 429) or error.code >= 500
    return True
