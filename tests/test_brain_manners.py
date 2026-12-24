"""The manners that the smart agent's models are told (docs/specs/brain-answers.spec.md).

What they are told about facts and trams is in docs/specs/brain.spec.md.

A manner is a rule of the instructions, so each test reads the system text that
the fake model is sent and looks for the rule, not for its exact words.
"""

from __future__ import annotations

import asyncio
import re
from pathlib import Path

import pytest

from homespeaker.brain.client import Incoming, Source
from homespeaker.brain.messages import Request
from homespeaker.brain.service import BrainService
from tests.fake_claude_brain import (
    Body,
    FakeClaude,
    brain,
    reply,
    role,
    system_text,
    task,
    tool_results,
)
from tests.test_brain_tasks import chat_and_tasks, settled


@pytest.fixture
def claude(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> FakeClaude:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-fake")
    return FakeClaude(monkeypatch)


def told_for_a_text(claude: FakeClaude, folder: Path, *, terminal: bool = False) -> str:
    """The system text for a chat message, or for a `think` question."""

    async def scenario() -> None:
        async with brain(folder) as home:
            await home.text("Which bike should I get?", terminal=terminal)

    asyncio.run(scenario())
    return system_text(claude.of("text")[0])


def told_for_a_background_task(
    claude: FakeClaude, folder: Path, monkeypatch: pytest.MonkeyPatch
) -> str:
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(folder / "data"))
    claude.script = chat_and_tasks

    async def scenario() -> None:
        async with brain(folder) as home:
            service = BrainService(home.assistant)
            request = Request(Incoming("start:boats", "chat-1", Source.TELEGRAM), None, False)
            await service.handle(request)
            await settled()
            await service.close(grace=1)

    asyncio.run(scenario())
    return system_text(claude.of("background")[0])


def told_for_a_voice_question(claude: FakeClaude, folder: Path) -> str:
    async def scenario() -> None:
        async with brain(folder) as home:
            await home.voice("Which bike should I get?")

    asyncio.run(scenario())
    return system_text(claude.of("voice")[0])


