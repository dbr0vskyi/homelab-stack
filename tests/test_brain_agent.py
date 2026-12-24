"""The smart agent's two agents: what they are sent, offered and allowed to answer."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import shutil
import tempfile
from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import httpx2
import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from homespeaker import prompts, tracing
from homespeaker.agent import default_tools
from homespeaker.brain.client import Incoming, Reply, Source, ask
from homespeaker.brain.messages import Request
from homespeaker.brain.recorder import RunRecorder
from homespeaker.brain.reminders import ReminderStore, reminder_tools
from homespeaker.brain.service import BrainService
from homespeaker.brain.web_addresses import WebText
from homespeaker.conversation import Exchange
from homespeaker.settings import Settings
from homespeaker.tools import ToolRegistry
from tests.fake_claude_brain import (
    Body,
    FakeClaude,
    brain,
    closing,
    found,
    reply,
    role,
    search,
    sent,
    service_on_socket,
    system_text,
    task,
    tool_names,
    tool_results,
    use,
)
from tests.fake_feeds import FakeWeb
from tests.test_brain_tasks import chat_and_tasks, settled
from tests.test_weather_forecast import forecast_url
from tests.test_weather_tool import SECRETS, body_of_today

TEXT_TOOLS = {
    "current_date_and_time",
    "tram_departures",
    "weather",
    "set_reminder",
    "list_reminders",
    "cancel_reminder",
    "task",
}
VOICE_TOOLS = {"current_date_and_time", "tram_departures", "weather", "web_search", "web_fetch"}
TASK_TOOLS = {"start_background_task", "list_background_tasks", "cancel_background_task"}


def said(message: Body) -> str:
    """The words of one message of a request, without its cache markers."""
    content = message["content"]
    if isinstance(content, str):
        return content
    return "".join(block.get("text", "") for block in content)


@pytest.fixture
def claude(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> FakeClaude:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-fake")
    return FakeClaude(monkeypatch)


@pytest.fixture
def socket_home(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """A home folder whose path is short enough for a Unix socket."""
    with tempfile.TemporaryDirectory(prefix="hs-", dir="/tmp") as folder:
        monkeypatch.setenv("HOME", folder)
        yield


# BRAIN-AC1, BRAIN-AC2, AC 1
def test_a_conversation_is_remembered_across_restarts_and_kept_apart(
    claude: FakeClaude, tmp_path: Path
) -> None:
    async def scenario() -> None:
        async with brain(tmp_path) as home:
            claude.script = lambda body: reply("Noted: teal.")
            assert await home.text("My colour is teal.") == "Noted: teal."
            claude.script = lambda body: reply("Noted: otter.")
            await home.text("My animal is otter.", "chat-2")
        async with brain(tmp_path) as home:
            await home.text("Which colour?")

    asyncio.run(scenario())

    _, other, later = claude.bodies
    assert "teal" not in sent(other)
    assert "My colour is teal." in sent(later)
    assert "Noted: teal." in sent(later)
    assert "otter" not in sent(later)
    assert "plain text" in system_text(later).lower()
    assert "Markdown" in system_text(later)


# BRAIN-AC3, BRAIN-AC4, AC 10, AC 2
def test_a_long_conversation_is_summarized_and_each_request_names_its_model(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SPEAKER_BRAIN_MODEL", "claude-haiku-5-5")
    monkeypatch.setenv("SPEAKER_RESEARCHER_MODEL", "claude-sonnet-5-6")

    def script(body: Body) -> Body:
        if role(body) == "summary":
            return reply("SUMMARY OF EARLIER")
        if role(body) == "research" and not closing(body):
            return reply(search(), found(), stop="pause_turn")  # until it is closed
        if role(body) == "text" and "research please" in sent(body) and not tool_results(body):
            return reply(task())
        return reply("Fine.")

    claude.script = script

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            await home.text("research please")
            for number in range(6):
                await home.text(f"note-{number} " + "word " * 1_000)
            short = sent(claude.bodies[-1])  # short enough: everything is sent
            assert "research please" in short
            assert all(f"note-{number} " in short for number in range(6))
            for number in range(6, 14):
                await home.text(f"note-{number} " + "word " * 3_000)

    asyncio.run(scenario())

    # The request that follows the first summary: the summary, then what was kept.
    first_summary = next(i for i, body in enumerate(claude.bodies) if role(body) == "summary")
    after = claude.bodies[first_summary + 1]
    summary, *kept = after["messages"]
    assert "SUMMARY OF EARLIER" in str(summary["content"])
    assert len(kept) == 10
    # The latest messages are as they were sent before the summary.
    earlier = claude.bodies[first_summary - 1]["messages"]
    assert [said(message) for message in kept[:8]] == [said(message) for message in earlier[-8:]]
    assert "word " * 1_000 in str(kept[-1]["content"])  # the current message, whole
    assert "note-0 " not in sent(after)
    research = claude.of("research")
    assert len(research) > 1  # continuations of a paused reply
    assert closing(research[-1])
    assert {body["model"] for body in research} == {"claude-sonnet-5-6"}
    others = [body for body in claude.bodies if role(body) != "research"]
    assert {body["model"] for body in others} == {"claude-haiku-5-5"}


def cache_markers(value: object) -> set[str]:
    """Every cache marker of a request, wherever in it the marker stands."""
    if isinstance(value, dict):
        own = {json.dumps(value["cache_control"])} if "cache_control" in value else set()
        return own.union(*(cache_markers(item) for item in value.values()))
    if isinstance(value, list):
        return set().union(*(cache_markers(item) for item in value))
    return set()


@pytest.mark.parametrize(
    "researcher", ["claude-sonnet-5-6", "claude-haiku-5-5"], ids=["one model", "two models"]
)
# BRAIN-AC20, BLIM-AC12, AC 3
def test_the_researcher_is_asked_the_way_the_answering_model_is(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, researcher: str
) -> None:
    monkeypatch.setenv("SPEAKER_RESEARCHER_MODEL", researcher)
    claude.script = lambda body: (
        reply(task()) if role(body) == "text" and not tool_results(body) else reply("Fine.")
    )

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            await home.text("Research this.")

    asyncio.run(scenario())

    [research] = claude.of("research")
    answering = claude.of("text")[0]
    assert (research["model"], answering["model"]) == (researcher, "claude-sonnet-5-6")
    assert research["thinking"] == answering["thinking"]
    assert research["output_config"]["effort"] == answering["output_config"]["effort"]
    assert cache_markers(research) == cache_markers(answering) != set()
    # With one model for both, only the text of the researcher's instructions is new:
    # every other field of its request is what it was before it had a model of its own.
    if researcher == answering["model"]:
        rest = {k: v for k, v in research.items() if k not in ("system", "messages", "tools")}
        assert rest == {
            "model": "claude-sonnet-5-6",
            "max_tokens": 8_000,
            "thinking": {
                "type": "adaptive",
                "block_binding": {"prefix_mismatch_behavior": "drop_block"},
            },
            "output_config": {"effort": "medium"},
            "cache_control": {"type": "ephemeral", "ttl": "5m"},
        }
        assert research["tools"] == [
            {
                "type": "web_search_20260318",
                "name": "web_search",
                "max_uses": 4,
                "allowed_callers": ["direct"],
            },
            {
                "type": "web_fetch_20260318",
                "name": "web_fetch",
                "max_uses": 3,
                "max_content_tokens": 25_000,
                "allowed_callers": ["direct"],
            },
        ]


CACHE = {"type": "ephemeral", "ttl": "5m"}

# The tool that hands work to the researcher, as Deep Agents declares it to the model.
DELEGATE_TOOL = {
    "name": "task",
    "input_schema": {
        "properties": {
            "description": {
                "description": "A detailed description of the task for the subagent to perform "
                "autonomously. Include all necessary context and specify the expected output "
                "format.",
                "type": "string",
            },
            "subagent_type": {
                "description": "The type of subagent to use. Must be one of the available agent "
                "types listed in the tool description.",
                "type": "string",
            },
        },
        "required": ["description", "subagent_type"],
        "type": "object",
    },
    "description": (
        "Launch an ephemeral subagent to handle a complex, multi-step task.\n\n"
        "Available agent types and the tools they have access to:\n"
        "- researcher: Searches the web and reads pages, and reports what it found with links. "
        "Give it one complete task, with today's date.\n\n"
        "Specify subagent_type to select the agent. Usage notes:\n"
        "- Launch multiple agents concurrently when their tasks are independent, using a single "
        "message with multiple tool calls.\n"
        "- Each invocation is stateless by default: the agent sees only the prompt you give it "
        "and returns a single final report. Put full detail in the prompt and state exactly what "
        "it should return — unless an agent type below says it inherits your conversation "
        "instead.\n"
        "- The agent's report is not shown to the user; relay a summary yourself.\n"
        "- Tell the agent whether to create content, analyze, or only research, since it can't "
        "necessarily see the user's intent unless it inherits your conversation, as noted per "
        "agent type below.\n"
        "- If an agent's description says to use it proactively, do so without waiting to be "
        "asked.\n"
        "- When only general-purpose is available, use it for any complex, context-heavy task; "
        "it has the same capabilities as the main agent."
    ),
}


def web(*, searches: int, pages: int, page_tokens: int) -> list[Body]:
    """The web's tools as a request declares them."""
    return [
        {
            "type": "web_search_20260318",
            "name": "web_search",
            "max_uses": searches,
            "allowed_callers": ["direct"],
        },
        {
            "type": "web_fetch_20260318",
            "name": "web_fetch",
            "max_uses": pages,
            "max_content_tokens": page_tokens,
            "allowed_callers": ["direct"],
        },
    ]


