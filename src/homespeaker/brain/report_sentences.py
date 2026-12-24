"""The joining of a report's blocks (BRES-B2 and BRES-B5 of docs/specs/brain-research.spec.md).

The researcher's words arrive in blocks, and now and then a block holds a whole
sentence that stands inside another one. Joined as written, the two run together.
A name, a time or an amount that ends with a full stop only looks like such a
sentence, and stays where it is.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence

_SENTENCE_ENDS = ".!?…"
_MOVABLE_SIGNS = (".", ",", ";", ":")
# A full stop can follow a letter, a digit, one of these or a currency sign.
_PERCENT_AND_DEGREE_SIGNS = "%°℃℉"
_BRACKETS = "()[]{}"
_QUOTATION_MARKS = "\"'\u2018\u2019\u201a“”„«»\u2039\u203a"
_FORMATTING_SIGNS = "*_`"
# What may stand around a word without being a part of it.
_AROUND_A_WORD = _BRACKETS + _QUOTATION_MARKS + _FORMATTING_SIGNS
# The full stop is not among these: an abbreviation is told by its full stops.
_PUNCTUATION = "-\u2013—,;:!?…"
# Words that a name or a list keeps small, so they show no sentence.
_SMALL_WORDS_OF_NAMES = frozenset(
    {
        "a",
        "an",
        "and",
        "as",
        "at",
        "but",
        "by",
        "da",
        "de",
        "etc",
        "for",
        "from",
        "in",
        "la",
        "le",
        "nor",
        "of",
        "on",
        "or",
        "the",
        "to",
        "upon",
        "van",
        "von",
        "vs",
        "with",
    }
)
# Single letters that each have a full stop, such as "p.m.".
_LETTERS_WITH_FULL_STOPS = re.compile(r"(?:[^\W\d_]\.)+")


def joined_blocks(blocks: Sequence[str]) -> str:
    """The blocks as one text, a sentence that is set inside another kept apart.

    The sign that the outer sentence goes on with moves in front of the inner
    one, as a full stop.
    """
    words = ""  # the report so far
    run = ""  # the blocks of whole sentences in a row that are not yet added
    for block in blocks:
        if not block:
            continue
        if _is_whole_sentences(block):
            run += block
            continue
        if run and _can_take_a_full_stop(words) and block.startswith(_MOVABLE_SIGNS):
            words = _with_full_stop(words, run) + block[1:]
        else:
            words += run + block
        run = ""
    return words + run


def _can_take_a_full_stop(words: str) -> bool:
    """Whether the words end so that a full stop can stand behind them."""
    last = words.rstrip()[-1:]
    if not last:
        return False
    return last.isalnum() or last in _PERCENT_AND_DEGREE_SIGNS or unicodedata.category(last) == "Sc"


def _with_full_stop(words: str, run: str) -> str:
    """The words, a full stop, and then the sentences of the run."""
    before = words.rstrip()
    sentences = run.lstrip()
    gap = words[len(before) :] + run[: len(run) - len(sentences)]
    if "\n" not in gap:
        gap = " "
    return f"{before}.{gap}{sentences}"


def _is_whole_sentences(block: str) -> bool:
    """Whether the block reads as one or more sentences from start to end."""
    sentences = block.strip()
    if not sentences:
        return False
    return (
        (sentences[0].isupper() or sentences[0].isdigit())
        and sentences[-1] in _SENTENCE_ENDS
        and _holds_a_word_of_a_sentence(sentences)
    )


def _holds_a_word_of_a_sentence(sentences: str) -> bool:
    """Whether a word shows that this is a sentence and not a name, a time or an amount."""
    previous = ""
    for word in sentences.split():
        bare = word.strip(_AROUND_A_WORD + _PUNCTUATION)
        name = bare.strip(".")
        after_a_number = previous.rstrip(_AROUND_A_WORD)[-1:].isdigit()
        if (
            name[:1].islower()
            and name not in _SMALL_WORDS_OF_NAMES
            and not _LETTERS_WITH_FULL_STOPS.fullmatch(bare)
            and not after_a_number
        ):
            return True
        previous = word
    return False
