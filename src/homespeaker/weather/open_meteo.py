"""Requests to Open-Meteo and the reading of its answers (weather-forecast.spec.md).

A request's address holds a position, so no address, error text or body leaves
this module (FCST-B2).
"""

from __future__ import annotations

import json
import logging
import math
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from itertools import pairwise
from urllib.parse import urlencode

from homespeaker.trams.web import FetchError, fetch
from homespeaker.weather.forecast import (
    Current,
    Hour,
    Place,
    PlaceWeather,
    WeatherUnavailableError,
)

logger = logging.getLogger(__name__)

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
SEARCH_URL = "https://geocoding-api.open-meteo.com/v1/search"

# For the search and the forecast together. The rest of the 3 seconds that a
# question may take (FCST-B6) is left to the program.
QUESTION_SECONDS = 2.8

# From 00:00 UTC of the running date. The week of an answer that is used after
# midnight ends 9 dates later, and the last hour asked for starts no hour (its
# rain is not there), so 9 days would leave the week one hour short.
FORECAST_DAYS = 10
# All the hours asked for; a shorter answer may not cover the week.
MIN_HOURS = FORECAST_DAYS * 24
# The WMO codes of a sky without precipitation: clear, cloud and fog.
DRY_CODES = frozenset({0, 1, 2, 3, 45, 48})

# What reading an answer of an unexpected shape can raise.
_UNREADABLE = (ValueError, KeyError, TypeError, ArithmeticError, OSError, RecursionError)


@dataclass(frozen=True)
class FoundPlace:
    """A search result: the place and where it is."""

    place: Place
    latitude: float
    longitude: float


def find_place(name: str, deadline: float) -> FoundPlace | None:
    """The first place found for `name` (FCST-B5), or `None` when there is none."""
    query = urlencode({"name": name, "count": 1, "language": "en"}, safe=",")
    body = _request(f"{SEARCH_URL}?{query}", "place search", deadline)
    try:
        return _read_search(body)
    except _UNREADABLE:
        # `from None`: a parsing error can quote the body.
        raise _unavailable("place search") from None


def forecast(
    latitude: Decimal, longitude: Decimal, place: Place | None, deadline: float
) -> PlaceWeather:
    """The weather at a position.

    The position is sent unrounded (FCST-B1) and without an exponent (FCST-B14).
    A `Decimal` keeps every digit it was made from, and the format "f" never
    writes an exponent, as `str` does for a number near 0.
    """
    query = urlencode(
        {
            "latitude": format(latitude, "f"),
            "longitude": format(longitude, "f"),
            "current": "temperature_2m,wind_speed_10m,weather_code,apparent_temperature",
            "hourly": "temperature_2m,wind_speed_10m,weather_code,"
            "precipitation_probability,precipitation,apparent_temperature",
            "timeformat": "unixtime",
            "timezone": "GMT",  # the caller turns the times into the set zone
            "forecast_days": FORECAST_DAYS,
        },
        safe=",",
    )
    body = _request(f"{FORECAST_URL}?{query}", "forecast", deadline)
    try:
        return _read_forecast(body, place)
    except _UNREADABLE:
        raise _unavailable("forecast") from None


def _request(url: str, what: str, deadline: float) -> bytes:
    """The body at `url`, asked for once and waited for until `deadline`."""
    left = deadline - time.monotonic()
    if left <= 0:
        raise _unavailable(what)
    try:
        return fetch(url, left, silent_seconds=left)
    except FetchError:
        raise _unavailable(what) from None
    except Exception as error:
        # A fault in the program. Its text may hold the address, so only its type goes on.
        msg = f"the {what} failed with {type(error).__name__}"
        raise RuntimeError(msg) from None


def _unavailable(what: str) -> WeatherUnavailableError:
    """Log that `what` failed, and nothing about the question, and give the error."""
    logger.info("weather: the %s failed", what)
    return WeatherUnavailableError(f"the {what} failed")


