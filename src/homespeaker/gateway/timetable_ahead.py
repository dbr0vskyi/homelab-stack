"""Download the day's tram timetable before anybody asks for departures.

The loop looks at the clock once a second instead of computing one long sleep, so
a clock change, a clock set after boot, a copy from another program and a pause
are all conditions of one check.

The download runs in a daemon thread, because a stop of the gateway must not wait
for it: the program ends without joining daemon threads, while the thread of
`asyncio.to_thread` would be waited for.
"""

from __future__ import annotations

import asyncio
import logging
import threading
from collections.abc import Awaitable, Callable
from contextlib import suppress
from datetime import date, datetime, time, timedelta
from pathlib import Path

from homespeaker.clock import utc_now
from homespeaker.trams.timetable import (
    PAUSE,
    WARSAW,
    TimetableUnavailableError,
    held_back,
    is_cached,
    load,
)

TICK_SECONDS = 1.0
# The Warsaw time from which a new date's timetable is asked for.
FIRST_OF_DAY = time(0, 5)
# The wait after the second and each further failure of a date.
LATER_RETRY = timedelta(hours=1)

logger = logging.getLogger(__name__)


async def keep_timetable_ahead(
    data_dir: Path,
    *,
    busy: Callable[[], bool],
    clock: Callable[[], datetime] = utc_now,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> None:
    """Keep today's timetable cached in `data_dir`, until cancelled.

    No download is started while `busy` answers true. A failure is logged and
    tried again later; it never ends the loop.
    """
    started_on = clock().astimezone(WARSAW).date()
    failed_at: datetime | None = None
    failures = 0  # in a row on the date of `failed_at`
    while True:
        failure: Exception | None = None
        try:
            now = clock()
            local = now.astimezone(WARSAW)
            today = local.date()
            # The order matters: the cheap questions first, the files last.
            due = (
                (today == started_on or local.time() >= FIRST_OF_DAY)
                and not _waits_for_retry(now, failed_at, failures)
                and not busy()
                and not is_cached(data_dir, today)
                and not held_back(data_dir, now)
            )
            if due:
                failure = await _download(data_dir, today, clock)
                # Not cached and no failure: another program's pause began meanwhile.
                if failure is None and is_cached(data_dir, today):
                    logger.info("A tram timetable is ready")
        # Whatever goes wrong, the gateway goes on and the next try waits.
        except Exception as error:
            failure = error
        if failure is not None:
            # The type only: the message could hold the data folder's path.
            logger.warning("The background timetable download failed: %s", type(failure).__name__)
            now = clock()
            same_date = failed_at is not None and _warsaw_date(failed_at) == _warsaw_date(now)
            failures = failures + 1 if same_date else 1
            failed_at = now
        await sleep(TICK_SECONDS)


def _warsaw_date(moment: datetime) -> date:
    return moment.astimezone(WARSAW).date()


def _waits_for_retry(now: datetime, failed_at: datetime | None, failures: int) -> bool:
    """Whether the last failure, if it is of today, still holds the next try back."""
    if failed_at is None or _warsaw_date(failed_at) != _warsaw_date(now):
        return False
    delay = PAUSE if failures == 1 else LATER_RETRY
    # A time after `now` means the clock was set back: that holds nothing back.
    return timedelta() <= now - failed_at < delay


async def _download(data_dir: Path, today: date, clock: Callable[[], datetime]) -> Exception | None:
    """Run `load` in a daemon thread and return the error of a failed download."""
    loop = asyncio.get_running_loop()
    outcome: asyncio.Future[Exception | None] = loop.create_future()

    def finish(error: Exception | None) -> None:
        if not outcome.done():  # it is cancelled when the loop is stopped
            outcome.set_result(error)

    def work() -> None:
        errors: list[Exception] = []
        try:
            load(data_dir, today, clock=clock, on_failure=errors.append)
        except TimetableUnavailableError:
            pass  # a failure is in `errors` already; a held-back call has none
        except Exception as error:
            errors.append(error)
        # RuntimeError: the event loop is closed, so nobody waits for the outcome.
        with suppress(RuntimeError):
            loop.call_soon_threadsafe(finish, errors[0] if errors else None)

    threading.Thread(target=work, daemon=True, name="timetable-ahead").start()
    return await outcome
