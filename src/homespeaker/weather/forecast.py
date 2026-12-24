"""What a weather source gives, and the source that asks Open-Meteo (weather-forecast.spec.md).

Nothing here holds a coordinate, so none can reach the model, a trace or a log
through a weather answer (FCST-B2).
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from homespeaker.settings import Settings

KEEP_SECONDS = 600  # FCST-B8


@dataclass(frozen=True)
class Hour:
    """One hour. The rain is what falls during it (FCST-B4)."""

    start: datetime  # in UTC
    temperature: float  # degrees Celsius, at the start
    wind: float  # km/h, at the start
    code: int  # the WMO weather code
    rain_chance: float | None  # percent
    rain_mm: float | None
    feels_like: float | None = None  # degrees Celsius, `None` when the service gives none


@dataclass(frozen=True)
class Current:
    """The weather at this moment."""

    temperature: float
    wind: float
    code: int
    feels_like: float | None = None


@dataclass(frozen=True)
class Place:
    """A place the search found."""

    name: str
    region: str | None
    country: str | None


@dataclass(frozen=True)
class PlaceWeather:
    """The weather of one place. `place` is `None` for the home."""

    current: Current
    hours: tuple[Hour, ...]
    place: Place | None


class NoHomePositionError(Exception):
    """The home's weather was asked for and `SPEAKER_HOME_POSITION` is not set."""


class UnknownPlaceError(Exception):
    """The search found no place of the name."""


class WeatherUnavailableError(Exception):
    """A service did not answer, answered with an error or sent something unreadable."""


# Takes the name of a place, or `None` for the home.
WeatherSource = Callable[[str | None], PlaceWeather]


@dataclass(frozen=True)
class Kept:
    """One kept answer. A `weather` of `None` means that no place has the name."""

    arrived: float
    weather: PlaceWeather | None


class KeptAnswers:
    """Usable answers of the last 10 minutes, in memory only (FCST-B8, FCST-B10).

    The key is the name of the place in one letter case, or `None` for the home.
    """

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._answers: dict[str | None, Kept] = {}
        # The gateway may answer two questions at once, each in its own thread.
        self._lock = threading.Lock()

    def get(self, key: str | None) -> Kept | None:
        """The answer kept for `key`, unless there is none or it is too old."""
        with self._lock:
            kept = self._answers.get(key)
            if kept is None or not self._is_fresh(kept):
                return None
            return kept

    def keep(self, key: str | None, weather: PlaceWeather | None) -> None:
        """Keep an answer that has just arrived, and drop the ones too old to use."""
        with self._lock:
            self._answers = {k: kept for k, kept in self._answers.items() if self._is_fresh(kept)}
            self._answers[key] = Kept(self._clock(), weather)

    def _is_fresh(self, kept: Kept) -> bool:
        return self._clock() - kept.arrived < KEEP_SECONDS


# What every source of the program shares.
KEPT = KeptAnswers()


def open_meteo_weather(settings: Settings, kept: KeptAnswers | None = None) -> WeatherSource:
    """A weather source that asks Open-Meteo and remembers what it got."""
    # Imported here: `open_meteo` imports the classes above from this module.
    from homespeaker.weather import open_meteo

    answers = KEPT if kept is None else kept

    def weather(place: str | None) -> PlaceWeather:
        name = (place or "").strip()
        key = name.casefold() or None
        earlier = answers.get(key)
        if earlier is not None:
            if earlier.weather is None:
                raise UnknownPlaceError
            return earlier.weather

        deadline = time.monotonic() + open_meteo.QUESTION_SECONDS
        if name:
            found = open_meteo.find_place(name, deadline)
            if found is None:
                answers.keep(key, None)
                raise UnknownPlaceError
            # `repr` gives the shortest digits that are this number.
            latitude = Decimal(repr(found.latitude))
            longitude = Decimal(repr(found.longitude))
            answer = open_meteo.forecast(latitude, longitude, found.place, deadline)
        else:
            if settings.home_position is None:
                raise NoHomePositionError
            # From the setting's text, so that no digit is lost in a `float`. The
            # settings have checked it, and `Decimal` takes spaces and a sign.
            position = settings.home_position.get_secret_value()
            latitude, longitude = map(Decimal, position.split(","))
            answer = open_meteo.forecast(latitude, longitude, None, deadline)
        answers.keep(key, answer)
        return answer

    return weather