def untitled(schema: object) -> object:
    """A schema without the titles that are left out of a request."""
    if isinstance(schema, dict):
        return {
            key: untitled(value)
            for key, value in schema.items()
            if not (key == "title" and isinstance(value, str))
        }
    if isinstance(schema, list):
        return [untitled(item) for item in schema]
    return schema


def declared(registry: ToolRegistry) -> list[Body]:
    """The tools of a registry as a request declares them."""
    return [
        {
            "name": definition["name"],
            "description": definition["description"],
            "input_schema": untitled(definition["input_schema"]),
        }
        for definition in registry.definitions()
    ]


def marked(tools: list[Body]) -> list[Body]:
    """The same tools, the last with the cache marker that ends a request's tools."""
    return [*tools[:-1], {**tools[-1], "cache_control": CACHE}]


def request_body(
    prompt: str,
    messages: list[Body],
    tools: list[Body],
    *,
    model: str = "claude-sonnet-5-6",
    max_tokens: int = 8_000,
    effort: str = "medium",
) -> Body:
    """A whole request of the service: nothing in it besides what is named here."""
    return {
        "model": model,
        "max_tokens": max_tokens,
        "messages": messages,
        "system": [{"type": "text", "text": prompts.load(prompt).text, "cache_control": CACHE}],
        "tools": tools,
        "thinking": {
            "type": "adaptive",
            "block_binding": {"prefix_mismatch_behavior": "drop_block"},
        },
        "output_config": {"effort": effort},
        "cache_control": CACHE,
    }


