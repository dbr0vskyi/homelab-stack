"""What a trace says of the prompts (TRACE-B14 to TRACE-B19).

The model is replaced at HTTP level and Phoenix by replacing
`tracing.make_exporter`, so a test reads every span that would be sent.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import shutil
import tempfile
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import httpx2
import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from homespeaker import agent, prompts, tracing
from homespeaker.brain.messages import Incoming, Request, Source
from homespeaker.brain.service import BrainService
from homespeaker.brain.tasks import TaskStore
from homespeaker.hand_over_tool import INSTRUCTION_LINE
from homespeaker.records import Carried, FailedModelCall, FailedTurn, ModelCall
from homespeaker.settings import Settings
from homespeaker.spoken_lines import SPOKEN_LINES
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
    task,
    tool_results,
)
from tests.fake_device import gateway
from tests.test_agent import API_KEY, asks, use, words
from tests.test_agent import FakeClaude as FakeTurnClaude
from tests.test_brain_limits import keeps_asking
from tests.test_brain_tasks import asked, chat_and_tasks, service, settled

PHOENIX_KEY = "phoenix-fake-key"


@pytest.fixture(autouse=True)
def home(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Fake keys, and a home folder whose path is short enough for a Unix socket."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(clean_env / "data"))
    with tempfile.TemporaryDirectory(prefix="hs-", dir="/tmp") as folder:
        monkeypatch.setenv("HOME", folder)
        yield


@pytest.fixture
def exported(monkeypatch: pytest.MonkeyPatch) -> InMemorySpanExporter:
    exporter = InMemorySpanExporter()
    monkeypatch.setattr(tracing, "make_exporter", lambda settings: exporter)
    return exporter


@pytest.fixture
def claude(monkeypatch: pytest.MonkeyPatch) -> FakeClaude:
    return FakeClaude(monkeypatch)


@pytest.fixture
def package(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """A copy of the package's prompt files, which a test may edit."""
    copy = tmp_path / "package"
    shutil.copytree(prompts.ROOT, copy, ignore=shutil.ignore_patterns("*.py", "__pycache__"))
    monkeypatch.setattr(prompts, "ROOT", copy)
    return copy


def edit(package: Path, name: str) -> None:
    path = package / prompts.FILES[name]
    path.write_text(path.read_text(encoding="utf-8") + "Edited.\n", encoding="utf-8")


