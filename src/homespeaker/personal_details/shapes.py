"""The four personal shapes and the values that are allowed (PERS-B6 to B10)."""

import re
from collections.abc import Iterator
from enum import StrEnum

from .words import entry_of

ALLOWED_DOMAINS = frozenset(
    {"example.com", "example.org", "example.net", "users.noreply.github.com"}
)
ALLOWED_ADDRESS = "noreply@anthropic.com"
# Names that stand for a machine or a tailnet in a guide.
PLACEHOLDERS = frozenset({"example", "your-machine", "your-tailnet", "pi-name", "tailnet-name"})
# Made-up users, and the users of the stack's containers.
STAND_IN_USERS = frozenset({"pi", "gateway", "nonroot", "user", "username", "you", "alice", "bob"})


class Shape(StrEnum):
    """A kind of value that is personal whatever it holds. The text names it in a report."""

    EMAIL = "an email address"
    TAILSCALE = "a Tailscale host name"
    HARDWARE = "a hardware address"
    HOME = "a home folder path"


# An email address and a Tailscale host name may start with any number of characters. One
# pattern read from the left would try each position of a long run and read to its end
# every time: minutes for a minified line. So each search starts at the part that marks
# the value, the `@` or the ending, and reads the rest from there backwards, in the text
# written from its end to its start.

# An address from its `@` on. The last label of the domain is letters, or starts with `xn--`.
_AT_DOMAIN = re.compile(
    r"@(?P<domain>(?:(?:[^\W_]|-)+\.)+(?:xn--[A-Za-z0-9-]+|[^\W\d_]+))(?![^\W_]|-)"
)
# The part of an address before its `@`.
_LOCAL_PART = re.compile(r"[\w.%+-]+")
# Backwards: the ending `ts.net`, then one or more names, each in angle brackets or written out.
_TAILSCALE_BACKWARDS = re.compile(
    r"(?<![\w-])ten\.st(?P<names>(?:\.(?:>[^<>\n]*<|[\w-]+))+)", re.IGNORECASE
)
# Exactly six pairs with one separator: no further pair stands before or after them.
_HARDWARE = re.compile(
    r"(?<![0-9A-Za-z])(?<!(?<![0-9A-Za-z])[0-9A-Fa-f]{2}[:-])"
    r"[0-9A-Fa-f]{2}(?P<separator>[:-])(?:[0-9A-Fa-f]{2}(?P=separator)){4}[0-9A-Fa-f]{2}"
    r"(?![0-9A-Za-z])(?![:-][0-9A-Fa-f]{2}(?![0-9A-Za-z]))"
)
# A path under `/Users/` or `/home/`. It may be glued to what stands before it, but not
# to the folder of a relative path, such as `docs` or `~`.
# A link's scheme has at most 40 characters, more than a real one needs. Without a limit,
# each `+` of a long run would start a search for `://` to the run's end.
_HOME = re.compile(
    r"(?<![\w.~-])"  # nothing before it belongs to the same word
    r"(?:--?[A-Za-z]+"  # a compiler's or Docker's flag, such as `-I`,
    r"|(?!(?i:https?):)[A-Za-z][\w+.-]{0,39}://[^/\s]*"  # or a link that is not a web page
    r")?"
    r"(?P<path>/(?:Users|home)/(?P<user>[\w.-]*[^\W_]))"
)


def _emails(text: str, backwards: str) -> Iterator[tuple[str, int]]:
    """Each personal email address in a text and where it starts."""
    end = 0  # where the last address ended: the next one starts no earlier
    for match in _AT_DOMAIN.finditer(text):
        # The position `n` of the text is the position `len(text) - n` backwards.
        local = _LOCAL_PART.match(backwards, len(text) - match.start(), len(text) - end)
        if local is None:  # nothing stands before the `@`
            continue
        start = len(text) - local.end()
        end = match.end()
        value = text[start:end]
        allowed_domain = match["domain"].casefold() in ALLOWED_DOMAINS
        if not allowed_domain and value.casefold() != ALLOWED_ADDRESS:
            yield value, start


def _is_personal_host(names: str) -> bool:
    found = re.findall(r"<[^<>\n]*>|[^.]+", names)
    return any(not name.startswith("<") and name.casefold() not in PLACEHOLDERS for name in found)


def _hosts(text: str, backwards: str) -> Iterator[tuple[str, int]]:
    """Each personal Tailscale host name in a text and where it starts.

    A name that holds the ending twice is one value: the search finds the last
    ending first and reads back over the other.
    """
    for match in _TAILSCALE_BACKWARDS.finditer(backwards):
        if _is_personal_host(match["names"][::-1]):
            yield match[0][::-1], len(text) - match.end()


def _personal(text: str) -> Iterator[tuple[Shape, str, int]]:
    """Each personal value in a text with its kind and where it starts."""
    backwards = text[::-1]
    for value, start in _emails(text, backwards):
        yield Shape.EMAIL, value, start
    for value, start in reversed(list(_hosts(text, backwards))):  # in the text's order
        yield Shape.TAILSCALE, value, start
    for m in _HARDWARE.finditer(text):
        yield Shape.HARDWARE, m[0], m.start()
    for m in _HOME.finditer(text):
        if m["user"] not in STAND_IN_USERS:
            yield Shape.HOME, m["path"], m.start()


def find(text: str, allow_text: str = "") -> list[tuple[Shape, int]]:
    """Each shape in a text with the number of its line, the first line being 1.

    `allow_text` is what `.allowed-shapes` holds. A value that is exactly one of its
    entries is left out.
    """
    allowed = {entry_of(line) for line in allow_text.splitlines()}
    return [
        (shape, text.count("\n", 0, start) + 1)
        for shape, value, start in _personal(text)
        if value not in allowed
    ]
