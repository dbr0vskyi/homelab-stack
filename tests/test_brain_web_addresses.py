"""Which addresses page reading may open (docs/specs/brain-web-addresses.spec.md)."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage, ToolMessage

from homespeaker.brain.assistant import thread_id
from homespeaker.brain.messages import Incoming, Source
from homespeaker.brain.web_addresses import (
    NOT_FINISHED,
    OPEN,
    OWN_TOOLS,
    REFUSED,
    SEARCH_FIRST,
    TASK_FAILED,
    UNFINISHED,
    _host,
    holds_web_text,
    persons_hosts,
    research_task,
)
from homespeaker.conversation import Exchange
from tests.conftest import REPO_ROOT
from tests.fake_claude_brain import (
    Body,
    Brain,
    FakeClaude,
    brain,
    closing,
    found,
    reply,
    role,
    search,
    task,
    tool_results,
    use,
)
from tests.test_brain_tasks import Gate, asked, of_task, service, settled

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
# BADDR-AC1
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
# BADDR-AC2
def test_anything_else_is_web_text(sent: list[AnyMessage]) -> None:
    assert holds_web_text(sent)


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
        ("„https://example.org“", "example.org"),
        ("«www.example.org», please", "www.example.org"),
        ("**https://example.org**", "example.org"),
        ("https://example.org—the docs", "example.org"),
        ("[docs](https://example.org).Then", "example.org"),
        # An address inside another is a part of it, and gives no host of its own.
        ("www.example.net/share?u=https://example.org/x", "www.example.net"),
        ("web.archive.org/web/2026/https://example.org/a", "web.archive.org"),
    ],
)
# BADDR-AC3
def test_the_persons_hosts_are_read_from_their_addresses(written: str, host: str) -> None:
    assert persons_hosts([person(written)]) == {host}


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
        "http://grafana/d/x",  # a name without a dot
    ],
)
# BADDR-AC3
def test_only_a_plain_name_is_a_host_of_the_persons(written: str) -> None:
    assert persons_hosts([person(written)]) == NO_HOSTS


# What may stand around an address in a sentence or in markdown.
FORMS = [
    "{}",
    "*{}*",
    "**{}**",
    "_{}_",
    "__{}__",
    "**_{}_**",
    "({})",
    "[{}]",
    "{{{}}}",
    "<{}>",
    "`{}`",
    '"{}"',
    "'{}'",
    "“{}”",
    "\u2018{}\u2019",
    "„{}“",
    "\u201a{}\u2018",
    "«{}»",
    "»{}«",
    "\u2039{}\u203a",
    "\u203a{}\u2039",
    "—{}—",
    "\u2013{}\u2013",
    "See the docs—{}—today",
    "See the docs\u2013{}\u2013today",
    "|{}|",
    "{}.",
    "{}?",
    "{}!",
    "...{}...",
    "{}👍",
    "{}'s prices",
]


@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize(
    ("address", "host"),
    [
        ("https://example.org", "example.org"),
        ("https://example.org/a", "example.org"),
        ("www.example.org", "www.example.org"),
        ("www.example.org/a", "www.example.org"),
        ("example.org/a", "example.org"),
    ],
)
# BADDR-AC3, AC 3, and BADDR-AC4: what stays in a task's words is a host that it names.
def test_the_person_and_a_task_read_the_same_host_from_a_marked_up_address(
    form: str, address: str, host: str
) -> None:
    words = f"{form.format(address)} now"

    assert persons_hosts([person(words)]) == {host}
    assert research_task(words, web_text=True, hosts=frozenset({host})) == (
        words,
        {"allowed_domains": [host]},
    )


@pytest.mark.parametrize(
    "written",
    [
        "name@example.org/a",
        "**name@example.org/a**",
        "name@www.example.org",
        "my_www.example.org",
        "my_www.example.org/a",
        "my-www.example.org",
        "my.www.example.org",
        "-www.example.org",
        "-example.org/a",
        "~www.example.org",
        "x=www.example.org",
        "x\\www.example.org",
    ],
)
# BADDR-AC3
def test_no_host_is_read_after_a_sign_that_belongs_to_a_name(written: str) -> None:
    assert persons_hosts([person(written)]) == NO_HOSTS


# BADDR-AC3
@pytest.mark.parametrize("name", ["my_www.example.org", "www.example.org_x", "a-www.example.org"])
def test_a_name_that_only_holds_the_persons_host_does_not_name_it(name: str) -> None:
    _, reading = research_task(f"Read {name}", web_text=True, hosts=frozenset({"www.example.org"}))

    assert reading == REFUSED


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


@pytest.mark.parametrize(
    "words",
    [
        "Read example.org",
        "Read EXAMPLE.ORG.",
        "Read https://Example.org/a",
        "Read https://example.org:8443/a",
    ],
)
# BADDR-AC3
def test_a_task_that_names_the_persons_host_is_kept_to_it(words: str) -> None:
    _, reading = research_task(words, web_text=True, hosts=HOSTS)

    assert reading == {"allowed_domains": ["example.org"]}


# BADDR-AC3
def test_the_named_hosts_are_sorted() -> None:
    hosts = frozenset({"example.org", "example.net", "example.com"})

    _, reading = research_task("Compare example.org and example.net", web_text=True, hosts=hosts)

    assert reading == {"allowed_domains": ["example.net", "example.org"]}


@pytest.mark.parametrize(
    "words",
    [
        "Read example.org.evil.test",
        "Read evil-example.org",
        "Read docs.example.org",
        "Read example.organisation",
        "Read example.org-evil.test",
        "Read example",
        "Read my_example.org",
        "Read example.org_x",
        "Write to name@example.org",
        "Read example.org@evil.test",
        "Read www.example.net/share?u=https://example.org/x",
        "Read web.archive.org/web/2026/https://example.org/a",
    ],
)
# BADDR-AC3
def test_a_longer_or_shorter_name_is_not_the_persons_host(words: str) -> None:
    _, reading = research_task(words, web_text=True, hosts=HOSTS)

    assert reading == REFUSED
    assert REFUSED == {"url_sources": {"user_input": {"type": "none"}}}


@pytest.mark.parametrize(
    ("words", "left"),
    [
        ("Read https://example.net/a?q=secret now", "Read  now"),
        ("Read HTTP://EXAMPLE.NET.", "Read ."),
        ("Read (www.example.net), then stop", "Read (), then stop"),
        ("Read <WWW.Example.net/a>!", "Read <>!"),
        ("Read https://en.example.net/A_(b) today", "Read  today"),
        ("Read `https://example.net/`: it helps", "Read ``: it helps"),
        # Without `https://` or `www.` it may be no address at all.
        ("Compare Node.js/Deno and 4.x/5.x", "Compare Node.js/Deno and 4.x/5.x"),
        ('Read "example.net/page".', 'Read "example.net/page".'),
        ("Compare and/or, 24/7 and km/h", "Compare and/or, 24/7 and km/h"),
        ("Read https://example.net/releases—it lists them", "Read —it lists them"),
        ("Read (https://example.net/a).Then stop", "Read ().Then stop"),
        ("Read „https://example.net“, then stop", "Read „“, then stop"),
        ("Read **https://example.net/a** now", "Read **** now"),
        ("Read _www.example.net_ now", "Read __ now"),
        ("See ...www.example.net now", "See ... now"),
        ("See ..._www.example.net_ now", "See ...__ now"),
        ("See -www.example.net now", "See - now"),
        ("Read https://example.net\u2013the docs", "Read \u2013the docs"),
        ("Read \u2039www.example.net\u203a!", "Read \u2039\u203a!"),
        ("Read https://example.net👍", "Read 👍"),
    ],
)
# BADDR-AC4
def test_addresses_are_cut_out_and_the_task_is_told_to_search(words: str, left: str) -> None:
    text, reading = research_task(words, web_text=True, hosts=NO_HOSTS)

    assert text == f"{left}\n\n{SEARCH_FIRST}"
    assert reading == REFUSED


# BADDR-AC4
def test_a_named_hosts_addresses_stay_and_no_sentence_is_added() -> None:
    words = (
        "Read https://example.org/b, https://docs.example.org/c and "
        "http://name@example.org:8443/d, not www.example.net/page."
    )

    text, _ = research_task(words, web_text=True, hosts=HOSTS)

    assert text == "Read https://example.org/b,  and http://name@example.org:8443/d, not ."


@pytest.mark.parametrize(
    ("words", "left"),
    [
        (
            "Read [https://example.org/a](https://evil.test/b)",
            "Read [https://example.org/a]()",
        ),
        ("Read [example.org/a](www.evil.test/b)", "Read [example.org/a]()"),
        ("Read https://example.org/a,https://evil.test/b", "Read https://example.org/a,"),
        ("Read example.org/a;www.evil.test/b", "Read example.org/a;"),
        ("Read https://example.org/a|www.evil.test", "Read https://example.org/a|"),
        ("Read https://example.org/a(https://evil.test/b)", "Read https://example.org/a()"),
        ("Read **https://example.org**", "Read **https://example.org**"),
        # An address inside the path or the query of another is a part of it.
        (
            "Read https://example.org/r?to=https://example.net/b",
            "Read https://example.org/r?to=https://example.net/b",
        ),
        (
            "Read https://example.org/a_www.example.net",
            "Read https://example.org/a_www.example.net",
        ),
        (
            "Read example.org/r?to=https://example.net/b",
            "Read example.org/r?to=https://example.net/b",
        ),
    ],
)
# BADDR-AC4
def test_each_address_is_judged_by_its_own_host(words: str, left: str) -> None:
    text, reading = research_task(words, web_text=True, hosts=HOSTS)

    assert text == left
    assert reading == {"allowed_domains": ["example.org"]}


# The ways an address begins: with a scheme, with `www.` and with a name and a path.
BEGINNINGS = [
    "https://docs.example.org",
    "HTTP://Docs.Example.org",
    "https://name:word@docs.example.org",
    "www.example.org",
    "www.example.org@docs.example.org",
    "docs.example.org",
]
# What may stand after the host, another address included.
RESTS = [
    "/a",
    ":8443/a",
    "/a:b",
    "/a//b",
    "/a://b",
    *[
        f"/a{part}{sign}{inner}"
        for part in ("/p", "?q", "#f")
        for sign in "/=@"
        for inner in ("https://example.net/b", "www.example.net/b")
    ],
]


@pytest.mark.parametrize("rest", RESTS)
@pytest.mark.parametrize("beginning", BEGINNINGS)
# BADDR-AC3, AC 3, BADDR-AC4
def test_the_host_of_an_address_is_the_one_that_a_url_parser_reads(
    beginning: str, rest: str
) -> None:
    address = beginning + rest
    has_scheme = address.lower().startswith(("http://", "https://"))

    parsed = urlsplit(address if has_scheme else f"https://{address}")

    assert _host(address) == parsed.hostname


# Runs of the brain against a fake of the API: what each request declares.

NONE_OF_THE_USERS = {"url_sources": {"user_input": {"type": "none"}}}
ADDRESS = "https://example.net/a?q=teal"


@pytest.fixture
def claude(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> FakeClaude:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-fake")
    # Where the service keeps its tasks and leaves what it sends.
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(clean_env / "data"))
    return FakeClaude(monkeypatch)


def said(message: Body) -> str:
    """The words of one message of a request."""
    content = message["content"]
    if isinstance(content, str):
        return content
    return "".join(block.get("text", "") for block in content)


def fetch(body: Body) -> Body:
    """The declaration of page reading in a request, without its cache marker."""
    [tool] = [tool for tool in body["tools"] if tool["name"] == "web_fetch"]
    return {key: value for key, value in tool.items() if key != "cache_control"}


def reading(body: Body) -> Body:
    """What a request's page reading says about addresses."""
    return {k: v for k, v in fetch(body).items() if k in ("url_sources", "allowed_domains")}


