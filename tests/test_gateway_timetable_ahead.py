"""The gateway's background download of the day's timetable (`background-timetable-download`)."""

from __future__ import annotations

import asyncio
import logging
import os
import signal
import threading
import urllib.error
from collections.abc import AsyncIterator, Callable, Coroutine, Iterator
from contextlib import asynccontextmanager, suppress
from datetime import UTC, date, datetime, timedelta
from datetime import time as clock_time
from functools import partial
from pathlib import Path
from typing import Any

import pytest

from homespeaker import cli
from homespeaker.gateway import control, service
from homespeaker.gateway.follow_up import FOLLOW_UP_PHRASE
from homespeaker.gateway.timetable_ahead import keep_timetable_ahead
from homespeaker.trams import next_departures, timetable
from homespeaker.trams.live import LIVE_URL
from homespeaker.trams.timetable import (
    TIMETABLE_URL,
    WARSAW,
    TimetableUnavailableError,
    cached,
    is_cached,
    load,
)
from tests.fake_device import SPOKEN, Gateway, LabelledVoice, gateway, wait_until
from tests.fake_feeds import FakeWeb, Reply, live_feed, timetable_zip
from tests.test_agent import API_KEY, FakeClaude, words
from tests.test_gateway_command import CountingDevice, Fakes, fakes, gateway_env, running_gateway
from tests.test_gateway_follow_up import offer_listen, turn

__all__ = ["fakes", "gateway_env"]  # fixtures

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


# AHEAD-AC1, AC 1
def test_a_start_just_after_midnight_does_not_wait_for_five_past(
    web: FakeWeb, folder: Path
) -> None:
    cache(web, folder, YESTERDAY)

    async def scenario() -> None:
        async with running(folder, FakeTime(warsaw(TODAY, 0, 2))):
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


# AHEAD-AC5, AC 4
def test_a_clock_that_is_set_back_holds_no_download_back(web: FakeWeb, folder: Path) -> None:
    web.answers[TIMETABLE_URL] = b"not a timetable"
    fake = FakeTime(warsaw(TODAY, 12))

    async def scenario() -> None:
        async with running(folder, fake):
            assert requests(web) == 1
            await fake.move_to(warsaw(TODAY, 9))
            assert requests(web) == 2

    asyncio.run(scenario())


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


# ------------------------------------------------ with the gateway that serves turns

HELD_TEXT = "Hold on"


class HeldVoice(LabelledVoice):
    """A voice that keeps a `say` turn under way until it is released."""

    def __init__(self) -> None:
        super().__init__()
        self.release = asyncio.Event()

    async def speak(self, text: str) -> AsyncIterator[bytes]:
        if text == HELD_TEXT:
            await self.release.wait()
        async for audio in super().speak(text):
            yield audio


@pytest.fixture
def turns_env(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)


@asynccontextmanager
async def beside(folder: Path, rig: Gateway) -> AsyncIterator[FakeTime]:
    """The loop beside a gateway, held back while that gateway serves somebody."""
    fake = FakeTime(warsaw(TODAY, 12))
    async with running(folder, fake, busy=lambda: rig.service.is_serving):
        yield fake


@pytest.mark.parametrize("phrase", ["Hey Jarvis", "say"])
# AHEAD-AC8, AC 5
def test_no_download_starts_during_a_turn(
    web: FakeWeb, folder: Path, turns_env: None, phrase: str
) -> None:
    async def scenario() -> None:
        voice = HeldVoice()
        async with gateway(FakeClaude(words("It is noon.")), voice=voice) as rig:
            if phrase == "say":
                await offer_listen(rig)
                said = asyncio.create_task(rig.service.say(HELD_TEXT))
                await wait_until(lambda: ("start", "say") in rig.device.log)
            else:
                await rig.device.wake()
            async with beside(folder, rig) as fake:
                await fake.tick()
                assert requests(web) == 0
                if phrase == "say":
                    voice.release.set()
                    assert await said is None
                else:
                    await rig.device.send_speech(SPOKEN)
                    await rig.device.turns_ended()
                await wait_until(lambda: requests(web) == 1)

    asyncio.run(scenario())


# AHEAD-AC8, AC 5
def test_the_download_waits_ten_seconds_after_a_request_to_listen(
    web: FakeWeb, folder: Path, turns_env: None
) -> None:
    seconds = 100.0

    async def scenario() -> None:
        nonlocal seconds
        async with gateway(FakeClaude(words("It is noon.")), clock=lambda: seconds) as rig:
            await offer_listen(rig)
            await turn(rig)  # the speaker is asked to listen, and starts no turn
            assert len(rig.device.pauses) == 1
            async with beside(folder, rig) as fake:
                seconds = 109.9
                await fake.tick()
                assert requests(web) == 0
                seconds = 110.0
                await fake.tick()
                assert requests(web) == 1

    asyncio.run(scenario())


