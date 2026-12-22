"""Finding a stop by the name a person types."""

from __future__ import annotations

import difflib
import unicodedata
from collections.abc import Iterable, Sequence

SUGGESTIONS = 5


class UnknownStopError(Exception):
    """A name that selects no stop, with up to 5 stop names to choose from."""

    def __init__(self, asked: str, stop_names: Sequence[str]) -> None:
        super().__init__(f"unknown stop: {asked!r}")
        self.asked = asked
        self.stop_names = tuple(stop_names)


def fold(name: str) -> str:
    """A name without case, Polish diacritics or extra spaces, for comparing."""
    # NFKD splits `ą` into `a` and a combining mark; `ł` is one letter of its own.
    decomposed = unicodedata.normalize("NFKD", name.casefold())
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(plain.replace("ł", "l").split())


def find_stop(asked: str, stops: Iterable[tuple[str, str]]) -> list[str]:
    """The platform ids of the stop that `asked` selects.

    `stops` are `(stop_id, stop_name)` pairs. The stop whose whole name is
    `asked` wins, else the only stop whose name contains it. Otherwise
    `UnknownStopError` holds the closest names, taken from those that contain it
    when any does.
    """
    platforms: dict[str, list[str]] = {}
    names: dict[str, str] = {}  # folded name to the name to show
    for stop_id, name in stops:
        key = fold(name)
        platforms.setdefault(key, []).append(stop_id)
        names[key] = min(name, names.get(key, name))

    wanted = fold(asked)
    if wanted in platforms:
        return platforms[wanted]
    containing = [key for key in platforms if wanted in key]
    if len(containing) == 1:
        return platforms[containing[0]]

    def closest_first(key: str) -> tuple[float, str]:
        return (-difflib.SequenceMatcher(None, key, wanted).ratio(), key)

    suggested = sorted(containing or platforms, key=closest_first)[:SUGGESTIONS]
    raise UnknownStopError(asked, [names[key] for key in suggested])