def version(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def of_prompts(*names: str) -> tuple[str, str]:
    """What the entry of a call that carried these prompts holds."""
    return ",".join(names), ",".join(prompts.load(name).version for name in names)


def named_by(entry: dict[str, Any]) -> tuple[str | None, str | None]:
    return entry.get("prompt.id"), entry.get("llm.prompt_template.version")


def calls(exporter: InMemorySpanExporter) -> list[dict[str, Any]]:
    """The attributes of every model call's entry, in the order they started."""
    spans = sorted(exporter.get_finished_spans(), key=lambda span: span.start_time or 0)
    entries = [dict(span.attributes or {}) for span in spans]
    return [entry for entry in entries if entry["openinference.span.kind"] == "LLM"]


def own_prompts(exporter: InMemorySpanExporter) -> list[dict[str, str]]:
    """`metadata.prompts` of the own entry of every turn and run."""
    spans = sorted(exporter.get_finished_spans(), key=lambda span: span.start_time or 0)
    return [
        json.loads(str((span.attributes or {})["metadata"]))["prompts"]
        for span in spans
        if span.name == "turn"
    ]


def versions_of(*names: str) -> dict[str, str]:
    return {name: prompts.load(name).version for name in names}


def traced_turn(*replies: Any, lines: tuple[str, ...] = (), follow_up: bool = False) -> None:  # noqa: ANN401
    """Run a turn and trace it, as a calling program does."""
    settings = Settings()
    try:
        turn: Any = agent.run_turn(
            "q",
            settings=settings,
            client=FakeTurnClaude(*replies).client,
            tools=ToolRegistry([]),
            lines=lines,
            follow_up=follow_up,
        )
    except agent.ModelCallError as error:
        turn = error.turn
    tracing.send_trace("q", turn, settings)


def ask_brain(folder: Path, *requests: Request) -> None:
    """Have the brain's service answer, which traces each run and each task."""

    async def scenario() -> None:
        async with service(folder) as running:
            for request in requests:
                await running.handle(request)
                await settled()

    asyncio.run(scenario())


def starts_a_task(body: Body) -> Body:
    """A chat message starts a background task, and the task asks the researcher."""
    if role(body) == "background" and not tool_results(body):
        return reply(task())
    return chat_and_tasks(body)


def researches(body: Body) -> Body:
    if role(body) == "text" and not tool_results(body):
        return reply(task())
    return reply("Done.")


def closing_words(body: Body) -> str:
    content = body["messages"][-1]["content"]
    return content if isinstance(content, str) else str(content[-1]["text"])


# TRACE-AC13, TRACE-AC14, TRACE-AC15, TRACE-AC16, AC 4
def test_a_turns_calls_name_the_prompt_and_each_added_line_in_order(
    exported: InMemorySpanExporter, monkeypatch: pytest.MonkeyPatch
) -> None:
    voice = prompts.load("voice-agent").version
    traced_turn(words())
    traced_turn(
        asks(use("unknown", {})),
        httpx2.Response(500, json={}),  # the second call fails
        lines=(*SPOKEN_LINES, "A line of no name."),
        follow_up=True,
    )
    plain, *both = [named_by(entry) for entry in calls(exported)]

    assert plain == ("voice-agent", voice)
    follow_up = version(agent.FOLLOW_UP_INSTRUCTIONS)
    carried = (
        "voice-agent,speech-recognition,hand-over,follow-up",
        f"{voice},{','.join(version(line) for line in SPOKEN_LINES)},{follow_up}",
    )
    assert both == [carried, carried]  # the answered call and the failed one

    exported.clear()
    monkeypatch.setattr(agent, "FOLLOW_UP_INSTRUCTIONS", "Other words.\n")
    traced_turn(words(), follow_up=True)
    assert [named_by(entry) for entry in calls(exported)] == [
        ("voice-agent,follow-up", f"{voice},{version('Other words.' + chr(10))}")
    ]


# TRACE-AC15, AC 4
def test_every_line_of_a_spoken_question_has_a_name_of_its_own(
    exported: InMemorySpanExporter,
) -> None:
    traced_turn(words(), lines=SPOKEN_LINES)

    [(names, versions)] = [named_by(entry) for entry in calls(exported)]
    # A line added to `SPOKEN_LINES` without a name would be sent and not shown.
    assert names is not None
    assert versions is not None
    assert len(set(names.split(","))) == len(versions.split(",")) == 1 + len(SPOKEN_LINES)


# TRACE-AC13, TRACE-AC14, AC 4
def test_a_runs_calls_name_the_prompts_that_their_agent_carries(
    exported: InMemorySpanExporter, claude: FakeClaude, tmp_path: Path
) -> None:
    claude.script = starts_a_task

    ask_brain(tmp_path, asked("start:boats"), asked("spoken", voice=True))

    assert {named_by(entry) for entry in calls(exported)} == {
        of_prompts("chat-agent", "chat-tasks"),
        of_prompts("background-task"),
        of_prompts("researcher"),
        of_prompts("voice-research"),
    }

    exported.clear()
    claude.script = lambda body: httpx2.Response(
        400, json={"type": "error", "error": {"type": "invalid_request_error", "message": "no"}}
    )
    ask_brain(tmp_path, asked("fails", "chat-2"))
    assert [named_by(entry) for entry in calls(exported)] == [
        of_prompts("chat-agent", "chat-tasks")
    ]


# TRACE-AC15, TRACE-AC16, AC 4
def test_a_closing_request_names_the_closing_line_it_carries(
    exported: InMemorySpanExporter, claude: FakeClaude, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        if role(body) == "voice":
            return keeps_asking(body)
        if role(body) == "text":
            return reply("Done.") if tool_results(body) else reply(task())
        if closing(body):
            return reply("Report.")
        return reply(search(), found(), stop="pause_turn")

    claude.script = script

    ask_brain(tmp_path, asked("spoken", voice=True), asked("Research."))

    for who, name, line in (
        ("voice", "voice-research", "closing-answer"),
        ("research", "researcher", "closing-report"),
    ):
        [body] = [body for body in claude.of(who) if closing(body)]
        expected = (
            f"{name},{line}",
            f"{prompts.load(name).version},{version(closing_words(body))}",
        )
        assert [named_by(e) for e in calls(exported)].count(expected) == 1


# TRACE-B14: an entry names only what its request carried, and no closing line is
# appended behind a search that is still open. That a closing line is named at all
# is proved by the test above.
def test_a_closing_request_behind_an_open_search_names_no_closing_line(
    exported: InMemorySpanExporter, claude: FakeClaude, tmp_path: Path
) -> None:
    usage = {"input_tokens": 100, "output_tokens": 4_000}
    first = reply(search(), stop="pause_turn", usage=usage)
    claude.script = lambda body: (
        reply("Words.") if closing(body) or len(claude.bodies) > 1 else first
    )

    ask_brain(tmp_path, asked("Search.", voice=True))

    assert closing(claude.bodies[-1])
    assert named_by(calls(exported)[-1]) == of_prompts("voice-research")


# TRACE-AC17, AC 4
def test_a_summary_and_a_call_with_no_prompt_name_nothing(
    exported: InMemorySpanExporter, claude: FakeClaude, tmp_path: Path
) -> None:
    async def scenario() -> None:
        async with brain(tmp_path) as at_home:
            for number in range(6):
                await at_home.text(f"note-{number} " + "word " * 3_800)
            running = BrainService(at_home.assistant)
            await running.handle(Request(Incoming("Go on.", "chat-1", Source.TELEGRAM), None))
            await running.close()

    asyncio.run(scenario())

    summary, answered = [named_by(entry) for entry in calls(exported)]
    assert summary == (None, None)
    assert answered == of_prompts("chat-agent", "chat-tasks")

    exported.clear()
    failed = FailedModelCall("claude-haiku-5-5", "no prompt", 1, 2)
    tracing.send_trace("q", FailedTurn(failed, (), ()), Settings())
    assert [named_by(entry) for entry in calls(exported)] == [(None, None)]
    # TRACE-AC19, AC 5: nothing was carried.
    assert own_prompts(exported) == [{}]


# A kept call is journalled after a restart and never traced, so what it carried is
# left out of the store, which older code can then still read. Says nothing of a
# trace's entry.
def test_a_kept_call_of_a_task_is_stored_without_what_it_carried(tmp_path: Path) -> None:
    store = TaskStore(tmp_path / "tasks.sqlite")
    number = store.add("chat-1", "boats", "about boats", "find out")
    assert number is not None
    call = ModelCall(
        "claude-sonnet-5-6", 10, 5, 1, 2, carried=(Carried("researcher", "0123456789ab"),)
    )

    store.add_call(number, call)

    assert store.calls(number) == [replace(call, carried=())]


# TRACE-AC19, AC 5
def test_the_own_entry_lists_the_prompts_of_a_turn_and_no_added_line(
    exported: InMemorySpanExporter,
) -> None:
    traced_turn(words(), lines=(INSTRUCTION_LINE,), follow_up=True)

    assert own_prompts(exported) == [versions_of("voice-agent")]


# TRACE-AC19, AC 5
def test_the_own_entry_of_a_run_lists_what_its_requests_carried(
    exported: InMemorySpanExporter, claude: FakeClaude, tmp_path: Path
) -> None:
    claude.script = researches
    ask_brain(tmp_path, asked("Research."))
    claude.script = lambda body: reply("An answer.")
    ask_brain(tmp_path, asked("Hello.", "chat-2"))

    assert own_prompts(exported) == [
        versions_of("chat-agent", "chat-tasks", "researcher"),
        versions_of("chat-agent", "chat-tasks"),
    ]


# TRACE-AC20, AC 5
def test_a_handed_over_turn_holds_both_versions_of_an_edited_prompt(
    exported: InMemorySpanExporter, package: Path
) -> None:
    before = prompts.load("voice-agent").version
    claude = FakeTurnClaude(asks(use("ask_smart_agent", {})), words("I cannot."))
    # After the first request is built and before the second asking reads the file.
    claude.on_call = lambda: edit(package, "voice-agent") if len(claude.requests) == 1 else None

    async def scenario() -> None:
        async with gateway(claude) as rig:  # no brain, so the text agent is asked again
            await rig.ask()
            await rig.device.turns_ended(1)

    asyncio.run(scenario())

    after = prompts.load("voice-agent").version
    assert before != after
    assert own_prompts(exported) == [{"voice-agent": f"{before},{after}"}]


# TRACE-AC18, AC 6
def test_a_turns_trace_names_the_version_that_was_sent(
    exported: InMemorySpanExporter, package: Path
) -> None:
    sent = of_prompts("voice-agent")
    settings = Settings()
    turn = agent.run_turn(
        "q", settings=settings, client=FakeTurnClaude(words()).client, tools=ToolRegistry([])
    )
    edit(package, "voice-agent")

    tracing.send_trace("q", turn, settings)

    assert [named_by(entry) for entry in calls(exported)] == [sent]


# TRACE-AC18, AC 6
def test_a_runs_trace_names_the_version_that_was_sent(
    exported: InMemorySpanExporter, claude: FakeClaude, package: Path, tmp_path: Path
) -> None:
    sent = of_prompts("voice-research")

    def script(body: Body) -> Body:
        edit(package, "voice-research")  # while the request is under way
        return reply("An answer.")

    claude.script = script

    ask_brain(tmp_path, asked("spoken", voice=True))

    assert [named_by(entry) for entry in calls(exported)] == [sent]


# PRM-AC15, AC 6
@pytest.mark.parametrize(
    "block", ["name: [unclosed", "name: voice-agent"], ids=["not YAML", "field missing"]
)
def test_a_prompt_with_missing_facts_is_traced_under_its_name(
    exported: InMemorySpanExporter,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    block: str,
) -> None:
    path = tmp_path / "prompt.md"
    path.write_text(f"---\n{block}\n---\nSay it.\n", encoding="utf-8")
    monkeypatch.setitem(prompts.FILES, "voice-agent", str(path))

    traced_turn(words())

    assert [named_by(entry) for entry in calls(exported)] == [("voice-agent", version("Say it.\n"))]
    assert own_prompts(exported) == [{"voice-agent": version("Say it.\n")}]
