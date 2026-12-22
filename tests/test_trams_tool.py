"""The tram departures tool of the agent (text-agent.spec.md, AGT-B28 to AGT-B33).

The feeds are fake and the model is scripted, so each test reads what the model
would be given.
"""

from __future__ import annotations

import json
import urllib.error
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from homespeaker import agent, cli
from homespeaker.settings import Settings
from homespeaker.trams.live import LIVE_URL
from homespeaker.trams.timetable import TIMETABLE_URL, WARSAW
from tests.fake_feeds import FakeWeb, LiveStop, LiveTrip, Reply, live_feed, timetable_zip
from tests.test_agent import API_KEY, FakeClaude, asks, use, words

NOW = datetime(2026, 12, 22, 10, 0, tzinfo=WARSAW)
DOWN = Reply(error=urllib.error.URLError("down"))
NO_TRAM = "No tram leaves in the next 60 minutes."
STOP_NAMES = [
    "Rondo Mogilskie",
    "Salwator",
    "Dworzec Główny Tunel imienia Bardzo Długiej Nazwy Przystanku",
    "Dworzec Główny Zachód imienia Bardzo Długiej Nazwy Przystanku",
    "Łagiewniki Sanktuarium Bożego Miłosierdzia",
    "Łagiewniki Zakłady Uzdatniania Wody i Zajezdnia",
    "Bronowice Małe Pętla Tramwajowa",
    "Czerwone Maki Parkuj i Jedź",
]


class World:
    """The fake feeds and clock of one test.

    Two trams leave `Rondo Mogilskie`; the line 6 one is live. None leaves
    `Salwator` for 2 hours.
    """

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.web = FakeWeb(monkeypatch)
        self.now = NOW
        monkeypatch.setattr("homespeaker.trams.board.utc_now", lambda: self.now)
        self.web.answers[TIMETABLE_URL] = timetable_zip(
            stops=[(str(number), name) for number, name in enumerate(STOP_NAMES)],
            routes=[("6", "6"), ("14", "14")],
            trips=[
                ("late", "6", "daily", "Salwator"),
                ("soon", "14", "daily", "Bronowice"),
                ("far", "14", "daily", "Bronowice"),
            ],
            stop_times=[
                ("late", "10:09:00", "10:09:00", "0", 1),
                ("late", "10:30:00", "10:30:00", "1", 2),
                ("soon", "10:02:00", "10:02:00", "0", 1),
                ("soon", "10:30:00", "10:30:00", "5", 2),
                ("far", "12:00:00", "12:00:00", "1", 1),
                ("far", "12:30:00", "12:30:00", "5", 2),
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


def ask_tool(**arguments: str) -> tuple[dict[str, Any], bool]:
    """Run a turn in which the model calls the tool once. Return the result and `is_error`."""
    claude = FakeClaude(asks(use("tram_departures", arguments)), words())
    turn = agent.run_turn(
        "When is the next tram?",
        settings=Settings(),
        client=claude.client,
        tools=agent.default_tools(Settings()),
    )
    assert turn.answer == "Done."
    [sent] = claude.results(1)
    return json.loads(sent["content"]), sent["is_error"]


def test_ask_offers_the_tool_and_gives_a_lines_departures(
    world: World, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # AGT-AC27, AC 1
    call = use("tram_departures", {"stop": "Rondo Mogilskie", "line": "6"})
    claude = FakeClaude(asks(call), words("In 4 minutes."))
    monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)

    assert cli.main(["ask", "When is the next tram 6 from Rondo Mogilskie?"]) == cli.EXIT_OK

    assert capsys.readouterr().out == "In 4 minutes.\n"
    assert len(claude.requests) == 2
    for request in claude.requests:
        offered = {tool["name"]: tool["input_schema"] for tool in request["tools"]}
        assert set(offered) == {"current_date_and_time", "tram_departures"}
        assert set(offered["tram_departures"]["properties"]) == {"stop", "line"}
        assert offered["tram_departures"]["required"] == ["stop"]
    [sent] = claude.results(1)
    assert [d["line"] for d in json.loads(sent["content"])["departures"]] == ["6"]


def test_each_departure_has_its_facts_soonest_first(world: World) -> None:
    # AGT-AC28, AC 2
    result, failed = ask_tool(stop="Rondo Mogilskie")

    assert not failed
    assert result["departures"] == [
        {
            "line": "14",
            "headsign": "Bronowice",
            "departure_time": "10:02",
            "minutes_from_now": 2,
            "time_is": "scheduled",
        },
        {
            "line": "6",
            "headsign": "Salwator",
            "departure_time": "10:04",
            "minutes_from_now": 4,
            "time_is": "live",
        },
    ]


@pytest.mark.parametrize(
    ("live_down", "old_timetable", "later"),
    [(False, False, False), (True, False, False), (False, True, False), (True, True, True)],
    ids=["no notice", "live", "timetable", "both, no departure"],
)
def test_the_notices_are_told(
    world: World, live_down: bool, old_timetable: bool, later: bool
) -> None:
    # AGT-AC29, AC 2
    ask_tool(stop="Rondo Mogilskie")  # caches today's timetable
    if old_timetable:
        # The next date: the timetable is requested again, and that fails.
        world.now = NOW + timedelta(days=1, hours=2 if later else 0)
        world.live()
        world.web.answers[TIMETABLE_URL] = DOWN
    if live_down:
        world.web.answers[LIVE_URL] = DOWN

    result, _ = ask_tool(stop="Rondo Mogilskie")

    assert result["live_data_unavailable"] is live_down
    assert result["timetable_may_be_out_of_date"] is old_timetable
    assert bool(result["departures"]) is not later


@pytest.mark.parametrize("asked", ["dworzec glowny", "lagiewnicki"], ids=["several", "unknown"])
def test_a_name_that_selects_no_stop_gives_the_names_of_trams_next(
    world: World, capsys: pytest.CaptureFixture[str], asked: str
) -> None:
    # AGT-AC30, AC 3
    cli.main(["trams", "next", asked])
    printed = [line.strip() for line in capsys.readouterr().err.splitlines()[1:]]

    result, failed = ask_tool(stop=asked)

    assert not failed
    assert result["stop_names"] == printed
    assert len(json.dumps(result)) > 200  # a failed result would have been cut here


def test_a_name_like_no_stop_is_said_in_words(world: World) -> None:
    # AGT-AC30
    result, failed = ask_tool(stop="Hogwarts")

    assert not failed
    assert result == {"message": "The timetable has no stop with this name or a similar one."}


def test_no_timetable_is_said_in_words(world: World) -> None:
    # AGT-AC31, AC 4
    world.web.answers[TIMETABLE_URL] = DOWN

    result, failed = ask_tool(stop="Rondo Mogilskie")

    assert not failed
    assert result == {"message": "The timetable is not available."}


@pytest.mark.parametrize(
    ("arguments", "said"),
    [
        ({"stop": "Salwator"}, NO_TRAM),
        # Other lines may leave the stop, so the line is named.
        (
            {"stop": "Rondo Mogilskie", "line": "50"},
            "No tram of line 50 leaves this stop in the next 60 minutes.",
        ),
    ],
    ids=["stop", "line"],
)
def test_no_departure_is_said_in_words(world: World, arguments: dict[str, str], said: str) -> None:
    # AGT-AC32, AC 4
    result, failed = ask_tool(**arguments)

    assert not failed
    assert result["departures"] == []
    assert result["message"] == said
