"""The weather forecast and place search (weather-forecast.spec.md).

Every position and every weather value here is made up, but for Berlin's `52.52,13.41`.
"""

from __future__ import annotations

import io
import json
import logging
import subprocess
import sys
import time
import traceback
import urllib.error
from datetime import UTC, datetime, timedelta
from email.message import Message
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import pytest

from homespeaker import agent
from homespeaker.settings import Settings
from homespeaker.weather.forecast import (
    Current,
    Hour,
    KeptAnswers,
    NoHomePositionError,
    Place,
    PlaceWeather,
    UnknownPlaceError,
    WeatherSource,
    WeatherUnavailableError,
    open_meteo_weather,
)
from tests.fake_feeds import FakeWeb, Reply

FIRST_HOUR = datetime(2026, 3, 9, tzinfo=UTC)
HOME = "52.52,13.41"


def forecast_url(latitude: str = "52.52", longitude: str = "13.41", days: int = 10) -> str:
    query = urlencode(
        {
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,wind_speed_10m,weather_code,apparent_temperature",
            "hourly": "temperature_2m,wind_speed_10m,weather_code,"
            "precipitation_probability,precipitation,apparent_temperature",
            "timeformat": "unixtime",
            "timezone": "GMT",
            "forecast_days": days,
        },
        safe=",",
    )
    return f"https://api.open-meteo.com/v1/forecast?{query}"


def search_url(name: str) -> str:
    query = urlencode({"name": name, "count": 1, "language": "en"}, safe=",")
    return f"https://geocoding-api.open-meteo.com/v1/search?{query}"


def forecast_body(first: datetime = FIRST_HOUR, hours: int = 240) -> dict[str, Any]:
    """A forecast of dry, overcast hours. The coordinates are those of an answer."""
    start = int(first.timestamp())
    temperatures = [float(i % 10) for i in range(hours)]
    return {
        "latitude": 52.520004,
        "longitude": 13.419998,
        "elevation": 38.25,
        "current": {
            "temperature_2m": 4.0,
            "wind_speed_10m": 11.0,
            "weather_code": 3,
            "apparent_temperature": 4.0,
        },
        "hourly": {
            "time": [start + 3600 * i for i in range(hours)],
            "temperature_2m": temperatures,
            # The same list: a test that changes a temperature changes what it feels like.
            "apparent_temperature": temperatures,
            "wind_speed_10m": [10.0] * hours,
            "weather_code": [3] * hours,
            "precipitation_probability": [0] * hours,
            "precipitation": [0.0] * hours,
        },
    }


def encode(body: object) -> bytes:
    return json.dumps(body).encode()


def found(name: str, latitude: float = 52.52437, longitude: float = 13.41053) -> dict[str, Any]:
    return {
        "name": name,
        "latitude": latitude,
        "longitude": longitude,
        "admin1": "Pomerania",
        "country": "Poland",
    }


def search_body(*results: dict[str, Any]) -> bytes:
    return encode({"results": list(results)})


@pytest.fixture
def web(monkeypatch: pytest.MonkeyPatch, clean_env: Path) -> FakeWeb:
    monkeypatch.setenv("SPEAKER_HOME_POSITION", HOME)
    return FakeWeb(monkeypatch)


def source(kept: KeptAnswers | None = None) -> WeatherSource:
    return open_meteo_weather(Settings(), kept=kept)


def asked_at(moment: datetime, when: str, place: str | None = None) -> dict[str, Any]:
    """What the agent's weather tool shows at a moment, in the set time zone."""
    tools = agent.default_tools(Settings(), now=lambda: moment)
    text, failed = tools.run("weather", {"when": when, "place": place})
    assert not failed, text
    result: dict[str, Any] = json.loads(text)
    return result


