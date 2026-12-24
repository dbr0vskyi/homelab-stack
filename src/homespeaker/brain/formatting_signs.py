"""The removal of formatting signs (docs/specs/brain-formatting-signs.spec.md).

A chat shows the signs of Markdown as they are, so headings, emphasis and code
lose their signs here. Keys are masked on the way (BPRV-B3). Every other
character stays in its place.
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from typing import NamedTuple

from homespeaker.redaction import redact
from homespeaker.settings import Settings

# At the start of a line one `#` is enough. Within a line, where a page's heading
# was joined to the text, it takes two: a single one can mean "number".
_HEADING_SIGNS = re.compile(r"^(?:#+ )+|(?<!\S)(?:##+ )+")
# An address begins with `http://`, `https://` or `www.`, or is a name with an ending
# of letters and a path. A name begins only where no letter, digit, dot or hyphen
# stands before it; underscores there are marks of the text, not of the address.
# It ends at white space and at a mark that a sentence puts around an address, such
# as a quotation mark or a dash (`\u2013` and `—`), so that the words after it are
# not read as part of it.
_ADDRESS = re.compile(
    r"""(?: (?<![\w.-]) _* (?P<name> (?![_-]) (?:[\w-]+\.)+ [^\W\d_]+/ )
          | https?:// | www\. )
        [^\s<>"'|\u2018\u2019“”„«»\u2039\u203a\u2013—…]*""",
    re.IGNORECASE | re.VERBOSE,
)
# One sign: a whole run of one to three `*` or `_`, or one backtick.
_SIGN = re.compile(r"(?<!\*)\*{1,3}(?!\*)|(?<!_)_{1,3}(?!_)|(?<!`)`(?!`)")
# Signs side by side, as in `**_`, which are judged together; or a letter or digit.
_SIGNS_OR_LETTER = re.compile(rf"(?P<signs>(?:{_SIGN.pattern})+)|[^\W_]")
_WORD = re.compile(r"\w+")

# What may stand beside signs (BSIGN-B3), besides letters, digits, white space
# and currency signs. `\u2013` is the shorter dash, `\u2212` the minus sign.
_QUOTES = "\"'\u2018\u2019\u201a“”„«»\u2039\u203a"
# Brackets, dashes and quotation marks that open or are straight, and a slash.
_BEFORE_OPENING = "([{</-\u2013—\"'\u2018\u201a“„«\u2039"
_AFTER_OPENING = "([{<-\u2013\u2212+#" + _QUOTES
_BEFORE_CLOSING = ")]}>+#%°.,;:!?…" + _QUOTES
_AFTER_CLOSING = ")]}>/-\u2013—.,;:!?…" + _QUOTES


class _Address(NamedTuple):
    start: int
    end: int
    last_letter: int  # where its last letter or digit stands


def without_formatting_signs(text: str, settings: Settings) -> str:
    """The text without its heading signs and pairs of signs, and with its keys masked.

    Keys are masked before the signs go, for a key that holds a pair itself, and
    after, for one that is whole only without them. A mask is a run of asterisks
    too long to be a sign, so it stays.
    """
    lines = redact(text, settings).split("\n")
    return redact("\n".join(map(_clean_line, lines)), settings)


def _clean_line(line: str) -> str:
    line = _HEADING_SIGNS.sub("", line)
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
        if found["signs"] is None:
            last_letter = found.start()
            continue
        # An end of the line counts as white space.
        before = line[found.start() - 1 : found.start()] or " "
        after = line[found.end() : found.end() + 1] or " "
        opening_place = (before.isspace() or before in _BEFORE_OPENING) and (
            after.isalnum() or after in _AFTER_OPENING or _is_currency(after)
        )
        closes_before = before.isalnum() or before in _BEFORE_CLOSING or _is_currency(before)
        closes_after = after.isspace() or after in _AFTER_CLOSING

        for one in _SIGN.finditer(line, found.start(), found.end()):
            sign = one[0]
            start, end = one.span()
            while address < len(addresses) and addresses[address].end <= start:
                address += 1
            within = address < len(addresses) and addresses[address].start <= start
            if fresh[sign] and fresh[sign][-1] < last_letter:
                ready[sign] += fresh[sign]
                fresh[sign].clear()

            # Within an address a sign closes only where it ends the address.
            ends_address = within and end > addresses[address].last_letter
            can_close = closes_after and (ends_address if within else closes_before)
            if can_close and ready[sign]:
                opening = ready[sign].pop()
                if not _is_name_of_code(line, sign, opening + len(sign), start):
                    taken += [(opening, opening + len(sign)), (start, end)]
            elif opening_place and not within:
                fresh[sign].append(start)
    return taken


def _is_currency(character: str) -> bool:
    return unicodedata.category(character) == "Sc"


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
