"""What the words of a transcript say about what to do with it.

Here, and not in the gateway, because speech-to-text needs both rules, and
`voice-check` uses it without loading the speaker's library.
"""

from __future__ import annotations

import re

# Words of ending, without apostrophes and hyphens, which the transcript loses too.
_UNITS = r"(?:stop|thanks|thank you|thats all|thats it|no thanks|never ?mind|goodbye|okay|ok) "
_ENDINGS = re.compile(f"(?:{_UNITS})+")
# One unit of those words, to tell them apart.
_UNIT = re.compile(_UNITS)
# The two spellings of a word that may stand beside the others but ends nothing by itself.
_OKAY = {"okay", "ok"}
_DROPPED = re.compile(r"['\u2019-]")
_PUNCTUATION = re.compile(r"[^\w\s]")

# The words that make a question sound like one about trams (HEAR-B1).
_TRAM_WORDS = frozenset(
    ("tram", "trams", "train", "trains", "line", "stop", "stops", "leave", "leaves", "rondo")
)
# A word is a run of letters and digits: `\w` without the underscore.
_WORD = re.compile(r"[^\W_]+")


def _ending_units(transcript: str) -> list[str] | None:
    """The units of ending that the transcript is made of, or none if it is not only those."""
    words = _PUNCTUATION.sub(" ", _DROPPED.sub("", transcript.casefold())).split()
    spoken = "".join(f"{w} " for w in words)
    # An "okay" alone, or repeated, says nothing about ending.
    if set(words) <= _OKAY or not _ENDINGS.fullmatch(spoken):
        return None
    return [unit.strip() for unit in _UNIT.findall(spoken)]


def is_ending(transcript: str) -> bool:
    """Whether the transcript holds only words of ending (FUP-B7)."""
    return _ending_units(transcript) is not None


def holds_thanks(transcript: str) -> bool:
    """Whether the transcript is words of ending that hold `thanks` or `thank you`.

    `no thanks` is a unit of its own and holds no thanks.
    """
    units = _ending_units(transcript)
    return units is not None and not {"thanks", "thank you"}.isdisjoint(units)


def holds_tram_word(text: str) -> bool:
    """Whether a tram word stands in the text as a whole word, in any letter case."""
    return not _TRAM_WORDS.isdisjoint(_WORD.findall(text.casefold()))