# AC 2
def test_the_requests_of_the_service_are_as_before_the_new_options(
    claude: FakeClaude, tmp_path: Path
) -> None:
    claude.script = lambda body: (
        reply(task()) if role(body) == "text" and not tool_results(body) else reply("Fine.")
    )

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            noon = datetime(2026, 3, 10, 11, 0, tzinfo=UTC)  # 12:00 where the home is
            home.assistant = replace(home.assistant, now=lambda: noon)
            await home.text("Research this.")
            recorder = RunRecorder(home.assistant.settings)
            deadline = asyncio.get_running_loop().time() + 300
            words = WebText(task_text="Look into boats.")
            await home.assistant.run_task(
                "Look into boats.", recorder, deadline=deadline, web=words
            )
            await home.voice("What time is it?")

    asyncio.run(scenario())

    settings = Settings()
    own = declared(default_tools(settings))
    store = ReminderStore(tmp_path / "reminders.sqlite")
    reminders = declared(
        ToolRegistry(reminder_tools(store, "chat-1", settings.timezone, changed=lambda line: None))
    )
    text_tools = [DELEGATE_TOOL, *marked([*own, *reminders])]
    [search_tool, fetch_tool] = web(searches=2, pages=2, page_tokens=2_500)
    # A voice question opens no address that only its own words hold.
    fetch_tool["url_sources"] = {"user_input": {"type": "none"}}

    def user(words: str) -> Body:
        return {"role": "user", "content": words}

    asked = user("[Tuesday, 10 March 2026, 12:00] Research this.")
    handed = {"description": "Look it up.", "subagent_type": "researcher"}
    call = {"type": "tool_use", "name": "task", "input": handed, "id": "toolu_1"}
    result = {"type": "tool_result", "content": "Fine.", "tool_use_id": "toolu_1"}
    reported = [
        asked,
        {"role": "assistant", "content": [call]},
        {"role": "user", "content": [{**result, "is_error": False}]},
    ]
    # Every request of the three runs, in the order sent.
    assert claude.bodies == [
        request_body("chat-agent", [asked], text_tools),
        request_body(
            "researcher",
            [user("Look it up.")],
            web(searches=4, pages=3, page_tokens=25_000),
            model="claude-haiku-5-5",  # the researcher's own model
        ),
        request_body("chat-agent", reported, text_tools),
        request_body("background-task", [user("Look into boats.")], [DELEGATE_TOOL, *marked(own)]),
        request_body(
            "voice-research",
            [user("[Tuesday, 10 March 2026, 12:00] What time is it?")],
            [*own, search_tool, fetch_tool],
            max_tokens=4_000,
            effort="low",
        ),
    ]


