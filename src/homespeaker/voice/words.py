"""What the words of a transcript say about what to do with it.

Here, and not in the gateway, because speech-to-text needs both rules, and
`voice-check` uses it without loading the speaker's library.
"""

from __future__ import annotations

import re

# Words of ending, without apostrophes and hyphens, which the transcript loses too.
_ENDINGS = re.compile(
    r"(?:(?:stop|thanks|thank you|thats all|thats it|no thanks|never ?mind|goodbye|okay|ok) )+"
)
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


def is_ending(transcript: str) -> bool:
    """Whether the transcript holds only words of ending (FUP-B7)."""
    words = _PUNCTUATION.sub(" ", _DROPPED.sub("", transcript.casefold())).split()
    # An "okay" alone, or repeated, says nothing about ending.
    return not set(words) <= _OKAY and bool(_ENDINGS.fullmatch("".join(f"{w} " for w in words)))


def holds_tram_word(text: str) -> bool:
    """Whether a tram word stands in the text as a whole word, in any letter case."""
    return not _TRAM_WORDS.isdisjoint(_WORD.findall(text.casefold()))
