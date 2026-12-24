"""What a model is sent of each of the home's prompts (PRM-B5, PRM-B8).

Each of the eleven is asked for by the use that carries it, with the model
replaced at HTTP level, so a test reads the system text of the real request.
"""

from __future__ import annotations

import asyncio
import shutil
from pathlib import Path

import pytest

from homespeaker import agent, prompts
from homespeaker.brain.service import BrainService
from homespeaker.evaluation import judge
from homespeaker.reading import call as reading
from homespeaker.settings import Settings
from homespeaker.tools import ToolRegistry
from homespeaker.unanswered import check
from tests.fake_claude_brain import Body, FakeClaude, reply, role, system_text, task, tool_results
from tests.test_agent import API_KEY, words
from tests.test_agent import FakeClaude as FakeTurnClaude
from tests.test_brain_tasks import asked, chat_and_tasks, service, settled
from tests.test_conversation_reading import Said

HOME = (
    "voice-agent",
    "chat-agent",
    "chat-tasks",
    "background-task",
    "researcher",
    "voice-research",
    "answer-check",
    "conversation-reading",
    "judge-helpful",
    "judge-grounded",
    "judge-tone",
)


def bodies_of_files() -> dict[str, str]:
    """What follows the front matter in each prompt's file, read here and not by `load`."""
    texts = {}
    for name in HOME:
        content = (prompts.ROOT / prompts.FILES[name]).read_text(encoding="utf-8")
        texts[name] = content.partition("\n---\n")[2]
    return texts


def front_matter_lines() -> list[str]:
    """Every line of front matter that the prompts' files hold, such as `name: voice-agent`."""
    lines = []
    for file in prompts.FILES.values():
        block = (prompts.ROOT / file).read_text(encoding="utf-8").partition("\n---\n")[0]
        lines += block.splitlines()[1:]
    assert len(lines) >= 4 * len(HOME)
    return lines


def script(body: Body) -> Body:
    """A chat message starts a background task, and the task asks the researcher."""
    if role(body) == "background" and not tool_results(body):
        return reply(task())
    return chat_and_tasks(body)


async def system_texts(running: BrainService, claude: FakeClaude) -> dict[str, str]:
    """Have each prompt sent once and return the system text of its request."""
    claude.bodies.clear()
    await running.handle(asked("start:boats"))
    await settled()
    await running.handle(asked("spoken", voice=True))
    chat = system_text(claude.of("text")[0])

    turn = FakeTurnClaude(words())
    agent.run_turn("q", settings=Settings(), client=turn.client, tools=ToolRegistry([]))
    checking = FakeTurnClaude(words("{}"))
    check.call(checking.client, Settings(), "q", "a", [], None, spoken=False)
    finished = FakeTurnClaude(words("{}"))
    reading.call(finished.client, Settings(), [Said(), Said()])
    # The judge sends each request once; a reply of any words will do here.
    judging = FakeTurnClaude(*(words("{}") for _ in judge.QUALITIES))
    what = judge.ToJudge(question="q", answer="a", spoken=False)
    for quality, prompt in judge.load_prompts().items():
        judge.ask(judging.client, Settings().judge_model, quality, prompt, what)
    judged = zip(judge.QUALITIES, judging.requests, strict=True)

    return {
        **{f"judge-{quality}": request["system"] for quality, request in judged},
        "voice-agent": turn.requests[0]["system"],
        "chat-agent": chat,
        "chat-tasks": chat,
        "background-task": system_text(claude.of("background")[0]),
        "researcher": system_text(claude.of("research")[0]),
        "voice-research": system_text(claude.of("voice")[0]),
        "answer-check": checking.requests[0]["system"],
        "conversation-reading": finished.requests[0]["system"],
    }


def assert_sent(systems: dict[str, str], texts: dict[str, str]) -> None:
    for name, system in systems.items():
        assert texts[name].strip(), name
        assert texts[name] in system, name
        for line in front_matter_lines():
            assert line not in system, name
    # What a chat with background tasks adds follows with nothing between (PRM-B5).
    assert texts["chat-agent"] + texts["chat-tasks"] in systems["chat-agent"]


# PRM-AC7, PRM-AC10, AC 2, AC 4
def test_each_request_carries_its_prompts_text_as_the_file_has_it_now(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(clean_env / "data"))
    claude = FakeClaude(monkeypatch)
    claude.script = script
    copy = tmp_path / "package"
    shutil.copytree(prompts.ROOT, copy, ignore=shutil.ignore_patterns("*.py", "__pycache__"))
    monkeypatch.setattr(prompts, "ROOT", copy)

    async def scenario() -> None:
        async with service(tmp_path) as running:
            assert_sent(await system_texts(running, claude), bodies_of_files())

            for name in HOME:
                path = copy / prompts.FILES[name]
                path.write_text(
                    path.read_text(encoding="utf-8") + f"Edited {name}.\n", encoding="utf-8"
                )
            edited = bodies_of_files()
            assert all(f"Edited {name}." in edited[name] for name in HOME)
            assert_sent(await system_texts(running, claude), edited)

    asyncio.run(scenario())