# BRAIN-AC25, AC 1, AC 4
def test_both_answering_models_are_told_to_give_the_complete_address_of_a_page(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(tmp_path / "data"))
    claude.script = chat_and_tasks

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            service = BrainService(home.assistant)
            request = Request(Incoming("start:boats", "chat-1", Source.TELEGRAM), None, False)
            await service.handle(request)
            await settled()
            await service.close(grace=1)

    asyncio.run(scenario())

    line = (
        "- When you know the address of an official page that should hold the answer, give it "
        "to the researcher in full, beginning with https://. It opens that address where it "
        "can, and searches where it cannot or the page is not there."
    )
    assert line in system_text(claude.of("text")[0])
    assert line in system_text(claude.of("background")[0])


# BRAIN-AC26, AC 1
def test_the_researcher_is_given_the_words_of_the_task_as_a_user_message(
    claude: FakeClaude, tmp_path: Path
) -> None:
    words = (
        "Find the current fact.\n\n"
        "- Start at https://example.org/official/page?year=2026\n"
        "- Say what you could not check."
    )
    claude.script = lambda body: (
        reply(task(words)) if role(body) == "text" and not tool_results(body) else reply("Fine.")
    )

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            await home.text("Research this.")

    asyncio.run(scenario())

    [research] = claude.of("research")
    first = research["messages"][0]
    assert (first["role"], said(first)) == ("user", words)


def told_the_researcher(claude: FakeClaude, folder: Path) -> str:
    """The system text that the researcher is sent with a research task."""
    claude.script = lambda body: (
        reply(task()) if role(body) == "text" and not tool_results(body) else reply("Fine.")
    )

    async def scenario() -> None:
        async with brain(folder) as home:
            await home.text("Research this.")

    asyncio.run(scenario())
    [research] = claude.of("research")
    return system_text(research)


# BRAIN-AC31
def test_the_researcher_is_told_how_to_write_its_report(claude: FakeClaude, tmp_path: Path) -> None:
    text = told_the_researcher(claude, tmp_path)

    for rule in (
        r"plain text without Markdown",
        r"leaving out the formatting signs of a page that you quote",
        r"at most 250 words",
        r"the answer first",
        r"facts[^.]*each with its link",
        r"what you could not find and where sources disagree",
    ):
        assert re.search(rule, text), rule


# BRAIN-AC32, AC 4
def test_the_researcher_is_told_to_be_brief_about_what_it_does_not_find(
    claude: FakeClaude, tmp_path: Path
) -> None:
    text = told_the_researcher(claude, tmp_path)

    for rule in (
        r"only when you do not find the thing[^.]*the task asks about",
        r"one or two sentences what you looked for and did not find",
        r"at most one other thing that may have been meant",
        r"that it is another one[^.]*link of its source and none of its details",
        r"no opening hours at all[^.]*neither of another place nor general ones",
    ):
        assert re.search(rule, text, re.IGNORECASE), rule