@pytest.mark.parametrize(
    ("first", "noon_today", "noon_tomorrow", "midnight", "hours_of_that_date"),
    [
        # FCST-AC4: in New York the clocks go back on 1 November 2026...
        (datetime(2026, 10, 31, tzinfo=UTC), "08:00 to 09:00", "07:00 to 08:00", 28, 25),
        # ...and forward on 8 March 2026.
        (datetime(2026, 3, 7, tzinfo=UTC), "07:00 to 08:00", "08:00 to 09:00", 29, 23),
    ],
    ids=["back", "forward"],
)
def test_hours_are_those_of_the_set_zone_across_a_clock_change(  # FCST-AC4, AC 2
    web: FakeWeb,
    monkeypatch: pytest.MonkeyPatch,
    first: datetime,
    noon_today: str,
    noon_tomorrow: str,
    midnight: int,
    hours_of_that_date: int,
) -> None:
    # Not the default zone, so that an ignored setting shows.
    monkeypatch.setenv("SPEAKER_TIMEZONE", "America/New_York")
    body = forecast_body(first)
    hourly = body["hourly"]
    # Rain at 12:00 UTC of both days. Its chance is stamped with the hour's end.
    for noon in (12, 36):
        hourly["precipitation_probability"][noon + 1] = 90
    # The first and last hour of the date of the change, and the hours around it.
    # `midnight` is the hour of the body at which that date begins.
    last = midnight + hours_of_that_date - 1
    hourly["temperature_2m"][midnight - 1] = -30.0
    hourly["temperature_2m"][midnight] = -5.0
    hourly["temperature_2m"][last] = 25.0
    hourly["temperature_2m"][last + 1] = 30.0
    web.answers[forecast_url()] = encode(body)
    morning = first + timedelta(hours=10)

    assert asked_at(morning, "today")["rain_likely"] == [noon_today]
    assert asked_at(morning, "tomorrow")["rain_likely"] == [noon_tomorrow]
    changing_date = asked_at(morning, "week")["days"][0]
    assert changing_date["day"] == "Sunday"
    assert (changing_date["lowest"], changing_date["highest"]) == (-5, 25)


