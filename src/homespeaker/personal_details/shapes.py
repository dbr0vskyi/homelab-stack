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


# The last label of the domain is letters, or starts with `xn--`.
_EMAIL = re.compile(
    r"[\w.%+-]+@(?P<domain>(?:(?:[^\W_]|-)+\.)+(?:xn--[A-Za-z0-9-]+|[^\W\d_]+))(?![^\W_]|-)"
)
# One or more names, each in angle brackets or written out, then the ending.
_TAILSCALE = re.compile(r"(?P<names>(?:(?:<[^<>\n]*>|[\w-]+)\.)+)ts\.net(?![\w-])", re.IGNORECASE)
# Exactly six pairs with one separator: no further pair stands before or after them.
_HARDWARE = re.compile(
    r"(?<![0-9A-Za-z])(?<!(?<![0-9A-Za-z])[0-9A-Fa-f]{2}[:-])"
    r"[0-9A-Fa-f]{2}(?P<separator>[:-])(?:[0-9A-Fa-f]{2}(?P=separator)){4}[0-9A-Fa-f]{2}"
    r"(?![0-9A-Za-z])(?![:-][0-9A-Fa-f]{2}(?![0-9A-Za-z]))"
)
# A path under `/Users/` or `/home/`. It may be glued to what stands before it, but not
# to the folder of a relative path, such as `docs` or `~`.
_HOME = re.compile(
    r"(?<![\w.~-])"  # nothing before it belongs to the same word
    r"(?:--?[A-Za-z]+"  # a compiler's or Docker's flag, such as `-I`,
    r"|(?!(?i:https?):)[A-Za-z][\w+.-]*://[^/\s]*"  # or a link that is not a web page
    r")?"
    r"(?P<path>/(?:Users|home)/(?P<user>[\w.-]*[^\W_]))"
)


def _is_personal_email(match: re.Match[str]) -> bool:
    return (
        match["domain"].casefold() not in ALLOWED_DOMAINS and match[0].casefold() != ALLOWED_ADDRESS
    )


def _is_personal_host(match: re.Match[str]) -> bool:
    names = re.findall(r"<[^<>\n]*>|[^.]+", match["names"])
    return any(not name.startswith("<") and name.casefold() not in PLACEHOLDERS for name in names)


def _personal(text: str) -> Iterator[tuple[Shape, str, int]]:
    """Each personal value in a text with its kind and where it starts."""
    for m in _EMAIL.finditer(text):
        if _is_personal_email(m):
            yield Shape.EMAIL, m[0], m.start()
    for m in _TAILSCALE.finditer(text):
        if _is_personal_host(m):
            yield Shape.TAILSCALE, m[0], m.start()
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
