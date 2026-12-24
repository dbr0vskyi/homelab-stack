"""The weather forecast tool (weather-forecast-tool.spec.md).

Every position and every weather value here is made up, but for Berlin's `52.52,13.41`.
"""

from __future__ import annotations

import io
import json
import logging
import re
import time
import urllib.error
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from email.message import Message
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from homespeaker import agent, tracing
from homespeaker.journal import Journal
from homespeaker.records import TurnResult
from homespeaker.settings import Settings
from homespeaker.tools import ToolRegistry
from homespeaker.weather.forecast import Current, Hour, Place, PlaceWeather
from homespeaker.weather.tool import weather_tool
from tests.fake_feeds import FakeWeb, Reply
from tests.test_agent import FakeClaude, asks, use, words
from tests.test_tracing import PHOENIX_KEY
from tests.test_weather_forecast import (
    encode,
    forecast_body,
    forecast_url,
    found,
    search_body,
    search_url,
)

NOT_AVAILABLE = {"message": "The weather is not available."}
NO_POSITION = {
    "message": "The position of the home is not set, so the weather at home is not known."
}
NO_PLACE = {"message": "No place of this name was found."}

WARSAW = ZoneInfo("Europe/Warsaw")


def at(day: int, hour: int, minute: int = 0, *, month: int = 3) -> datetime:
    """A moment of 2026 in Warsaw. 10 March 2026 is a Tuesday."""
    return datetime(2026, month, day, hour, minute, tzinfo=WARSAW)


def hours(
    changes: Mapping[datetime, Mapping[str, Any]] | None = None,
    *,
    first: datetime = datetime(2026, 3, 8, tzinfo=UTC),
    count: int = 264,
) -> tuple[Hour, ...]:
    """Dry overcast hours. `changes` gives some hours, by their start, other values."""
    by_start = {start.astimezone(UTC): values for start, values in (changes or {}).items()}
    made = []
    for i in range(count):
        start = first + timedelta(hours=i)
        values: dict[str, Any] = {
            "temperature": 5.0,
            "wind": 10.0,
            "code": 3,
            "rain_chance": 0.0,
            "rain_mm": 0.0,
        }
        values.update(by_start.get(start, {}))
        made.append(Hour(start=start, **values))
    return tuple(made)


def weather_of(
    made: tuple[Hour, ...], place: Place | None = None, current: Current | None = None
) -> PlaceWeather:
    return PlaceWeather(current=current or Current(4.4, 11.6, 3), hours=made, place=place)


def ask(
    when: str,
    now: datetime,
    answer: PlaceWeather | None = None,
    *,
    place: str | None = None,
    timezone: str = "Europe/Warsaw",
) -> dict[str, Any]:
    """One call of the tool, with a source and a clock of the test's own."""
    given = answer or weather_of(hours())
    tool = weather_tool(lambda name: given, timezone, lambda: now.astimezone(UTC))
    text, failed = ToolRegistry([tool]).run("weather", {"when": when, "place": place})
    assert not failed, text
    result: dict[str, Any] = json.loads(text)
    return result


def spans(result: dict[str, Any]) -> list[tuple[str, str]]:
    return [(block["from"], block["to"]) for block in result["blocks"]]


def test_today_runs_from_the_running_hour_to_midnight() -> None:  # WTOOL-AC8, AC 1
    result = ask("today", at(10, 14, 20))

    assert result["when"] == "today"
    assert spans(result) == [
        ("14:00", "17:00"),
        ("17:00", "20:00"),
        ("20:00", "23:00"),
        ("23:00", "24:00"),
    ]


@pytest.mark.parametrize(
    ("now", "first", "last"),
    [
        (at(10, 12), "18:00", "06:00"),
        (at(10, 22), "22:00", "06:00"),
        (at(10, 1), "01:00", "06:00"),
    ],
)
def test_tonight_holds_only_the_night(now: datetime, first: str, last: str) -> None:  # WTOOL-AC9
    result = ask("tonight", now)

    assert spans(result)[0][0] == first
    assert spans(result)[-1][1] == last
    lengths = {"18:00": 4, "22:00": 3, "01:00": 2}
    assert len(spans(result)) == lengths[first]