def research_of(claude: FakeClaude) -> list[tuple[str, Body]]:
    """The words and the page reading of each request of the researcher."""
    return [(said(body["messages"][0]), reading(body)) for body in claude.of("research")]


def researching(
    *tasks: str, answer: str = "Fine.", report: str = "A report."
) -> Callable[[Body], Body]:
    """A model that hands these tasks over, in one reply, when a message says `research`."""

    def script(body: Body) -> Body:
        if role(body) == "summary":
            return reply("A summary.")
        if role(body) == "research":
            return reply(report)
        last = body["messages"][-1]
        if "tool_result" not in json.dumps(last) and "research" in said(last):
            number = len(body["messages"])
            return reply(
                *[task(words, call=f"{number}-{n}") for n, words in enumerate(tasks, start=1)]
            )
        return reply(answer)

    return script


async def remember_result(home: Brain, text: str = "Your request: boats\n\nRed boats.") -> None:
    """Put the result of a background task into the chat's memory."""
    await home.assistant.remember_sent("chat-1", text, message_id="task-1-2026-01-05T09:30:00")


async def summarize(claude: FakeClaude, home: Brain) -> None:
    """Write until the chat has been summarized."""
    for number in range(12):
        await home.text(f"note-{number} " + "word " * 2_500)
    assert claude.of("summary")