@pytest.mark.parametrize("then", ["a follow-up turn", "a lost connection"])
# AHEAD-AC8, AC 5
def test_the_download_starts_once_no_follow_up_is_listened_for(
    web: FakeWeb, folder: Path, turns_env: None, monkeypatch: pytest.MonkeyPatch, then: str
) -> None:
    # One follow-up turn: after it the speaker is not asked to listen again.
    monkeypatch.setenv("SPEAKER_FOLLOW_UP_TURNS", "1")
    seconds = 100.0

    async def scenario() -> None:
        nonlocal seconds
        claude = FakeClaude(*[words("It is noon.")] * 2)
        async with gateway(claude, clock=lambda: seconds) as rig:
            await offer_listen(rig)
            await turn(rig)
            async with beside(folder, rig) as fake:
                assert requests(web) == 0
                if then == "a follow-up turn":
                    await rig.device.wake(FOLLOW_UP_PHRASE)
                    seconds += 60  # the turn alone holds the download back now
                    await fake.tick()
                    assert requests(web) == 0
                    await rig.device.send_speech(SPOKEN)
                    await rig.device.turns_ended(2)
                else:
                    rig.device.drop()
                await wait_until(lambda: requests(web) == 1)
                assert len(rig.device.pauses) == 1

    asyncio.run(scenario())


# ------------------------------------------------------- with `homespeaker gateway`


@pytest.fixture
def real_download(fakes: Fakes, folder: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """The gateway of `Fakes`, with its background download and `folder` as data folder."""
    monkeypatch.setattr(service, "keep_timetable_ahead", keep_timetable_ahead)
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(folder))
    yield
    join_downloads()


class Held:
    """Keeps a part of the download under way until the test releases it."""

    def __init__(
        self,
        monkeypatch: pytest.MonkeyPatch,
        part: str,
        once_held: Callable[[], None] = lambda: None,
    ) -> None:
        self.entered = threading.Event()
        self.release = threading.Event()
        self.ended = threading.Event()  # the part is no longer held
        self.thread: threading.Thread | None = None  # the one that is held
        real = getattr(timetable, part)

        def held(*args: object) -> object:
            self.thread = threading.current_thread()
            self.entered.set()
            once_held()
            self.release.wait(10)
            self.ended.set()
            return real(*args)

        monkeypatch.setattr(timetable, part, held)

    def let_go(self) -> None:
        self.release.set()
        join_downloads()


class Watched(CountingDevice):
    """Stops a gateway that no test has stopped, so that a failing test ends."""

    async def connect(
        self,
        on_stop: Callable[[bool], Coroutine[Any, Any, None]] | None = None,
        login: bool = False,
        log_errors: bool = True,
    ) -> None:
        await super().connect(on_stop, login, log_errors)
        asyncio.get_running_loop().call_later(5, os.kill, os.getpid(), signal.SIGTERM)


def stopped_during_the_download(
    fakes: Fakes, monkeypatch: pytest.MonkeyPatch, part: str, number: signal.Signals
) -> Held:
    """Run `homespeaker gateway`, stopped by `number` while `part` of a download is held."""
    fakes.device = Watched()
    held = Held(monkeypatch, part, lambda: os.kill(os.getpid(), number))
    assert cli.main(["gateway"]) == cli.EXIT_OK
    assert held.entered.is_set()
    return held


async def ask_the_time(fakes: Fakes) -> None:
    """A whole turn that asks nothing about trams, which is answered aloud."""
    fakes.transcriber.text = "What time is it?"
    await fakes.device.wake()
    await fakes.device.send_speech(SPOKEN)
    await fakes.device.turns_ended()
    assert len(fakes.claude.requests) == 1
    assert fakes.device.sent_audio


# AHEAD-AC2, AC 2
def test_the_gateway_requests_no_timetable_with_a_copy_of_today(
    web: FakeWeb, folder: Path, fakes: Fakes, real_download: None
) -> None:
    cache(web, folder, datetime.now(WARSAW).date())

    async def scenario() -> None:
        async with running_gateway(fakes):
            await ask_the_time(fakes)  # by now the loop has had its first look
            join_downloads()
            assert requests(web) == 0

    asyncio.run(scenario())


