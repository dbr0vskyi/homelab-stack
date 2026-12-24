"""The joining of a report's blocks (BRES-B2 of docs/specs/brain-research.spec.md).

The researcher's words arrive in blocks, and now and then a block holds a whole
sentence that stands inside another one. Joined as written, the two run together
and a doubled full stop follows: "without permission This is for examples.. It".
That doubled full stop is the mark. Without it, code cannot tell a sentence from
a name such as "Acme Holdings plc.", so such blocks stay as they are.
"""

from __future__ import annotations

from collections.abc import Sequence

# A shorter block may be a name, an amount or a motto that ends with a full stop.
_WORDS_OF_A_SENTENCE = 5


def joined_blocks(blocks: Sequence[str]) -> str:
    """The blocks as one text, a sentence that is set inside another kept apart.

    The full stop behind the inner sentence belongs to the outer one, so it
    moves in front of the inner one.
    """
    left = [block for block in blocks if block]  # a block loses its full stop here
    words = ""
    for index, block in enumerate(left):
        following = left[index + 1] if index + 1 < len(left) else ""
        if _is_set_inside(words, block, following):
            words = _with_full_stop(words, block)
            left[index + 1] = following[1:]
        else:
            words += block
    return words


def _is_set_inside(words: str, block: str, following: str) -> bool:
    """Whether the block is a whole sentence in the middle of another one."""
    sentence = block.strip()
    return (
        words.rstrip()[-1:].isalnum()
        and len(sentence.split()) >= _WORDS_OF_A_SENTENCE
        and (sentence[0].isupper() or sentence[0].isdigit())
        and sentence.endswith(".")
        and following.startswith(".")
    )


def _with_full_stop(words: str, block: str) -> str:
    """The words, a full stop, and then the block."""
    before = words.rstrip()
    sentence = block.lstrip()
    gap = words[len(before) :] + block[: len(block) - len(sentence)]
    return f"{before}.{gap if '\n' in gap else ' '}{sentence}"
