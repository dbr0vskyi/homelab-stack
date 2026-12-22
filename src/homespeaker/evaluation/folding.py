"""Text comparison without letter case or Polish diacritics (EVAL-B4)."""

import unicodedata

# An explicit table: `ł` has no decomposed form, so Unicode cannot strip its mark.
_POLISH_MARKS = str.maketrans("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ", "acelnoszzACELNOSZZ")


def strip_polish_marks(text: str) -> str:
    """Replace each Polish letter with its plain Latin letter, keeping the case."""
    # NFC joins a letter and a separate accent into one character, which the table knows.
    return unicodedata.normalize("NFC", text).translate(_POLISH_MARKS)


def fold(text: str) -> str:
    """The form in which two texts are compared."""
    return strip_polish_marks(text).casefold()