# BADDR-AC1, AC 1
def test_research_in_a_new_chat_is_open_and_keeps_its_words(
    claude: FakeClaude, tmp_path: Path
) -> None:
    words = f"Read {ADDRESS} and www.example.net."
    claude.script = researching(words)

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            await home.text("research this")

    asyncio.run(scenario())

    assert research_of(claude) == [(words, {})]


# BADDR-AC1, AC 1
def test_research_stays_open_in_a_chat_of_the_brains_own_words(
    claude: FakeClaude, tmp_path: Path
) -> None:
    first, second = f"Read {ADDRESS}", "Read www.example.net/b"

    def script(body: Body) -> Body:
        last = body["messages"][-1]
        if role(body) == "text" and "the time" in said(last):
            return reply(use("current_date_and_time", call="time"))
        return researching(first, second)(body)

    claude.script = script

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            await home.text("Hello")
            await home.text("What is the time?")
            await home.assistant.remember_sent("chat-1", "Reminder: Water the plants.")
            thread = thread_id("chat-1")
            before = await home.assistant.memory_before(thread)
            cut = Incoming("Stop", "chat-1", Source.TELEGRAM)
            await home.assistant.remember_unfinished(thread, before, cut, [])
            await home.text("research both")

    asyncio.run(scenario())

    # The two tasks run at once, so their requests come in either order.
    assert sorted(research_of(claude)) == [(first, {}), (second, {})]


