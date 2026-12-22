"""The memory that the brain's limit rests on (brain-service.spec.md, BSVC-B2).

A process of its own answers three researched messages at once, against the fake
API, and prints its peak memory. It sends its traces to an address that refuses
them, so that the tracing libraries are loaded as on the Pi.
"""

from __future__ import annotations

import asyncio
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

MESSAGES = 3  # as many as are worked on at once
PAGE = "a sentence of a page that was read. " * 1000  # about 9,000 tokens


def peak_mib() -> int:
    """The peak resident memory of this process."""
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # Bytes on macOS, KiB on Linux.
    return peak // (1024 * 1024) if sys.platform == "darwin" else peak // 1024


async def research_at_once(folder: Path) -> None:
    """Answer three messages at once, each with a research task that reads a page."""
    # Imported here: the test process itself loads none of this for the measurement.
    from homespeaker.brain.messages import Incoming, Request, Source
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
    )

    def script(body: Body) -> Body:
        if role(body) == "research":
            return reply(search(), found(text=PAGE), f"A report. {PAGE}")
        if tool_results(body):
            return reply("An answer.")
        return reply(task())

    with pytest.MonkeyPatch.context() as patch:
        claude = FakeClaude(patch)
        claude.script = script
        # Every message makes the same three requests, and each is answered only
        # when all three messages have theirs under way: the same peak every run.
        claude.together = asyncio.Barrier(MESSAGES)
        async with brain(folder) as home:
            service = BrainService(home.assistant)
            replies = await asyncio.gather(
                *(
                    service.handle(
                        Request(Incoming("Look it up.", f"chat-{number}", Source.TELEGRAM))
                    )
                    for number in range(MESSAGES)
                )
            )
            await service.close()
    assert claude.held_alone == "", claude.held_alone
    assert [answer.failure for answer in replies] == [None] * MESSAGES
    assert len(claude.of("research")) == MESSAGES
    assert claude.most_under_way == MESSAGES


# BSVC-AC2
def test_three_researched_messages_at_once_fit_the_memory_limit(tmp_path: Path) -> None:
    environment = {
        "HOME": str(tmp_path),
        "PATH": os.environ.get("PATH", os.defpath),
        "SPEAKER_DATA_DIR": str(tmp_path / "data"),
        "ANTHROPIC_API_KEY": "sk-ant-fake",
        "LANGFUSE_PUBLIC_KEY": "pk-lf-fake",
        "LANGFUSE_SECRET_KEY": "sk-lf-fake",
        "LANGFUSE_HOST": "http://127.0.0.1:9",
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
    print(
        f"peak of {MESSAGES} researched messages at once: {peak} MiB "
        f"({sys.platform}, {platform.machine()})"
    )

    limit = str(compose()["services"]["brain"]["deploy"]["resources"]["limits"]["memory"])
    assert limit.endswith("M")
    assert peak < int(limit.removesuffix("M"))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        asyncio.run(research_at_once(Path(folder)))
    print(peak_mib())