def _read_answer(body: bytes) -> dict[str, object]:
    answer = _object(json.loads(body))
    if answer.get("error"):
        msg = "the service reports an error"
        raise ValueError(msg)
    return answer


def _read_search(body: bytes) -> FoundPlace | None:
    results = _read_answer(body).get("results", [])
    if results == []:
        return None
    first = _object(_list(results)[0])
    region, country = first.get("admin1"), first.get("country")
    return FoundPlace(
        place=Place(
            name=_text(first["name"]),
            region=region if isinstance(region, str) else None,
            country=country if isinstance(country, str) else None,
        ),
        latitude=_number(first["latitude"]),
        longitude=_number(first["longitude"]),
    )


def _read_forecast(body: bytes, place: Place | None) -> PlaceWeather:
    # The answer's `latitude`, `longitude` and `elevation` are never read (FCST-B2).
    answer = _read_answer(body)
    current = _object(answer["current"])
    return PlaceWeather(
        current=Current(
            temperature=_number(current["temperature_2m"]),
            wind=_number(current["wind_speed_10m"]),
            code=int(_number(current["weather_code"])),
            # `.get`: a feels-like value left out costs no weather (FCST-B17).
            feels_like=_number_or_none(current.get("apparent_temperature")),
        ),
        hours=_read_hours(_object(answer["hourly"])),
        place=place,
    )


def _read_hours(hourly: dict[str, object]) -> tuple[Hour, ...]:
    times = [int(_number(value)) for value in _list(hourly["time"])]
    temperatures = [_number(value) for value in _list(hourly["temperature_2m"])]
    winds = [_number(value) for value in _list(hourly["wind_speed_10m"])]
    codes = [int(_number(value)) for value in _list(hourly["weather_code"])]
    chances = [_number_or_none(value) for value in _list(hourly["precipitation_probability"])]
    amounts = [_number_or_none(value) for value in _list(hourly["precipitation"])]

    # The whole column may be left out or null, unlike the others (FCST-B17).
    column = hourly.get("apparent_temperature")
    feels: list[float | None] = (
        [None] * len(times)
        if column is None
        else [_number_or_none(value) for value in _list(column)]
    )

    columns = (times, temperatures, winds, codes, chances, amounts, feels)
    if len({len(column) for column in columns}) != 1 or len(times) < MIN_HOURS:
        msg = "the hourly lists are too short or of unequal length"
        raise ValueError(msg)
    if any(later - earlier != 3600 for earlier, later in pairwise(times)):
        msg = "the hourly times are not one hour apart"
        raise ValueError(msg)

    # Temperature, feels-like and wind are those of the hour's start. Rain is stamped with
    # the end of its hour, so it comes from the next entry (FCST-B4), and the
    # last entry starts no hour.
    return tuple(
        Hour(
            start=datetime.fromtimestamp(times[i], UTC),
            temperature=temperatures[i],
            wind=winds[i],
            code=_hour_code(at_start=codes[i], at_end=codes[i + 1]),
            rain_chance=chances[i + 1],
            rain_mm=amounts[i + 1],
            feels_like=feels[i],
        )
        for i in range(len(times) - 1)
    )


def _hour_code(*, at_start: int, at_end: int) -> int:
    """The condition of an hour, from the codes stamped at its start and at its end.

    Precipitation is stamped at the end of its hour, a dry sky at the moment.
    """
    if at_end not in DRY_CODES or at_start not in DRY_CODES:
        return at_end
    return at_start


def _object(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        msg = "not a JSON object"
        raise ValueError(msg)
    return value


def _list(value: object) -> list[object]:
    if not isinstance(value, list):
        msg = "not a list"
        raise ValueError(msg)
    return value


def _text(value: object) -> str:
    if not isinstance(value, str):
        msg = "not a text"
        raise ValueError(msg)
    return value


def _number(value: object) -> float:
    # `bool` is a kind of `int`, and Python's JSON reader accepts `NaN`.
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        msg = "not a number"
        raise ValueError(msg)
    return float(value)


def _number_or_none(value: object) -> float | None:
    return None if value is None else _number(value)
