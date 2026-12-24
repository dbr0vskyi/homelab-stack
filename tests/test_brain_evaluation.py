"""What the brain offers to an evaluation (docs/specs/brain-evaluation.spec.md)."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import shutil
import socket
import subprocess
import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import httpx2
import pytest
import yaml
from langchain_anthropic import ChatAnthropic

from homespeaker import prompts, tracing
from homespeaker.agent import default_tools
from homespeaker.brain import assistant as assistant_module
from homespeaker.brain import limits
from homespeaker.brain.assistant import Assistant, make_model
from homespeaker.brain.client import Incoming, Source, socket_path
from homespeaker.brain.messages import Request, voice_parts, with_limit_note
from homespeaker.brain.recorder import RunRecorder
from homespeaker.brain.service import BrainService
from homespeaker.brain.web_addresses import WebText
from homespeaker.cli import main
from homespeaker.costs import calls_cost
from homespeaker.evaluation.fingerprints import tools_fingerprint
from homespeaker.fixed_trams import FIXED_NOW, fixed_departures
from homespeaker.fixed_weather import fixed_weather
from homespeaker.journal import Usage
from homespeaker.settings import Settings
from tests.fake_claude_brain import (
    Block,
    Body,
    FakeClaude,
    brain,
    closing,
    found,
    moving_clock,
    reply,
    role,
    search,
    system_text,
    task,
    tool_names,
    tool_results,
    use,
)
from tests.fake_feeds import FakeWeb

LIMIT = "A limit was reached, so this answer may be incomplete."
KEY = "sk-ant-fake"
README = Path(__file__).parent.parent / "README.md"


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


# BEV-B14
# What the evaluation hands to the assistant in place of the tram and weather sources.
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


# BEV-B8
# A stand-in changes who answers a research task and nothing that the models are sent.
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


# BEV-B7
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


# BEV-B21
# Measuring a suite builds its model this way, with a class that sends nothing.
def test_the_model_is_built_of_the_class_it_is_given(claude: FakeClaude) -> None:
    class Offline(ChatAnthropic):
        pass

    assert type(make_model(Settings(), Offline)) is Offline


# BEV-B12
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


# BEV-B11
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


# EREP-B19
# An evaluation reads this to tell a time-out of the model from one of anything else.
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


# `homespeaker eval` on suites of the brain: what follows runs the command itself.

BRAIN_PROMPTS = {
    "chat": ["chat-agent", "chat-tasks"],
    "background": ["background-task"],
    "researcher": ["researcher"],
    "voice-research": ["voice-research"],
}
FIXED_TIME = "[Tuesday, 10 March 2026, 12:00]"


def write_suite(name: str, measures: Sequence[str], *cases: Mapping[str, object]) -> None:
    """A made-up suite in `evals/` of the working directory, which the test's own folder is."""
    Path("evals").mkdir(exist_ok=True)
    content = {"suite": name, "prompts": list(measures), "cases": list(cases)}
    Path(f"evals/{name}.yaml").write_text(yaml.safe_dump(content), encoding="utf-8")


def case(case_id: str, question: str, *expect: object, **fields: object) -> dict[str, object]:
    return {
        "id": case_id,
        "question": question,
        "runs": 1,
        "expect": list(expect) or [{"not_contains": "no such words"}],
        **fields,
    }


def evaluate(name: str, *options: str) -> tuple[int, dict[str, Any]]:
    """Run `homespeaker eval` and return its exit code and JSON report."""
    code = main(["eval", name, *options])
    path = Path(f"evals/reports/suites/{name}.json")
    report: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return code, report


def one_run(report: Mapping[str, Any], case_id: str) -> dict[str, Any]:
    [found_case] = [made for made in report["cases"] if made["id"] == case_id]
    run: dict[str, Any] = found_case["runs"][0]
    return run


def said(body: Body) -> str:
    return json.dumps(body["messages"], ensure_ascii=False)


