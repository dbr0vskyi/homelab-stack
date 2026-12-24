"""The gateway's background download of the day's timetable (`background-timetable-download`)."""

from __future__ import annotations

import asyncio
import logging
import threading
import urllib.error
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager, suppress
from datetime import UTC, date, datetime, timedelta
from datetime import time as clock_time
from pathlib import Path

import pytest

from homespeaker.gateway.timetable_ahead import keep_timetable_ahead
from homespeaker.trams import next_departures
from homespeaker.trams.live import LIVE_URL
from homespeaker.trams.timetable import (
    TIMETABLE_URL,
    WARSAW,
    TimetableUnavailableError,
    is_cached,
    load,
)
from tests.fake_feeds import FakeWeb, Reply, live_feed, timetable_zip

YESTERDAY = date(2026, 12, 21)
TODAY = date(2026, 12, 22)
TOMORROW = date(2026, 12, 23)
MINUTE = timedelta(minutes=1)
SECOND = timedelta(seconds=1)
HOUR = timedelta(hours=1)
NOT_A_ZIP = b"<html>maintenance</html>"
FAILING = Reply(error=urllib.error.URLError("down"))


def archive() -> bytes:
    return timetable_zip(
        stops=[("s1", "Rondo Mogilskie"), ("s2", "Bronowice")],
        routes=[("r4", "4")],
        trips=[("t1", "r4", "daily", "Bronowice")],
        stop_times=[("t1", "12:10:00", "12:10:00", "s1", 1), ("t1", "12:30:00", "", "s2", 2)],
        calendar=[("daily", "1111111", "20260101", "20261231")],
    )


def warsaw(day: date, hour: int, minute: int = 0) -> datetime:
    """A Warsaw wall-clock time, as the UTC moment that the program's clock gives."""
    return datetime.combine(day, clock_time(hour, minute), WARSAW).astimezone(UTC)


class FakeTime:
    """The loop's `clock` and `sleep`: the time moves only when a test moves it."""

    def __init__(self, now: datetime) -> None:
        self.now = now
        self.sleeps = 0

    def clock(self) -> datetime:
        return self.now

    async def sleep(self, _seconds: float) -> None:
        self.sleeps += 1
        await asyncio.sleep(0)

    async def tick(self) -> None:
        """Wait until the loop has looked at the time that is set now."""
        # Two more calls: the first may end a look that began at the old time.
        wanted = self.sleeps + 2
        async with asyncio.timeout(10):
            while self.sleeps < wanted:
                await asyncio.sleep(0.001)

    async def move_to(self, now: datetime) -> None:
        self.now = now
        await self.tick()


def join_downloads() -> None:
    for thread in threading.enumerate():
        if thread.name == "timetable-ahead":
            thread.join(10)
            assert not thread.is_alive()


@asynccontextmanager
async def running(
    folder: Path, fake: FakeTime, busy: Callable[[], bool] = lambda: False
) -> AsyncIterator[None]:
    """The loop, after its first look; it is stopped at the end of the block."""
    task = asyncio.create_task(
        keep_timetable_ahead(folder, busy=busy, clock=fake.clock, sleep=fake.sleep)
    )
    try:
        await fake.tick()
        yield
        assert not task.done()
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        join_downloads()


@pytest.fixture
def web(monkeypatch: pytest.MonkeyPatch) -> FakeWeb:
    fake = FakeWeb(monkeypatch)
    fake.answers[TIMETABLE_URL] = archive()
    return fake


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    return tmp_path / "data" / "homespeaker"


def requests(web: FakeWeb) -> int:
    return web.requests.count(TIMETABLE_URL)


def lines(caplog: pytest.LogCaptureFixture, level: int) -> list[str]:
    """The loop's log lines at `level`."""
    return [
        record.getMessage()
        for record in caplog.records
        if record.name == "homespeaker.gateway.timetable_ahead" and record.levelno == level
    ]


def cache(web: FakeWeb, folder: Path, day: date) -> None:
    """Put a copy of `day` into the folder, as another program would, and forget the request."""
    load(folder, day)
    web.requests.clear()


@pytest.mark.parametrize("copy_of", [None, YESTERDAY], ids=["empty folder", "yesterday's copy"])
# AHEAD-AC1, AC 1
def test_the_loop_downloads_at_its_start(web: FakeWeb, folder: Path, copy_of: date | None) -> None:
    if copy_of:
        cache(web, folder, copy_of)

    async def scenario() -> None:
        async with running(folder, FakeTime(warsaw(TODAY, 12))):
            assert requests(web) == 1
            assert is_cached(folder, TODAY)

    asyncio.run(scenario())


