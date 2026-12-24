"""The tram departures tool of the agent (tram-departures-tool.spec.md).

The feeds are fake and the model is scripted, so each test reads what the model
would be given.
"""

from __future__ import annotations

import json
import logging
import re
import urllib.error
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from homespeaker import agent, cli
from homespeaker.settings import Settings
from homespeaker.trams.board import Departure, DepartureBoard, LineNeverStops
from homespeaker.trams.live import LIVE_URL
from homespeaker.trams.stops import find_stop
from homespeaker.trams.timetable import TIMETABLE_URL, WARSAW
from homespeaker.trams.tool import tram_departures_tool
from tests.fake_feeds import FakeWeb, LiveStop, LiveTrip, Reply, live_feed, timetable_zip
from tests.test_agent import API_KEY, FakeClaude, asks, use, words

NOW = datetime(2026, 12, 22, 10, 0, tzinfo=WARSAW)
DOWN = Reply(error=urllib.error.URLError("down"))
NO_TRAM = "No tram leaves in the next 60 minutes."
# What a message ends with: with one to three directions, and with more.
SAY_DIRECTIONS = "Say so for the directions given, which are where such trams run at other times."
ANY_DIRECTION = "That holds for every direction, so say 'in any direction'."
NO_SUCH_STOP = (
    "No tram stop in the current timetable has this name or a similar one. "
    "The timetable holds only stops that trams serve now, so do not try another name."
)
INSTRUCTION = (
    "No stop has the name asked for. These are the departures of the stop with the "
    "closest name. Name that stop in the answer. If it is clearly another place, say "
    "instead that no tram stop has the name asked for."
)
NAMES_LIKE = (
    "No stop has the name asked for. Say so and ask whether one of the stops in stop_names "
    "is meant, and do not choose one yourself. If the name asked for is clearly another "
    "place, say only that no tram stop has it."
)
# The messages for line 50, which in `World` runs only at other stops: with other trams
# and with none.
NEVER_STOPS_AT_MOGILSKIE = (
    "Line 50 never stops at Rondo Mogilskie, and the line may have been misheard. These are "
    "the next trams of the other lines there. Say in one short sentence that line 50 does not "
    "stop there, and in another which tram leaves next, with its line, headsign and minutes."
)
NEVER_STOPS_AT_WAWEL = (
    "Line 50 never stops at Wawel, and the line may have been misheard. "
    "No tram leaves that stop in the next 60 minutes. "
    f"{SAY_DIRECTIONS}"
)
# What a result holds beside the departures only when another stop was taken.
CLOSEST_STOP_FIELDS = {"name_asked_for", "stop_used", "instruction"}
STOP_NAMES = [
    "Rondo Mogilskie",
    "Wawel",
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
    `Wawel` for 2 hours. Lines 22, 24 and 26 stop at `Rondo Mogilskie` with no
    departure in the next 60 minutes: 22 runs only at weekends, 24 leaves at
    14:00 and 26 ends there. Line 50 runs only at other stops: it never stops at
    `Rondo Mogilskie` or `Wawel`. No trip has line 9.
    """

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.web = FakeWeb(monkeypatch)
        self.now = NOW
        monkeypatch.setattr("homespeaker.trams.board.utc_now", lambda: self.now)
        self.web.answers[TIMETABLE_URL] = timetable_zip(
            stops=[(str(number), name) for number, name in enumerate(STOP_NAMES)],
            routes=[
                ("6", "6"),
                ("14", "14"),
                ("22", "22"),
                ("24", "24"),
                ("26", "26"),
                ("50", "50"),
            ],
            trips=[
                ("late", "6", "daily", "Wawel"),
                ("soon", "14", "daily", "Bronowice"),
                ("far", "14", "daily", "Bronowice"),
                ("saturday", "22", "weekend", "Wawel"),
                ("afternoon", "24", "daily", "Wawel"),
                ("ending", "26", "daily", "Rondo Mogilskie"),
                ("elsewhere", "50", "daily", "Zajezdnia"),
            ],
            stop_times=[
                ("late", "10:09:00", "10:09:00", "0", 1),
                ("late", "10:30:00", "10:30:00", "1", 2),
                ("soon", "10:02:00", "10:02:00", "0", 1),
                ("soon", "10:30:00", "10:30:00", "5", 2),
                ("far", "12:00:00", "12:00:00", "1", 1),
                ("far", "12:30:00", "12:30:00", "5", 2),
                ("saturday", "10:06:00", "10:06:00", "0", 1),
                ("saturday", "10:30:00", "10:30:00", "1", 2),
                ("afternoon", "14:00:00", "14:00:00", "0", 1),
                ("afternoon", "14:30:00", "14:30:00", "1", 2),
                ("ending", "10:05:00", "10:05:00", "6", 1),
                ("ending", "10:20:00", "10:20:00", "0", 2),
                ("elsewhere", "10:15:00", "10:15:00", "2", 1),
                ("elsewhere", "10:40:00", "10:40:00", "3", 2),
            ],
            calendar=[
                ("daily", "1111111", "20260101", "20271231"),
                ("weekend", "0000011", "20260101", "20271231"),
            ],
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
    # AGT-AC27, AC 1; AC 1 of weather-tool: `ask` offers the weather tool too.
    call = use("tram_departures", {"stop": "Rondo Mogilskie", "line": "6"})
    claude = FakeClaude(asks(call), words("In 4 minutes."))
    monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)

    assert cli.main(["ask", "When is the next tram 6 from Rondo Mogilskie?"]) == cli.EXIT_OK

    assert capsys.readouterr().out == "In 4 minutes.\n"
    assert len(claude.requests) == 2
    for request in claude.requests:
        offered = {tool["name"]: tool["input_schema"] for tool in request["tools"]}
        assert set(offered) == {"current_date_and_time", "tram_departures", "weather"}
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
            "headsign": "Wawel",
            "departure_time": "10:04",
            "minutes_from_now": 4,
            "time_is": "live",
        },
    ]


@pytest.mark.parametrize(
    ("age", "said"),
    [
        (timedelta(seconds=30), r"used: download \d\.\d\d s, parsing \d\.\d\d s, age 30 s"),
        (timedelta(minutes=6), r"not used, it is too old: .* age 360 s"),
        (None, r"not used after \d\.\d\d s: .*could not be fetched: .*down.*"),
    ],
    ids=["used", "old", "down"],
)
def test_one_log_line_says_whether_the_live_feed_was_used(
    world: World, caplog: pytest.LogCaptureFixture, age: timedelta | None, said: str
) -> None:
    # AGT-AC38
    caplog.set_level(logging.INFO)
    world.web.answers[LIVE_URL] = (
        Reply(error=urllib.error.URLError("down"))
        if age is None
        else live_feed([], timestamp=NOW - age)
    )

    ask_tool(stop="Rondo Mogilskie", line="6")

    [line] = [r.getMessage() for r in caplog.records if r.name == "homespeaker.trams.tool"]
    assert re.fullmatch(f"Live tram feed {said}", line)
    assert "Mogilskie" not in line


def test_a_busy_stops_later_departures_are_grouped_by_line() -> None:
    # AGT-AC28
    def departure(minute: int) -> Departure:
        line, headsign = [("4", "Bronowice"), ("10", "Łagiewniki")][minute % 2]
        return Departure(
            line=line,
            headsign=headsign,
            stop_name="Rondo Mogilskie",
            departure_time=NOW + timedelta(minutes=minute),
            minutes_from_now=minute,
            live=minute < 3,
        )

    departures = tuple(departure(minute) for minute in range(9))
    tool = tram_departures_tool(
        lambda stop, line: DepartureBoard(departures, False, False, stop_name="Rondo Mogilskie")
    )

    result = tool("Rondo Mogilskie")

    in_full = result["departures"]
    assert isinstance(in_full, list)
    assert [each["minutes_from_now"] for each in in_full] == [0, 1, 2, 3, 4]
    assert result["later_departures"] == [
        {"line": "10", "headsign": "Łagiewniki", "minutes_from_now": [5, 7]},
        {"line": "4", "headsign": "Bronowice", "minutes_from_now": [6, 8]},
    ]
    assert result["last_departure"] == {
        "line": "4",
        "headsign": "Bronowice",
        "departure_time": "10:08",
        "minutes_from_now": 8,
        "time_is": "scheduled",
    }

    # Up to 5 departures are all in full.
    few = tram_departures_tool(
        lambda stop, line: DepartureBoard(departures[:5], False, False, stop_name="Rondo Mogilskie")
    )
    assert not {"later_departures", "last_departure"} & set(few("Rondo Mogilskie"))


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
    assert "departures" not in result
    assert len(json.dumps(result)) > 200  # a failed result would have been cut here


def test_a_name_like_no_stop_is_said_in_words(world: World) -> None:
    # TTOOL-AC6, AC 4
    result, failed = ask_tool(stop="Hogwarts")

    assert not failed
    assert result == {"message": NO_SUCH_STOP}


def test_a_misheard_name_gets_the_departures_of_the_closest_stop(world: World) -> None:
    # TTOOL-AC1, TTOOL-AC4, AC 2
    exact, _ = ask_tool(stop="Rondo Mogilskie", line="6")

    result, failed = ask_tool(stop="Rondo Mogilska", line="6")

    assert not failed
    assert [departure["line"] for departure in result["departures"]] == ["6"]
    assert result == {
        **exact,
        "name_asked_for": "Rondo Mogilska",
        "stop_used": "Rondo Mogilskie",
        "instruction": INSTRUCTION,
    }


# TTOOL-AC4, AC 2; AGT-AC38, AC 7
def test_a_closest_stop_with_no_tram_is_named_and_logged_without_names(
    world: World, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)

    result, failed = ask_tool(stop="Vavel")

    assert not failed
    assert result["departures"] == []
    assert result["message"] == f"{NO_TRAM} {SAY_DIRECTIONS}"
    assert result["name_asked_for"] == "Vavel"
    assert result["stop_used"] == "Wawel"
    assert result["instruction"] == INSTRUCTION
    [line] = [r.getMessage() for r in caplog.records if r.name == "homespeaker.trams.tool"]
    assert line.startswith("Live tram feed used")
    assert "Vavel" not in line
    assert "Wawel" not in line


@pytest.mark.parametrize("asked", ["Rondo Mogilskie", "mogil"], ids=["whole name", "a part"])
def test_a_stop_that_the_name_selects_is_not_said_to_be_taken(world: World, asked: str) -> None:
    # TTOOL-AC5, AC 5
    result, failed = ask_tool(stop=asked)

    assert not failed
    assert result["departures"]
    assert not CLOSEST_STOP_FIELDS & set(result)


def test_trams_next_takes_no_closest_stop(world: World, capsys: pytest.CaptureFixture[str]) -> None:
    # TRAM-AC6, AC 6
    assert cli.main(["trams", "next", "Vavel"]) == cli.EXIT_UNKNOWN_STOP

    printed = capsys.readouterr()
    assert [line.strip() for line in printed.err.splitlines()[1:]] == ["Wawel"]
    assert printed.out == ""


def tool_over(*names: str) -> Callable[..., dict[str, object]]:
    """The tool over invented stops, from which no tram leaves."""

    def departures(stop: str, line: str | None) -> DepartureBoard:
        name = find_stop(stop, [(name, name) for name in names])[0]
        return DepartureBoard((), False, False, stop_name=name)

    return tram_departures_tool(departures)


@pytest.mark.parametrize(
    ("asked", "names", "taken"),
    [
        ("abcdefghxy", ["Abcdefghkl", "Abcdefgklm"], "Abcdefghkl"),  # 0.8 and 0.7
        ("abcdefghij", ["Abcdefghik", "Abcdefghkl"], "Abcdefghik"),  # 0.9 and 0.8
        ("Vola", ["Wola"], "Wola"),  # 4 letters
        # `Quoxa` sounds the same, but by spelling `Kwoksu` is far closer.
        ("kwoksa", ["Quoxa", "Kwoksu"], "Kwoksu"),
    ],
    ids=["a likeness of 0.8", "0.1 ahead", "4 letters", "by spelling, not by sound"],
)
def test_the_clearly_closest_stop_is_taken(asked: str, names: list[str], taken: str) -> None:
    # TTOOL-AC1, AC 2
    result = tool_over(*names)(asked)

    assert result["stop_used"] == taken
    assert result["departures"] == []


@pytest.mark.parametrize(
    ("asked", "names", "offered"),
    [
        ("Brama nr 6", ["Brama nr 4", "Brama nr 5"], ["Brama nr 4", "Brama nr 5"]),
        ("abcdefgxyz", ["Abcdefgklm"], ["Abcdefgklm"]),  # 0.7
        ("Vis", ["Wis"], ["Wis"]),
        ("Vis 4", ["Wis 4"], ["Wis 4"]),  # 3 letters
        ("olszyn", ["Olszyna", "Olszynianka"], ["Olszyna", "Olszynianka"]),
        # The name of a place, like two stop names: by sound at 0.96 and 0.80.
        ("Olszanka", ["Olszanica", "Olszyna"], ["Olszanica", "Olszyna"]),
        (
            "Rondo Molynskie",
            ["Rondo Mogilskie", "Rondo Młyńskie"],
            ["Rondo Młyńskie", "Rondo Mogilskie"],  # 0.976 and 0.867
        ),
    ],
    ids=[
        "between two",
        "not close enough",
        "3 letters",
        "and a digit",
        "in several names",
        "a place that is no stop",
        "less than 0.1 ahead",
    ],
)
def test_without_a_clearly_closest_stop_the_names_are_given(
    asked: str, names: list[str], offered: list[str]
) -> None:
    # TTOOL-AC2, TTOOL-AC3, TTOOL-AC14, AC 3
    result = tool_over(*names)(asked)

    assert set(result) == {"message", "stop_names"}
    assert result["stop_names"] == offered
    if asked == "olszyn":  # part of both names, so it is not a name no stop has
        assert "Ask which of these stops is meant" in str(result["message"])
    else:
        assert result["message"] == NAMES_LIKE


def test_similar_names_are_those_of_trams_next_and_said_to_be_no_stops(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    # TTOOL-AC14, AC 3
    cli.main(["trams", "next", "lagiewnicki"])
    printed = [line.strip() for line in capsys.readouterr().err.splitlines()[1:]]

    result, failed = ask_tool(stop="lagiewnicki")

    assert not failed
    assert printed
    assert result == {"message": NAMES_LIKE, "stop_names": printed}


def test_a_name_that_only_sounds_like_a_stop_takes_no_stop() -> None:
    # TTOOL-AC13, AC 4: like `Olszyna` by sound, and below 0.8 by spelling.
    result = tool_over("Stara Olszyna")("olshina")

    assert result == {"message": NAMES_LIKE, "stop_names": ["Stara Olszyna"]}


def test_the_description_says_what_to_do_with_each_kind_of_result() -> None:
    # TTOOL-B2, TTOOL-B3, AGT-B31, TTOOL-AC14. The agent's instructions say that a result
    # is data, so what the model is to do stands in the tool's description too.
    said = " ".join((tool_over("Wawel").__doc__ or "").split())

    assert "name the stop_used stop in the answer" in said
    assert "ask which of them is meant, and do not choose one yourself" in said
    assert "do not call this tool with another name" in said
    assert "say only that no tram stop has it" in said


def test_no_timetable_is_said_in_words(world: World) -> None:
    # AGT-AC31, AC 4
    world.web.answers[TIMETABLE_URL] = DOWN

    result, failed = ask_tool(stop="Rondo Mogilskie")

    assert not failed
    assert result == {"message": "The timetable is not available."}


@pytest.mark.parametrize(
    ("arguments", "said", "directions"),
    [
        ({"stop": "Wawel"}, f"{NO_TRAM} {SAY_DIRECTIONS}", ["Bronowice"]),
        # Other lines may leave the stop, so the line is named.
        (
            {"stop": "Rondo Mogilskie", "line": "22"},
            f"No tram of line 22 leaves this stop in the next 60 minutes. {SAY_DIRECTIONS}",
            ["Wawel"],
        ),
        (
            {"stop": "Rondo Mogilskie", "line": "24"},
            f"No tram of line 24 leaves this stop in the next 60 minutes. {SAY_DIRECTIONS}",
            ["Wawel"],
        ),
        (
            {"stop": "Rondo Mogilskie", "line": "26"},
            "No tram of line 26 leaves this stop in the next 60 minutes.",
            None,
        ),
    ],
    ids=["stop", "line on other dates", "line later", "line that ends there"],
)
# TTOOL-AC12, AGT-AC32, AC 2, AC 6
def test_no_departure_is_said_in_words(
    world: World, arguments: dict[str, str], said: str, directions: list[str] | None
) -> None:
    result, failed = ask_tool(**arguments)

    assert not failed
    assert result["departures"] == []
    assert result["message"] == said
    assert result.get("directions") == directions
    assert not {"later_departures", "last_departure"} & set(result)


def tool_with_directions(
    directions: tuple[str, ...], never_stops: bool = False
) -> Callable[..., dict[str, object]]:
    """The tool over a board with no departure and these directions."""
    board = DepartureBoard(
        (),
        False,
        False,
        line_never_stops=LineNeverStops("Wawel", ()) if never_stops else None,
        directions=directions,
        stop_name="Wawel",
    )
    return tram_departures_tool(lambda stop, line: board)


@pytest.mark.parametrize(
    "directions",
    [("Pleszów",), ("Pleszów", "Bronowice", "Kurdwanów")],
    ids=["one", "three"],
)
@pytest.mark.parametrize(
    ("line", "never_stops", "said"),
    [
        (None, False, NO_TRAM),
        ("6", False, "No tram of line 6 leaves this stop in the next 60 minutes."),
        (
            "50",
            True,
            "Line 50 never stops at Wawel, and the line may have been misheard. "
            "No tram leaves that stop in the next 60 minutes.",
        ),
    ],
    ids=["no line", "a line that stops there", "a line that never does"],
)
# TTOOL-AC16, AC 6
def test_up_to_three_directions_are_given(
    directions: tuple[str, ...], line: str | None, never_stops: bool, said: str
) -> None:
    result = tool_with_directions(directions, never_stops)("Wawel", line)

    assert result["directions"] == list(directions)
    assert result["message"] == f"{said} {SAY_DIRECTIONS}"


@pytest.mark.parametrize(
    ("line", "never_stops", "said"),
    [
        (None, False, NO_TRAM),
        (
            "50",
            True,
            "Line 50 never stops at Wawel, and the line may have been misheard. "
            "No tram leaves that stop in the next 60 minutes.",
        ),
    ],
    ids=["no line", "a line that never stops there"],
)
# TTOOL-AC17, AC 7
def test_more_than_three_directions_are_summed_up(
    line: str | None, never_stops: bool, said: str
) -> None:
    four = ("Pleszów", "Bronowice", "Kurdwanów", "Łagiewniki")

    result = tool_with_directions(four, never_stops)("Wawel", line)

    assert "directions" not in result
    assert result["message"] == f"{said} {ANY_DIRECTION}"


# TTOOL-AC18, AC 7
def test_with_no_direction_the_result_is_as_before(world: World) -> None:
    ending, _ = ask_tool(stop="Rondo Mogilskie", line="26")
    never = tool_with_directions((), never_stops=True)("Wawel", "50")
    no_line = tool_with_directions(())("Wawel")

    assert "directions" not in no_line
    assert no_line["message"] == NO_TRAM
    assert "directions" not in ending
    assert ending["message"] == "No tram of line 26 leaves this stop in the next 60 minutes."
    assert "directions" not in never
    assert never["message"] == (
        "Line 50 never stops at Wawel, and the line may have been misheard. "
        "No tram leaves that stop in the next 60 minutes."
    )


@pytest.mark.parametrize("line", [None, "6", "50"], ids=["stop", "line", "other lines"])
# TTOOL-AC19, AC 7
def test_a_result_with_a_departure_holds_no_directions(world: World, line: str | None) -> None:
    arguments = {"stop": "Rondo Mogilskie"} | ({} if line is None else {"line": line})

    result, failed = ask_tool(**arguments)

    assert not failed
    assert result["departures"]
    assert "directions" not in result
    said = str(result.get("message", ""))
    assert SAY_DIRECTIONS not in said
    assert ANY_DIRECTION not in said


def test_a_line_that_stops_there_gets_only_its_own_departures(world: World) -> None:
    # AGT-AC27, AC 3, AC 7
    result, failed = ask_tool(stop="Rondo Mogilskie", line=" 6 ")

    assert not failed
    assert [departure["line"] for departure in result["departures"]] == ["6"]
    assert "message" not in result


def ask_with_one_fetch(world: World, **arguments: str) -> dict[str, Any]:
    """The result of one call of the tool, which requests the live feed once."""
    before = world.web.requests.count(LIVE_URL)
    result, failed = ask_tool(**arguments)
    assert not failed
    assert world.web.requests.count(LIVE_URL) == before + 1
    return result


# TTOOL-AC7, TTOOL-AC10, AGT-AC38, AC 1, AC 6, AC 9
def test_a_line_that_never_stops_there_gets_the_other_lines_departures(
    world: World, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    without_a_line = ask_with_one_fetch(world, stop="Rondo Mogilskie")
    ask_with_one_fetch(world, stop="Rondo Mogilskie", line="6")
    ask_with_one_fetch(world, stop="Rondo Mogilska", line="6")
    caplog.clear()

    result = ask_with_one_fetch(world, stop="Rondo Mogilskie", line="50")

    assert [departure["line"] for departure in result["departures"]] == ["14", "6"]
    assert result == {**without_a_line, "message": NEVER_STOPS_AT_MOGILSKIE}
    [line] = [r.getMessage() for r in caplog.records if r.name == "homespeaker.trams.tool"]
    assert re.fullmatch(
        r"Live tram feed used: download \d\.\d\d s, parsing \d\.\d\d s, age 0 s", line
    )


# TTOOL-AC8, TTOOL-AC10, AC 4, AC 6
def test_with_no_tram_to_name_none_is_announced(world: World) -> None:
    result = ask_with_one_fetch(world, stop="Wawel", line="50")

    assert result["departures"] == []
    assert result["message"] == NEVER_STOPS_AT_WAWEL
    assert "which tram leaves next" not in result["message"]


@pytest.mark.parametrize(
    ("asked", "used", "message"),
    [
        ("Rondo Mogilska", "Rondo Mogilskie", NEVER_STOPS_AT_MOGILSKIE),
        ("Vavel", "Wawel", NEVER_STOPS_AT_WAWEL),
    ],
    ids=["other trams", "no tram"],
)
# TTOOL-AC9, TTOOL-AC10, AC 5, AC 6
def test_a_closest_stop_that_the_line_never_stops_at_is_named(
    world: World, asked: str, used: str, message: str
) -> None:
    result = ask_with_one_fetch(world, stop=asked, line="50")

    assert result["message"] == message
    assert result["name_asked_for"] == asked
    assert result["stop_used"] == used
    assert result["instruction"] == INSTRUCTION


@pytest.mark.parametrize(
    ("asked", "message"),
    [
        (
            "rondo mogilskie",
            "The current timetable, for 1 January 2026 to 31 December 2027, has no line 9 at "
            "any stop. This tool does not know why, and the number may also have been "
            "misheard. These are the next trams of the other lines at Rondo Mogilskie. Say in "
            "one short sentence, with no stop in it, that line 9 is not in the current "
            "timetable at all, and in another which tram leaves Rondo Mogilskie next, with its "
            "line, headsign and minutes.",
        ),
        (
            "Wawel",
            "The current timetable, for 1 January 2026 to 31 December 2027, has no line 9 at "
            "any stop. This tool does not know why, and the number may also have been "
            "misheard. No tram leaves Wawel in the next 60 minutes. Say in one short sentence, "
            "with no stop in it, that line 9 is not in the current timetable at all, and in "
            "another that no tram leaves Wawel in that time. "
            "Say so for the directions given, which are where such trams run at other times.",
        ),
    ],
    ids=["other trams", "no tram"],
)
# ABSENT-AC3, AC 1
def test_an_absent_line_is_said_not_to_be_in_the_timetable(
    world: World, asked: str, message: str
) -> None:
    result = ask_with_one_fetch(world, stop=asked, line="9")

    assert result["message"] == message


@pytest.mark.parametrize(
    "asked",
    ["Rondo Mogilskie", "Wawel", "Rondo Mogilska", "Vavel"],
    ids=["other trams", "no tram", "closest stop", "closest stop, no tram"],
)
# ABSENT-AC5, AC 3
def test_only_the_message_tells_an_absent_line_apart(world: World, asked: str) -> None:
    elsewhere = ask_with_one_fetch(world, stop=asked, line="50")

    absent = ask_with_one_fetch(world, stop=asked, line="9")

    assert absent == {**elsewhere, "message": absent["message"]}


@pytest.mark.parametrize(
    ("asked", "line"),
    [
        ("Rondo Mogilskie", "50"),
        ("Wawel", "50"),
        ("Rondo Mogilskie", "22"),
        ("Rondo Mogilskie", "24"),
    ],
    ids=["other stops, other trams", "other stops, no tram", "other dates", "later"],
)
# ABSENT-AC4, AC 2
def test_a_line_that_is_in_the_timetable_is_not_said_to_be_absent(
    world: World, asked: str, line: str
) -> None:
    result = ask_with_one_fetch(world, stop=asked, line=line)

    # What the messages of ABSENT-B3 and ABSENT-B4 both begin with.
    assert not result["message"].startswith("The current timetable, for ")


@pytest.mark.parametrize(
    ("arguments", "name", "departs"),
    [
        ({"stop": "rondo mogilskie"}, "Rondo Mogilskie", True),
        ({"stop": "mogil"}, "Rondo Mogilskie", True),
        ({"stop": "Rondo Mogilska"}, "Rondo Mogilskie", True),
        ({"stop": "Rondo Mogilskie", "line": "50"}, "Rondo Mogilskie", True),
        ({"stop": "wawel"}, "Wawel", False),
        (
            {"stop": "lagiewniki sanktuarium"},
            "Łagiewniki Sanktuarium Bożego Miłosierdzia",
            False,
        ),
        ({"stop": "Vavel"}, "Wawel", False),
        ({"stop": "Wawel", "line": "50"}, "Wawel", False),
    ],
    ids=[
        "whole name",
        "a part",
        "closest stop",
        "never stops, other trams",
        "no departure",
        "a part, no departure",
        "closest stop, no departure",
        "never stops, no tram",
    ],
)
# TTOOL-AC20, AC 11
def test_a_result_with_departures_names_its_stop(
    world: World, arguments: dict[str, str], name: str, departs: bool
) -> None:
    result, failed = ask_tool(**arguments)

    assert not failed
    assert result["stop"] == name
    assert bool(result["departures"]) is departs


@pytest.mark.parametrize("asked", ["Hogwarts", "dworzec glowny"], ids=["unknown", "several"])
# A result that lists no departures is about no one stop.
def test_a_result_without_departures_names_no_stop(world: World, asked: str) -> None:
    result, _ = ask_tool(stop=asked)

    assert not {"departures", "stop"} & set(result)


# STOP-AC5, AC 10
def test_a_text_that_stands_inside_a_word_is_compared_by_likeness(world: World) -> None:
    # "ondo" stands inside `Rondo Mogilskie` and in no other name. A stop taken for
    # its likeness is named as another stop than the one asked for.
    result, _ = ask_tool(stop="ondo")

    assert (result["name_asked_for"], result["stop_used"]) == ("ondo", "Rondo Mogilskie")


# TTOOL-AC11, AC 1
def test_the_offered_tool_tells_of_a_line_that_never_stops_there(world: World) -> None:
    assert (
        "When a line never stops at the stop, the result's message says so and the "
        "departures are those of the other lines." in offered_description()
    )


# TTOOL-AC15, AC 8
def test_the_offered_description_is_its_five_texts_and_nothing_else(world: World) -> None:
    texts = [
        # TTOOL-B11
        "Get the next trams that leave a Kraków stop in the next 60 minutes. Give the stop "
        "as the person said it, and a line only when one was named.",
        # TTOOL-B12
        "Each departure holds its line, headsign, departure time, minutes from now until it "
        "leaves and whether that time is live or scheduled. At a busy stop only the soonest "
        "are in full: later_departures holds the minutes from now of all the others by line, "
        "and last_departure the last of all.",
        # TTOOL-B13
        "A result with stop_used is for another stop, because no stop has the name asked "
        "for: name the stop_used stop in the answer, or, when the name asked for is clearly "
        "another place, say instead that no tram stop has it.",
        # TTOOL-B14
        "When a result holds stop_names instead of departures, ask which of them is meant, "
        "and do not choose one yourself. When no stop has the name and it is clearly another "
        "place, say only that no tram stop has it. When a result says that no tram stop has "
        "the name or a similar one, do not call this tool with another name.",
        # TTOOL-B8
        "When a line never stops at the stop, the result's message says so and the "
        "departures are those of the other lines.",
    ]

    assert offered_description() == " ".join(texts)


def offered_description() -> str:
    """The tram tool's description in a model call, with single spaces."""
    claude = FakeClaude(words())

    agent.run_turn(
        "When is the next tram?",
        settings=Settings(),
        client=claude.client,
        tools=agent.default_tools(Settings()),
    )

    [tool] = [tool for tool in claude.requests[0]["tools"] if tool["name"] == "tram_departures"]
    return " ".join(str(tool["description"]).split())