# BEV-AC1
def test_eval_runs_each_suite_on_its_own_part_of_the_brain(claude: FakeClaude) -> None:
    for name, measures in BRAIN_PROMPTS.items():
        write_suite(name, measures, case("one", "What is new?"))

    roles = {}
    for name in BRAIN_PROMPTS:
        claude.bodies.clear()
        assert evaluate(name)[0] == 0
        roles[name] = [role(body) for body in claude.bodies]
        if name == "chat":
            assert "start_background_task" in tool_names(claude.bodies[0])

    assert roles == {
        "chat": ["text"],
        "background": ["background"],
        "researcher": ["research"],
        "voice-research": ["voice"],
    }


@pytest.mark.parametrize(
    "measures",
    [["chat-agent"], ["researcher", "voice-agent"], ["background-task", "researcher"]],
)
# BEV-AC2
def test_another_set_of_the_brains_prompts_is_refused(
    claude: FakeClaude, capsys: pytest.CaptureFixture[str], measures: list[str]
) -> None:
    write_suite("mixed", measures, case("one", "What is new?"))

    for command in (["eval", "mixed"], ["eval-check"]):
        assert main(command) == 2
        assert "mixed" in capsys.readouterr().err
    assert claude.bodies == []


def declared(body: Body) -> list[dict[str, Any]]:
    """What a request tells the model of its tools."""
    return [sent_definition(tool) for tool in body["tools"]]


async def service_requests(claude: FakeClaude, folder: Path) -> dict[str, Body]:
    """The first request of each kind of run, as the service makes it."""
    claude.script = lambda body: (
        reply(task("Look it up."))
        if role(body) == "text" and not tool_results(body)
        else reply("Fine.")
    )
    claude.bodies.clear()
    async with brain(folder) as home:
        service = BrainService(home.assistant, voice_seconds=100, text_seconds=300)
        for source in (Source.TELEGRAM, Source.VOICE):
            await service.handle(Request(Incoming("Hello.", "chat-1", source), None, False))
        await run_task(home.assistant, "Hello.")  # what the service calls for a task
        await service.close(grace=1)
    kinds = {"chat": "text", "background": "background", "researcher": "research"}
    kinds["voice-research"] = "voice"
    return {name: claude.of(kind)[0] for name, kind in kinds.items()}


