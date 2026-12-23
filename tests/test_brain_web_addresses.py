"""Which addresses page reading may open (docs/specs/brain-web-addresses.spec.md)."""

from __future__ import annotations

import pytest
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage, ToolMessage

from homespeaker.brain.web_addresses import (
    NOT_FINISHED,
    OPEN,
    OWN_TOOLS,
    REFUSED,
    SEARCH_FIRST,
    TASK_FAILED,
    UNFINISHED,
    holds_web_text,
    persons_hosts,
    research_task,
)

STAMP = "[Monday, 05 January 2026, 09:30] "
NO_HOSTS: frozenset[str] = frozenset()
HOSTS = frozenset({"example.org"})


def person(text: str) -> HumanMessage:
    """A message of the person's, with the time that the brain puts before it."""
    return HumanMessage(STAMP + text)


def called(name: str, result: str = "done", *, status: str = "success") -> list[AnyMessage]:
    """A model's call of a tool and the result it got."""
    call = AIMessage("", tool_calls=[{"name": name, "args": {}, "id": f"call-{name}"}])
    return [call, ToolMessage(result, tool_call_id=f"call-{name}", status=status)]


def remembered(body: str) -> AIMessage:
    """What a chat's memory keeps of an ended background task."""
    return AIMessage(f"Your request: find boats\n\n{body}", id="task-1-2026-01-05T09:30:00")


# BADDR-AC1
@pytest.mark.parametrize(
    "sent",
    [
        [],
        [person("Read https://example.org/a")],
        [person("Hello"), AIMessage("Hello!")],
        [AIMessage("Reminder: Water the plants.")],
        [remembered(TASK_FAILED)],
        [remembered(NOT_FINISHED)],
        [person("Do it"), AIMessage(UNFINISHED)],
        [person("Look"), AIMessage("", tool_calls=[{"name": "task", "args": {}, "id": "open"}])],
        *[[person("Please"), *called(name)] for name in sorted(OWN_TOOLS)],
    ],
)
def test_a_chat_of_the_brains_own_words_holds_no_web_text(sent: list[AnyMessage]) -> None:
    assert not holds_web_text(sent)


# BADDR-AC1
def test_a_background_tasks_own_text_is_no_web_text() -> None:
    assert not holds_web_text([HumanMessage("Find boats")], task_text="Find boats")


# BADDR-AC1
def test_without_web_text_the_words_are_unchanged_and_the_addresses_open() -> None:
    words = "Read https://example.net/a and www.example.net."

    assert research_task(words, web_text=False, hosts=NO_HOSTS) == (words, OPEN)
    assert OPEN == {}


# BADDR-AC2
@pytest.mark.parametrize(
    "sent",
    [
        called("task", "A report"),
        called("task", "This research was not run.", status="error"),
        [ToolMessage("Something", tool_call_id="unknown")],
        called("a_new_tool"),
        [remembered("The boats are red.")],
        [remembered(f"It says:\n\n{TASK_FAILED}")],
        [HumanMessage("A summary", additional_kwargs={"lc_source": "summarization"})],
        [HumanMessage(STAMP + "A summary", additional_kwargs={"lc_source": "summarization"})],
        [HumanMessage("What did the page say?"), AIMessage("It said hello.")],
        [AIMessage(f"{UNFINISHED}\nThe reminder 'Call' was set.")],
        [AIMessage(f"{UNFINISHED}\nThe task 'boats' was started.")],
        [SystemMessage("Something else")],
        [HumanMessage("A question of an earlier exchange"), person("Hello")],
    ],
)
def test_anything_else_is_web_text(sent: list[AnyMessage]) -> None:
    assert holds_web_text(sent)


# BADDR-AC3
@pytest.mark.parametrize(
    ("written", "host"),
    [
        ("https://example.org/a", "example.org"),
        ("HTTP://Example.ORG", "example.org"),
        ("see www.example.org.", "www.example.org"),
        ("WWW.Example.org/a", "www.example.org"),
        ("docs.example.org/page?x=1", "docs.example.org"),
        ("(https://my-site.example.org), please", "my-site.example.org"),
        ("https://example.org?q=1", "example.org"),
        ("https://example.org#part", "example.org"),
    ],
)
def test_the_persons_hosts_are_read_from_their_addresses(written: str, host: str) -> None:
    assert persons_hosts([person(written)]) == {host}