# BADDR-AC2, AC 2
@pytest.mark.parametrize("restarted", [False, True])
def test_after_a_report_the_addresses_of_user_messages_are_refused(
    claude: FakeClaude, tmp_path: Path, restarted: bool
) -> None:
    claude.script = researching("Look it up.")

    async def scenario() -> None:
        # Nothing new is stored, so a memory opened anew stands for one kept before.
        async with brain(tmp_path) as home:
            await home.text("research this")
            if not restarted:
                await home.text("research more")
        if restarted:
            async with brain(tmp_path) as home:
                await home.text("research more")

    asyncio.run(scenario())

    assert [found_reading for _, found_reading in research_of(claude)] == [{}, NONE_OF_THE_USERS]


# BADDR-AC2, AC 2
def test_a_second_task_of_the_same_message_is_refused(claude: FakeClaude, tmp_path: Path) -> None:
    def script(body: Body) -> Body:
        if role(body) == "research":
            return reply("A report.")
        turns = sum(message["role"] == "assistant" for message in body["messages"])
        return reply(task("Look it up.", call=str(turns))) if turns < 2 else reply("Fine.")

    claude.script = script

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            await home.text("Research this twice.")

    asyncio.run(scenario())

    assert [found_reading for _, found_reading in research_of(claude)] == [{}, NONE_OF_THE_USERS]


# BADDR-AC2, AC 2
@pytest.mark.parametrize("how", ["a background result", "a summary"])
def test_a_remembered_result_or_a_summary_has_addresses_refused(
    claude: FakeClaude, tmp_path: Path, how: str
) -> None:
    claude.script = researching("Look it up.")

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            if how == "a summary":
                await summarize(claude, home)
            else:
                await remember_result(home)
            await home.text("research this")

    asyncio.run(scenario())

    assert [found_reading for _, found_reading in research_of(claude)] == [NONE_OF_THE_USERS]


