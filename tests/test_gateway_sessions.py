"""The session of a spoken conversation in Phoenix, as agent-traces.spec.md states it."""

from __future__ import annotations

import asyncio
import re
import time

import pytest

from homespeaker.gateway.service import CONVERSATION_QUIET_SECONDS
from tests.fake_device import SPOKEN, gateway, wait_until
from tests.test_agent import FakeClaude, words
from tests.test_brain_client import serving
from tests.test_gateway_follow_up import FOLLOW_UP, follow_up, talking, turn
from tests.test_gateway_hand_over import HAND_OVER, Brain, home
from tests.test_gateway_tracing import Phoenix, phoenix
from tests.test_tracing import attributes, refused

__all__ = ["home", "phoenix"]  # fixtures


def sessions(phoenix: Phoenix) -> list[str]:
    """The `session.id` of each traced turn's own entry, in the order of the turns."""
    own = sorted(phoenix.named("turn"), key=lambda span: span.start_time or 0)
    return [str(attributes(span).get("session.id")) for span in own]


# TRACE-AC8, AC 5, AC 11
def test_the_turns_of_one_conversation_are_one_session(
    phoenix: Phoenix, monkeypatch: pytest.MonkeyPatch
) -> None:
    # No reading, which would take one of the scripted replies after the quiet time.
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")
    now = time.monotonic()

    def clock() -> float:
        return now

    claude = FakeClaude(
        words("One."),
        words("Two."),
        words("Three."),
        refused("no"),
        refused("no"),
        words("Six."),
    )

    async def run() -> None:
        nonlocal now
        async with talking(claude, clock=clock) as rig:
            await turn(rig)
            await follow_up(rig)
            # The wake word takes over the next follow-up turn.
            ended = rig.device.events.count("RUN_END")
            await rig.device.wake(FOLLOW_UP)
            rig.device.wake_word_in_follow_up()
            await rig.device.send_speech(SPOKEN)
            await rig.device.turns_ended(ended + 1)
            await turn(rig)  # fails
            now += CONVERSATION_QUIET_SECONDS + 1
            await turn(rig)  # fails, and is the first of its conversation
            await turn(rig)

    async def restarted() -> None:
        async with talking(FakeClaude(words("Seven.")), clock=clock) as rig:
            await turn(rig)

    asyncio.run(run())
    asyncio.run(restarted())

    held = sessions(phoenix)
    assert len(held) == 7
    assert held[:4] == [held[0]] * 4
    # After the quiet time, after a first turn that failed and after a restart.
    assert len({held[0], *held[4:]}) == 4
    assert all(re.fullmatch(r"[0-9a-f]{32}", name) for name in held)


# TRACE-AC11, AC 6
def test_two_gateways_that_begin_at_once_give_different_session_names(phoenix: Phoenix) -> None:
    async def run() -> None:
        async with (
            gateway(FakeClaude(words("One."))) as first,
            gateway(FakeClaude(words("Two."))) as second,
        ):
            await asyncio.gather(first.ask(), second.ask())
            await first.device.turns_ended()
            await second.device.turns_ended()

    asyncio.run(run())

    one, other = sessions(phoenix)
    assert one != other
    assert re.fullmatch(r"[0-9a-f]{32}", one)
    assert re.fullmatch(r"[0-9a-f]{32}", other)


# FUP-AC14, AC 4
def test_a_follow_up_not_meant_after_a_hand_over_leaves_nothing_in_phoenix(
    phoenix: Phoenix,
) -> None:
    claude = FakeClaude(HAND_OVER, words("SILENT"))
    brain = Brain()

    async def run() -> None:
        async with talking(claude) as rig:
            await turn(rig)
            await wait_until(lambda: phoenix.spans)
            sent = len(phoenix.spans)
            await follow_up(rig)
        # Leaving the gateway waits for what its turns left to do.
        assert len(phoenix.spans) == sent

    with serving(brain):
        asyncio.run(run())

    assert len(phoenix.named("turn")) == 1
    assert len(brain.requests) == 1
