"""Finding a stop by the name a person types."""

from __future__ import annotations

import difflib
import unicodedata
from collections.abc import Iterable, Sequence

SUGGESTIONS = 5
# How alike, from 0 to 1, a name must be to be suggested when no stop name
# contains it. In the city's list of December 2026 misspelled and misheard names
# reach 0.7 with their stop, and names of places without a stop stay below it.
_ALIKE = 0.7


class UnknownStopError(Exception):
    """A name that selects no stop, with up to 5 stop names to choose from, or none.

    `likenesses` holds how alike each of `stop_names` is to the name, in the same
    order. It is empty when the names are those that contain the name.
    """

    def __init__(
        self, asked: str, stop_names: Sequence[str], likenesses: Sequence[float] = ()
    ) -> None:
        super().__init__(f"unknown stop: {asked!r}")
        self.asked = asked
        self.stop_names = tuple(stop_names)
        self.likenesses = tuple(likenesses)


def fold(name: str) -> str:
    """A name without case, Polish diacritics or extra spaces, for comparing."""
    # NFKD splits `ą` into `a` and a combining mark; `ł` is one letter of its own.
    decomposed = unicodedata.normalize("NFKD", name.casefold())
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(plain.replace("ł", "l").split())


def _likeness(wanted: str, name: str) -> float:
    """How alike the name is, or the part of it that has as many words as `wanted`.

    English speech-to-text writes the Polish `w` as `v` and may split a name, so
    those two letters count as one, and the text is compared without spaces too.
    """
    wanted, name = wanted.replace("w", "v"), name.replace("w", "v")
    words, size = name.split(), len(wanted.split())
    parts = [" ".join(words[at : at + size]) for at in range(len(words) - size + 1)]
    pairs = [(part, wanted) for part in [name, *parts]]
    pairs += [(part.replace(" ", ""), wanted.replace(" ", "")) for part, _ in pairs]
    return max(difflib.SequenceMatcher(None, *pair).ratio() for pair in pairs)


def find_stop(asked: str, stops: Iterable[tuple[str, str]]) -> list[str]:
    """The platform ids of the stop that `asked` selects.

    `stops` are `(stop_id, stop_name)` pairs. The stop whose whole name is
    `asked` wins, else the only stop whose name contains it. Otherwise
    `UnknownStopError` holds the closest names: of those that contain it when any
    does, else of those that are much like it, which may be none.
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

    suggested = sorted(containing, key=closest_first)
    likenesses: list[float] = []
    if not containing:
        alike = {key: _likeness(wanted, key) for key in platforms}
        suggested = sorted(
            (key for key in platforms if alike[key] >= _ALIKE),
            key=lambda key: (-alike[key], closest_first(key)),
        )
        likenesses = [alike[key] for key in suggested[:SUGGESTIONS]]
    raise UnknownStopError(asked, [names[key] for key in suggested[:SUGGESTIONS]], likenesses)
