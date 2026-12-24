"""The joining of a report's blocks (BRES-B2 of docs/specs/brain-research.spec.md).

The researcher's words arrive in blocks, and now and then a block holds a whole
sentence that stands inside another one. Joined as written, the two run together.
"""

from __future__ import annotations

from collections.abc import Sequence

_SENTENCE_ENDS = ".!?…"
_BRACKETS = "()[]{}"
_QUOTATION_MARKS = "\"'\u2018\u2019\u201a“”„«»\u2039\u203a"
# Words that end with one of these lead on to what follows, so nothing is moved.
_LEADING_ON = _SENTENCE_ENDS + ":" + _BRACKETS + _QUOTATION_MARKS
_MOVABLE_SIGNS = (".", ",", ";", ":")


def joined_blocks(blocks: Sequence[str]) -> str:
    """The blocks as one text, a sentence that is set inside another kept apart.

    The sign that the outer sentence goes on with moves in front of the inner
    one, as a full stop.
    """
    left = list(blocks)  # a block loses its sign here before it is added
    words = ""
    for index, block in enumerate(left):
        following = left[index + 1] if index + 1 < len(left) else ""
        if _is_set_inside(words, block, following):
            words = f"{words.rstrip()}. {block.lstrip()}"
            left[index + 1] = following[1:]
        else:
            words += block
    return words


def _is_set_inside(words: str, block: str, following: str) -> bool:
    """Whether the block is whole sentences in the middle of another sentence."""
    before = words.rstrip()
    sentences = block.strip()
    if not before or not sentences:
        return False
    return (
        before[-1] not in _LEADING_ON
        and (sentences[0].isupper() or sentences[0].isdigit())
        and sentences[-1] in _SENTENCE_ENDS
        and following.startswith(_MOVABLE_SIGNS)
    )