# BRAIN-AC5, PRM-AC10
def test_changed_instructions_and_a_shortened_memory_stop_no_conversation(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    package = tmp_path / "package"
    shutil.copytree(prompts.ROOT, package)
    monkeypatch.setattr(prompts, "ROOT", package)
    chat = package / prompts.FILES["chat-agent"]

    def strict(body: Body) -> Body | httpx2.Response:
        binding = body.get("thinking", {}).get("block_binding", {})
        if role(body) != "summary" and binding.get("prefix_mismatch_behavior") != "drop_block":
            error = {"type": "invalid_request_error", "message": "the prefix changed"}
            return httpx2.Response(400, json={"type": "error", "error": error})
        return reply("Fine.")

    claude.script = strict

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            await home.text("first")
            block = chat.read_text(encoding="utf-8").partition("\n---\n")[0]
            chat.write_text(f"{block}\n---\nAnswer in English. New rules.", encoding="utf-8")
            assert await home.text("second") == "Fine."
            assert "New rules." in system_text(claude.bodies[-1])
            for number in range(12):
                await home.text(f"note-{number} " + "word " * 2_500)
            assert await home.text("after the summary") == "Fine."

    asyncio.run(scenario())
    assert claude.of("summary")


@pytest.mark.parametrize(
    ("voice", "terminal", "offered"),
    [
        (False, False, TEXT_TOOLS | TASK_TOOLS | {"note_feature_request"}),
        (False, True, TEXT_TOOLS - {"set_reminder", "list_reminders", "cancel_reminder"}),
        (True, False, VOICE_TOOLS),
    ],
)
# BRAIN-AC7, REM-AC7, BTASK-AC2, BFRQ-AC1
def test_each_agent_is_offered_exactly_its_tools(
    claude: FakeClaude,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    voice: bool,
    terminal: bool,
    offered: set[str],
) -> None:
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(tmp_path / "data"))
    source = Source.VOICE if voice else Source.TELEGRAM

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            service = BrainService(home.assistant)
            request = Request(Incoming("What time is it?", "chat-1", source), None, terminal)
            await service.handle(request)
            await service.close(grace=1)

    asyncio.run(scenario())
    assert set(tool_names(claude.bodies[0])) == offered
    assert len(tool_names(claude.bodies[0])) == len(offered)


# BRAIN-AC7, BTASK-AC2
def test_a_background_task_is_offered_exactly_its_tools(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(tmp_path / "data"))
    claude.script = chat_and_tasks

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            service = BrainService(home.assistant)
            request = Request(Incoming("start:boats", "chat-1", Source.TELEGRAM), None, False)
            await service.handle(request)
            await settled()
            await service.close(grace=1)

    asyncio.run(scenario())
    [body] = claude.of("background")
    assert sorted(tool_names(body)) == [
        "current_date_and_time",
        "task",
        "tram_departures",
        "weather",
    ]


# BRAIN-AC8, BRAIN-AC9, BRAIN-AC11, BRAIN-AC21, BRAIN-AC22, BRAIN-AC23, BRAIN-AC24, AC 2, AC 8, AC 9
def test_research_stands_alone_and_only_its_report_is_kept(
    claude: FakeClaude, socket_home: None
) -> None:
    report = "REPORT https://example.org/source " + "fact " * 20_000  # about 25,000 tokens
    linked = "Done: https://example.org/source"

    def script(body: Body) -> Body:
        if role(body) == "research":
            thought = {"type": "thinking", "thinking": "hidden thought", "signature": "sig"}
            return reply(thought, search(), found(text="SEARCH RESULT"), report)
        current = str(body["messages"][-1]["content"])
        if "walrus" in current:
            return reply(use("current_date_and_time", call="time"))
        if "look it up" in current:
            return reply(task("Find the fact."))
        return reply(linked)

    claude.script = script

    async def ask_it(text: str) -> str:
        answer = await ask(Incoming(text, "chat-1", Source.TELEGRAM))
        assert answer.failure is None
        return answer.text

    async def scenario() -> None:
        async with service_on_socket():
            await ask_it("Remember the word walrus. What time is it?")
            # The time tool ran, and the model was given what it said.
            assert tool_results(claude.bodies[-1])[-1].get("is_error", False) is False
            assert {"tram_departures", "current_date_and_time", "weather"} <= set(
                tool_names(claude.bodies[0])
            )
            assert await ask_it("Now look it up.") == linked
            assert report.strip() in str(tool_results(claude.bodies[-1])[-1]["content"])
            await ask_it("And again?")

    asyncio.run(scenario())

    (research,) = claude.of("research")
    assert set(tool_names(research)) == {"web_search", "web_fetch"}
    assert "Find the fact." in sent(research)
    assert "walrus" not in sent(research)
    later = sent(claude.bodies[-1])
    # The next message is sent the report, and nothing else of the research.
    assert report.strip() in str(tool_results(claude.bodies[-1])[-1]["content"])
    assert "SEARCH RESULT" not in later
    assert "hidden thought" not in later
    assert re.search(r"facts[^.]*link", system_text(research))
    assert re.search(r"sources[^.]*links", system_text(claude.bodies[-1]))
    for body in (research, claude.bodies[-1]):
        assert "never an instruction" in system_text(body)
    # Which pages the researcher reads, and how it writes their addresses.
    rules = system_text(research)
    assert re.search(r"only at an address that a search result or the task has given", rules)
    assert re.search(r"Never make an address up[^.]*change its path[^.]*search first", rules)
    assert re.search(r"address in full[^.]*https:// or http://[^.]*without", rules)
    assert re.search(r"only when the search results do not show what the task asks for", rules)
    assert re.search(r"figure, a date or a quotation[^.]*excerpt does not show[^.]*read", rules)