def test_tomorrow_is_the_next_date_only() -> None:  # WTOOL-AC10
    marked = {at(11, 0): {"temperature": -3.0}, at(11, 23): {"temperature": 19.0}}
    outside = {at(10, 23): {"temperature": -30.0}, at(12, 0): {"temperature": 30.0}}

    result = ask("tomorrow", at(10, 23, 30), weather_of(hours(marked | outside)))

    assert spans(result)[0] == ("00:00", "03:00")
    assert spans(result)[-1] == ("21:00", "24:00")
    assert len(result["blocks"]) == 8
    assert min(block["lowest"] for block in result["blocks"]) == -3
    assert max(block["highest"] for block in result["blocks"]) == 19


def test_the_week_is_the_7_dates_after_today() -> None:  # WTOOL-AC11, WTOOL-AC12
    today = {at(10, hour): {"temperature": 33.0} for hour in range(24)}
    last = {at(17, 23): {"temperature": 21.0}, at(18, 0): {"temperature": 40.0}}

    result = ask("week", at(10, 12), weather_of(hours(today | last)))

    assert result["today"] == "Tuesday"
    assert [day["day"] for day in result["days"]] == [
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday",
        "Monday",
        "Tuesday",
    ]
    assert [day["highest"] for day in result["days"]] == [5, 5, 5, 5, 5, 5, 21]


def test_a_kept_answer_gives_the_hours_of_the_moment_of_the_call() -> None:  # WTOOL-AC8, AC 1
    moment = at(10, 22, 59)
    given = weather_of(hours())
    tool = weather_tool(lambda name: given, "Europe/Warsaw", lambda: moment.astimezone(UTC))

    before = tool("today")
    moment = at(10, 23, 1)
    after_the_hour = tool("today")
    moment = at(11, 0, 5)
    after_midnight = tool("today")

    assert [spans(r)[0][0] for r in (before, after_the_hour, after_midnight)] == [
        "22:00",
        "23:00",
        "00:00",
    ]
    assert tool("week")["today"] == "Wednesday"