# BEV-B3, BEV-AC4, BEV-B6
def test_requests_hold_the_set_models_the_prompts_and_what_comes_before(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SPEAKER_BRAIN_MODEL", "claude-haiku-5-5")
    monkeypatch.setenv("SPEAKER_RESEARCHER_MODEL", "claude-sonnet-5-6")
    earlier = [{"question": "Name a bike.", "answer": "A made-up one."}]
    for name, measures in BRAIN_PROMPTS.items():
        write_suite(name, measures, case("one", "And another?", earlier=earlier))

    bodies = {}
    for name in BRAIN_PROMPTS:
        claude.bodies.clear()
        assert evaluate(name)[0] == 0
        [bodies[name]] = claude.bodies

    for name, measures in BRAIN_PROMPTS.items():
        model = "claude-sonnet-5-6" if name == "researcher" else "claude-haiku-5-5"
        assert bodies[name]["model"] == model
        for prompt in measures:
            assert prompts.load(prompt).text.strip() in system_text(bodies[name]), prompt
    in_service = asyncio.run(service_requests(claude, tmp_path))
    for name, body in bodies.items():
        assert declared(body) == declared(in_service[name]), name
    chat = said(bodies["chat"])
    assert chat.index(f"{FIXED_TIME} Name a bike.") < chat.index("A made-up one.")
    assert chat.index("A made-up one.") < chat.index(f"{FIXED_TIME} And another?")
    voice = said(bodies["voice-research"])
    assert voice.index("Name a bike.") < voice.index("And another?")
    assert f"{FIXED_TIME} Name a bike." not in voice
    assert "Name a bike." not in said(bodies["background"])
    assert "Name a bike." not in said(bodies["researcher"])
    assert "Tuesday, 10 March 2026" in said(bodies["researcher"])
    assert "And another?" in said(bodies["researcher"])


@pytest.mark.parametrize(
    ("name", "requests"),
    [("chat", 12), ("background", 12), ("researcher", 6), ("voice-research", 5)],
)
# BEV-AC3, BEV-AC5, AC 1
def test_each_part_runs_as_in_service_up_to_its_limits(
    claude: FakeClaude, tmp_path: Path, name: str, requests: int
) -> None:
    write_suite(name, BRAIN_PROMPTS[name], case("one", "What is new?"))
    # A model that never ends: it asks for a tool again, or its turn pauses.
    claude.script = lambda body: (
        reply(use("weather", {"when": "now"}))
        if name in ("chat", "background")
        else reply(search(), found(), stop="pause_turn")
    )

    code, report = evaluate(name)

    assert report["suite"] == name
    assert len(claude.bodies) == requests
    assert closing(claude.bodies[-1])
    run = one_run(report, "one")
    assert len(run["calls"]) == requests
    if name == "researcher":  # a task at its limit reports that it has no report
        assert (code, run["answer"]) == (0, limits.NO_REPORT)
    else:
        assert code == 1
        assert run["error"].startswith("LimitReached")
        assert run["model_unasked"] is False

    # Up to there, each request is that of the part that the suite's prompts name.
    made = list(claude.bodies)
    kinds = {"chat": "text", "researcher": "research", "voice-research": "voice"}
    kind = kinds.get(name, name)
    assert [role(body) for body in made] == [kind] * requests
    model = "claude-haiku-5-5" if name == "researcher" else "claude-sonnet-5-6"
    assert {body["model"] for body in made} == {model}
    for prompt in BRAIN_PROMPTS[name]:
        assert prompts.load(prompt).text.strip() in system_text(made[0]), prompt
    if name == "researcher":
        assert "Tuesday, 10 March 2026" in said(made[0])
        assert "What is new?" in said(made[0])
    in_service = asyncio.run(service_requests(claude, tmp_path))
    assert declared(made[0]) == declared(in_service[name])


def sent_definition(tool: Mapping[str, Any]) -> dict[str, Any]:
    """What the model is told of a tool: of one the API runs, its whole declaration."""
    if "input_schema" in tool:
        return {key: tool[key] for key in ("name", "description", "input_schema")}
    return {key: value for key, value in tool.items() if key != "cache_control"}


def instructions_of(body: Body) -> str:
    system = body["system"]
    return system if isinstance(system, str) else "".join(block["text"] for block in system)


# BEV-AC14
def test_the_report_fingerprints_what_each_part_is_sent(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for relative in prompts.FILES.values():
        (tmp_path / "prompts" / relative).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(prompts.ROOT / relative, tmp_path / "prompts" / relative)
    monkeypatch.setattr(prompts, "ROOT", tmp_path / "prompts")
    for name, measures in BRAIN_PROMPTS.items():
        write_suite(name, measures, case("one", "What is new?"))

    for name, measures in BRAIN_PROMPTS.items():
        claude.bodies.clear()
        report = evaluate(name)[1]
        [body] = claude.bodies
        setting = "SPEAKER_RESEARCHER_MODEL" if name == "researcher" else "SPEAKER_BRAIN_MODEL"
        assert report["models"] == {setting: body["model"]}
        assert report["model"] == body["model"]
        assert report["prompts"] == {each: prompts.load(each).fingerprint for each in measures}
        sent = hashlib.sha256(instructions_of(body).encode()).hexdigest()
        assert report["instructions_fingerprint"] == sent, name
        tools = [sent_definition(tool) for tool in body["tools"]]
        assert report["tools_fingerprint"] == tools_fingerprint(tools), name

    # An edit to a prompt or to a tool's description changes the values.
    def both() -> tuple[dict[str, Any], dict[str, Any]]:
        return evaluate("chat")[1], evaluate("researcher")[1]

    def edit(name: str) -> None:
        with (tmp_path / "prompts" / prompts.FILES[name]).open("a", encoding="utf-8") as file:
            file.write("\nOne more made-up line.\n")

    chat, researcher = both()
    edit("researcher")
    chat_after, researcher_after = both()
    assert chat_after["prompts"] == chat["prompts"]
    assert researcher_after["prompts"] != researcher["prompts"]

    edit("chat-tasks")
    assert both()[0]["instructions_fingerprint"] != chat["instructions_fingerprint"]

    monkeypatch.setattr(assistant_module, "RESEARCHER_DESCRIPTION", "Another made-up one.")
    assert both()[0]["tools_fingerprint"] != chat["tools_fingerprint"]


# BEV-AC6, AC 7
@pytest.mark.parametrize("name", ["chat", "background"])
def test_the_stand_in_gives_the_cases_report_and_the_web_is_not_asked(
    claude: FakeClaude, name: str
) -> None:
    asked = {"researcher_asked": True}
    write_suite(
        name,
        BRAIN_PROMPTS[name],
        case("told", "Look up the made-up museum.", asked, report="## Hours\nIt opens at **ten**."),
        case("untold", "Look up the made-up garden.", asked),
        case("alone", "What is two and two?", asked),
        case("unasked", "What is two and two?", {"researcher_asked": False}),
    )

    def script(body: Body) -> Body:
        if tool_results(body) or "two and two" in said(body):
            return reply("Fine.")
        return reply(task("First.", call="1"), task("Second.", call="2"))

    claude.script = script

    report = evaluate(name)[1]

    results = [
        [words(block) for block in tool_results(body)]
        for body in claude.bodies
        if tool_results(body)
    ]
    assert results[0] == ["Hours\nIt opens at ten."] * 2
    assert len(results[1]) == 2
    assert all("nothing" in each for each in results[1])
    assert {role(body) for body in claude.bodies} == {"text" if name == "chat" else name}
    assert not [tool for body in claude.bodies for tool in body["tools"] if "type" in tool]
    passed = {made["id"]: made["passed"] for made in report["cases"]}
    assert passed == {"told": True, "untold": True, "alone": False, "unasked": True}


# BEV-AC7, BEV-AC12, AC 4, AC 6
def test_a_run_gives_what_it_stored_and_leaves_nothing_behind(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    temporary = tmp_path / "temporary"
    temporary.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(temporary))
    stored = case(
        "stored",
        "Bread in twenty minutes, research museums, drop the bike research.",
        {"reminder": {"text": "bread", "at": "2026-03-10 12:20"}},
        {"reminder": {"text": "plants", "at": "2026-03-11 08:00"}},
        {"reminder": {"text": "bread", "from": "2026-03-10 12:00", "to": "2026-03-10 13:00"}},
        {"reminder_count": 2},
        {"task_started": "museum"},
        {"started_task_count": 1},
        {"task_cancelled": "bike"},
        {"task_left": "flight"},
        {"tool_call": "set_reminder", "args": {"text": "bread", "in_minutes": 20}},
        reminders=[{"text": "water the plants", "due": "2026-03-11 08:00"}],
        tasks=[{"name": "bike research"}, {"name": "flight prices"}],
        runs=2,
    )
    failing = case("failing", "Break down.")
    write_suite("chat", BRAIN_PROMPTS["chat"], stored, failing)

    def script(body: Body) -> Body | httpx2.Response:
        if "Break down." in said(body):
            return httpx2.Response(401, json={"type": "error", "error": {"type": "x"}})
        if tool_results(body):
            return reply("Done.")
        museum: dict[str, object] = {
            "name": "museum research",
            "request": "Museums.",
            "task": "Compare them.",
        }
        return reply(
            use("set_reminder", {"text": "bread", "in_minutes": 20}, call="1"),
            use("start_background_task", museum, call="2"),
            use("cancel_background_task", {"task_id": 1}, call="3"),
        )

    claude.script = script

    report = evaluate("chat")[1]

    [first, second] = report["cases"][0]["runs"]
    assert (first["failures"], second["failures"]) == ([], [])
    opening = [
        body["messages"]
        for body in claude.bodies
        if "Bread in twenty" in said(body) and not tool_results(body)
    ]
    assert [len(messages) for messages in opening] == [1, 1]  # its own question alone
    calls = {call["name"]: call for call in first["tool_calls"]}
    assert calls["set_reminder"]["arguments"] == {"text": "bread", "in_minutes": 20}
    assert "Reminder" in calls["set_reminder"]["result"]
    assert calls["cancel_background_task"]["arguments"] == {"task_id": 1}
    assert {role(body) for body in claude.bodies} == {"text"}  # no task was worked on
    assert one_run(report, "failing")["error"]
    assert list(temporary.iterdir()) == []


def files_below(folder: Path) -> dict[str, bytes]:
    return {str(path): path.read_bytes() for path in folder.rglob("*") if path.is_file()}


# BEV-AC10, BEV-AC13, AC 3
def test_an_evaluation_reaches_nothing_of_the_home(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    web = FakeWeb(monkeypatch)
    data = tmp_path / "data"
    (data / "journal").mkdir(parents=True)
    (data / "journal" / "kept").write_text("an entry", encoding="utf-8")
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(data))
    monkeypatch.setenv("PHOENIX_API_KEY", "phoenix-fake")
    monkeypatch.setenv("LANGSMITH_API_KEY", "lsv2-fake")
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    traces: list[object] = []
    monkeypatch.setattr(tracing, "send_trace", lambda *args, **kwargs: traces.append(args))
    monkeypatch.setattr(tracing, "send_run_trace", lambda *args, **kwargs: traces.append(args))
    before = files_below(data)
    trams: dict[str, object] = {"stop": "Wawel", "line": "8"}
    now: dict[str, object] = {"when": "now"}
    for name, measures in BRAIN_PROMPTS.items():
        question = "Trams, weather, bread." if name == "chat" else "What is new?"
        write_suite(name, measures, case("one", question))
    claude.script = lambda body: (
        reply("Fine.")
        if tool_results(body) or "Trams, weather, bread." not in said(body)
        else reply(
            use("tram_departures", trams),
            use("weather", now, call="2"),
            use("set_reminder", {"text": "bread", "in_minutes": 5}, call="3"),
        )
    )

    # A service is up: it listens on its socket under the home folder, whose path
    # has to be short for that.
    with tempfile.TemporaryDirectory(prefix="hs-", dir="/tmp") as home:
        monkeypatch.setenv("HOME", home)
        socket_path().parent.mkdir(parents=True)
        with socket.socket(socket.AF_UNIX) as service:
            service.bind(str(socket_path()))
            service.listen()
            service.setblocking(False)

            for name in BRAIN_PROMPTS:  # the chat suite first
                assert evaluate(name)[0] == 0

            with pytest.raises(BlockingIOError):  # nothing connected to it
                service.accept()
        kept = [path for path in Path(home).rglob("*") if not path.is_dir()]
        assert kept == [socket_path()]

    registry = default_tools(
        Settings(), now=lambda: FIXED_NOW, departures=fixed_departures, weather=fixed_weather
    )
    expected = [registry.run("tram_departures", trams)[0], registry.run("weather", now)[0]]
    assert [words(block) for block in tool_results(claude.bodies[1])][:2] == expected
    assert f"{FIXED_TIME} Trams, weather, bread." in said(claude.bodies[0])
    assert web.requests == []
    assert files_below(data) == before
    assert traces == []
    assert os.environ["LANGSMITH_TRACING"] == "false"


# BEV-AC23, AC 8
def test_a_chat_run_offers_the_tool_that_notes_a_feature_request(claude: FakeClaude) -> None:
    write_suite("chat", BRAIN_PROMPTS["chat"], case("one", "What is new?"))

    assert evaluate("chat")[0] == 0

    assert "note_feature_request" in tool_names(claude.bodies[0])


# BEV-AC22, BEV-AC23, AC 8
def test_a_noted_request_of_a_run_stays_with_the_run(
    claude: FakeClaude,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    web = FakeWeb(monkeypatch)
    data = tmp_path / "data"
    data.mkdir()
    (data / "kept").write_text("an entry", encoding="utf-8")
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(data))
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("PHOENIX_API_KEY", "phoenix-fake")
    traces: list[object] = []
    monkeypatch.setattr(tracing, "send_trace", lambda *args, **kwargs: traces.append(args))
    monkeypatch.setattr(tracing, "send_run_trace", lambda *args, **kwargs: traces.append(args))
    caplog.set_level(logging.DEBUG)
    wish: dict[str, object] = {
        "title": "Zanzibar",
        "what_it_should_do": "Play the quokka song.",
        "ability": "music",
    }
    write_suite("chat", BRAIN_PROMPTS["chat"], case("one", "Yes, note it."))
    claude.script = lambda body: (
        reply("Done.") if tool_results(body) else reply(use("note_feature_request", wish))
    )
    before = files_below(data)

    code, report = evaluate("chat")

    assert code == 0
    [call] = one_run(report, "one")["tool_calls"]
    assert (call["name"], call["arguments"]) == ("note_feature_request", {})
    assert call["result"] == "The feature request is noted."
    assert files_below(data) == before
    assert traces == []
    assert web.requests == []
    assert any(record.levelno == logging.DEBUG for record in caplog.records)
    for word in ("Zanzibar", "quokka"):
        assert word not in caplog.text
        assert word not in json.dumps(report)


# BEV-AC8
def test_each_parts_answer_is_what_the_brain_would_send(claude: FakeClaude) -> None:
    for name, measures in BRAIN_PROMPTS.items():
        write_suite(name, measures, case("one", "What is new?"))
    claude.script = lambda body: reply("Short words.\n\nThe full answer.")

    runs = {name: one_run(evaluate(name)[1], "one") for name in BRAIN_PROMPTS}

    voice = runs.pop("voice-research")
    assert (voice["spoken"], voice["answer"]) == ("Short words.", "The full answer.")
    for name, run in runs.items():
        assert run["answer"] == "Short words.\n\nThe full answer.", name
        assert run["spoken"] is None

    # An answer given at a limit says so. The model asks for a tool until it may
    # call none, and then it answers.
    claude.script = lambda body: (
        reply("Short words.\n\nThe full answer.")
        if closing(body)
        else reply(use("weather", {"when": "now"}))
    )
    voice = one_run(evaluate("voice-research")[1], "one")
    assert voice["spoken"] == f"Short words. {LIMIT}"
    assert voice["answer"] == f"The full answer.\n\n{LIMIT}"
    for name in ("chat", "background"):
        run = one_run(evaluate(name)[1], "one")
        assert run["spoken"] is None
        assert run["answer"] == f"Short words.\n\nThe full answer.\n\n{LIMIT}", name


# BEV-AC15, AC 8
def test_a_spoken_part_is_checked_for_length_links_and_symbols(claude: FakeClaude) -> None:
    spoken = {
        "plain": " ".join(["word"] * 25),
        "time": "The film starts at 9:00.",
        "long": " ".join(["word"] * 26),
        "domain": "For more, see example.org.",
        "address": "Go to www.example now.",
        "percent": "It is 50% likely.",
        "degree": "It is 6° outside.",
    }
    # One case states the spoken part and the full answer separately.
    separately = (
        {"contains": "word", "part": "spoken"},
        {"not_contains": "word"},
        {"contains": "full answer"},
        {"not_contains": "full answer", "part": "spoken"},
    )
    cases = [
        case(name, f"Say {name}.", *(separately if name == "plain" else ())) for name in spoken
    ]
    write_suite("voice-research", BRAIN_PROMPTS["voice-research"], *cases)
    claude.script = lambda body: reply(
        next(text for name, text in spoken.items() if f"Say {name}." in said(body))
        + "\n\nThe full answer."
    )

    report = evaluate("voice-research")[1]

    failed = {
        made["id"]: {score["name"] for score in made["runs"][0]["scores"] if score["score"] == 0}
        for made in report["cases"]
    }
    assert failed == {
        "plain": set(),
        "time": set(),
        "long": {"spoken_length"},
        "domain": {"spoken_plain"},
        "address": {"spoken_plain"},
        "percent": {"spoken_plain"},
        "degree": {"spoken_plain"},
    }


# BEV-AC9, AC 10
def test_the_report_counts_each_models_tokens_cache_and_searches(claude: FakeClaude) -> None:
    write_suite("chat", BRAIN_PROMPTS["chat"], case("one", "What is new?"))
    write_suite("researcher", BRAIN_PROMPTS["researcher"], case("one", "What is new?"))
    usage = {
        "input_tokens": 1000,
        "output_tokens": 100,
        "cache_read_input_tokens": 3000,
        "cache_creation_input_tokens": 2000,
        "cache_creation": {"ephemeral_5m_input_tokens": 2000, "ephemeral_1h_input_tokens": 0},
        "server_tool_use": {"web_search_requests": 2, "web_fetch_requests": 0},
    }
    claude.script = lambda body: reply("A report.", usage=usage)

    report = evaluate("researcher")[1]

    [call] = one_run(report, "one")["calls"]
    assert call == {
        "input_tokens": 6000,
        "output_tokens": 100,
        "model": "claude-haiku-5-5",
        "cache_read_tokens": 3000,
        "cache_write_5m_tokens": 2000,
        "cache_write_1h_tokens": 0,
        "web_searches": 2,
    }
    # 1000 at 0.10, 100 at 0.50, 3000 at 0.01 and 2000 at 0.125 a million, two searches.
    assert report["cost_dollars"] == pytest.approx(0.00043 + 0.02)
    assert report["cost_dollars"] == pytest.approx(calls_cost([Usage(**call)]))
    [sonnet] = one_run(evaluate("chat")[1], "one")["calls"]
    assert sonnet["model"] == "claude-sonnet-5-6"

    # A run that fails keeps the call that was answered, with its cache and searches.
    claude.script = lambda body: (
        httpx2.Response(401, json={"type": "error", "error": {"type": "x"}})
        if tool_results(body)
        else reply(use("weather", {"when": "now"}), usage=usage)
    )
    failed = evaluate("chat")[1]
    assert one_run(failed, "one")["error"]
    assert one_run(failed, "one")["calls"] == [{**call, "model": "claude-sonnet-5-6"}]
    assert failed["input_tokens"] == 6000
    [kept] = one_run(failed, "one")["calls"]
    assert failed["cost_dollars"] == pytest.approx(calls_cost([Usage(**kept)]))
    # The README has a place for the cost of a full run of each suite of the repository.
    lines = README.read_text(encoding="utf-8").splitlines()
    cost = re.compile(r"not measured|\d+(\.\d+)? US dollars")
    for name in BRAIN_PROMPTS:
        assert any(line.startswith(f"| `{name}` |") and cost.search(line) for line in lines), name


@pytest.mark.parametrize(
    ("ending", "unasked", "tokens"),
    [
        ("refused key", True, 100),
        ("time-out", True, 100),
        ("refusal", False, 200),
        ("limit", False, 1200),
        ("answered after a failed request", False, 200),
    ],
)
# EREP-AC18, BEV-B13, AC 13
def test_a_run_is_marked_only_when_the_model_could_not_be_asked(
    claude: FakeClaude,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    ending: str,
    unasked: bool,
    tokens: int,
) -> None:
    write_suite("chat", BRAIN_PROMPTS["chat"], case("one", "What is new?"))
    overloaded: list[Body] = []

    def script(body: Body) -> Body | httpx2.Response:
        if not tool_results(body) or ending == "limit":
            return reply(use("weather", {"when": "now"}))
        if ending == "refused key":
            return httpx2.Response(401, json={"type": "error", "error": {"type": "x"}})
        if ending == "refusal":
            return reply("No.", stop="refusal")
        if not overloaded:  # the client asks again, after the millisecond that is named
            overloaded.append(body)
            error = {"type": "error", "error": {"type": "overloaded_error"}}
            return httpx2.Response(529, headers={"retry-after-ms": "1"}, json=error)
        return reply("Fine.")

    claude.script = script
    if ending == "time-out":
        answering = claude._hold

        async def hang(body: Body) -> None:
            if not tool_results(body):
                await answering(body)
                return
            # The clock passes the run's time only once this request is under way.
            moving_clock(monkeypatch)(limits.TEXT_SECONDS + 1)
            await asyncio.sleep(3600)

        monkeypatch.setattr(claude, "_hold", hang)

    run = one_run(evaluate("chat")[1], "one")

    assert bool(run["error"]) is (ending != "answered after a failed request")
    assert run["model_unasked"] is unasked
    assert ("could not be asked" in capsys.readouterr().out) is unasked
    assert run["input_tokens"] == tokens  # the answered calls, however the run ended
    if unasked:  # such a report gives no score
        assert main(["eval-accept", "chat"]) == 1
        assert "could not be asked. Evaluate again" in capsys.readouterr().err
        assert not Path("evals/scores").exists()


# BEV-AC11
@pytest.mark.parametrize("variable", ["SPEAKER_BRAIN_MODEL", "SPEAKER_RESEARCHER_MODEL"])
def test_an_unpriced_brain_model_is_refused_also_without_a_limit(
    claude: FakeClaude,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    variable: str,
) -> None:
    monkeypatch.setenv(variable, "claude-test-model")
    write_suite("chat", BRAIN_PROMPTS["chat"], case("one", "What is new?"))

    assert main(["eval", "chat", "--no-limit"]) == 2
    assert "claude-test-model" in capsys.readouterr().err
    assert claude.bodies == []


def git(*arguments: str) -> None:
    identity = ["-c", "user.name=Test", "-c", "user.email=test@example.com"]
    subprocess.run(["git", *identity, "-c", "commit.gpgsign=false", *arguments], check=True)


# SCORE-B9, SCORE-AC9
def test_the_merge_check_measures_the_brains_suites_with_no_key_and_writes_nothing(
    claude: FakeClaude,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    for variable in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        monkeypatch.delenv(variable, raising=False)
    git("init", "-q", "-b", "main")
    for name, measures in BRAIN_PROMPTS.items():
        write_suite(name, measures, case("one", "What is new?"))
    git("add", "evals")
    git("commit", "-q", "-m", "made up")
    for name in BRAIN_PROMPTS:
        assert evaluate(name)[0] == 0
        assert main(["eval-accept", name, "--base", "main"]) == 0
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    claude.bodies.clear()
    capsys.readouterr()

    assert main(["eval-check", "--base", "main"]) == 0

    said_of = capsys.readouterr().out
    for name in BRAIN_PROMPTS:
        assert f"suite {name}: passed" in said_of
    assert claude.bodies == []
    assert not (tmp_path / "home").exists()