# AHEAD-AC8, AC 5
def test_the_gateway_downloads_nothing_while_it_serves_somebody(
    web: FakeWeb,
    folder: Path,
    fakes: Fakes,
    real_download: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cache(web, folder, TODAY)  # nothing is due when the gateway starts
    fake = FakeTime(warsaw(TODAY, 12))
    # Only the time is handed in: `busy` stays the gateway's own.
    download = partial(keep_timetable_ahead, clock=fake.clock, sleep=fake.sleep)
    monkeypatch.setattr(service, "keep_timetable_ahead", download)

    async def scenario() -> None:
        async with running_gateway(fakes):
            await fakes.device.wake()
            await fake.move_to(warsaw(TOMORROW, 0, 5))
            assert requests(web) == 0  # a turn is under way
            await fakes.device.send_speech(SPOKEN)
            await fakes.device.turns_ended()
            await fake.tick()
            assert len(fakes.device.pauses) == 1
            assert requests(web) == 0  # the speaker was asked to listen
            fakes.device.drop()
            await wait_until(lambda: requests(web) == 1)

    asyncio.run(scenario())


# AHEAD-AC1, AC 1
def test_the_gateway_downloads_with_the_speaker_off(
    web: FakeWeb, folder: Path, fakes: Fakes, real_download: None
) -> None:
    fakes.device.switch_off()

    async def scenario() -> None:
        async with running_gateway(fakes, connected=False):
            await wait_until(lambda: cached(folder) is not None)

    asyncio.run(scenario())

    assert requests(web) == 1
    assert fakes.device.connections == 0


# AHEAD-AC9, AC 6
def test_the_gateway_connects_and_answers_while_a_download_is_under_way(
    web: FakeWeb,
    fakes: Fakes,
    real_download: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    held = Held(monkeypatch, "fetch")

    async def scenario() -> None:
        async with running_gateway(fakes):
            await wait_until(held.entered.is_set)
            assert await control.request({"command": "health"}) == "ready"
            await ask_the_time(fakes)
            assert not held.ended.is_set()

    try:
        asyncio.run(scenario())
    finally:
        held.let_go()


@pytest.mark.parametrize("failure", ["no zip", "unforeseen"])
# AHEAD-AC10, AC 7
def test_the_gateway_runs_on_after_a_failed_download(
    web: FakeWeb,
    fakes: Fakes,
    real_download: None,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    failure: str,
) -> None:
    web.answers[TIMETABLE_URL] = NOT_A_ZIP
    if failure == "unforeseen":

        def fetch(*args: object) -> bytes:
            raise ZeroDivisionError

        monkeypatch.setattr(timetable, "fetch", fetch)

    async def scenario() -> None:
        async with running_gateway(fakes) as task:
            await wait_until(lambda: lines(caplog, logging.WARNING))
            assert await control.request({"command": "health"}) == "ready"
            assert await control.request({"command": "status"}) == "connected"
            await ask_the_time(fakes)
            assert not task.done()

    asyncio.run(scenario())


# AHEAD-AC11, AC 7
def test_a_failed_download_is_not_spoken(
    web: FakeWeb, fakes: Fakes, real_download: None, caplog: pytest.LogCaptureFixture
) -> None:
    web.answers[TIMETABLE_URL] = NOT_A_ZIP

    async def scenario() -> None:
        async with running_gateway(fakes):
            await wait_until(lambda: lines(caplog, logging.WARNING))
            # A round trip through the gateway, after which it has had time to speak.
            assert await control.request({"command": "status"}) == "connected"
            assert fakes.device.log == []  # no turn, no action and no audio

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("number", "part"),
    [(signal.SIGTERM, "fetch"), (signal.SIGINT, "_build")],
    ids=["SIGTERM while it arrives", "SIGINT while it is made"],
)
# AHEAD-AC14, AC 8
def test_a_stop_does_not_wait_for_a_download(
    web: FakeWeb,
    fakes: Fakes,
    real_download: None,
    monkeypatch: pytest.MonkeyPatch,
    number: signal.Signals,
    part: str,
) -> None:
    held = stopped_during_the_download(fakes, monkeypatch, part, number)
    try:
        assert not held.ended.is_set()
        # `cli.main` returns without joining any thread; the program that ends
        # after it waits for every thread that is not a daemon.
        assert held.thread is not None
        assert held.thread.daemon
    finally:
        held.let_go()


@pytest.mark.parametrize("had_copy", [True, False], ids=["yesterday's copy", "no copy"])
# AHEAD-AC15, AC 8
def test_a_stopped_download_leaves_a_whole_timetable_or_none(
    web: FakeWeb,
    folder: Path,
    fakes: Fakes,
    real_download: None,
    monkeypatch: pytest.MonkeyPatch,
    had_copy: bool,
) -> None:
    whole = [("s1", "Rondo Mogilskie"), ("s2", "Bronowice")]
    yesterday = datetime.now(WARSAW).date() - timedelta(days=1)
    if had_copy:
        cache(web, folder, yesterday)

    def stops() -> list[tuple[str, str]] | None:
        copy = cached(folder)
        return None if copy is None else sorted(copy.stops(), key=lambda stop: stop[0])

    held = stopped_during_the_download(fakes, monkeypatch, "fetch", signal.SIGTERM)
    try:
        assert stops() == (whole if had_copy else None)
        assert is_cached(folder, yesterday) == had_copy
    finally:
        held.let_go()
    assert stops() == whole
