"""What the bot tells on its own: the speaker is down, yesterday's errors, spending,
and the new cases of questions without a useful answer and new feature requests.
It also makes the day's run that opens GitHub issues for the two.

`Watch.check` starts every 30 seconds, or at once after one that took longer. What
was already told is kept in a small file, so that a restart repeats nothing. It is
written after the message was sent: a message that could not be sent is tried again
at the next check.
"""

from __future__ import annotations

import asyncio
import logging
from collections import Counter
from collections.abc import Awaitable, Callable
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ValidationError

from homespeaker.costs import entries_cost
from homespeaker.gateway import control
from homespeaker.journal import Entry, Journal
from homespeaker.settings import Settings
from homespeaker.unanswered import issues
from homespeaker.unanswered.cases import Ability, Case, Cause
from homespeaker.unanswered.requests import FeatureRequest, RequestStore
from homespeaker.unanswered.store import CaseStore

CHECK_SECONDS = 30.0
# A restart of the gateway or of the speaker takes less.
DOWN_FOR = timedelta(minutes=3)
SUMMARY_TIME = time(9)
STATE_FILE = "telegram-state.json"
_STATUS_SECONDS = 5.0
# The message about cases counts these apart, in this order.
_COUNTED_BY_CAUSE = {
    Cause.MISUNDERSTOOD: "Misunderstood questions",
    Cause.CONTRADICTED: "Answers contradicted by a tool",
}

logger = logging.getLogger(__name__)

Send = Callable[[str], Awaitable[object]]


class _State(BaseModel):
    """What was already told."""

    speaker_is_down: bool = False
    summary_on: date | None = None
    spending_month: str = ""
    spending_mark: float = 0.0
    issues_on: date | None = None
    cases_on: date | None = None
    told_cases: tuple[str, ...] = ()
    told_requests: tuple[str, ...] = ()
    # The links of issues that no message about cases has held yet.
    issue_links: tuple[str, ...] = ()


async def speaker_connected() -> bool:
    """Whether a gateway on this computer answers that the speaker is connected."""
    try:
        async with asyncio.timeout(_STATUS_SECONDS):
            return await control.request({"command": "status"}) == "connected"
    except control.NoGatewayError, OSError, ValueError:  # a timeout is an `OSError`
        return False


