"""What the brain offers to an evaluation (docs/specs/brain-evaluation.spec.md)."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest
from langchain_anthropic import ChatAnthropic

from homespeaker.agent import default_tools
from homespeaker.brain.assistant import Assistant, make_model
from homespeaker.brain.client import Incoming, Source
from homespeaker.brain.messages import Request, voice_parts, with_limit_note
from homespeaker.brain.recorder import RunRecorder
from homespeaker.brain.service import BrainService
from homespeaker.brain.web_addresses import WebText
from homespeaker.fixed_trams import FIXED_NOW, fixed_departures
from homespeaker.fixed_weather import fixed_weather
from homespeaker.settings import Settings
from tests.fake_claude_brain import (
    Block,
    Body,
    FakeClaude,
    brain,
    found,
    reply,
    role,
    search,
    task,
    tool_results,
    use,
)
from tests.fake_feeds import FakeWeb

LIMIT = "A limit was reached, so this answer may be incomplete."
KEY = "sk-ant-fake"


@pytest.fixture
def claude(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> FakeClaude:
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
    return FakeClaude(monkeypatch)


def fixed(assistant: Assistant, research: Callable[[str], str] | None = None) -> Assistant:
    """The assistant as an evaluation builds it: a fixed clock and fixed data."""
    return replace(
        assistant,
        now=lambda: FIXED_NOW,
        departures=fixed_departures,
        weather=fixed_weather,
        research=research,
    )


async def run_task(assistant: Assistant, text: str) -> str:
    deadline = asyncio.get_running_loop().time() + 300
    recorder = RunRecorder(assistant.settings)
    return await assistant.run_task(text, recorder, deadline=deadline, web=WebText(task_text=text))


def words(block: Block) -> str:
    content = block["content"]
    return content if isinstance(content, str) else "".join(part["text"] for part in content)


# BEV-AC10, AC 3
def test_given_departures_and_weather_answer_the_tools(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    web = FakeWeb(monkeypatch)
    trams: dict[str, object] = {"stop": "Wawel", "line": "8"}
    now: dict[str, object] = {"when": "now"}
    claude.script = lambda body: (
        reply("Fine.")
        if tool_results(body)
        else reply(use("tram_departures", trams), use("weather", now, call="2"))
    )

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            home.assistant = fixed(home.assistant)
            await home.text("Trams and weather?")
            await run_task(home.assistant, "Trams and weather.")
            await home.voice("Trams and weather?")

    asyncio.run(scenario())

    registry = default_tools(
        Settings(), now=lambda: FIXED_NOW, departures=fixed_departures, weather=fixed_weather
    )
    expected = [registry.run("tram_departures", trams)[0], registry.run("weather", now)[0]]
    results = [
        [words(block) for block in tool_results(body)]
        for body in claude.bodies
        if tool_results(body)
    ]
    assert results == [expected] * 3
    assert web.requests == []
    # A text message carries the fixed moment's time.
    marked = "[Tuesday, 10 March 2026, 12:00] Trams and weather?"
    assert marked in json.dumps(claude.bodies[0]["messages"])


# BEV-AC6, AC 7
def test_a_stand_in_researcher_takes_the_place_of_the_researcher(
    claude: FakeClaude, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        if role(body) == "research":
            return reply("REPORT")
        if not tool_results(body):
            return reply(task("First thing.", call="1"), task("Second thing.", call="2"))
        return reply("Fine.")

    claude.script = script
    asked: list[str] = []

    def stand_in(words: str) -> str:
        asked.append(words)
        return "REPORT"

    async def scenario(folder: Path, research: Callable[[str], str] | None) -> list[Body]:
        folder.mkdir()
        claude.bodies.clear()
        async with brain(folder) as home:
            home.assistant = fixed(home.assistant, research)
            await home.text("Research two things.")
            await run_task(home.assistant, "Research two things.")
        return list(claude.bodies)

    real = asyncio.run(scenario(tmp_path / "real", None))
    stood_in = asyncio.run(scenario(tmp_path / "stand-in", stand_in))

    assert sorted(asked) == sorted(["First thing.", "Second thing."] * 2)
    assert [role(body) for body in stood_in] == ["text", "text", "background", "background"]
    for body in stood_in:
        assert not [tool for tool in body["tools"] if "type" in tool]
    for body in (stood_in[1], stood_in[3]):
        assert [words(block) for block in tool_results(body)] == ["REPORT", "REPORT"]
    assert stood_in == [body for body in real if role(body) != "research"]


# BEV-AC5, AC 1
def test_the_researcher_alone_is_asked_as_in_a_text_message(
    claude: FakeClaude, tmp_path: Path
) -> None:
    asked = "Today is Tuesday. Read https://example.org/official and say what it says."
    claude.script = lambda body: (
        reply("A report.")
        if role(body) == "research"
        else reply("Fine.")
        if tool_results(body)
        else reply(task(asked))
    )
    answers: list[str] = []
    in_message: list[Body] = []

    async def alone(assistant: Assistant) -> str:
        deadline = asyncio.get_running_loop().time() + 300
        return await assistant.run_research(
            asked, RunRecorder(assistant.settings), deadline=deadline
        )

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            await home.text("Research this.")
            in_message.extend(claude.of("research"))
            claude.bodies.clear()
            answers.append(await alone(home.assistant))
            assert [role(body) for body in claude.bodies] == ["research"]
            body = claude.bodies[0]
            [same] = in_message
            for name in ("system", "tools", "model", "max_tokens", "thinking", "output_config"):
                assert body[name] == same[name], name
            assert asked in json.dumps(body["messages"])
            [fetch] = [tool for tool in body["tools"] if tool["name"] == "web_fetch"]
            assert "url_sources" not in fetch

            claude.bodies.clear()
            claude.script = lambda body: reply(search(), found(), stop="pause_turn")
            await alone(home.assistant)
            assert len(claude.bodies) == 6

    asyncio.run(scenario())
    assert answers == ["A report."]


# BEV-AC5, AC 1
def test_the_model_is_built_of_the_class_it_is_given(claude: FakeClaude) -> None:
    class Offline(ChatAnthropic):
        pass

    assert type(make_model(Settings(), Offline)) is Offline


# BEV-AC7, AC 4
def test_each_call_gives_its_arguments_under_the_names_the_model_gave(
    claude: FakeClaude, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        if tool_results(body):
            return reply("Done.")
        if role(body) == "voice":
            return reply(
                search(),
                found(),
                use("tram_departures", {"stop": "Wawel", "line": KEY}),
                use("ls", {"paths": [KEY]}, call="2"),
            )
        return reply(task(f"Look up {KEY}."))

    claude.script = script
    recorders: list[RunRecorder] = []

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            home.assistant = fixed(home.assistant, lambda words: "A report.")
            await home.voice("Which trams?")
            recorders.append(home.recorder)
            await home.text("Research this.")
            recorders.append(home.recorder)

    asyncio.run(scenario())

    named = {
        call.name: recorder.named_arguments(call)
        for recorder in recorders
        for call in recorder.tool_calls
    }
    assert set(named) == {"web_search", "tram_departures", "ls", "task"}
    assert named["web_search"] == {"query": "a query"}
    assert named["tram_departures"]["stop"] == "Wawel"
    assert set(named["tram_departures"]) == {"stop", "line"}
    assert set(named["ls"]) == {"paths"}
    assert set(named["task"]) == {"description", "subagent_type"}
    assert KEY not in json.dumps(named)
    [searched] = [call for call in recorders[0].tool_calls if call.name == "web_search"]
    assert searched.arguments == {"input": "{'query': 'a query'}"}


# BEV-AC8, AC 8
@pytest.mark.parametrize(
    ("answer", "at_limit", "spoken", "text"),
    [
        ("Short.\n\nThe full one.\n\nMore.", False, "Short.", "The full one.\n\nMore."),
        ("Only this", False, "Only this", "Only this"),
        ("Short\n\nThe full one.", True, f"Short. {LIMIT}", f"The full one.\n\n{LIMIT}"),
    ],
)
def test_a_reply_is_split_as_the_service_splits_it(
    claude: FakeClaude, tmp_path: Path, answer: str, at_limit: bool, spoken: str, text: str
) -> None:
    claude.script = lambda body: reply(answer)
    # With less time than a closing request is given, the answer is one at a limit.
    seconds = 20.0 if at_limit else 100.0

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            service = BrainService(home.assistant, voice_seconds=seconds, text_seconds=seconds * 3)
            replies = []
            for source in (Source.VOICE, Source.TELEGRAM):
                request = Request(Incoming("Tell me.", "chat-1", source), None, False)
                replies.append(await service.handle(request))
            await service.close(grace=1)
        voice, written = replies
        assert (voice.spoken, voice.text) == (spoken, text)
        assert written.text == with_limit_note(answer, at_limit)

    asyncio.run(scenario())

    assert voice_parts(answer, at_limit) == (spoken, text)
    assert with_limit_note(answer, at_limit) == (f"{answer}\n\n{LIMIT}" if at_limit else answer)


# EREP-AC18, AC 13
def test_the_recorder_says_whether_a_model_request_still_waits(
    claude: FakeClaude, tmp_path: Path
) -> None:
    async def scenario() -> None:
        async with brain(tmp_path) as home:
            home.assistant = fixed(home.assistant)
            await home.text("Hello.")
            answered = home.recorder
            assert not answered.request_waiting

            claude.linger = 3600.0
            claude.bodies.clear()
            run = asyncio.create_task(home.text("Hello again."))
            async with asyncio.timeout(10):
                while not claude.bodies:
                    await asyncio.sleep(0.01)
            assert home.recorder.request_waiting
            run.cancel()
            await asyncio.gather(run, return_exceptions=True)
            assert home.recorder.request_waiting

    asyncio.run(scenario())
