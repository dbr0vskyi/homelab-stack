"""The weather tool (weather-forecast-tool.spec.md).

The tool picks the hours of the time asked for out of what a weather source
gives and sums them up in a small result the model can read. Each result is a
normal one, so the turn goes on.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime, time, timedelta
from itertools import batched
from typing import Literal
from zoneinfo import ZoneInfo

from homespeaker.weather.forecast import (
    Hour,
    NoHomePositionError,
    Place,
    PlaceWeather,
    UnknownPlaceError,
    WeatherSource,
    WeatherUnavailableError,
)

When = Literal["now", "today", "tonight", "tomorrow", "week"]

HOURS_IN_BLOCK = 3
LIKELY_CHANCE = 50  # percent (WTOOL-B15)
FEELS_GAP = 3  # degrees between feels-like and temperature worth saying (WTOOL-B19)
NIGHT_STARTS = time(18)
NIGHT_ENDS = time(6)

NO_HOME_POSITION = "The position of the home is not set, so the weather at home is not known."
NO_SUCH_PLACE = "No place of this name was found."
NOT_AVAILABLE = "The weather is not available."

# The WMO weather codes, as the source's documentation names them.
CONDITIONS = {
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
}


def weather_tool(
    source: WeatherSource, timezone: str, now: Callable[[], datetime]
) -> Callable[..., dict[str, object]]:
    """Make the tool for one source and time zone. A test passes its own `now`."""

    # The model sees this inner function's name and docstring.
    def weather(when: When, place: str | None = None) -> dict[str, object]:
        """Get the weather at home or in a named place, for one time.

        `when` is "now", "today" (the rest of today), "tonight", "tomorrow" or
        "week" (each of the 7 days after today). For a weekday, the weekend or
        the next few days, ask for "week". Leave `place` out for the home, and
        give it only when the person names a place.

        Temperatures are in degrees Celsius, wind in km/h, rain_chance in
        percent and rain_mm in millimetres. Rain includes snow. rain_likely
        holds the hours in which rain is likely. A result with `place` is for
        the place found: name it in the answer. feels_like, or feels_lowest and
        feels_highest, says how warm it feels, and is given only when that
        differs from the temperature by 3 degrees or more.
        """
        try:
            answer = source(place)
        except NoHomePositionError:
            return {"message": NO_HOME_POSITION}
        except UnknownPlaceError:
            return {"message": NO_SUCH_PLACE}
        except WeatherUnavailableError:
            return {"message": NOT_AVAILABLE}

        zone = ZoneInfo(timezone)
        # Worked out at each call: a kept answer is used after the hour has turned.
        summary = _summary(answer, when, now().astimezone(zone), zone)
        if summary is None:
            return {"message": NOT_AVAILABLE}
        named = {} if answer.place is None else {"place": _place(answer.place)}
        return {**named, "when": when, **summary}

    return weather


def _summary(
    answer: PlaceWeather, when: When, moment: datetime, zone: ZoneInfo
) -> dict[str, object] | None:
    """The result for the time asked for, or `None` when the answer lacks its hours."""
    today = moment.date()
    tomorrow = today + timedelta(days=1)
    running = moment.astimezone(UTC).replace(minute=0, second=0, microsecond=0)

    if when == "week":
        days: list[dict[str, object]] = []
        for ahead in range(1, 8):
            day = today + timedelta(days=ahead)
            hours = _between(
                answer.hours,
                _at(day, time(0), zone),
                _at(day + timedelta(days=1), time(0), zone),
            )
            if not hours:
                return None
            days.append({"day": f"{day:%A}", **_sum_up(hours), **_likely(hours, zone)})
        return {"today": f"{today:%A}", "days": days}

    if when == "now":
        hours = _between(answer.hours, running, running + timedelta(hours=1))
        if not hours:
            return None
        current = answer.current
        temperature = round(current.temperature)
        return {
            "temperature": temperature,
            **_feels("feels_like", current.feels_like, temperature),
            "wind_kmh": round(current.wind),
            "conditions": _words(current.code),
            **_rain_chance(hours),
            **_likely(hours, zone),
        }

    if when == "today":
        begin, end = running, _at(tomorrow, time(0), zone)
    elif when == "tomorrow":
        begin = _at(tomorrow, time(0), zone)
        end = _at(tomorrow + timedelta(days=1), time(0), zone)
    else:  # tonight: up to the first 06:00 after now
        morning = today if moment.time() < NIGHT_ENDS else tomorrow
        evening = _at(morning - timedelta(days=1), NIGHT_STARTS, zone)
        begin, end = max(evening, running), _at(morning, NIGHT_ENDS, zone)

    hours = _between(answer.hours, begin, end)
    if not hours:
        return None
    blocks = [
        {
            "from": _clock(block[0].start, zone),
            "to": _end(block[-1].start + timedelta(hours=1), zone),
            **_sum_up(block),
        }
        for block in batched(hours, HOURS_IN_BLOCK, strict=False)  # the last may be shorter
    ]
    return {**_likely(hours, zone), "blocks": blocks}


def _at(day: date, clock: time, zone: ZoneInfo) -> datetime:
    """A time of the set zone as a moment in UTC.

    In UTC, because Python compares two times of one zone without regard to the
    hour that a clock change repeats.
    """
    return datetime.combine(day, clock, zone).astimezone(UTC)


def _between(hours: Sequence[Hour], begin: datetime, end: datetime) -> list[Hour]:
    return [hour for hour in hours if begin <= hour.start < end]


def _sum_up(hours: Sequence[Hour]) -> dict[str, object]:
    """One stretch of hours in one line (WTOOL-B14)."""
    lowest = round(min(hour.temperature for hour in hours))
    highest = round(max(hour.temperature for hour in hours))
    summed: dict[str, object] = {"lowest": lowest, "highest": highest}
    # Only when every hour has a value: else the lowest or highest could be wrong.
    felt = [hour.feels_like for hour in hours if hour.feels_like is not None]
    if len(felt) == len(hours):
        summed.update(_feels("feels_lowest", min(felt), lowest))
        summed.update(_feels("feels_highest", max(felt), highest))
    summed |= {
        **_rain_chance(hours),
        "wind_kmh": round(max(hour.wind for hour in hours)),
        "conditions": _words(max(hour.code for hour in hours)),
    }
    amount = round(sum(hour.rain_mm or 0.0 for hour in hours), 1)
    if amount:
        summed["rain_mm"] = amount
    return summed


def _feels(key: str, feels: float | None, temperature: int) -> dict[str, object]:
    """The feels-like value under `key`; empty when unknown or close to the temperature."""
    if feels is None or abs(round(feels) - temperature) < FEELS_GAP:
        return {}
    return {key: round(feels)}


def _rain_chance(hours: Sequence[Hour]) -> dict[str, object]:
    """The highest chance of rain; empty when no hour has one."""
    known = [hour.rain_chance for hour in hours if hour.rain_chance is not None]
    return {"rain_chance": round(max(known))} if known else {}


def _likely(hours: Sequence[Hour], zone: ZoneInfo) -> dict[str, object]:
    """The stretches in which rain is likely (WTOOL-B15); empty when there are none."""
    stretches: list[tuple[datetime, datetime]] = []
    for hour in hours:
        if hour.rain_chance is None or hour.rain_chance < LIKELY_CHANCE:
            continue
        end = hour.start + timedelta(hours=1)
        if stretches and stretches[-1][1] == hour.start:
            stretches[-1] = (stretches[-1][0], end)
        else:
            stretches.append((hour.start, end))
    if not stretches:
        return {}
    said = [f"{_clock(begin, zone)} to {_end(end, zone)}" for begin, end in stretches]
    return {"rain_likely": said}


def _clock(moment: datetime, zone: ZoneInfo) -> str:
    return f"{moment.astimezone(zone):%H:%M}"


def _end(moment: datetime, zone: ZoneInfo) -> str:
    """The end of a stretch: midnight as 24:00, or a whole day would read as an empty one."""
    clock = _clock(moment, zone)
    return "24:00" if clock == "00:00" else clock


def _words(code: int) -> str:
    return CONDITIONS.get(code, "unknown conditions")


def _place(place: Place) -> dict[str, str]:
    """The place found, without the parts the search did not give (WTOOL-B5)."""
    parts = {"name": place.name, "region": place.region, "country": place.country}
    return {key: value for key, value in parts.items() if value is not None}
