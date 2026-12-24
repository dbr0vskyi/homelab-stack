"""Finding a stop by the name a person types."""

from __future__ import annotations

import difflib
import re
import unicodedata
from collections.abc import Iterable, Sequence

SUGGESTIONS = 5  # of the names that contain the asked one
_SIMILAR_SUGGESTIONS = 3  # of the names that are only like it
# How alike, from 0 to 1, a name must be to be suggested when no stop name
# contains it. It is low, so that a badly misheard name still gets its stop among
# the suggestions; the person is then asked which stop is meant.
_ALIKE = 0.55
# Letters that sound alike to an English ear are written alike (STOP-B2). The
# order matters: `szcz` goes before `sz`, and `y` before `q`.
_SOUNDS = (
    ("sch", "s"),
    ("szcz", "s"),
    ("sz", "s"),
    ("cz", "c"),
    ("ch", "h"),
    ("sh", "s"),
    ("rz", "z"),
    ("zh", "z"),
    ("dz", "z"),
    ("ck", "k"),
    ("ph", "f"),
    ("th", "t"),
    ("qu", "kw"),
    ("x", "ks"),
    ("w", "v"),
    ("j", "y"),
    ("tz", "c"),
    ("ts", "c"),
    ("ie", "e"),
    ("ee", "i"),
    ("oo", "u"),
    ("ou", "u"),
    ("y", "i"),
    ("q", "k"),
)


class UnknownStopError(Exception):
    """A name that selects no stop, with stop names to choose from, or none.

    `by_spelling` holds up to 2 pairs of a stop name and its likeness by spelling
    to the name, the most alike of all stops first. It is empty when stop names
    hold it from the start of a word.
    """

    def __init__(
        self,
        asked: str,
        stop_names: Sequence[str],
        by_spelling: Sequence[tuple[str, float]] = (),
    ) -> None:
        super().__init__(f"unknown stop: {asked!r}")
        self.asked = asked
        self.stop_names = tuple(stop_names)
        self.by_spelling = tuple(by_spelling)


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


def _as_it_sounds(name: str) -> str:
    """The name written as it sounds (STOP-B2, STOP-B3)."""
    sound = "".join(char for char in fold(name) if char.isalnum() or char == " ")
    for written, said in _SOUNDS:
        sound = sound.replace(written, said)
    sound = re.sub(r"c(?=[aouklrt]|$)", "k", sound)  # a hard `c`
    return re.sub(r"([^\W\d_])\1+", r"\1", sound)  # a repeated letter once


def _consonants(text: str) -> str:
    return "".join(char for char in text if char.isalpha() and char not in "aeiou")


def sound_likeness(asked: str, name: str) -> float:
    """How alike by sound the name is, or the part of it with as many words as `asked`.

    Speech-to-text gets vowels wrong more often than consonants, so the consonants
    are compared once more on their own: the whole text weighs 0.6 and they 0.4.
    """
    wanted, written = _as_it_sounds(asked), _as_it_sounds(name)
    words, size = written.split(), len(wanted.split())
    if not size:  # nothing to compare, and empty texts would match each other
        return 0.0
    parts = [" ".join(words[at : at + size]) for at in range(len(words) - size + 1)]
    wanted = wanted.replace(" ", "")

    def score(part: str) -> float:
        part = part.replace(" ", "")
        whole = difflib.SequenceMatcher(None, part, wanted).ratio()
        consonants = difflib.SequenceMatcher(None, _consonants(part), _consonants(wanted)).ratio()
        return 0.6 * whole + 0.4 * consonants

    return max(score(part) for part in [written, *parts])


def find_stop(asked: str, stops: Iterable[tuple[str, str]]) -> list[str]:
    """The platform ids of the stop that `asked` selects.

    `stops` are `(stop_id, stop_name)` pairs. The stop whose whole name is
    `asked` wins, else the only stop whose name holds it from the start of a
    word. Otherwise `UnknownStopError` holds the closest names: of those that
    hold it from the start of a word when any does, else of those that are much
    like it, which may be none.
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
    # No letter or digit may stand before the text: `(?<!...)` looks behind
    # without taking a character, and `[^\W_]` is one letter or digit.
    word_start = re.compile(r"(?<![^\W_])" + re.escape(wanted))
    containing = [key for key in platforms if word_start.search(key)]
    if len(containing) == 1:
        return platforms[containing[0]]

    def closest_first(key: str) -> tuple[float, str]:
        return (-difflib.SequenceMatcher(None, key, wanted).ratio(), key)

    if containing:
        suggested = sorted(containing, key=closest_first)[:SUGGESTIONS]
        raise UnknownStopError(asked, [names[key] for key in suggested])

    spelled = {key: _likeness(wanted, key) for key in platforms}
    alike = {key: max(spelled[key], sound_likeness(wanted, key)) for key in platforms}
    suggested = sorted(
        (key for key in platforms if alike[key] >= _ALIKE),
        key=lambda key: (-alike[key], closest_first(key)),
    )[:_SIMILAR_SUGGESTIONS]
    # Which stop may be taken in place of the name is decided by spelling alone,
    # over all stops, whatever is suggested.
    by_spelling = sorted(platforms, key=lambda key: (-spelled[key], closest_first(key)))[:2]
    raise UnknownStopError(
        asked,
        [names[key] for key in suggested],
        [(names[key], spelled[key]) for key in by_spelling],
    )