class Watch:
    """The bot's alerts, sent with `send`."""

    def __init__(
        self,
        settings: Settings,
        journal: Journal,
        send: Send,
        *,
        now: Callable[[], datetime],
        connected: Callable[[], Awaitable[bool]] = speaker_connected,
    ) -> None:
        self._has_speaker = settings.speaker_host is not None
        self._marks = settings.spend_alerts
        self._zone = ZoneInfo(settings.timezone)
        self._path = settings.data_dir / STATE_FILE
        self._journal = journal
        self._case_days = settings.case_days
        self._token = settings.github_issues_token
        self._cases = CaseStore(settings, now=now)
        self._requests = RequestStore(settings)
        self._send = send
        self._now = now
        self._connected = connected
        self._down_since: datetime | None = None
        self._state = self._load()

    async def run(self) -> None:
        """Start a check every 30 seconds, or at once after a longer one, until cancelled."""
        clock = asyncio.get_running_loop()
        while True:
            started = clock.time()
            await self.check()
            # Counted from the start, so that a slow failing send does not add to the wait.
            await asyncio.sleep(max(0.0, started + CHECK_SECONDS - clock.time()))

    async def check(self) -> None:
        """Send what is due. One part that fails does not hold up the others."""
        parts = (
            self._check_speaker,
            self._check_errors,
            self._check_spending,
            # Issues before cases: the day's message holds the links of the day's issues.
            self._check_issues,
            self._check_cases,
        )
        for part in parts:
            try:
                await part()
            except Exception as error:
                # The type only: the message could hold the chat's id.
                logger.warning("An alert was not sent: %s", type(error).__name__)

    async def _check_speaker(self) -> None:
        if not self._has_speaker:
            return
        if await self._connected():
            self._down_since = None
            if self._state.speaker_is_down:
                await self._send("The speaker is back.")
                self._save(speaker_is_down=False)
            return
        now = self._now()
        if self._down_since is None:
            self._down_since = now
        if not self._state.speaker_is_down and now - self._down_since >= DOWN_FOR:
            minutes = int(DOWN_FOR.total_seconds() // 60)
            await self._send(
                f"The speaker is down: it has not been connected for {minutes} minutes."
            )
            self._save(speaker_is_down=True)

    async def _check_errors(self) -> None:
        now = self._now().astimezone(self._zone)
        today = now.date()
        if now.time() < SUMMARY_TIME or self._state.summary_on == today:
            return
        yesterday = today - timedelta(days=1)
        entries = await asyncio.to_thread(self._journal.read, yesterday, yesterday)
        if (text := summary(entries)) is not None:
            await self._send(text)
        self._save(summary_on=today)

    async def _check_spending(self) -> None:
        today = self._now().astimezone(self._zone).date()
        month = today.strftime("%Y-%m")
        told = self._state.spending_mark if self._state.spending_month == month else 0.0
        if not any(mark > told for mark in self._marks):
            return
        spent = entries_cost(
            await asyncio.to_thread(self._journal.read, today.replace(day=1), today)
        )
        # Only the highest one, when several were passed since the last check.
        passed = max((mark for mark in self._marks if told < mark <= spent), default=None)
        if passed is None:
            return
        await self._send(
            f"Claude has cost about ${spent:.2f} this month. That is past your ${passed:g} mark."
        )
        self._save(spending_month=month, spending_mark=passed)

    async def _check_issues(self) -> None:
        now = self._now().astimezone(self._zone)
        today = now.date()
        if self._token is None:
            return
        if now.time() < SUMMARY_TIME or self._state.issues_on == today:
            return
        # Saved before the first request: a run that fails waits for the next day.
        self._save(issues_on=today)
        cases = await self._kept_cases()
        requests = await asyncio.to_thread(self._requests.kept)
        # With no kept days only a feature request brings a run.
        if self._case_days == 0 and not requests:
            return
        # In a thread: the requests block, and the bot goes on answering.
        links = await asyncio.to_thread(issues.run, cases, issues.GitHub(self._token), requests)
        if links:
            self._save(issue_links=(*self._state.issue_links, *links))

    async def _check_cases(self) -> None:
        """Send the day's message about new cases and new feature requests."""
        now = self._now().astimezone(self._zone)
        today = now.date()
        if now.time() < SUMMARY_TIME or self._state.cases_on == today:
            return
        cases = await self._kept_cases()
        requests = await asyncio.to_thread(self._requests.kept)
        told_cases = set(self._state.told_cases)
        new_cases = [case for case in cases if case.id not in told_cases]
        told_requests = set(self._state.told_requests)
        new_requests = [request for request in requests if request.id not in told_requests]
        if not new_cases and not new_requests:
            self._save(cases_on=today)  # the links wait for the next message
            return
        await self._send(day_message(new_cases, self._state.issue_links, new_requests))
        self._save(
            cases_on=today,
            told_cases=tuple(case.id for case in cases),
            told_requests=tuple(request.id for request in requests),
            issue_links=(),
        )

    async def _kept_cases(self) -> list[Case]:
        """The kept cases; none where `SPEAKER_CASE_DAYS` is 0."""
        if self._case_days == 0:
            return []
        return await asyncio.to_thread(self._cases.kept)

    def _load(self) -> _State:
        try:
            return _State.model_validate_json(self._path.read_bytes())
        except OSError, ValidationError:  # the first start, or a damaged file
            return _State()

    def _save(self, **changes: object) -> None:
        # In memory first: without a writable disk, nothing is told at every check.
        self._state = self._state.model_copy(update=changes)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        aside = self._path.with_suffix(".tmp")
        aside.write_text(self._state.model_dump_json(), encoding="utf-8")
        aside.replace(self._path)


def summary(entries: list[Entry]) -> str | None:
    """The errors among a day's questions, the most frequent first. `None` without any."""
    # A check, a reading of a conversation and a judge call are no questions.
    entries = [entry for entry in entries if not (entry.check or entry.reading or entry.judge)]
    kinds = Counter(
        f"{entry.source}, {entry.failed_stage}: {entry.cause}"
        for entry in entries
        if entry.failed_stage is not None
    )
    if not kinds:
        return None
    lines = [f"Yesterday {kinds.total()} of {len(entries)} questions failed:"]
    lines += [f"• {kind} ({count}x)" for kind, count in kinds.most_common()]
    return "\n".join(lines)


def day_message(cases: list[Case], links: tuple[str, ...], requests: list[FeatureRequest]) -> str:
    """What the owner is told of a day: new cases, links and new feature requests.

    Cases of a cause in `_COUNTED_BY_CAUSE` are no missing ability: they are counted
    under its words, the others by group.
    """
    others = [case for case in cases if case.cause not in _COUNTED_BY_CAUSE]
    groups = Counter(case.group for case in others)
    causes = Counter(case.cause for case in cases)
    lines = []
    if cases:
        lines += [f"Questions without a useful answer since the last message: {len(cases)}"]
        lines += [f"• {group}: {count}" for group, count in groups.most_common()]
        lines += [
            f"{words}: {causes[cause]}"
            for cause, words in _COUNTED_BY_CAUSE.items()
            if causes[cause]
        ]
    if links:
        lines += ["Issues:", *links]
    other = [
        f"• {case.explanation}"
        for case in others
        if case.ability is Ability.OTHER and case.explanation
    ]
    if other:
        lines += ["Missing, as other:", *other]
    if requests:
        lines += [f"Feature requests since the last message: {len(requests)}"]
    for request in requests:
        # One line for the title and an indent for the text, so that no line of a
        # feature request looks like a heading of the message.
        lines += [f"• {' '.join(request.title.split())}"]
        lines += [f"  {line}" for line in request.what_it_should_do.splitlines()]
    return "\n".join(lines)
