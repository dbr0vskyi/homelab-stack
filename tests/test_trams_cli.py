"""The `homespeaker trams next` command (tram-departures.spec.md)."""

from __future__ import annotations

import urllib.error
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from homespeaker.cli import EXIT_BAD_SETTINGS, EXIT_NO_TIMETABLE, EXIT_OK, EXIT_UNKNOWN_STOP, main
from homespeaker.trams.live import LIVE_URL
from homespeaker.trams.timetable import TIMETABLE_URL, WARSAW
from tests.fake_feeds import FakeWeb, LiveStop, LiveTrip, Reply, live_feed, timetable_zip

NOW = datetime(2026, 12, 22, 10, 0, tzinfo=WARSAW)
DOWN = Reply(error=urllib.error.URLError("down"))
NO_DEPARTURE = "No departure in the next 60 minutes."
NO_LIVE_DATA = "Live data is unavailable."
OLD_TIMETABLE = "The timetable may be out of date."
STOP_NAMES = [
    "Rondo Mogilskie",
    "Wawel",
    "Dworzec Główny Tunel",
    "Dworzec Główny Zachód",
    "Łagiewniki",
    "Bronowice",
    "Czerwone Maki",
]


class World:
    """The fake feeds and clock of one test.

    Two trams leave `Rondo Mogilskie` and one leaves `Łagiewniki`.
    """

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.web = FakeWeb(monkeypatch)
        self.now = NOW
        monkeypatch.setattr("homespeaker.trams.board.utc_now", lambda: self.now)
        self.web.answers[TIMETABLE_URL] = timetable_zip(
            stops=[(str(number), name) for number, name in enumerate(STOP_NAMES)],
            routes=[("6", "6"), ("14", "14")],
            trips=[
                ("late", "6", "daily", "Wawel"),
                ("soon", "14", "daily", "Bronowice"),
                ("other", "6", "daily", "Wawel"),
            ],
            stop_times=[
                ("late", "10:09:00", "10:09:00", "0", 1),
                ("late", "10:30:00", "10:30:00", "1", 2),
                ("soon", "10:02:00", "10:02:00", "0", 1),
                ("soon", "10:30:00", "10:30:00", "5", 2),
                ("other", "10:07:00", "10:07:00", "4", 1),
                ("other", "10:30:00", "10:30:00", "1", 2),
            ],
            calendar=[("daily", "1111111", "20260101", "20271231")],
        )
        self.live()

    def live(self) -> None:
        """A fresh live feed that has the line 6 tram leave at 10:04."""
        trip = LiveTrip("late", [LiveStop("0", departure=NOW + timedelta(minutes=4))])
        self.web.answers[LIVE_URL] = live_feed([trip], timestamp=self.now)


@pytest.fixture
def world(monkeypatch: pytest.MonkeyPatch, clean_env: Path) -> World:
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(clean_env / "data"))
    return World(monkeypatch)


def run(capsys: pytest.CaptureFixture[str], *arguments: str) -> tuple[int, list[str], str]:
    """The exit code, the lines on stdout and the text on stderr of `trams next`."""
    code = main(["trams", "next", *arguments])
    output = capsys.readouterr()
    return code, output.out.splitlines(), output.err


# TRAM-AC25, AC 1: soonest first, and no notice when both feeds are fine.
def test_one_line_per_departure(world: World, capsys: pytest.CaptureFixture[str]) -> None:
    code, lines, errors = run(capsys, "rondo mogilskie")

    assert code == EXIT_OK
    assert lines == [" 14  Bronowice  2 min  scheduled", "  6  Wawel  4 min  live"]
    assert errors == ""


@pytest.mark.parametrize(
    ("stop", "line", "expected"),
    [
        ("Rondo Mogilskie", "6", ["  6  Wawel  4 min  live"]),
        ("Rondo Mogilskie", "50", [NO_DEPARTURE]),
        ("Łagiewniki", "14", [NO_DEPARTURE]),  # never stops there, and line 6 leaves
        ("Bronowice", "14", [NO_DEPARTURE]),  # its trip ends there
        ("Rondo Mogilskie", " 6 ", ["  6  Wawel  4 min  live"]),
    ],
)
def test_a_line_can_be_picked(
    world: World, capsys: pytest.CaptureFixture[str], stop: str, line: str, expected: list[str]
) -> None:
    # TRAM-AC10, AC 8
    code, lines, _ = run(capsys, stop, "--line", line)

    assert code == EXIT_OK
    assert lines == expected


@pytest.mark.parametrize("asked", ["lagiewniki", "lagiew"])
# TRAM-AC2, TRAM-AC4, AC 3: typed without capitals or Polish letters, whole or in part.
def test_a_name_without_diacritics_selects_the_stop(
    world: World, capsys: pytest.CaptureFixture[str], asked: str
) -> None:
    code, lines, _ = run(capsys, asked)

    assert code == EXIT_OK
    assert lines == ["  6  Wawel  7 min  scheduled"]  # the tram of `Łagiewniki`


