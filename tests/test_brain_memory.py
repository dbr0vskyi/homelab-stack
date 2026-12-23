"""The memory that the brain's limit rests on (brain-service.spec.md, BSVC-B2).

A process of its own has the most runs at once at work, against the fake API:
three researched messages, two researching background tasks and two voice
questions that search. It prints its peak memory. It sends its traces to an
address that refuses them, so that the tracing libraries are loaded as on the Pi.
"""

from __future__ import annotations

import asyncio
import json
import os
import platform
import resource
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from tests.conftest import REPO_ROOT
from tests.test_gateway_compose import compose

MESSAGES = 3  # text messages worked on at once
TASKS = 2  # background tasks at work at once
QUESTIONS = 2  # voice questions worked on at once
RUNS = MESSAGES + TASKS + QUESTIONS
PAGE = "a sentence of a page that was read. " * 3000  # about 27,000 tokens, more than a page holds


def peak_mib() -> int:
    """The peak resident memory of this process."""
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # Bytes on macOS, KiB on Linux.
    return peak // (1024 * 1024) if sys.platform == "darwin" else peak // 1024


async def research_at_once(folder: Path) -> None:
    """Have seven runs research at once, each with a page that was read."""
    # Imported here: the test process itself loads none of this for the measurement.
    from homespeaker import outbox
    from homespeaker.brain.messages import Incoming, Reply, Request, Source
    from homespeaker.brain.service import BrainService
    from tests.fake_claude_brain import (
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

    start = use(
        "start_background_task",
        {"name": "pages", "request": "Read about it.", "task": "Look it up."},
    )

    def script(body: Body) -> Body:
        who = role(body)
        if who == "research":
            return reply(search(), found(text=PAGE), f"A report. {PAGE}")
        if who == "voice":
            return reply(search(), found(text=PAGE), "An answer.")
        if tool_results(body):
            return reply("An answer.")
        if who == "text" and "Start a task." in json.dumps(body["messages"]):
            return reply(start)
        return reply(task())

    with pytest.MonkeyPatch.context() as patch:
        claude = FakeClaude(patch)
        claude.script = script
        # The researching requests of all seven runs are answered only when all
        # seven are under way: the same peak every run.
        claude.together = asyncio.Barrier(RUNS)
        claude.held = lambda body: role(body) in ("research", "voice")
        async with brain(folder) as home:
            service = BrainService(home.assistant)

            async def ask(text: str, conversation: str, source: Source) -> Reply:
                return await service.handle(Request(Incoming(text, conversation, source)))

            started = [
                await ask("Start a task.", f"task-chat-{number}", Source.TELEGRAM)
                for number in range(TASKS)
            ]
            replies = await asyncio.gather(
                *(
                    ask("Look it up.", f"chat-{number}", Source.TELEGRAM)
                    for number in range(MESSAGES)
                ),
                *(ask("Look it up.", "speaker", Source.VOICE) for _ in range(QUESTIONS)),
            )
            async with asyncio.timeout(30):
                while len(list(outbox.waiting(home.assistant.settings))) < TASKS:
                    await asyncio.sleep(0.01)
            await service.close()
    assert claude.held_alone == "", claude.held_alone
    assert [answer.failure for answer in [*started, *replies]] == [None] * (TASKS + len(replies))
    assert len(claude.of("research")) == MESSAGES + TASKS
    assert len(claude.of("voice")) == QUESTIONS
    assert claude.most_under_way == RUNS


# BSVC-AC2, BSVC-AC7, AC 11
def test_seven_runs_at_once_fit_the_memory_limit(tmp_path: Path) -> None:
    environment = {
        "HOME": str(tmp_path),
        "PATH": os.environ.get("PATH", os.defpath),
        "SPEAKER_DATA_DIR": str(tmp_path / "data"),
        "ANTHROPIC_API_KEY": "sk-ant-fake",
        "PHOENIX_API_KEY": "phoenix-fake-key",
        "PHOENIX_URL": "http://127.0.0.1:9",
        # No check of a late result: pytest-socket does not guard this process.
        "SPEAKER_CASE_DAYS": "0",
    }
    measured = subprocess.run(
        [sys.executable, "-m", "tests.test_brain_memory"],
        cwd=REPO_ROOT,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert measured.returncode == 0, measured.stderr
    peak = int(measured.stdout.split()[-1])
    print(f"peak of {RUNS} runs at once: {peak} MiB ({sys.platform}, {platform.machine()})")

    limit = str(compose()["services"]["brain"]["deploy"]["resources"]["limits"]["memory"])
    assert limit.endswith("M")
    assert peak < int(limit.removesuffix("M"))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        asyncio.run(research_at_once(Path(folder)))
    print(peak_mib())
