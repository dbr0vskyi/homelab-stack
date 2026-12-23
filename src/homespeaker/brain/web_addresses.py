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
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.tools import BaseTool

# What the memory keeps of a message whose run did not end with an answer.
UNFINISHED = "(This message was not finished.)"
# What a chat gets about a background task that gave no answer.
TASK_FAILED = "Sorry, I could not do that task."
NOT_FINISHED = "Sorry, the work was not finished: I was stopped. Please ask again."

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
    }
)

# The time that the brain puts before each message of the person's.
_TIME_MARK = re.compile(r"\[\w+, \d{2} \w+ \d{4}, \d{2}:\d{2}\] ")

# `http://` or `https://`, `www.`, or a name with an ending of letters and a path.
_ADDRESS = re.compile(
    r"""(?:
        (?P<scheme>https?://)(?=[\w\[%@:-])
      | (?<![\w.-])www\.(?=\w)
      | (?:[\w-]+\.)+[^\W\d_]+/
    )
    [^\s<>"`]*""",
    re.IGNORECASE | re.VERBOSE,
)
_PUNCTUATION = ".,;:!?'”\u2019»"
_BRACKETS = {")": "(", "]": "[", "}": "{"}
# What may stand before an address that has no scheme. After any other sign,
# as in `name@example.org/a`, its host cannot be taken from it.
_BEFORE_A_HOST = re.compile(r"""[\s(\[{<>"'`“\u2018„«,;:]""")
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
        if text.startswith(UNFINISHED) and text != UNFINISHED:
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
        for match in _ADDRESS.finditer(text):
            if not match["scheme"] and not _BEFORE_A_HOST.match(text[: match.start()][-1:]):
                continue
            host = _authority(_trimmed(match[0]))
            if _is_plain_name(host):
                hosts.add(host.lower())
    return frozenset(hosts)


def _trimmed(address: str) -> str:
    """The address without the punctuation and brackets of the sentence around it."""
    while address:
        last = address[-1]
        unopened = last in _BRACKETS and address.count(last) > address.count(_BRACKETS[last])
        if last not in _PUNCTUATION and not unopened:
            break
        address = address[:-1]
    return address


def _authority(address: str) -> str:
    """The host of an address, with its user part and port if it has them."""
    _, scheme, rest = address.partition("://")
    return re.split(r"[/?#]", rest if scheme else address, maxsplit=1)[0]


def _is_plain_name(host: str) -> bool:
    # The signs are checked as written: lower case turns some other letters into ASCII.
    if not _HOST_SIGNS.fullmatch(host):
        return False
    labels = host.split(".")
    # A last label that begins with a digit is an IP address in one of its notations.
    return all(labels) and labels[-1][0].isalpha()


def research_task(words: str, *, web_text: bool, hosts: frozenset[str]) -> tuple[str, Reading]:
    """What the researcher gets of a task's words, and what its page reading may open."""
    if not web_text:
        return words, OPEN
    named = sorted(host for host in hosts if _names(words, host))

    def keep_or_cut(match: re.Match[str]) -> str:
        address = _trimmed(match[0])
        host = _authority(address).rpartition("@")[2].partition(":")[0]
        if host.lower() in hosts:
            return match[0]
        return match[0][len(address) :]

    words = _ADDRESS.sub(keep_or_cut, words)
    if named:
        return words, {"allowed_domains": named}
    return f"{words}\n\n{SEARCH_FIRST}", REFUSED


def _names(words: str, host: str) -> bool:
    """Whether the words hold this whole name, not a part of a longer one."""
    whole = rf"(?<![\w.-]){re.escape(host)}(?![\w-]|\.[^\W_])"
    return re.search(whole, words, re.IGNORECASE) is not None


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