# TRAM-AC5, AC 4
def test_a_part_of_two_names_is_refused_with_both(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    code, lines, errors = run(capsys, "dworzec glowny")

    assert code == EXIT_UNKNOWN_STOP == 2
    assert lines == []
    assert errors.splitlines() == [
        "Unknown stop: dworzec glowny. Stop names that match or are closest:",
        "  Dworzec Główny Tunel",
        "  Dworzec Główny Zachód",
    ]


# TRAM-AC46
def test_a_name_like_no_stop_says_so(world: World, capsys: pytest.CaptureFixture[str]) -> None:
    code, lines, errors = run(capsys, "hogwarts")

    assert code == EXIT_UNKNOWN_STOP
    assert lines == []
    assert errors == "Unknown stop: hogwarts. No stop has a similar name.\n"


# TRAM-AC6, AC 4
def test_a_misspelled_name_gets_the_similar_names(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _, errors = run(capsys, "lagiewnicki")

    suggested = errors.splitlines()[1:]
    assert code == EXIT_UNKNOWN_STOP
    # The word `Główny` is like the name at 0.59, by sound.
    assert suggested == ["  Łagiewniki", "  Dworzec Główny Zachód", "  Dworzec Główny Tunel"]


# TRAM-AC6: `vovil` is like `Wawel` by sound more than by spelling.
def test_a_name_that_sounds_like_a_stop_gets_that_stop_first(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    code, lines, errors = run(capsys, "vovil")

    suggested = errors.splitlines()[1:]
    assert code == EXIT_UNKNOWN_STOP
    assert lines == []
    assert suggested[0] == "  Wawel"
    assert len(suggested) <= 3


@pytest.mark.parametrize("later", [False, True], ids=["departures", "no departure"])
@pytest.mark.parametrize(
    ("live_down", "download"),
    [
        (False, None),
        (True, None),
        (False, DOWN),
        (True, DOWN),
        (False, b"<html>maintenance</html>"),
    ],
    ids=["no notice", "live", "timetable", "both", "unreadable timetable"],
)
def test_the_notices_that_apply_are_printed(
    world: World,
    capsys: pytest.CaptureFixture[str],
    later: bool,
    live_down: bool,
    download: Reply | bytes | None,
) -> None:
    # TRAM-AC26, TRAM-AC27, TRAM-AC28, TRAM-AC35, AC 16
    run(capsys, "Rondo Mogilskie")  # caches today's timetable
    # The next date: the timetable is requested again.
    world.now = NOW + timedelta(days=1, hours=2 if later else 0)
    world.live()
    if live_down:
        world.web.answers[LIVE_URL] = DOWN
    if download is not None:
        world.web.answers[TIMETABLE_URL] = download

    code, lines, _ = run(capsys, "Rondo Mogilskie")

    notices = [NO_LIVE_DATA] * live_down + [OLD_TIMETABLE] * (download is not None)
    assert code == EXIT_OK
    if later:
        assert lines == [NO_DEPARTURE, *notices]
    else:
        assert len(lines) == 2 + len(notices)
        assert lines[2:] == notices


# TRAM-AC65, AC 5: the stop has directions, and the command does not print them.
def test_no_departure_is_one_line_without_directions(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    world.now = NOW - timedelta(hours=2)  # the trams of 10:00 are more than 60 minutes away
    world.live()

    code, lines, _ = run(capsys, "Rondo Mogilskie")

    assert code == EXIT_OK
    assert lines == [NO_DEPARTURE]


# TRAM-AC36, AC 15: without a cached timetable, then with one.
def test_a_failed_download_without_and_with_a_cached_timetable(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    good = world.web.answers[TIMETABLE_URL]
    world.web.answers[TIMETABLE_URL] = DOWN

    code, lines, errors = run(capsys, "Rondo Mogilskie")

    assert code == EXIT_NO_TIMETABLE == 1
    assert lines == []
    assert errors == "The timetable is not available.\n"

    # TRAM-AC45, AC 5: for 10 minutes the download is not tried again.
    world.web.answers[TIMETABLE_URL] = good
    world.now = NOW + timedelta(minutes=9)
    assert run(capsys, "Rondo Mogilskie")[0] == EXIT_NO_TIMETABLE
    assert world.web.requests.count(TIMETABLE_URL) == 1

    # Once a timetable is cached, a failed download of a later date is only noted.
    world.now = NOW + timedelta(minutes=10)
    world.live()
    run(capsys, "Rondo Mogilskie")
    world.now = NOW + timedelta(days=1)
    world.live()
    world.web.answers[TIMETABLE_URL] = DOWN

    code, lines, _ = run(capsys, "Rondo Mogilskie")

    assert code == EXIT_OK
    assert lines[-1] == OLD_TIMETABLE


def test_an_invalid_setting_is_named(
    world: World, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "LOUD")

    code, lines, errors = run(capsys, "Rondo Mogilskie")

    assert code == EXIT_BAD_SETTINGS
    assert lines == []
    assert "SPEAKER_LOG_LEVEL" in errors
    assert "LOUD" not in errors
    assert "Traceback" not in errors