# BADDR-AC3, AC 3
@pytest.mark.parametrize("summarized", [False, True])
def test_a_host_that_the_person_wrote_stays_open(
    claude: FakeClaude, tmp_path: Path, summarized: bool
) -> None:
    claude.script = researching("Read the news of example.org.")

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            await home.text("Look at https://example.org/a")
            if summarized:
                await summarize(claude, home)
            else:
                await remember_result(home)
            await home.text("research this")

    asyncio.run(scenario())

    [(_, found_reading)] = research_of(claude)
    assert found_reading == {"allowed_domains": ["example.org"]}
    if summarized:  # the message with the address is no longer sent to the model
        assert "https://example.org/a" not in json.dumps(claude.of("text")[-1]["messages"])


@pytest.mark.parametrize(
    "named",
    [
        "answer.example",
        "report.example",
        "example.org",  # shorter than the person's
        "en.www.example.org",  # longer than the person's
        "ported.example",
    ],
)
# BADDR-AC3, AC 3
def test_a_host_that_is_not_the_persons_is_refused(
    claude: FakeClaude, tmp_path: Path, named: str
) -> None:
    claude.script = researching(
        f"Read {named}.",
        answer="See https://answer.example/x",
        report="Found at https://report.example/x",
    )

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            await home.text("Look at https://www.example.org/a and https://ported.example:8443/a")
            await home.text("research this")  # a chat without web text: open
            await home.text("research more")

    asyncio.run(scenario())

    assert research_of(claude)[-1][1] == NONE_OF_THE_USERS


# BADDR-AC4, AC 4
def test_after_a_report_the_words_lose_their_addresses_and_say_to_search(
    claude: FakeClaude, tmp_path: Path
) -> None:
    words = f"Read {ADDRESS}, then www.example.net. Compare 24/7."
    claude.script = researching(words)

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            await remember_result(home)
            await home.text("research this")
            assert await home.text("Thanks") == "Fine."

    asyncio.run(scenario())

    [(given, _)] = research_of(claude)
    assert given == f"Read , then . Compare 24/7.\n\n{SEARCH_FIRST}"
    # The answering model keeps its own call as it wrote it.
    [kept] = [
        block["input"]["description"]
        for message in claude.of("text")[-1]["messages"]
        if isinstance(message["content"], list)
        for block in message["content"]
        if block["type"] == "tool_use"
    ]
    assert kept == words


# BADDR-AC4, AC 4
def test_with_a_named_host_only_other_hosts_addresses_are_taken_out(
    claude: FakeClaude, tmp_path: Path
) -> None:
    claude.script = researching("Read https://example.org/b and https://docs.example.org/c today.")

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            await remember_result(home)
            await home.text("research what https://example.org/a says")

    asyncio.run(scenario())

    [(given, _)] = research_of(claude)
    assert given == "Read https://example.org/b and  today."


@pytest.mark.parametrize(
    ("written", "expected"),
    [
        ("research this", NONE_OF_THE_USERS),
        ("research https://example.org/a", {"allowed_domains": ["example.org"]}),
    ],
)
# BADDR-AC5
def test_every_request_of_a_research_task_declares_the_same_page_reading(
    claude: FakeClaude, tmp_path: Path, written: str, expected: Body
) -> None:
    def script(body: Body) -> Body:
        if role(body) == "research" and not closing(body):
            return reply(search(), found(), stop="pause_turn")  # until it is closed
        return researching("Read example.org.")(body)

    claude.script = script

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            await remember_result(home)
            await home.text(written)

    asyncio.run(scenario())

    research = claude.of("research")
    assert len(research) > 2  # continuations of a paused reply
    assert closing(research[-1])
    assert [reading(body) for body in research] == [expected] * len(research)


# BADDR-AC6, AC 6
def test_every_request_of_a_voice_question_refuses_the_addresses_of_user_messages(
    claude: FakeClaude, tmp_path: Path
) -> None:
    claude.script = lambda body: (
        reply(search(), found(), stop="pause_turn") if len(claude.bodies) == 1 else reply("Fine.")
    )

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            await home.voice("What is new?", earlier=(Exchange(f"Read {ADDRESS}", "Done."),))

    asyncio.run(scenario())

    declared = {
        "type": "web_fetch_20260318",
        "name": "web_fetch",
        "max_uses": 2,
        "max_content_tokens": 2_500,
        "allowed_callers": ["direct"],
        **NONE_OF_THE_USERS,
    }
    assert [fetch(body) for body in claude.bodies] == [declared, declared]