# BADDR-AC3
@pytest.mark.parametrize(
    "written",
    [
        "example.org",
        "https://name@example.org/a",
        "https://example.org:8443/a",
        "http://192.0.2.7/a",
        "http://3221225991/a",
        "http://0xC0.0x00.0x02.0x07/a",
        "http://[2001:db8::1]/a",
        "https://exam\u0440le.org/a",  # a Cyrillic letter that looks like a Latin one
        "https://\u212aexample.org/a",  # the Kelvin sign, whose lower case is ASCII
        "https://exa_mple.org/a",
        "https://example.org./a",
        "https://example..org/a",
    ],
)
def test_only_a_plain_name_is_a_host_of_the_persons(written: str) -> None:
    assert persons_hosts([person(written)]) == NO_HOSTS


# BADDR-AC3
def test_no_host_is_taken_from_what_the_person_did_not_write() -> None:
    address = "https://example.org/a"
    messages = [
        AIMessage(address),
        *called("task", address),
        HumanMessage(address),
        HumanMessage(STAMP + address, additional_kwargs={"lc_source": "summarization"}),
        remembered(address),
    ]

    assert persons_hosts(messages) == NO_HOSTS


# BADDR-AC3
@pytest.mark.parametrize(
    "words",
    [
        "Read example.org",
        "Read EXAMPLE.ORG.",
        "Read https://Example.org/a",
        "Read https://example.org:8443/a",
    ],
)
def test_a_task_that_names_the_persons_host_is_kept_to_it(words: str) -> None:
    _, reading = research_task(words, web_text=True, hosts=HOSTS)

    assert reading == {"allowed_domains": ["example.org"]}


# BADDR-AC3
def test_the_named_hosts_are_sorted() -> None:
    hosts = frozenset({"example.org", "example.net", "example.com"})

    _, reading = research_task("Compare example.org and example.net", web_text=True, hosts=hosts)

    assert reading == {"allowed_domains": ["example.net", "example.org"]}


# BADDR-AC3
@pytest.mark.parametrize(
    "words",
    [
        "Read example.org.evil.test",
        "Read evil-example.org",
        "Read docs.example.org",
        "Read example.organisation",
        "Read example.org-evil.test",
        "Read example",
    ],
)
def test_a_longer_or_shorter_name_is_not_the_persons_host(words: str) -> None:
    _, reading = research_task(words, web_text=True, hosts=HOSTS)

    assert reading == REFUSED
    assert REFUSED == {"url_sources": {"user_input": {"type": "none"}}}


# BADDR-AC4
@pytest.mark.parametrize(
    ("words", "left"),
    [
        ("Read https://example.net/a?q=secret now", "Read  now"),
        ("Read HTTP://EXAMPLE.NET.", "Read ."),
        ("Read (www.example.net), then stop", "Read (), then stop"),
        ("Read <WWW.Example.net/a>!", "Read <>!"),
        ('Read "example.net/page".', 'Read "".'),
        ("Read https://en.example.net/A_(b) today", "Read  today"),
        ("Read `example.net/`: it helps", "Read ``: it helps"),
        ("Compare and/or, 24/7 and km/h", "Compare and/or, 24/7 and km/h"),
    ],
)
def test_addresses_are_cut_out_and_the_task_is_told_to_search(words: str, left: str) -> None:
    text, reading = research_task(words, web_text=True, hosts=NO_HOSTS)

    assert text == f"{left}\n\n{SEARCH_FIRST}"
    assert reading == REFUSED


# BADDR-AC4
def test_a_named_hosts_addresses_stay_and_no_sentence_is_added() -> None:
    words = (
        "Read https://example.org/b, https://docs.example.org/c and "
        "http://name@example.org:8443/d, not example.net/page."
    )

    text, _ = research_task(words, web_text=True, hosts=HOSTS)

    assert text == "Read https://example.org/b,  and http://name@example.org:8443/d, not ."