def told_to(who: str, claude: FakeClaude, folder: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    """The system text of the model that answers the chat, a task or a voice question."""
    if who == "chat":
        return told_for_a_text(claude, folder)
    if who == "background":
        return told_for_a_background_task(claude, folder, monkeypatch)
    return told_for_a_voice_question(claude, folder)


def assert_rules(text: str, *rules: str) -> None:
    for rule in rules:
        assert re.search(rule, text), rule


# BANS-AC1, AC 1
def test_a_matter_of_the_persons_is_asked_back_once(claude: FakeClaude, tmp_path: Path) -> None:
    assert_rules(
        told_for_a_text(claude, tmp_path),
        r"personal[^.]*not told[^.]*taste, budget, size or purpose[^.]*short first answer or "
        r"two to four options[^.]*then ask one question",
        r"Do not ask for what the chat already told you",
        r"after the person's reply, however short, ask no further question of that kind",
        r"say what you assumed",
    )


# BANS-AC7, AC 5
def test_a_question_back_is_about_one_thing(claude: FakeClaude, tmp_path: Path) -> None:
    assert_rules(
        told_for_a_text(claude, tmp_path),
        r"Whenever you ask back[^.]*personal[^.]*unclear detail[^.]*which task to cancel[^.]*"
        r"exactly one question about one thing, the one that changes the answer most",
    )


# BANS-AC2, AC 2
def test_a_direct_request_is_not_asked_back(claude: FakeClaude, tmp_path: Path) -> None:
    assert_rules(
        told_for_a_text(claude, tmp_path),
        r"Ask nothing personal before a reminder, a lookup, a fact, a sum, the weather, "
        r"a tram,? or long work whose request says what to find out",
        r"time is unclear, choose the most sensible one and say which",
        r"never about the time of a reminder",
    )


# BANS-AC3, AC 2
def test_another_unclear_detail_is_chosen(claude: FakeClaude, tmp_path: Path) -> None:
    assert_rules(
        told_for_a_text(claude, tmp_path),
        r"not personal is unclear, choose the most sensible option[^.]*say what you chose",
        r"only when a wrong guess would waste the person's time",
    )


# BTASK-AC21, AC 2
def test_a_background_task_asks_nothing_and_chooses(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert_rules(
        told_for_a_background_task(claude, tmp_path, monkeypatch),
        r"Nobody can answer a question[^.]*ask none",
        r"detail is unclear, choose the most sensible option[^.]*say what you chose",
    )


# BANS-AC4, AC 3
@pytest.mark.parametrize("terminal", [False, True], ids=["chat", "think"])
def test_what_cannot_be_done_comes_with_its_reason_and_the_nearest_help(
    claude: FakeClaude, tmp_path: Path, terminal: bool
) -> None:
    text = told_for_a_text(claude, tmp_path, terminal=terminal)

    assert_rules(text, r"cannot do something[^.]*why in one short sentence[^.]*nearest help")
    if terminal:  # `think` can note no wish, so it is told of no offer
        assert "feature request" not in text.lower()


# BANS-AC5, BANS-AC6, AC 9
@pytest.mark.parametrize("who", ["chat", "background"])
def test_numbers_come_with_their_meaning_and_the_tone_is_set(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, who: str
) -> None:
    text = (
        told_for_a_text(claude, tmp_path)
        if who == "chat"
        else told_for_a_background_task(claude, tmp_path, monkeypatch)
    )

    assert_rules(
        text,
        r"number that the person has to judge with what it means",
        r"only from common sense or a source[^.]*never invent",
        r"sum, a time, a date or a number that was asked for by itself stays bare",
        r"friendly[^.]*light humour[^.]*none about bad news, health or safety",
        r"no familiar form of address[^.]*no emoji",
    )


# BRAIN-AC35, BRAIN-AC36
@pytest.mark.parametrize("who", ["chat", "background", "voice"])
def test_a_fact_of_a_tool_and_missing_live_times_are_not_guessed(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, who: str
) -> None:
    assert_rules(
        told_to(who, claude, tmp_path, monkeypatch),
        r"Use a tool when you need information you do not have\. "
        r"Never guess a fact that a tool can give you",
        r"only when live_data_unavailable is true[^.]*no live times, only the timetable",
    )


# BANS-AC8, BANS-AC9, BANS-AC10, AC 1
@pytest.mark.parametrize("terminal", [False, True], ids=["chat", "think"])
def test_a_claim_is_checked_before_a_reason_is_looked_for(
    claude: FakeClaude, tmp_path: Path, terminal: bool
) -> None:
    assert_rules(
        told_for_a_text(claude, tmp_path, terminal=terminal),
        r"takes as true something about trams, the weather, a reminder or a background task"
        r"[^.]*check it with that tool before you look for a reason",
        r"If the result shows that it is wrong, say so kindly and give what is true",
        r"on the web for the reason only when it holds and the person wants the reason",
    )


# BRAIN-AC33, BRAIN-AC34, AC 2
def test_what_can_change_is_looked_up(claude: FakeClaude, tmp_path: Path) -> None:
    assert_rules(
        told_for_a_text(claude, tmp_path),
        r"Look up what can change, such as who holds an office, a price, opening hours, "
        r"a result or a version, and do not answer it from memory",
        r"what cannot change, such as a sum[^.]*directly from what you know",
    )


# BRAIN-AC37, AC 3
@pytest.mark.parametrize("who", ["chat", "background", "voice"])
def test_every_answer_about_trams_says_where_the_tram_goes(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, who: str
) -> None:
    assert_rules(
        told_to(who, claude, tmp_path, monkeypatch),
        r"Name the direction or destination in every answer about trams[^.]*"
        r"each tram where it goes[^.]*when none leaves, that none does towards the directions "
        r"the result holds",
    )


# BRAIN-AC29, AC 10
def test_the_researcher_reports_only_what_this_task_found(
    claude: FakeClaude, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        if role(body) == "text" and not tool_results(body):
            return reply(task())
        return reply("Fine.")

    claude.script = script

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            await home.text("Who said it?")

    asyncio.run(scenario())
    [research] = claude.of("research")
    assert_rules(
        system_text(research),
        r"quotation or a fact only from a search result or a page of this task, with its link"
        r"[^.]*also when you believe that you know the answer",
    )