def starting(task_text: str, *researches: str) -> Callable[[Body], Body]:
    """A model that starts a background task, which hands these over one after another.

    A chat message with `start` starts the task. With `research` it first hands
    over research of its own.
    """
    start = use(
        "start_background_task",
        {"name": "boats", "request": "tell me about boats", "task": task_text},
        call="start",
    )

    def script(body: Body) -> Body:
        if role(body) == "research":
            return reply("A report.")
        if role(body) == "background":
            done = len(tool_results(body))
            if done < len(researches):
                return reply(task(researches[done], call=f"background-{done}"))
            return reply("All about boats.")
        current = body["messages"][-1]
        if "tool_result" in json.dumps(current):
            results = json.dumps(current)
            return reply(start) if "A report." in results else reply("Fine.")
        if "start" not in said(current):
            return reply("Fine.")
        if "research" in said(current):
            return reply(task("Look it up.", call="chat"))
        return reply(start)

    return script


@pytest.mark.parametrize(
    ("message", "report_before"),
    [("start", True), ("research, then start", False)],
    ids=["after-an-earlier-result", "after-its-own-research"],
)
# BTASK-AC19, AC 5
def test_a_task_started_after_web_text_refuses_from_its_first_research(
    claude: FakeClaude, tmp_path: Path, message: str, report_before: bool
) -> None:
    claude.script = starting("Find boats.", f"Read {ADDRESS}")

    async def scenario() -> None:
        if report_before:
            async with brain(tmp_path) as home:
                await remember_result(home)
        async with service(tmp_path) as running:
            await running.handle(asked(message))
            await settled()

    asyncio.run(scenario())

    assert research_of(claude)[-1] == (f"Read \n\n{SEARCH_FIRST}", NONE_OF_THE_USERS)


# BTASK-AC19, AC 5
def test_a_task_started_without_web_text_is_open_until_its_first_report(
    claude: FakeClaude, tmp_path: Path
) -> None:
    words = f"Read {ADDRESS}"
    claude.script = starting("Find boats.", words, words)

    async def scenario() -> None:
        async with service(tmp_path) as running:
            await running.handle(asked("start"))
            await settled()

    asyncio.run(scenario())

    assert research_of(claude) == [
        (words, {}),
        (f"Read \n\n{SEARCH_FIRST}", NONE_OF_THE_USERS),
    ]


# BTASK-AC20
def test_a_task_has_the_hosts_that_its_chat_had_when_it_started(
    claude: FakeClaude, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    gate = Gate(monkeypatch)
    claude.script = starting(
        "Find boats at example.com.",
        "Read example.org.",
        "Read example.net.",
        "Read example.com.",
    )

    async def scenario() -> None:
        released = gate.hold(of_task())
        async with brain(tmp_path) as home:
            await remember_result(home)
        async with service(tmp_path) as running:
            await running.handle(asked("Look at https://example.org/a"))
            await running.handle(asked("start"))
            await running.handle(asked("Also https://example.net/b"))
            released.set()
            await settled()

    asyncio.run(scenario())

    assert [found_reading for _, found_reading in research_of(claude)] == [
        {"allowed_domains": ["example.org"]},
        NONE_OF_THE_USERS,
        NONE_OF_THE_USERS,
    ]


# AC 7. Whether the real models answer the questions from official pages is the
# operator's check; here is only what their researcher may open and is told.
def test_an_official_address_is_open_in_a_new_chat_and_searched_for_after_a_report(
    claude: FakeClaude, tmp_path: Path
) -> None:
    words = "Find the latest security release. Start at https://official.example/releases/"
    claude.script = researching(words)

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            await home.text("research this")
            await home.text("research it once more")

    asyncio.run(scenario())

    assert research_of(claude) == [
        (words, {}),
        (f"Find the latest security release. Start at \n\n{SEARCH_FIRST}", NONE_OF_THE_USERS),
    ]


# AC 8
def test_the_decision_record_names_the_protection_and_what_stays_open() -> None:
    record = REPO_ROOT / "docs/adr/brain-harness-narrowed-and-page-reading-restricted.adr.md"
    text = record.read_text(encoding="utf-8")

    assert "`url_sources`" in text
    assert "`allowed_domains`" in text
    risks = text.partition("## Risks")[2].partition("\n## ")[0]
    assert "a link in an answer" in risks
    assert "when the person opens it" in risks