# AHEAD-AC2, AC 2
def test_a_copy_of_today_is_not_requested(web: FakeWeb, folder: Path) -> None:
    cache(web, folder, TODAY)
    fake = FakeTime(warsaw(TODAY, 12))

    async def scenario() -> None:
        async with running(folder, fake):
            assert requests(web) == 0
            fake.now = warsaw(TOMORROW, 0, 1)
            load(folder, TOMORROW, clock=fake.clock)  # as departures asked for at 00:01 do
            await fake.move_to(warsaw(TOMORROW, 0, 5))
            assert requests(web) == 1

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "day",
    [
        TOMORROW,
        date(2026, 3, 29),
        date(2026, 3, 30),
        date(2026, 10, 25),
        date(2026, 10, 26),
    ],
    ids=["ordinary", "spring change", "after spring", "autumn change", "after autumn"],
)
# AHEAD-AC3, AC 3
def test_the_new_date_is_requested_at_five_past_midnight(
    web: FakeWeb, folder: Path, day: date
) -> None:
    before = day - timedelta(days=1)
    cache(web, folder, before)
    fake = FakeTime(warsaw(before, 12))

    async def scenario() -> None:
        async with running(folder, fake):
            await fake.move_to(warsaw(day, 0, 5) - SECOND)
            assert requests(web) == 0
            await fake.move_to(warsaw(day, 0, 5))
            assert requests(web) == 1
            assert is_cached(folder, day)

    asyncio.run(scenario())


async def next_request_comes(web: FakeWeb, fake: FakeTime, at: datetime) -> None:
    """Assert that the next request is made at `at` and not a second before."""
    made = requests(web)
    await fake.move_to(at - SECOND)
    assert requests(web) == made
    await fake.move_to(at)
    assert requests(web) == made + 1


@pytest.mark.parametrize("departures_failed", [False, True], ids=["alone", "after departures"])
# AHEAD-AC4, AC 4
def test_the_first_failure_is_followed_after_the_pause(
    web: FakeWeb, folder: Path, departures_failed: bool
) -> None:
    web.answers[TIMETABLE_URL] = NOT_A_ZIP
    start = warsaw(TODAY, 12)
    if departures_failed:
        with pytest.raises(TimetableUnavailableError):
            load(folder, TODAY, clock=lambda: start - HOUR)
        web.requests.clear()
    fake = FakeTime(start)

    async def scenario() -> None:
        async with running(folder, fake):
            assert requests(web) == 1
            await next_request_comes(web, fake, start + 10 * MINUTE)

    asyncio.run(scenario())


# AHEAD-AC4, AC 4
def test_the_failures_of_yesterday_do_not_count(web: FakeWeb, folder: Path) -> None:
    web.answers[TIMETABLE_URL] = NOT_A_ZIP
    fake = FakeTime(warsaw(YESTERDAY, 12))

    async def scenario() -> None:
        async with running(folder, fake):
            await fake.move_to(warsaw(YESTERDAY, 12, 10))
            assert requests(web) == 2
            await fake.move_to(warsaw(TODAY, 0, 5))
            assert requests(web) == 3
            await next_request_comes(web, fake, warsaw(TODAY, 0, 15))

    asyncio.run(scenario())


# AHEAD-AC5, AC 4
def test_further_failures_are_followed_an_hour_later(web: FakeWeb, folder: Path) -> None:
    web.answers[TIMETABLE_URL] = NOT_A_ZIP
    start = warsaw(TODAY, 21, 20)
    fake = FakeTime(start)

    async def scenario() -> None:
        async with running(folder, fake):
            await next_request_comes(web, fake, start + 10 * MINUTE)  # the second, at 21:30
            await next_request_comes(web, fake, warsaw(TODAY, 22, 30))
            await next_request_comes(web, fake, warsaw(TODAY, 23, 30))
            # The retry of 00:30 is dropped: the new date is tried at 00:05.
            await next_request_comes(web, fake, warsaw(TOMORROW, 0, 5))

    asyncio.run(scenario())


# AHEAD-AC6, AC 4
def test_a_copy_from_another_program_ends_the_retries(web: FakeWeb, folder: Path) -> None:
    web.answers[TIMETABLE_URL] = NOT_A_ZIP
    start = warsaw(TODAY, 12)
    fake = FakeTime(start)

    async def scenario() -> None:
        async with running(folder, fake):
            assert requests(web) == 1
            web.answers[TIMETABLE_URL] = archive()
            load(folder, TODAY, clock=lambda: start + 10 * MINUTE)
            await fake.move_to(start + 10 * MINUTE)
            await fake.move_to(start + 2 * HOUR)
            assert requests(web) == 2

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("failed_at", "start", "due_at"),
    [
        (warsaw(TODAY, 11, 57), warsaw(TODAY, 12), warsaw(TODAY, 12, 7)),
        (warsaw(YESTERDAY, 23, 58), warsaw(YESTERDAY, 23, 59), warsaw(TODAY, 0, 8)),
    ],
    ids=["at the start", "over midnight"],
)
# AHEAD-AC7, AC 4
def test_a_held_back_download_starts_when_the_pause_is_over(
    web: FakeWeb,
    folder: Path,
    caplog: pytest.LogCaptureFixture,
    failed_at: datetime,
    start: datetime,
    due_at: datetime,
) -> None:
    web.answers[TIMETABLE_URL] = NOT_A_ZIP
    with pytest.raises(TimetableUnavailableError):
        load(folder, failed_at.astimezone(WARSAW).date(), clock=lambda: failed_at)
    web.requests.clear()
    fake = FakeTime(start)

    async def scenario() -> None:
        async with running(folder, fake):
            await next_request_comes(web, fake, due_at)
            assert len(lines(caplog, logging.WARNING)) == 1  # of the download just made
            # Having been held back counts as no failure: the pause, not an hour.
            await next_request_comes(web, fake, due_at + 10 * MINUTE)

    asyncio.run(scenario())


