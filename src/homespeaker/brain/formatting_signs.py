"""The removal of formatting signs (docs/specs/brain-formatting-signs.spec.md).

A chat shows the signs of Markdown as they are, so headings, emphasis and code
lose their signs here. Every other character stays in its place.
"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import NamedTuple

_HEADING_SIGNS = re.compile(r"(?:#+ )+")
# An address begins with `http://`, `https://` or `www.`, or is a name with an ending
# of letters and a path. A name begins only where no letter, digit, dot or hyphen
# stands before it; underscores there are marks of the text, not of the address.
_ADDRESS = re.compile(
    r"""(?: (?<![\w.-]) _* (?P<name> (?![_-]) (?:[\w-]+\.)+ [^\W\d_]+/ )
          | https?:// | www\. )
        [^\s<>"]*""",
    re.IGNORECASE | re.VERBOSE,
)
# A whole run of one sign, or a letter or digit.
_SIGNS_OR_LETTER = re.compile(r"(?P<signs>\*+|_+|`+)|[^\W_]")
_LONGEST = {"*": 3, "_": 3, "`": 1}
_WORD = re.compile(r"\w+")


class _Address(NamedTuple):
    start: int
    end: int
    last_letter: int  # where its last letter or digit stands


def without_formatting_signs(text: str) -> str:
    """The text without its heading signs and its pairs of signs."""
    return "\n".join(_clean_line(line) for line in text.split("\n"))


def _clean_line(line: str) -> str:
    if heading := _HEADING_SIGNS.match(line):
        line = line[heading.end() :]
    kept = []
    copied = 0
    for start, end in sorted(_pairs(line)):
        kept.append(line[copied:start])
        copied = end
    kept.append(line[copied:])
    return "".join(kept)


def _pairs(line: str) -> list[tuple[int, int]]:
    """Where the signs stand that are taken out, as (start, end) of each sign."""
    addresses = _addresses(line)
    address = 0  # the first address that does not end before the current sign
    taken = []
    # The open signs that wait to be closed, under the sign as written. A sign is
    # `fresh` until a letter or a digit follows it: only then can it be closed.
    ready: defaultdict[str, list[int]] = defaultdict(list)
    fresh: defaultdict[str, list[int]] = defaultdict(list)
    last_letter = -1
    for found in _SIGNS_OR_LETTER.finditer(line):
        sign = found["signs"]
        start, end = found.span()
        if sign is None:
            last_letter = start
            continue
        if len(sign) > _LONGEST[sign[0]]:
            continue
        while address < len(addresses) and addresses[address].end <= start:
            address += 1
        within = address < len(addresses) and addresses[address].start <= start
        if fresh[sign] and fresh[sign][-1] < last_letter:
            ready[sign] += fresh[sign]
            fresh[sign].clear()

        before = line[start - 1 : start]  # empty at the start of the line
        after = line[end : end + 1]  # empty at the end of the line
        can_close = (
            before.strip() != ""
            and not after.isalnum()
            # Within an address, only where no letter or digit of it follows.
            and not (within and end <= addresses[address].last_letter)
        )
        if can_close and ready[sign]:
            opening = ready[sign].pop()
            if not _is_name_of_code(line, sign, opening + len(sign), start):
                taken += [(opening, opening + len(sign)), (start, end)]
        elif not within and after.strip() != "" and not before.isalnum():
            fresh[sign].append(start)
    return taken


def _addresses(line: str) -> list[_Address]:
    addresses = []
    for found in _ADDRESS.finditer(line):
        start = found.start("name") if found["name"] else found.start()
        # Found once here, so that no sign within the address searches its rest.
        last_letter = next(i for i in reversed(range(start, found.end())) if line[i].isalnum())
        addresses.append(_Address(start, found.end(), last_letter))
    return addresses


def _is_name_of_code(line: str, sign: str, start: int, end: int) -> bool:
    """Whether the pair around `line[start:end]` is part of a name, as in `__main__`."""
    return sign == "__" and _WORD.fullmatch(line, start, end) is not None