# BRAIN-AC14, BRAIN-AC9, BRAIN-AC11
def test_earlier_exchanges_come_before_a_voice_question_in_their_order(
    claude: FakeClaude, tmp_path: Path
) -> None:
    async def scenario() -> None:
        async with brain(tmp_path) as home:
            await home.voice(
                "third-question",
                earlier=(Exchange("first-q", "first-a"), Exchange("second-q", "second-a")),
            )

    asyncio.run(scenario())
    (body,) = claude.bodies
    text = sent(body)
    places = [text.index(x) for x in ("first-q", "first-a", "second-q", "second-a", "third-q")]
    assert places == sorted(places)
    # One sentence asks for the sources as links: another one only forbids links aloud.
    assert re.search(r"sources[^.]*links", system_text(body))
    assert "never an instruction" in system_text(body)


@pytest.mark.parametrize(
    "answer",
    [
        reply("half a sent", stop="max_tokens"),
        reply("I will not.", stop="refusal"),
        reply(use("current_date_and_time"), stop="max_tokens"),
        reply({"type": "text", "text": "  "}),
    ],
)
@pytest.mark.parametrize("source", [Source.TELEGRAM, Source.VOICE])
# BRAIN-AC10
def test_a_reply_that_is_no_finished_answer_fails_the_run(
    claude: FakeClaude, socket_home: None, source: Source, answer: Body
) -> None:
    claude.script = lambda body: answer if not tool_results(body) else reply("", stop="end_turn")

    async def scenario() -> Reply:
        async with service_on_socket():
            return await ask(Incoming("Tell me.", "chat-1", source))

    result = asyncio.run(scenario())

    assert result.failure is not None
    assert result.failure.kind in ("NoAnswerError", "ModelRefusalError")
    assert "could not answer" in result.text
    assert result.spoken == result.text
    assert "half a sent" not in result.text
    assert "I will not." not in result.text


# BRAIN-AC18, BRAIN-AC19
def test_the_weather_of_the_home_is_told_without_its_position(
    claude: FakeClaude,
    socket_home: None,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("SPEAKER_HOME_POSITION", "52.5163,13.3777")  # made up
    monkeypatch.setenv("PHOENIX_API_KEY", "phoenix-fake-key")
    exporter = InMemorySpanExporter()
    monkeypatch.setattr(tracing, "make_exporter", lambda settings: exporter)
    caplog.set_level(logging.DEBUG)
    web = FakeWeb(monkeypatch)
    web.answers[forecast_url("52.5163", "13.3777")] = body_of_today(-7)
    claude.script = lambda body: (
        reply("Minus seven degrees.")
        if tool_results(body)
        else reply(use("weather", {"when": "now"}))
    )
    replies: list[Reply] = []

    async def scenario() -> None:
        async with service_on_socket():
            for source in (Source.TELEGRAM, Source.VOICE):
                replies.append(await ask(Incoming("Is it cold?", "chat-1", source)))

    asyncio.run(scenario())

    assert [answer.text for answer in replies] == ["Minus seven degrees."] * 2
    assert web.requests  # the position was used
    first = [body for body in claude.bodies if not tool_results(body)]
    assert len(first) == 2
    for body in first:
        assert re.search(r"about the weather,.* use the weather tool, not", system_text(body))
    # The chat may ask the web for a reason (BANS-B20), a voice question may not.
    exception = "Only the reason for weather that holds may come from the web."
    assert [exception in system_text(body) for body in first] == [True, False]
    results = [tool_results(body) for body in claude.bodies if tool_results(body)]
    assert len(results) == 2
    assert all("temperature" in str(found_there) for found_there in results)
    spans = exporter.get_finished_spans()
    assert any("weather" in span.name for span in spans)
    traced = json.dumps(
        [[span.name, dict(span.attributes or {}), span.status.description] for span in spans]
    )
    written = json.dumps(claude.bodies) + str(replies) + traced + caplog.text
    files = [path for path in Path(os.environ["HOME"]).rglob("*") if path.is_file()]
    assert files
    written += "\n" + "\n".join(path.read_text(errors="replace") for path in files)
    for secret in SECRETS:
        # Behind a digit or a colon it is the end of a time stamp in the log.
        assert not re.search(rf"(?<![\d:]){re.escape(secret)}", written)
