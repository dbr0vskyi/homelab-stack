"""Follow-up turns that meet the hand-over to the brain and the noting of questions."""

from __future__ import annotations

import asyncio
import logging
from contextlib import nullcontext

import pytest

from homespeaker import agent
from tests.fake_device import tone, wait_until
from tests.test_agent import Reply, words
from tests.test_brain_client import serving
from tests.test_gateway_follow_up import follow_up, journal, talking, turn
from tests.test_gateway_hand_over import (
    HAND_OVER,
    OWN_ANSWER,
    PENDING,
    SAID,
    WORDS,
    Brain,
    home,
)
from tests.test_gateway_tracing import Phoenix, phoenix
from tests.test_tracing import refused
from tests.test_unanswered_gateway import LINE, SortingClaude, cases, lines
from tests.test_unanswered_notes import verdict

__all__ = ["home", "phoenix"]  # fixtures

pytestmark = pytest.mark.usefixtures("noting")

FIRST = "It is noon."
ASKED_ON = "And what is in the news?"


# FUP-AC17, FUP-AC18, FUP-AC9
@pytest.mark.parametrize("ending", ["answered", "pending", "no brain"])
def test_a_follow_up_question_is_handed_over_as_any_other(
    phoenix: Phoenix, caplog: pytest.LogCaptureFixture, ending: str
) -> None:
    caplog.set_level(logging.INFO)
    replies = [words(FIRST), HAND_OVER] + ([words(OWN_ANSWER)] if ending == "no brain" else [])
    claude = SortingClaude(*replies, verdicts=(verdict(), verdict()))
    brain = Brain(PENDING) if ending == "pending" else Brain()
    spoken = {"answered": SAID, "pending": PENDING.spoken, "no brain": OWN_ANSWER}[ending]

    async def run() -> None:
        async with talking(claude) as rig:
            await turn(rig)
            await follow_up(rig, ASKED_ON)
            assert bytes(rig.device.received) == tone(FIRST) + tone(WORDS) + tone(spoken)
            assert len(rig.device.pauses) == 2  # it listens again after either answer
            await wait_until(lambda: len(lines(caplog)) == 2)
            await wait_until(lambda: len(phoenix.named("turn")) == 2)

    with nullcontext() if ending == "no brain" else serving(brain):
        asyncio.run(run())

    said = {"answered": "yes", "pending": "pending", "no brain": "yes"}[ending]
    # In any order: the check of the first question may take longer than the second turn.
    expected = [f"{LINE} yes; tools: none", f"{LINE} {said}; tools: ask_smart_agent"]
    assert sorted(lines(caplog)) == sorted(expected)
    assert len(claude.checks) == (1 if ending == "pending" else 2)
    assert cases() == []
    told = [agent.FOLLOW_UP_INSTRUCTIONS in request["system"] for request in claude.requests]
    # Asked a second time, the question has already shown that it was meant.
    assert told == [False, True] + ([False] if ending == "no brain" else [])
    if ending != "no brain":
        [asked] = brain.requests
        assert asked.incoming is not None
        assert asked.incoming.text == ASKED_ON
        assert [exchange.answer for exchange in asked.incoming.earlier] == [FIRST]


# FUP-AC17
@pytest.mark.parametrize("kind", ["silent", "failed", "not finished"])
def test_speech_not_meant_for_the_speaker_is_not_noted(
    phoenix: Phoenix, caplog: pytest.LogCaptureFixture, kind: str
) -> None:
    caplog.set_level(logging.INFO)
    replies: dict[str, Reply] = {
        "silent": words("SILENT"),
        "failed": refused("no"),
        "not finished": words(""),
    }
    claude = SortingClaude(words(FIRST), replies[kind], verdicts=(verdict(),))

    async def run() -> None:
        async with talking(claude) as rig:
            await turn(rig)
            await follow_up(rig, ASKED_ON)
            assert bytes(rig.device.received) == tone(FIRST)
            # The gateway drops a check that still runs when it closes.
            await wait_until(lambda: lines(caplog))

    asyncio.run(run())  # leaving the gateway waits for what its turns left to do

    assert lines(caplog) == [f"{LINE} yes; tools: none"]
    assert len(claude.checks) == 1
    assert cases() == []
    assert len(phoenix.named("turn")) == 1
    # The journal still has it, with the failure where there was one. In any order: a turn
    # writes its entry after its answer, by when the next turn may have written its own.
    asked = [entry for entry in journal() if not entry.check]
    assert sorted(bool(entry.failed_stage) for entry in asked) == [False, kind == "failed"]
