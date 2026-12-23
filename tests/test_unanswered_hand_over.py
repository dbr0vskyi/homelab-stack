"""Tests for noting a question that was handed over to the brain.

The rules are those of question-cases.spec.md. The brain is a handler served on the
agent's real socket, as in `test_gateway_hand_over.py`.
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import AbstractContextManager, nullcontext
from dataclasses import replace

import pytest

from homespeaker.brain.client import Reply
from homespeaker.records import ToolCall
from homespeaker.unanswered.cases import Cause
from tests.fake_device import QUESTION, gateway, wait_until
from tests.test_agent import words
from tests.test_brain_client import serving
from tests.test_gateway_hand_over import (
    BUSY,
    HAND_OVER,
    OWN_ANSWER,
    PENDING,
    REPLY,
    SAID,
    Brain,
    home,
)
from tests.test_unanswered_gateway import LINE, SortingClaude, cases, lines
from tests.test_unanswered_notes import NOT_ANSWERED, verdict

__all__ = ["home"]  # a fixture

pytestmark = pytest.mark.usefixtures("noting")

TOOLS = "tools: ask_smart_agent"


def ask_once(claude: SortingClaude, brain: Brain | None, caplog: pytest.LogCaptureFixture) -> None:
    """One spoken question, to the line that says what became of it."""
    caplog.set_level(logging.INFO)

    async def run() -> None:
        async with gateway(claude) as rig:
            await rig.ask()
            await rig.device.turns_ended()
            await wait_until(lambda: lines(caplog))

    served: AbstractContextManager[None] = nullcontext() if brain is None else serving(brain)
    with served:
        asyncio.run(run())


# CASE-AC6, CASE-AC7, CASE-AC19
def test_an_answered_hand_over_is_checked_once_with_what_the_brain_said(
    caplog: pytest.LogCaptureFixture,
) -> None:
    claude = SortingClaude(HAND_OVER, verdicts=(verdict(),))

    ask_once(claude, Brain(), caplog)

    assert len(claude.checks) == 1
    given = claude.given(0)
    assert (given["question"], given["answer"]) == (QUESTION, SAID)
    assert given["tools"] == [{"name": "ask_smart_agent", "result": REPLY.text}]
    assert cases() == []
    assert lines(caplog) == [f"{LINE} yes; {TOOLS}"]


@pytest.mark.parametrize("every", [True, False], ids=["all known", "not all known"])
# CHK-AC2, AC 2
def test_a_hand_over_is_checked_with_the_tool_calls_of_both_agents(
    caplog: pytest.LogCaptureFixture, every: bool
) -> None:
    claude = SortingClaude(HAND_OVER, verdicts=(verdict(),))
    search = ToolCall("web_search", {"query": "quokka"}, "Quokka office", False, 1, 2)
    reply = replace(REPLY, tool_calls=(search,), every_tool_call=every)

    ask_once(claude, Brain(reply), caplog)

    given = claude.given(0)
    assert given["tools"] == [
        {"name": "ask_smart_agent", "result": REPLY.text},
        {"name": "web_search", "result": "Quokka office"},
    ]
    assert given.get("tools_incomplete", False) is not every
    assert lines(caplog) == [f"{LINE} yes; {TOOLS}, web_search"]


# CASE-AC17, CASE-AC20
def test_a_pending_hand_over_leaves_one_line_and_no_case(
    caplog: pytest.LogCaptureFixture,
) -> None:
    claude = SortingClaude(HAND_OVER)

    ask_once(claude, Brain(PENDING), caplog)

    assert claude.checks == []
    assert cases() == []
    assert lines(caplog) == [f"{LINE} pending; {TOOLS}"]


@pytest.mark.parametrize("reply", [BUSY, Reply(text="", spoken="", failure=BUSY.failure)])
# CASE-AC1
def test_a_failed_hand_over_is_one_case_by_rule(
    caplog: pytest.LogCaptureFixture, reply: Reply
) -> None:
    claude = SortingClaude(HAND_OVER)

    ask_once(claude, Brain(reply), caplog)

    [case] = cases()
    assert (case.cause, case.stage, case.question) == (Cause.FAILED, "brain", QUESTION)
    assert claude.checks == []
    assert lines(caplog) == [f"{LINE} no ({Cause.FAILED}); {TOOLS}"]


# CASE-AC7, CASE-AC10; CHK-AC2, AC 2
def test_without_a_brain_the_agents_own_answer_is_checked(
    caplog: pytest.LogCaptureFixture,
) -> None:
    claude = SortingClaude(HAND_OVER, words(OWN_ANSWER), verdicts=(NOT_ANSWERED,))

    ask_once(claude, None, caplog)

    assert len(claude.checks) == 1
    given = claude.given(0)
    assert given["answer"] == OWN_ANSWER
    # None of the brain's calls, and nothing is said to be missing.
    assert [tool["name"] for tool in given["tools"]] == ["ask_smart_agent"]
    assert "tools_incomplete" not in given
    [case] = cases()
    assert (case.question, case.answer) == (QUESTION, OWN_ANSWER)


# CASE-AC16
def test_a_hand_over_interrupted_before_its_reply_is_no_case(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    claude = SortingClaude(HAND_OVER)
    brain = Brain(held=True)

    async def run() -> None:
        async with gateway(claude) as rig:
            await rig.ask()
            await wait_until(lambda: brain.requests)
            rig.device.barge_in()
            await wait_until(lambda: lines(caplog))

    with serving(brain):
        asyncio.run(run())

    assert claude.checks == []
    assert cases() == []
    assert lines(caplog) == [f"{LINE} unchecked; {TOOLS}"]


# CASE-AC1, CASE-AC17
def test_a_hand_over_that_runs_out_of_time_is_one_case(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    claude = SortingClaude(HAND_OVER)

    async def run() -> None:
        async with gateway(claude, answer_seconds=1.5) as rig:
            await rig.ask()
            await rig.device.turns_ended()
            await wait_until(lambda: lines(caplog))

    with serving(Brain(held=True)):
        asyncio.run(run())

    [case] = cases()
    assert (case.cause, case.stage) == (Cause.OUT_OF_TIME, "the deadline")
    assert case.answer is None
    assert claude.checks == []
