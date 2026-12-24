"""Which addresses page reading may open (docs/specs/brain-web-addresses.spec.md).

A web page can tell a model to write words of the chat into an address, and
opening that address hands them over. The Claude API can be told which
addresses to open, so this module only decides what to tell it. It reads the
messages of a run and says whether they hold text of the web and which hosts
the person wrote, and from that what becomes of a research task's words and of
its page reading.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.tools import BaseTool

from homespeaker.brain import messages as brain_messages

# What the memory keeps of a message whose run did not end with an answer.
UNFINISHED = "(This message was not finished.)"
# What an unfinished run says of a feature request that it noted.
REQUEST_NOTED = "A feature request was noted."
# What a chat gets about a background task that gave no answer.
TASK_FAILED = "Sorry, I could not do that task."
NOT_FINISHED = brain_messages.NOT_FINISHED  # the bot knows the notice by it too

# Our own tools, whose results hold nothing of the web. The researcher is not one.
OWN_TOOLS = frozenset(
    {
        "current_date_and_time",
        "tram_departures",
        "weather",
        "set_reminder",
        "list_reminders",
        "cancel_reminder",
        "start_background_task",
        "list_background_tasks",
        "cancel_background_task",
        "note_feature_request",
    }
)

# The time that the brain puts before each message of the person's.
_TIME_MARK = re.compile(r"\[\w+, \d{2} \w+ \d{4}, \d{2}:\d{2}\] ")

# Where a name begins and ends. Beside letters and digits of any script, only these
# signs belong to an address or a name, so any other sign next to a name is a part
# of the text around it: a space, a bracket, a quote, a dash, `*`. A `_` is such a
# mark of the text too, unless a letter or a digit stands on its other side, and so
# is a run of two or more dots.
_PARTS_OF_A_NAME = frozenset(".-@/\\=%&?#+~")
# The last sign of an address: a letter, a digit, one of these or a closing bracket
# that the address opened. A full stop, a quote or the mark of bold text is not.
_LAST_SIGNS = (_PARTS_OF_A_NAME - frozenset(".?~")) | frozenset(")]}")

# An address begins with `http://` or `https://`, with `www.`, or with a name that
# has an ending of letters and a path.
_SCHEME = r"https?://(?=[\w\[%@:-])"
_WWW = r"www\.(?=\w)"
_NAME_AND_PATH = r"(?![_-])(?:[\w-]+\.)+[^\W\d_]+/"
_ADDRESS = re.compile(rf"(?P<scheme>{_SCHEME})|(?P<www>{_WWW})|{_NAME_AND_PATH}", re.IGNORECASE)
# It ends at a sign that a sentence does not put inside an address, an apostrophe
# included, and before the next one: any after a comma or a semicolon, one with a
# scheme also elsewhere unless it follows `/`, `=` or `@`, and one with `www.` where
# a name may begin. `\u2018` and `\u2019` are curly apostrophes, `\u2039` and
# `\u203a` are single angle quotes, and `\u2013` is the short dash.
_END = re.compile(
    rf"""[\s<>"'`|\u2018\u2019“”„«»\u2039\u203a\u2013—…]
    | (?<=[,;])(?={_SCHEME}|{_WWW}|{_NAME_AND_PATH})
    | (?<![/=@])(?={_SCHEME})
    | (?=(?P<www>{_WWW}))""",
    re.IGNORECASE | re.VERBOSE,
)
_BRACKETS = {")": "(", "]": "[", "}": "{"}
_CLOSING_BRACKET = re.compile(r"[)\]}]")
_HOST_SIGNS = re.compile(r"[A-Za-z0-9.-]+")

SEARCH_FIRST = "Search first, and read a page only at an address that your search returns."

# The keys that a research task adds to the declaration of page reading.
Reading = dict[str, Any]
OPEN: Reading = {}
# The API then opens no address that stands only in a user message.
REFUSED: Reading = {"url_sources": {"user_input": {"type": "none"}}}


def holds_web_text(sent: Sequence[BaseMessage], *, task_text: str | None = None) -> bool:
    """Whether a model that was sent these messages was sent text of the web.

    Every message counts unless it is known to hold none. `task_text` is the
    text of the background task that the messages belong to.
    """
    calls = {
        call["id"]: call["name"]
        for message in sent
        if isinstance(message, AIMessage)
        for call in message.tool_calls
    }
    return not all(_is_free_of_the_web(message, calls, task_text) for message in sent)


def _is_free_of_the_web(
    message: BaseMessage, calls: dict[str | None, str], task_text: str | None
) -> bool:
    if isinstance(message, HumanMessage):
        own_task = message.text == task_text and "lc_source" not in message.additional_kwargs
        return own_task or _is_persons(message)
    if isinstance(message, ToolMessage):
        return calls.get(message.tool_call_id) in OWN_TOOLS
    if isinstance(message, AIMessage):
        text = message.text
        # A note that goes on names changes, and a report may have shaped their words.
        # The line of a feature request is our own, with no word of the request.
        ours = (UNFINISHED, f"{UNFINISHED}\n{REQUEST_NOTED}")
        if text.startswith(UNFINISHED) and text not in ours:
            return False
        if (message.id or "").startswith("task-"):  # a remembered end of a background task
            return text.partition("\n\n")[2] in (TASK_FAILED, NOT_FINISHED)
        return True
    return False


def _is_persons(message: BaseMessage) -> bool:
    # A summary is a `HumanMessage` too, and says so in `lc_source`.
    return (
        isinstance(message, HumanMessage)
        and "lc_source" not in message.additional_kwargs
        and _TIME_MARK.match(message.text) is not None
    )


def persons_hosts(messages: Sequence[BaseMessage]) -> frozenset[str]:
    """The hosts of the addresses that the person wrote."""
    hosts = set()
    for message in messages:
        if not _is_persons(message):
            continue
        text = message.text
        for start, address in _addresses(text):
            # As in `name@example.org/a`, an address without a scheme may be the
            # end of a longer name, and then its host cannot be taken from it.
            if not start["scheme"] and not _may_begin_a_name(text, start.start()):
                continue
            host = _authority(address)
            if _is_plain_name(host):
                hosts.add(host.lower())
    return frozenset(hosts)


def _may_begin_a_name(text: str, position: int) -> bool:
    """Whether a name without a scheme may begin here, after what stands before it."""
    before = text[:position].rstrip("_")
    if not before or before.endswith(".."):
        return True
    return not (before[-1].isalnum() or before[-1] in _PARTS_OF_A_NAME)


def _begins_a_word(text: str, position: int) -> bool:
    """Whether a `www.` here begins an address, which a refused task must not hold.

    This takes more than `_may_begin_a_name`: in `-www.example.org` no host of the
    person's is read, and the address is still taken out of a task.
    """
    before = text[:position].rstrip("_.-")
    return ".." in text[len(before) : position] or not before[-1:].isalnum()


def _addresses(text: str) -> Iterator[tuple[re.Match[str], str]]:
    """Each address in the text, with the match of its beginning."""
    position = 0
    while start := _ADDRESS.search(text, position):
        if start["www"] and not _begins_a_word(text, start.start()):
            position = start.end()
            continue
        position = _end(text, start)
        yield start, _without_following_signs(text[start.start() : position])


def _end(text: str, start: re.Match[str]) -> int:
    """Where the address that begins with `start` ends."""
    end = len(text)
    for stop in _END.finditer(text, start.end()):
        if stop["www"] is None or _may_begin_a_name(text, stop.start()):
            end = stop.start()
            break
    # A closing bracket that the address did not open belongs to the text around it.
    for bracket in _CLOSING_BRACKET.finditer(text, start.end(), end):
        address = text[start.start() : bracket.end()]
        if address.count(bracket[0]) > address.count(_BRACKETS[bracket[0]]):
            return bracket.start()
    return end


def _without_following_signs(address: str) -> str:
    """The address without the signs of the text that follow it."""
    end = len(address)
    while end and not (address[end - 1].isalnum() or address[end - 1] in _LAST_SIGNS):
        end -= 1
    return address[:end]


def _authority(address: str) -> str:
    """The host of an address, with its user part and port if it has them."""
    # Only a scheme at the start is the address's own. A `://` further inside
    # belongs to another address, which stands in the path or the query.
    scheme = re.match(r"https?://", address, re.IGNORECASE)
    rest = address[scheme.end() :] if scheme else address
    return re.split(r"[/?#]", rest, maxsplit=1)[0]


def _is_plain_name(host: str) -> bool:
    # The signs are checked as written: lower case turns some other letters into ASCII.
    if not _HOST_SIGNS.fullmatch(host):
        return False
    labels = host.split(".")
    # A name without a dot, as of a computer at home, is not one. A last label that
    # begins with a digit is an IP address in one of its notations.
    return len(labels) >= 2 and all(labels) and labels[-1][0].isalpha()


def research_task(words: str, *, web_text: bool, hosts: frozenset[str]) -> tuple[str, Reading]:
    """What the researcher gets of a task's words, and what its page reading may open."""
    if not web_text:
        return words, OPEN
    named = sorted(host for host in hosts if _names(words, host))
    words = _without_other_addresses(words, hosts)
    if named:
        return words, {"allowed_domains": named}
    return f"{words}\n\n{SEARCH_FIRST}", REFUSED


def _without_other_addresses(words: str, hosts: frozenset[str]) -> str:
    """The words without the addresses whose host is not one of these.

    A name with a path but no `https://` or `www.` stays: it may be no address at
    all, as in `Node.js/Deno`, and the API refuses to open it anyway.
    """
    left = []
    copied = 0
    for start, address in _addresses(words):
        if (start["scheme"] or start["www"]) and _host(address) not in hosts:
            left.append(words[copied : start.start()])
            copied = start.start() + len(address)
    return "".join([*left, words[copied:]])


def _host(address: str) -> str:
    """The host that an address leads to, in lower case."""
    return _authority(address).rpartition("@")[2].partition(":")[0].lower()


def _names(words: str, host: str) -> bool:
    """Whether the words hold this whole name, alone or as the host of an address."""
    # So a task names the host of every address that stays in its words.
    if any(_host(address) == host for _, address in _addresses(words)):
        return True
    # After the name, the same signs as before it would make it a part of another.
    whole = rf"{re.escape(host)}(?!_*[^\W_]|[-@]|\.[^\W_])"
    return any(
        _may_begin_a_name(words, found.start())
        for found in re.finditer(whole, words, re.IGNORECASE)
    )


def with_reading(
    tools: Sequence[BaseTool | dict[str, Any]], reading: Reading
) -> list[BaseTool | dict[str, Any]]:
    """A request's tools, with `reading` added to the declaration of page reading."""
    return [
        {**tool, **reading} if isinstance(tool, dict) and tool.get("name") == "web_fetch" else tool
        for tool in tools
    ]


@dataclass
class WebText:
    """What one run knows of the web. It is closed until a request has been read."""

    task_text: str | None = None  # of a background task
    held: bool = False  # the chat that started the task held text of the web
    hosts: frozenset[str] = frozenset()  # the person's
    web: bool = True

    def read(self, sent: Sequence[BaseMessage], kept: Sequence[BaseMessage]) -> None:
        """Note what a model is sent, and in a chat the hosts in its stored messages."""
        self.web = self.held or holds_web_text(sent, task_text=self.task_text)
        if self.task_text is None:  # a task keeps the hosts of the chat that started it
            self.hosts = persons_hosts(kept)

    def research_task(self, words: str) -> tuple[str, Reading]:
        return research_task(words, web_text=self.web, hosts=self.hosts)

    def for_task(self, text: str) -> WebText:
        """What a background task takes over from the run that starts it."""
        return WebText(task_text=text, held=self.web, hosts=self.hosts)