@pytest.mark.parametrize(
    ("now", "count"),
    [
        (at(28, 12), 23),  # the clocks go forward in the night to 29 March
        (at(24, 12, month=10), 25),  # and back in the night to 25 October
    ],
)
def test_the_windows_hold_across_a_clock_change(now: datetime, count: int) -> None:  # WTOOL-AC10
    first = (now - timedelta(days=1)).astimezone(UTC).replace(hour=0)
    given = weather_of(hours(first=first, count=96))

    result = ask("tomorrow", now, given)

    assert spans(result)[0][0] == "00:00"
    assert spans(result)[-1][1] == "24:00"
    # Blocks of 3 hours, the last one shorter or not.
    assert len(result["blocks"]) == -(-count // 3)


def test_an_hour_belongs_to_the_time_in_which_it_starts() -> None:  # WTOOL-AC16
    zone = "Asia/Kolkata"  # 5 and a half hours ahead of UTC: its hours start at half past

    def moment(day: int, hour: int, minute: int = 0) -> datetime:
        return datetime(2026, 3, day, hour, minute, tzinfo=ZoneInfo(zone))

    # Each of these hours runs across 18:00, 06:00 or midnight.
    given = weather_of(
        hours(
            {
                moment(10, 17, 30): {"temperature": -17.0},
                moment(10, 23, 30): {"temperature": 23.0},
                moment(11, 5, 30): {"temperature": 35.0},
            }
        )
    )

    def asked(when: str, now: datetime) -> tuple[str, str, int, int]:
        result = ask(when, now, given, timezone=zone)
        blocks = result["blocks"]
        return (
            blocks[0]["from"],
            blocks[-1]["to"],
            min(block["lowest"] for block in blocks),
            max(block["highest"] for block in blocks),
        )

    # The hour from 05:30 is the night's, the one from 17:30 is not.
    assert asked("tonight", moment(10, 12)) == ("18:30", "06:30", 5, 35)
    # The hour from 23:30 is that of the date on which it starts.
    assert asked("today", moment(10, 17, 40)) == ("17:30", "00:30", -17, 23)
    assert asked("tomorrow", moment(10, 12)) == ("00:30", "00:30", 5, 35)
    # While it runs, it is also the start of the rest of the next date.
    assert asked("today", moment(11, 0, 10)) == ("23:30", "00:30", 5, 35)


def test_a_day_of_rain_is_not_said_as_an_empty_stretch() -> None:  # WTOOL-B15
    rain = {at(11, hour): {"rain_chance": 90.0} for hour in range(24)}

    result = ask("tomorrow", at(10, 12), weather_of(hours(rain)))

    assert result["rain_likely"] == ["00:00 to 24:00"]


def test_a_stretch_of_hours_is_summed_up() -> None:  # WTOOL-AC13, AC 1
    changes: dict[datetime, dict[str, Any]] = {
        at(11, 0): {"temperature": 2.2, "wind": 8.0, "code": 3, "rain_chance": 10.0},
        at(11, 1): {"temperature": 4.6, "wind": 21.7, "code": 61, "rain_chance": 80.0},
        at(11, 2): {"temperature": 3.9, "wind": 10.0, "code": 1, "rain_chance": 30.0},
        at(11, 3): {"rain_chance": None, "rain_mm": None},
        at(11, 4): {"rain_chance": None, "rain_mm": None},
        at(11, 5): {"rain_chance": None, "rain_mm": None},
        at(11, 6): {"rain_mm": 0.14},
        at(11, 7): {"rain_mm": 0.14},
        at(11, 8): {"rain_mm": 0.14},
    }

    first, second, third = ask("tomorrow", at(10, 12), weather_of(hours(changes)))["blocks"][:3]

    assert first == {
        "from": "00:00",
        "to": "03:00",
        "lowest": 2,
        "highest": 5,
        "rain_chance": 80,
        "wind_kmh": 22,
        "conditions": "slight rain",
    }
    assert "rain_chance" not in second
    assert "rain_mm" not in second
    assert third["rain_mm"] == 0.4


def test_a_day_of_the_week_is_summed_up() -> None:  # WTOOL-AC13
    changes = {
        at(12, 3): {"temperature": -2.0, "rain_chance": 70.0, "rain_mm": 1.3, "code": 73},
        at(12, 4): {"temperature": 8.0, "wind": 40.0, "rain_mm": 1.0},
    }

    result = ask("week", at(10, 12), weather_of(hours(changes)))

    assert result["days"][1] == {
        "day": "Thursday",
        "lowest": -2,
        "highest": 8,
        "rain_chance": 70,
        "wind_kmh": 40,
        "conditions": "moderate snowfall",
        "rain_mm": 2.3,
        "rain_likely": ["03:00 to 04:00"],
    }
    assert "rain_likely" not in result["days"][0]


@pytest.mark.parametrize(
    ("temperature", "feels_like", "said"),
    [
        (24.0, 27.0, (24, 27)),
        (5.0, 2.0, (5, 2)),
        (4.0, 2.0, (4, None)),
        (4.6, 2.4, (5, 2)),
        (5.0, 2.5, (5, 2)),  # a half goes to the even number
    ],
)
def test_now_says_how_warm_it_feels_when_that_differs(  # WTOOL-AC18, WTOOL-AC17, AC 3
    temperature: float, feels_like: float, said: tuple[int, int | None]
) -> None:
    current = Current(temperature, 11.6, 3, feels_like=feels_like)

    result = ask("now", at(10, 12), weather_of(hours(), current=current))

    assert (result["temperature"], result.get("feels_like")) == said


def felt(
    first: datetime, *pairs: tuple[float, float | None]
) -> dict[datetime, dict[str, float | None]]:
    """Hours from `first` on, each with its temperature and what it feels like."""
    return {
        first + timedelta(hours=i): {"temperature": temperature, "feels_like": feels_like}
        for i, (temperature, feels_like) in enumerate(pairs)
    }


def feelings(stretch: dict[str, Any]) -> dict[str, int]:
    return {key: value for key, value in stretch.items() if key.startswith("feels_")}


# WTOOL-AC19, WTOOL-AC20, WTOOL-AC17, AC 4
def test_a_stretch_says_how_warm_it_feels_when_that_differs() -> None:
    changes = {
        # The lowest is felt in an hour that is not the coldest.
        **felt(at(11, 0), (2, 1), (4, -1), (5, 5)),
        **felt(at(11, 3), (2, 0), (4, 3), (5, 5)),
        **felt(at(11, 6), (2, 1), (3, 2), (5, 2)),
        **felt(at(11, 9), (2, 1), (3, 2), (5, 3)),
        # Warmer than it is, at the lowest and at the highest.
        **felt(at(11, 12), (2, 5), (3, 6), (5, 6)),
        **felt(at(11, 15), (2, 2), (3, 3), (5, 8)),
        # A half goes to the even number before the two are compared.
        **felt(at(11, 18), (4.6, 2.5), (5, 5), (5, 5)),
        **felt(at(11, 21), (5, 5), (5, 5), (5, 7.5)),
    }

    blocks = ask("tomorrow", at(10, 12), weather_of(hours(changes)))["blocks"]

    assert [feelings(block) for block in blocks] == [
        {"feels_lowest": -1},
        {},
        {"feels_highest": 2},
        {},
        {"feels_lowest": 5},
        {"feels_highest": 8},
        {"feels_lowest": 2},
        {"feels_highest": 8},
    ]


# WTOOL-AC19, WTOOL-AC20, AC 4
def test_a_day_of_the_week_says_how_warm_it_feels() -> None:
    day: list[tuple[float, float]] = [(5, 5)] * 24
    day[3], day[15] = (5, -1), (5, 9)

    result = ask("week", at(10, 12), weather_of(hours(felt(at(12, 0), *day))))

    assert feelings(result["days"][1]) == {"feels_lowest": -1, "feels_highest": 9}


# WTOOL-AC21, AC 5
def test_a_missing_feels_like_value_drops_only_feels_like_values() -> None:
    changes = {at(10, 14): {"rain_chance": 70.0}, at(10, 15): {"rain_chance": 95.0}}
    current = Current(4.4, 11.6, 3, feels_like=None)

    now = ask("now", at(10, 14, 20), weather_of(hours(changes), current=current))

    assert now == {
        "when": "now",
        "temperature": 4,
        "wind_kmh": 12,
        "conditions": "overcast",
        "rain_chance": 70,
        "rain_likely": ["14:00 to 15:00"],
    }

    stretches = felt(at(11, 0), (5, 0), (5, None), (5, 0), (5, 0), (5, 0), (5, 0))
    lacking, full = ask("tomorrow", at(10, 12), weather_of(hours(stretches)))["blocks"][:2]

    assert lacking == ask("tomorrow", at(10, 12))["blocks"][0]
    assert feelings(full) == {"feels_lowest": 0, "feels_highest": 0}


CODE_WORDS = {
    0: "clear sky",
    1: "mainly clear",
    2: "partly cloudy",
    3: "overcast",
    45: "fog",
    48: "rime fog",
    51: "light drizzle",
    53: "moderate drizzle",
    55: "dense drizzle",
    56: "light freezing drizzle",
    57: "dense freezing drizzle",
    61: "slight rain",
    63: "moderate rain",
    65: "heavy rain",
    66: "light freezing rain",
    67: "heavy freezing rain",
    71: "slight snowfall",
    73: "moderate snowfall",
    75: "heavy snowfall",
    77: "snow grains",
    80: "slight rain showers",
    81: "moderate rain showers",
    82: "violent rain showers",
    85: "slight snow showers",
    86: "heavy snow showers",
    95: "thunderstorm",
    96: "thunderstorm with slight hail",
    99: "thunderstorm with heavy hail",
    42: "unknown conditions",
}


@pytest.mark.parametrize(("code", "said"), CODE_WORDS.items())
def test_the_conditions_are_said_in_words(code: int, said: str) -> None:  # WTOOL-AC13
    given = weather_of(hours(), current=Current(1.0, 2.0, code))

    assert ask("now", at(10, 12), given)["conditions"] == said


def test_rain_is_likely_from_50_percent() -> None:  # WTOOL-AC14, AC 1
    chances = {14: 50.0, 15: 49.0, 17: 60.0, 18: 90.0}
    changes: dict[datetime, dict[str, Any]] = {
        at(10, hour): {"rain_chance": chance} for hour, chance in chances.items()
    }

    result = ask("today", at(10, 14), weather_of(hours(changes)))

    assert result["rain_likely"] == ["14:00 to 15:00", "17:00 to 19:00"]
    assert "rain_likely" not in ask("tomorrow", at(10, 14), weather_of(hours(changes)))


def test_now_holds_the_present_moment_and_the_running_hour() -> None:  # WTOOL-AC7
    changes = {at(10, 14): {"rain_chance": 70.0}, at(10, 15): {"rain_chance": 95.0}}

    result = ask("now", at(10, 14, 20), weather_of(hours(changes)))

    assert result == {
        "when": "now",
        "temperature": 4,
        "wind_kmh": 12,
        "conditions": "overcast",
        "rain_chance": 70,
        "rain_likely": ["14:00 to 15:00"],
    }


@pytest.mark.parametrize("when", ["now", "today", "tonight", "tomorrow", "week"])
def test_a_window_without_hours_is_weather_not_available(when: str) -> None:
    old = weather_of(hours(first=datetime(2026, 3, 1, tzinfo=UTC), count=24))

    assert ask(when, at(10, 12), old) == NOT_AVAILABLE


@pytest.mark.parametrize(
    ("place", "shown"),
    [
        (
            Place("Gdansk", "Pomerania", "Poland"),
            {"name": "Gdansk", "region": "Pomerania", "country": "Poland"},
        ),
        (Place("Monaco", None, "Monaco"), {"name": "Monaco", "country": "Monaco"}),
        (Place("Nowhere", None, None), {"name": "Nowhere"}),
    ],
)
def test_the_result_names_the_place_found(  # WTOOL-AC5, AC 4
    place: Place, shown: dict[str, str]
) -> None:
    given = weather_of(hours(), place=place)

    result = ask("now", at(10, 12), given, place=place.name)

    assert result["place"] == shown
    assert "place" not in ask("now", at(10, 12))


def turn(tools: ToolRegistry, **arguments: str) -> tuple[TurnResult, dict[str, Any], FakeClaude]:
    """A turn in which the model calls the weather tool once."""
    claude = FakeClaude(asks(use("weather", arguments)), words())
    result = agent.run_turn(
        "How is the weather?", settings=Settings(), client=claude.client, tools=tools
    )
    [sent] = claude.results(1)
    assert sent["is_error"] is False, sent["content"]
    return result, json.loads(sent["content"]), claude


def body_of_today(temperature: float | None = None) -> bytes:
    """A forecast for the fake web that begins with the running day.

    `temperature`, when given, is that of every hour, to tell two places apart.
    """
    today = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    body = forecast_body(today - timedelta(days=1), hours=264)
    if temperature is not None:
        body["hourly"]["temperature_2m"] = [temperature] * 264
        body["hourly"]["apparent_temperature"] = [temperature] * 264
    return encode(body)


def test_the_home_and_a_named_place_are_answered(  # WTOOL-AC2, WTOOL-AC6, AC 3, AC 4
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SPEAKER_HOME_POSITION", "52.52,13.41")
    web = FakeWeb(monkeypatch)
    web.answers[forecast_url()] = body_of_today(temperature=1.0)
    web.answers[search_url("Gdansk")] = search_body(found("Gdansk"))
    web.answers[forecast_url("52.52437", "13.41053")] = body_of_today(temperature=9.0)
    web.answers[search_url("Atlantis")] = encode({})
    tools = agent.default_tools(Settings())

    _, home, _ = turn(tools, when="tomorrow")
    _, named, _ = turn(tools, when="tomorrow", place="Gdansk")
    _, unknown, _ = turn(tools, when="now", place="Atlantis")

    assert {(block["lowest"], block["highest"]) for block in home["blocks"]} == {(1, 1)}
    assert "place" not in home
    assert {(block["lowest"], block["highest"]) for block in named["blocks"]} == {(9, 9)}
    assert named["place"]["name"] == "Gdansk"
    assert unknown == NO_PLACE


def test_without_a_home_position_only_a_named_place_is_answered(  # WTOOL-AC3, WTOOL-AC4, AC 3
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    web = FakeWeb(monkeypatch)
    tools = agent.default_tools(Settings())

    ran, result, _ = turn(tools, when="now")

    assert result == NO_POSITION
    assert web.requests == []
    assert ran.answer == "Done."

    web.answers[search_url("Gdansk")] = search_body(found("Gdansk"))
    web.answers[forecast_url("52.52437", "13.41053")] = body_of_today()
    assert turn(tools, when="now", place="Gdansk")[1]["place"]["name"] == "Gdansk"


@pytest.mark.parametrize("service", ["silent", "failing"])
def test_a_service_that_cannot_answer_ends_in_time(  # WTOOL-AC15, AC 6
    clean_env: Path, monkeypatch: pytest.MonkeyPatch, service: str
) -> None:
    monkeypatch.setenv("SPEAKER_HOME_POSITION", "52.52,13.41")
    web = FakeWeb(monkeypatch)
    web.answers[forecast_url()] = (
        Reply(silences=(10.0,))
        if service == "silent"
        else Reply(error=urllib.error.URLError("down"))
    )
    started = time.monotonic()

    ran, result, _ = turn(agent.default_tools(Settings()), when="today")

    assert time.monotonic() - started < 3.5  # the turn holds two fake model calls too
    assert ran.tool_calls[0].ended_ns - ran.tool_calls[0].started_ns < 3_000_000_000
    assert result == NOT_AVAILABLE
    assert ran.answer == "Done."


# WTOOL-AC1, AC 1, WTOOL-AC22, AC 6
def test_every_model_call_offers_the_weather_tool(clean_env: Path) -> None:
    claude = FakeClaude(words())
    agent.run_turn(
        "Hello", settings=Settings(), client=claude.client, tools=agent.default_tools(Settings())
    )

    offered = {tool["name"]: tool for tool in claude.requests[0]["tools"]}
    weather = offered["weather"]
    schema = weather["input_schema"]
    assert schema["properties"]["when"]["enum"] == ["now", "today", "tonight", "tomorrow", "week"]
    assert set(schema["properties"]) == {"when", "place"}
    assert schema["required"] == ["when"]
    said = " ".join(weather["description"].split())
    for wanted in ("tonight", "7 days", "weekend", "place", "Celsius", "km/h", "snow"):
        assert wanted in said
    assert (
        "name it in the answer. feels_like, or feels_lowest and feels_highest, says how warm "
        "it feels, and is given only when that differs from the temperature by 3 degrees or "
        "more."
    ) in said


# The home's position, exact and rounded, and what the answer says of where it is.
SECRETS = (
    "52.5163",
    "13.3777",
    "52.5",
    "13.4",
    "13.37",
    "13.38",
    "38.25",
    "38.2",
    "38.3",
    "api.open-meteo.com/v1/forecast?",
)


@pytest.mark.parametrize("outcome", ["success", "refused", "unreachable", "unreadable"])
def test_nothing_written_holds_the_position(  # FCST-AC2, FCST-AC3, AC 2
    clean_env: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    outcome: str,
) -> None:
    monkeypatch.setenv("SPEAKER_HOME_POSITION", "52.5163,13.3777")
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    exporter = InMemorySpanExporter()
    monkeypatch.setattr(tracing, "make_exporter", lambda settings: exporter)
    caplog.set_level(logging.DEBUG)
    web = FakeWeb(monkeypatch)
    url = forecast_url("52.5163", "13.3777")
    reason = "Latitude 52.5 and longitude 13.4 refused (52.5163,13.3777)"
    refusal = io.BytesIO(json.dumps({"error": True, "reason": reason}).encode())
    web.answers[url] = {
        "success": Reply(body=body_of_today()),
        "refused": Reply(error=urllib.error.HTTPError(url, 400, reason, Message(), refusal)),
        "unreachable": Reply(error=urllib.error.URLError(f"no route to {url}")),
        "unreadable": Reply(body=b"52.5163 is no forecast"),
    }[outcome]

    ran, result, claude = turn(agent.default_tools(Settings()), when="week")
    tracing.send_trace("How is the weather?", ran, Settings())

    assert ("days" in result) == (outcome == "success")
    finished = exporter.get_finished_spans()
    assert finished
    # Only what a span says: its times and ids may hold these digits by chance.
    traced = json.dumps(
        [
            [span.name, dict(span.attributes or {}), span.status.description]
            + [[event.name, dict(event.attributes or {})] for event in span.events]
            for span in finished
        ]
    )
    # Every model request: the instructions, the conversation and the tool result.
    assert len(claude.requests) == 2
    written = caplog.text + traced + json.dumps(claude.requests)
    for secret in SECRETS:
        assert secret not in written

    Journal(Settings()).record("speaker", ran.model_calls)
    files = [path for path in clean_env.rglob("*") if path.is_file()]
    assert any(path.parent.name == "journal" for path in files)
    stored = "".join(path.read_text(errors="replace") for path in files)
    for secret in SECRETS:
        # Behind a digit or a colon it is the end of a time stamp in the journal.
        assert not re.search(rf"(?<![\d:]){re.escape(secret)}", stored)
