"""Text comparison without letter case or Polish diacritics (EVAL-B4)."""

import re
import unicodedata

# An explicit table: `ł` has no decomposed form, so Unicode cannot strip its mark.
_POLISH_MARKS = str.maketrans("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ", "acelnoszzACELNOSZZ")

# One backslash escape of a regular expression. The last branch takes any other
# character, so in `\\u0142` (a backslash, then text) `\\` is one escape of its own.
_ESCAPE = re.compile(
    r"\\(?:x(?P<x>[0-9a-fA-F]{2})"
    r"|u(?P<u>[0-9a-fA-F]{4})"
    r"|U(?P<long_u>[0-9a-fA-F]{8})"
    r"|N\{(?P<name>[^}]*)\}"
    r"|(?P<octal>[0-7]{3})"
    r"|(?P<other>.))",
    re.DOTALL,
)


def strip_polish_marks(text: str) -> str:
    """Replace each Polish letter with its plain Latin letter, keeping the case."""
    # NFC joins a letter and a separate accent into one character, which the table knows.
    return unicodedata.normalize("NFC", text).translate(_POLISH_MARKS)


def _plain_escape(escape: re.Match[str]) -> str:
    """The plain letter for an escape of a Polish letter, else the escape unchanged."""
    try:
        if name := escape["name"]:
            letter = unicodedata.lookup(name)
        elif code := escape["x"] or escape["u"] or escape["long_u"]:
            letter = chr(int(code, 16))
        elif code := escape["octal"]:
            letter = chr(int(code, 8))
        else:
            letter = escape["other"]
    except KeyError, ValueError, OverflowError:  # no such character
        return escape[0]
    plain = letter.translate(_POLISH_MARKS)
    return plain if plain != letter else escape[0]


def strip_polish_marks_in_pattern(pattern: str) -> str:
    """`strip_polish_marks` for a regular expression, where `\\u0142` also means `ł`."""
    normalized = unicodedata.normalize("NFC", pattern)
    return strip_polish_marks(_ESCAPE.sub(_plain_escape, normalized))


def fold(text: str) -> str:
    """The form in which two texts are compared."""
    return strip_polish_marks(text).casefold()
