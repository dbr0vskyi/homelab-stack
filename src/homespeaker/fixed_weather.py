"""The fixed weather of an evaluation (agent-evaluation.spec.md).

Every evaluation gets the same weather around the fixed clock, so that two
reports differ only by what changed in the agent. All of it is invented, the
home's position is never read and nothing is requested.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from homespeaker.evaluation.folding import fold
from homespeaker.trams.timetable import WARSAW
from homespeaker.weather.forecast import (
    Current,
    Hour,
    Place,
    PlaceWeather,
    UnknownPlaceError,
)

# The day before `fixed_trams.FIXED_NOW`, and 11 days of hours from it.
_FIRST_HOUR = datetime(2026, 3, 9, tzinfo=UTC)
_HOURS = 11 * 24
_RAINY_AFTERNOON = date(2026, 3, 10)  # the fixed Tuesday
_SNOWY_DAY = date(2026, 3, 14)  # the Saturday that differs from the rest of the week

_PLACES = (
    Place("Gdańsk", "Pomeranian Voivodeship", "Poland"),
    Place("Warsaw", "Masovian Voivodeship", "Poland"),
    Place("Paris", "Île-de-France", "France"),
    Place("Berlin", "State of Berlin", "Germany"),
)


def fixed_weather(place: str | None) -> PlaceWeather:
    """Answer as `weather.forecast.open_meteo_weather` would, from invented data.

    Raises `UnknownPlaceError` for a name that is none of the four places.
    """
    name = fold((place or "").strip())
    found = None
    if name:
        # `fold` strips the Polish marks, the only ones these names have.
        found = next((known for known in _PLACES if fold(known.name) == name), None)
        if found is None:
            raise UnknownPlaceError
    return PlaceWeather(
        current=Current(temperature=6.0, wind=14.0, code=2, feels_like=2.0),
        hours=tuple(_hour(_FIRST_HOUR + timedelta(hours=i)) for i in range(_HOURS)),
        place=found,
    )


def _hour(start: datetime) -> Hour:
    # Days and hours of the fixed clock's zone, so a day does not spill into the next.
    local = start.astimezone(WARSAW)
    day = local.date()
    # Mild in the afternoon, cold at night.
    temperature = 7.0 - abs(local.hour - 14) / 2
    # The wind makes it feel colder than it is, most of all on the snowy day.
    if day == _SNOWY_DAY:
        snowy = temperature - 8
        return Hour(
            start, snowy, 35.0, code=73, rain_chance=80.0, rain_mm=0.8, feels_like=snowy - 6
        )
    feels_like = temperature - 2
    if day == _RAINY_AFTERNOON and 14 <= local.hour < 18:
        return Hour(
            start, temperature, 18.0, code=61, rain_chance=70.0, rain_mm=0.6, feels_like=feels_like
        )
    return Hour(
        start, temperature, 12.0, code=2, rain_chance=10.0, rain_mm=0.0, feels_like=feels_like
    )