def test_a_place_in_another_zone_is_shown_in_the_set_zone(  # FCST-AC4, AC 2
    web: FakeWeb, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SPEAKER_TIMEZONE", "America/New_York")
    web.answers[search_url("Tokyo")] = search_body(
        found("Tokyo", 52.4862, 13.4247) | {"timezone": "Asia/Tokyo"}
    )
    body = forecast_body()
    body["hourly"]["precipitation_probability"][37] = 90  # 12:00 to 13:00 UTC on 10 March
    web.answers[forecast_url("52.4862", "13.4247")] = encode(body)

    result = asked_at(FIRST_HOUR + timedelta(hours=34), "today", place="Tokyo")

    assert result["rain_likely"] == ["08:00 to 09:00"]


def test_the_week_is_whole_from_an_answer_kept_over_midnight(  # WTOOL-AC11, AC 1
    web: FakeWeb, monkeypatch: pytest.MonkeyPatch
) -> None:
    # No offset from UTC: the set zone's midnight is that of the service's days.
    monkeypatch.setenv("SPEAKER_TIMEZONE", "UTC")
    # As the service does: hours from 00:00 of the running date, for the days asked.
    for days in (9, 10):
        body = forecast_body(hours=24 * days)
        # The last hour of 17 March, the 7th date after 10 March. Its rain is
        # stamped with its end, in the 10th day.
        body["hourly"]["temperature_2m"][215] = 25.0
        if days == 10:
            body["hourly"]["precipitation_probability"][216] = 90
        web.answers[forecast_url(days=days)] = encode(body)

    asked_at(FIRST_HOUR + timedelta(hours=23, minutes=55), "week")
    after_midnight = asked_at(FIRST_HOUR + timedelta(hours=24, minutes=3), "week")

    assert len(web.requests) == 1  # the kept answer
    last = after_midnight["days"][-1]
    assert last["highest"] == 25
    assert last["rain_likely"] == ["23:00 to 24:00"]


def test_rain_counts_for_the_hour_that_ends_at_its_time(web: FakeWeb) -> None:  # FCST-AC5, AC 2
    body = forecast_body()
    hourly = body["hourly"]
    # Index 15 is stamped 15:00: moderate rain.
    hourly["weather_code"][15] = 63
    hourly["precipitation_probability"][15] = 90
    hourly["precipitation"][15] = 2.5
    hourly["temperature_2m"][15] = -7.0
    hourly["wind_speed_10m"][15] = 33.0
    # Drizzle stamped 20:00, a dry sky at 21:00: that hour is dry.
    hourly["weather_code"][20] = 51
    hourly["weather_code"][21] = 0
    # Fog stamped 22:00 and clear sky at 23:00: neither is precipitation.
    hourly["weather_code"][22] = 45
    hourly["weather_code"][23] = 0
    hourly["precipitation_probability"][25] = None
    hourly["precipitation"][25] = None
    # FCST-B4: the feels-like temperature given with 15:00 is that of 15:00.
    hourly["apparent_temperature"] = list(hourly["temperature_2m"])
    hourly["apparent_temperature"][15] = -12.0
    web.answers[forecast_url()] = encode(body)

    weather = source()(None)

    at = {hour.start.hour: hour for hour in weather.hours[:24]}
    assert (at[14].rain_chance, at[14].rain_mm, at[14].code) == (90, 2.5, 63)
    assert (at[15].temperature, at[15].wind) == (-7.0, 33.0)
    assert at[15].feels_like == -12.0
    assert (at[15].rain_chance, at[15].rain_mm) == (0, 0.0)
    assert at[19].code == 51
    assert at[20].code == 0
    assert at[22].code == 45
    assert (weather.hours[24].rain_chance, weather.hours[24].rain_mm) == (None, None)
    assert len(weather.hours) == 239  # the last entry starts no hour
    assert weather.current == Current(temperature=4.0, wind=11.0, code=3, feels_like=4.0)


def test_the_feels_like_temperature_is_asked_for(web: FakeWeb) -> None:  # FCST-AC17, AC 2
    web.answers[forecast_url()] = encode(forecast_body())

    source()(None)

    assert web.requests == [forecast_url()]


def test_an_hour_with_a_null_feels_like_keeps_its_other_values(  # FCST-AC18, AC 5
    web: FakeWeb,
) -> None:
    body = forecast_body()
    feels = list(body["hourly"]["temperature_2m"])
    feels[15] = None
    body["hourly"]["apparent_temperature"] = feels
    web.answers[forecast_url()] = encode(body)

    hours = source()(None).hours

    assert hours[15] == Hour(
        start=FIRST_HOUR + timedelta(hours=15),
        temperature=5.0,
        wind=10.0,
        code=3,
        rain_chance=0,
        rain_mm=0.0,
        feels_like=None,
    )
    assert (hours[14].feels_like, hours[16].feels_like) == (4.0, 6.0)


@pytest.mark.parametrize("missing", ["null", "left out"])
def test_the_present_moment_may_have_no_feels_like(  # FCST-AC18, AC 5
    web: FakeWeb, missing: str
) -> None:
    body = forecast_body()
    if missing == "null":
        body["current"]["apparent_temperature"] = None
    else:
        del body["current"]["apparent_temperature"]
    web.answers[forecast_url()] = encode(body)

    weather = source()(None)

    assert weather.current == Current(temperature=4.0, wind=11.0, code=3, feels_like=None)
    assert weather.hours[15].feels_like == 5.0


@pytest.mark.parametrize("missing", ["left out", "null"])
def test_weather_with_no_feels_like_at_all_is_given(  # FCST-AC18, AC 5
    web: FakeWeb, missing: str
) -> None:
    body = forecast_body()
    for part in (body["current"], body["hourly"]):
        if missing == "null":
            part["apparent_temperature"] = None
        else:
            del part["apparent_temperature"]
    web.answers[forecast_url()] = encode(body)

    weather = source()(None)

    assert weather.current == Current(temperature=4.0, wind=11.0, code=3, feels_like=None)
    assert weather.hours == tuple(
        Hour(
            start=FIRST_HOUR + timedelta(hours=i),
            temperature=float(i % 10),
            wind=10.0,
            code=3,
            rain_chance=0,
            rain_mm=0.0,
            feels_like=None,
        )
        for i in range(239)
    )


@pytest.mark.parametrize(
    ("setting", "latitude", "longitude"),
    [
        ("52.5163,13.3777", "52.5163", "13.3777"),
        ("+52.516300, 13.3777", "52.516300", "13.3777"),
        # More digits than a floating-point number keeps.
        ("52.516300000000000001,13.3777", "52.516300000000000001", "13.3777"),
    ],
)
def test_a_position_is_sent_unrounded(  # FCST-AC1, AC 1
    web: FakeWeb,
    monkeypatch: pytest.MonkeyPatch,
    setting: str,
    latitude: str,
    longitude: str,
) -> None:
    monkeypatch.setenv("SPEAKER_HOME_POSITION", setting)
    web.answers[forecast_url(latitude, longitude)] = encode(forecast_body())
    web.answers[search_url("Gdansk")] = search_body(found("Gdansk"))
    web.answers[forecast_url("52.52437", "13.41053")] = encode(forecast_body())
    weather = source()

    weather(None)
    weather("Gdansk")

    assert web.requests == [
        forecast_url(latitude, longitude),
        search_url("Gdansk"),
        forecast_url("52.52437", "13.41053"),
    ]


def test_a_number_near_zero_is_sent_without_an_exponent(web: FakeWeb) -> None:  # FCST-AC15
    # A made-up longitude of a place search, not a position of anyone.
    web.answers[search_url("Gdansk")] = search_body(found("Gdansk", 52.52437, 0.00001))
    web.answers[forecast_url("52.52437", "0.00001")] = encode(forecast_body())

    source()("Gdansk")

    assert "longitude=0.00001&" in web.requests[-1]
    assert "1e-05" not in web.requests[-1].lower()


SECRETS = (
    "52.5163",
    "13.3777",
    "52.5",
    "13.4",
    "13.37",
    "13.38",
    "api.open-meteo.com/v1/forecast?",
)


def _refused(url: str) -> Reply:
    reason = "Latitude 52.5 and longitude 13.4 refused (52.5163,13.3777)"
    body = io.BytesIO(json.dumps({"error": True, "reason": reason}).encode())
    return Reply(error=urllib.error.HTTPError(url, 400, reason, Message(), body))


@pytest.mark.parametrize("place", [None, "Gdansk"])
@pytest.mark.parametrize("failure", ["refused", "unreachable", "unreadable", "unexpected"])
def test_a_failure_says_nothing_of_the_position_or_the_address(  # FCST-AC2, AC 5
    web: FakeWeb,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    failure: str,
    place: str | None,
) -> None:
    monkeypatch.setenv("SPEAKER_HOME_POSITION", "52.5163,13.3777")
    caplog.set_level(logging.DEBUG)
    url = forecast_url("52.5163", "13.3777")
    if place is not None:  # a place at the home's position, so one set of strings serves
        web.answers[search_url(place)] = search_body(found(place, 52.5163, 13.3777))
    web.answers[url] = {
        "refused": _refused(url),
        "unreachable": Reply(error=urllib.error.URLError(f"no route to {url}")),
        "unreadable": Reply(body=b"52.5163 is no forecast"),
        "unexpected": Reply(error=ValueError(f"unknown url type: {url}")),
    }[failure]
    expected = RuntimeError if failure == "unexpected" else WeatherUnavailableError

    with pytest.raises(expected) as raised:
        source()(place)

    written = caplog.text + str(raised.value) + "".join(traceback.format_exception(raised.value))
    for secret in SECRETS:
        assert secret not in written
    assert "Gdansk" not in caplog.text


def test_an_answer_holds_no_coordinate(  # FCST-AC3, AC 5
    web: FakeWeb, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    web.answers[search_url("Gdansk")] = search_body(found("Gdansk"))
    web.answers[forecast_url()] = encode(forecast_body())
    web.answers[forecast_url("52.52437", "13.41053")] = encode(forecast_body())
    weather = source()

    written = repr(weather(None)) + repr(weather("Gdansk")) + caplog.text

    for coordinate in ("52.5", "13.4", "13.38", "38.25", "38.2", "38.3"):
        assert coordinate not in written


@pytest.mark.parametrize(
    ("extra", "region", "country"),
    [
        ({"admin1": "Ile-de-France", "country": "France"}, "Ile-de-France", "France"),
        ({}, None, None),
    ],
)
def test_the_first_place_found_is_taken(  # FCST-AC6
    web: FakeWeb, extra: dict[str, str], region: str | None, country: str | None
) -> None:
    first = {"name": "Paris", "latitude": 52.4751, "longitude": 13.3653} | extra
    web.answers[search_url("Paris")] = search_body(first, found("Paris", 52.5251, 13.3694))
    web.answers[forecast_url("52.4751", "13.3653")] = encode(forecast_body())

    weather = source()("Paris")

    assert weather.place == Place(name="Paris", region=region, country=country)


@pytest.mark.parametrize("body", [{}, {"results": []}])
def test_a_name_with_no_place_is_unknown(web: FakeWeb, body: dict[str, Any]) -> None:
    web.answers[search_url("Nowhere")] = encode(body)

    with pytest.raises(UnknownPlaceError):
        source()("Nowhere")


def test_without_a_home_position_only_a_named_place_is_answered(
    web: FakeWeb, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SPEAKER_HOME_POSITION")
    web.answers[search_url("Gdansk")] = search_body(found("Gdansk"))
    web.answers[forecast_url("52.52437", "13.41053")] = encode(forecast_body())
    weather = source()

    for blank in (None, "  "):
        with pytest.raises(NoHomePositionError):
            weather(blank)
    assert web.requests == []
    assert isinstance(weather("Gdansk"), PlaceWeather)


def test_a_blank_place_means_the_home(web: FakeWeb) -> None:
    web.answers[forecast_url()] = encode(forecast_body())

    assert source()("  ").place is None


def _timed(weather: WeatherSource, place: str | None) -> float:
    started = time.monotonic()
    with pytest.raises(WeatherUnavailableError):
        weather(place)
    return time.monotonic() - started


@pytest.mark.parametrize("slow", ["forecast after a slow search", "search", "name lookup"])
def test_a_question_ends_within_3_seconds(web: FakeWeb, slow: str) -> None:  # FCST-AC7, AC 6
    silent = Reply(silences=(10.0,))
    web.answers[search_url("Gdansk")] = Reply(body=search_body(found("Gdansk")), delay=2.0)
    web.answers[forecast_url("52.52437", "13.41053")] = silent
    if slow == "search":
        web.answers[search_url("Gdansk")] = silent
    if slow == "name lookup":
        web.lookup_delay = 3.5

    assert _timed(source(), "Gdansk") < 3.0

    if slow == "name lookup":
        # The late thread still sends its request. Wait, so that it reaches
        # this test's fake web and not the next test's.
        time.sleep(1.0)
    assert len(web.requests) == len(set(web.requests))


def test_a_search_and_a_forecast_that_take_2_seconds_give_the_weather(  # FCST-AC7
    web: FakeWeb,
) -> None:
    web.answers[search_url("Gdansk")] = Reply(body=search_body(found("Gdansk")), delay=1.0)
    web.answers[forecast_url("52.52437", "13.41053")] = Reply(
        body=encode(forecast_body()), delay=1.0
    )

    assert source()("Gdansk").hours
    assert len(web.requests) == 2


def _without(key: str) -> dict[str, Any]:
    return {name: value for name, value in forecast_body().items() if name != key}


def _hourly(key: str, values: object) -> dict[str, Any]:
    body = forecast_body()
    body["hourly"][key] = values
    return body


BROKEN_FORECASTS: dict[str, bytes | Reply] = {
    "network": Reply(error=urllib.error.URLError("down")),
    "http": Reply(error=urllib.error.HTTPError("", 500, "broken", Message(), None)),
    "error true": encode(forecast_body() | {"error": True}),
    "not json": b"<html>",
    "not an object": b"[1]",
    "no current": encode(_without("current")),
    "no hourly": encode(_without("hourly")),
    "unequal lists": encode(_hourly("precipitation", [0.0] * 239)),
    "too short": encode(forecast_body(hours=239)),
    "gap in times": encode(
        _hourly("time", [1_000_000 + 7200 * i for i in range(240)]),
    ),
    "null temperature": encode(_hourly("temperature_2m", [None] * 240)),
    "null wind": encode(_hourly("wind_speed_10m", [None] * 240)),
    "null code": encode(_hourly("weather_code", [None] * 240)),
    "text chance": encode(_hourly("precipitation_probability", ["90"] * 240)),
    "text feels-like of an hour": encode(_hourly("apparent_temperature", ["4.0"] * 240)),
    "text feels-like now": encode(
        forecast_body()
        | {"current": forecast_body()["current"] | {"apparent_temperature": "4.0"}},
    ),
    "short feels-like list": encode(_hourly("apparent_temperature", [4.0] * 239)),
}


@pytest.mark.parametrize("answer", BROKEN_FORECASTS.values(), ids=BROKEN_FORECASTS)
def test_an_unusable_forecast_is_weather_not_available(  # FCST-AC8, AC 6
    web: FakeWeb, answer: bytes | Reply
) -> None:
    web.answers[forecast_url()] = answer

    with pytest.raises(WeatherUnavailableError):
        source()(None)


BROKEN_SEARCHES: dict[str, bytes | Reply] = {
    "network": Reply(error=urllib.error.URLError("down")),
    "http": Reply(error=urllib.error.HTTPError("", 500, "broken", Message(), None)),
    "error true": encode({"error": True}),
    "not json": b"<html>",
    "not an object": b"[1]",
    "results no list": encode({"results": "none"}),
    "no name": encode({"results": [{"latitude": 1.0, "longitude": 2.0}]}),
    "no latitude": encode({"results": [{"name": "Gdansk", "longitude": 2.0}]}),
}


@pytest.mark.parametrize("answer", BROKEN_SEARCHES.values(), ids=BROKEN_SEARCHES)
def test_an_unusable_search_is_not_an_unknown_place(  # FCST-AC8, AC 6
    web: FakeWeb, answer: bytes | Reply
) -> None:
    web.answers[search_url("Gdansk")] = answer

    with pytest.raises(WeatherUnavailableError):
        source()("Gdansk")


class Clock:
    """A clock that a test moves by hand."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.mark.parametrize(("first", "again"), [(None, None), ("Gdansk", "  gDANSK ")])
def test_a_usable_answer_is_kept_for_10_minutes(  # FCST-AC9, AC 7
    web: FakeWeb, first: str | None, again: str | None
) -> None:
    web.answers[search_url("Gdansk")] = search_body(found("Gdansk"))
    web.answers[forecast_url()] = encode(forecast_body())
    web.answers[forecast_url("52.52437", "13.41053")] = encode(forecast_body())
    clock = Clock()
    weather = source(KeptAnswers(clock))
    weather(first)
    made = len(web.requests)

    clock.now += 599.9
    weather(again)
    assert len(web.requests) == made

    clock.now += 0.1
    weather(first)
    assert len(web.requests) == 2 * made


def test_no_place_found_is_kept_too(web: FakeWeb) -> None:  # FCST-AC9
    web.answers[search_url("Nowhere")] = encode({})
    clock = Clock()
    weather = source(KeptAnswers(clock))

    for _ in range(2):
        with pytest.raises(UnknownPlaceError):
            weather("Nowhere")
    assert len(web.requests) == 1

    clock.now += 600
    with pytest.raises(UnknownPlaceError):
        weather("Nowhere")
    assert len(web.requests) == 2


def test_sources_share_what_is_kept(web: FakeWeb) -> None:  # FCST-AC9
    web.answers[forecast_url()] = encode(forecast_body())

    source()(None)
    source()(None)

    assert len(web.requests) == 1


@pytest.mark.parametrize("failing", ["search", "forecast"])
def test_a_failure_is_not_kept(web: FakeWeb, failing: str) -> None:  # FCST-AC10, AC 7
    search = search_url("Gdansk")
    forecast = forecast_url("52.52437", "13.41053")
    down = Reply(error=urllib.error.URLError("down"))
    web.answers[search] = search_body(found("Gdansk"))
    web.answers[forecast] = encode(forecast_body())
    url = search if failing == "search" else forecast
    web.answers[url] = [down, web.answers[url]]  # type: ignore[list-item]
    weather = source()

    with pytest.raises(WeatherUnavailableError):
        weather("Gdansk")
    made = len(web.requests)
    assert weather("Gdansk").hours

    assert web.requests[made:] == [search, forecast]


# A whole run of the program: it asks once and prints how many requests it made.
ONE_RUN = """
import io, sys, urllib.request

from homespeaker.settings import Settings
from homespeaker.trams import web
from homespeaker.weather.forecast import open_meteo_weather

requests = []

def urlopen(url, timeout=None):
    requests.append(url)
    return io.BytesIO(sys.argv[1].encode())

urllib.request.urlopen = urlopen
web.look_up = lambda url: None
open_meteo_weather(Settings())(None)
print(len(requests))
"""


def test_a_new_run_requests_again_and_no_file_holds_an_answer(  # FCST-AC11, AC 7
    web: FakeWeb, clean_env: Path
) -> None:
    command = [sys.executable, "-c", ONE_RUN, json.dumps(forecast_body())]

    for _ in range(2):
        run = subprocess.run(command, capture_output=True, text=True, check=True)
        assert run.stdout.strip() == "1"

    assert [path for path in clean_env.rglob("*") if path.is_file()] == []