# AHEAD-AC8, AC 5
def test_nothing_is_requested_while_busy(web: FakeWeb, folder: Path) -> None:
    serving = True
    fake = FakeTime(warsaw(TODAY, 12))

    async def scenario() -> None:
        nonlocal serving
        async with running(folder, fake, busy=lambda: serving):
            await fake.move_to(warsaw(TODAY, 13))
            assert requests(web) == 0
            serving = False
            await fake.tick()
            assert requests(web) == 1

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("bad", "copy_of", "kind"),
    [(archive()[:100], YESTERDAY, "BadZipFile"), (FAILING, None, "FetchError")],
    ids=["cut short, yesterday's copy", "fetch fails, no copy"],
)
# AHEAD-AC12, AC 7
def test_each_failed_download_is_warned_about_once(
    web: FakeWeb,
    folder: Path,
    caplog: pytest.LogCaptureFixture,
    bad: bytes | Reply,
    copy_of: date | None,
    kind: str,
) -> None:
    if copy_of:
        cache(web, folder, copy_of)
    web.answers[TIMETABLE_URL] = bad
    fake = FakeTime(warsaw(TODAY, 12))

    async def scenario() -> None:
        async with running(folder, fake):
            for failures in (1, 2):
                await fake.tick()
                warnings = lines(caplog, logging.WARNING)
                assert len(warnings) == failures
                assert kind in warnings[-1]
                fake.now += 10 * MINUTE
                await fake.tick()

    asyncio.run(scenario())


@pytest.mark.parametrize("broken", ["a check", "the thread"])
# AHEAD-AC10, AC 7
def test_an_error_around_the_download_does_not_end_the_loop(
    web: FakeWeb,
    folder: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    broken: str,
) -> None:
    failing = True
    start_thread = threading.Thread.start

    def start(thread: threading.Thread) -> None:
        if failing and broken == "the thread" and thread.name == "timetable-ahead":
            raise ZeroDivisionError
        start_thread(thread)

    def busy() -> bool:
        if failing and broken == "a check":
            raise ZeroDivisionError
        return False

    monkeypatch.setattr(threading.Thread, "start", start)
    began = warsaw(TODAY, 12)
    fake = FakeTime(began)

    async def scenario() -> None:
        nonlocal failing
        async with running(folder, fake, busy=busy):
            for _ in range(3):
                await fake.tick()
            await fake.move_to(began + 9 * MINUTE)
            warnings = lines(caplog, logging.WARNING)
            assert len(warnings) == 1
            assert "ZeroDivisionError" in warnings[0]
            failing = False
            await fake.tick()
            assert requests(web) == 0  # the retry time is not there yet
            await fake.move_to(began + 10 * MINUTE)
            assert requests(web) == 1

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("answer", "cached", "ready_lines"),
    [(None, False, 1), (NOT_A_ZIP, False, 0), (None, True, 0)],
    ids=["downloaded", "failed", "already there"],
)
# AHEAD-AC13, AC 1
def test_a_ready_timetable_is_logged(
    web: FakeWeb,
    folder: Path,
    caplog: pytest.LogCaptureFixture,
    answer: bytes | None,
    cached: bool,
    ready_lines: int,
) -> None:
    caplog.set_level(logging.INFO)
    if cached:
        cache(web, folder, TODAY)
    if answer:
        web.answers[TIMETABLE_URL] = answer
    fake = FakeTime(warsaw(TODAY, 12))

    async def scenario() -> None:
        async with running(folder, fake):
            await fake.tick()

    asyncio.run(scenario())

    ready = lines(caplog, logging.INFO)
    assert len(ready) == ready_lines
    assert all("ready" in line for line in ready)


# TRAM-AC34, AC 9
def test_departures_after_a_background_download_request_no_timetable(
    web: FakeWeb, folder: Path, clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = warsaw(TODAY, 12)
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(folder))
    monkeypatch.setattr("homespeaker.trams.board.utc_now", lambda: now)
    web.answers[LIVE_URL] = live_feed(timestamp=now)

    async def scenario() -> None:
        async with running(folder, FakeTime(now)):
            assert requests(web) == 1

    asyncio.run(scenario())
    board = next_departures("Rondo Mogilskie")

    assert [departure.line for departure in board.departures] == ["4"]
    assert requests(web) == 1
