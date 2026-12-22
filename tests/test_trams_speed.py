"""The speed of `homespeaker trams next` on a timetable of the real one's size."""

from __future__ import annotations

import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import pytest

from homespeaker.cli import EXIT_OK, main
from homespeaker.trams.live import LIVE_URL
from homespeaker.trams.timetable import TIMETABLE_URL, WARSAW
from tests.fake_feeds import FakeWeb, LiveStop, LiveTrip, StopTime, live_feed, timetable_zip

TRIPS = 15_000
CALLS = 30  # stop times of each trip: 450,000 in all
BUSY_TRIPS = 1_440  # one leaves the busy stop every minute of the day
BUSY_CALL = 15  # the busy stop is in the middle of those trips
LIVE_TRIPS = 400

# The command in a program of its own, as a person runs it: its live feed comes
# from a file, and any other request (the timetable is cached) is a failure.
PROGRAM = """
import io, sys, urllib.request
from pathlib import Path

feed = Path(sys.argv[1]).read_bytes()

def urlopen(url, timeout=None):
    if url != sys.argv[2]:
        raise AssertionError(url)
    return io.BytesIO(feed)

urllib.request.urlopen = urlopen

from homespeaker.cli import main

sys.exit(main(["trams", "next", "Busy"]))
"""


def clock(minutes: int) -> str:
    return f"{minutes // 60}:{minutes % 60:02}:00"


def large_timetable() -> bytes:
    stop_times: list[StopTime] = []
    for trip in range(TRIPS):
        start = trip % 1440
        for call in range(1, CALLS + 1):
            busy = trip < BUSY_TRIPS and call == BUSY_CALL
            stop = "busy" if busy else f"s{(trip + call) % 200}"
            at = clock(start + call)
            stop_times.append((f"t{trip}", at, at, stop, call))
    return timetable_zip(
        stops=[("busy", "Busy"), *((f"s{n}", f"Stop {n}") for n in range(200))],
        routes=[("4", "4")],
        trips=[(f"t{trip}", "4", "daily", "Salwator") for trip in range(TRIPS)],
        stop_times=stop_times,
        calendar=[("daily", "1111111", "20000101", "20991231")],
    )


def current_live_feed() -> bytes:
    """Delays for the trips that leave the busy stop around the real time."""
    now = datetime.now(UTC)
    minute = now.astimezone(WARSAW).hour * 60 + now.astimezone(WARSAW).minute
    first = minute - LIVE_TRIPS // 2 - BUSY_CALL
    trips = [
        LiveTrip(
            f"t{(first + number) % BUSY_TRIPS}",
            [LiveStop(sequence=1, departure_delay=60)],
        )
        for number in range(LIVE_TRIPS)
    ]
    return live_feed(trips, timestamp=now)


# TRAM-AC37, AC 10: the fake feed answers at once, so no wait for it is counted.
def test_a_query_on_a_cached_timetable_is_fast(
    monkeypatch: pytest.MonkeyPatch, clean_env: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(clean_env / "data"))
    web = FakeWeb(monkeypatch)
    web.answers[TIMETABLE_URL] = large_timetable()
    web.answers[LIVE_URL] = current_live_feed()
    assert main(["trams", "next", "Busy"]) == EXIT_OK
    capsys.readouterr()
    feed = clean_env / "live.pb"
    feed.write_bytes(current_live_feed())

    durations = []
    for _ in range(3):
        start = time.perf_counter()
        result = subprocess.run(
            [sys.executable, "-c", PROGRAM, str(feed), LIVE_URL],
            capture_output=True,
            text=True,
            check=False,
        )
        durations.append(time.perf_counter() - start)
        assert result.returncode == EXIT_OK, result.stderr
        assert " min  live" in result.stdout

    assert min(durations) < 0.5
