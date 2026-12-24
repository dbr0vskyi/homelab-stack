"""The researcher and the report it makes (docs/specs/brain-research.spec.md).

Each test asks the researcher alone, so what comes back is the report as the
answering model would get it.
"""

from __future__ import annotations

import asyncio
import itertools
import re
from collections.abc import Iterable
from pathlib import Path

import pytest

from homespeaker.brain import limits
from homespeaker.brain.recorder import RunRecorder
from tests.fake_claude_brain import (
    Body,
    FakeClaude,
    brain,
    found,
    reply,
    search,
    system_text,
)

THINKING = {"type": "thinking", "thinking": "Which days?", "signature": "abc"}


@pytest.fixture
def claude(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> FakeClaude:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-fake")
    return FakeClaude(monkeypatch)


def report(claude: FakeClaude, folder: Path, replies: Iterable[Body]) -> str:
    """The report of a research task whose requests get these replies in order."""
    waiting = iter(replies)
    claude.script = lambda body: next(waiting)

    async def scenario() -> str:
        async with brain(folder) as home:
            deadline = asyncio.get_running_loop().time() + 300
            recorder = RunRecorder(home.assistant.settings)
            return await home.assistant.run_research("Look it up.", recorder, deadline=deadline)

    return asyncio.run(scenario())


# BRES-AC2, AC 4
@pytest.mark.parametrize(
    ("replies", "expected"),
    [
        pytest.param(
            [
                reply(
                    "Visitors may take photos",
                    " Flash is not allowed inside.",
                    ". Tripods need a permit.",
                )
            ],
            "Visitors may take photos. Flash is not allowed inside. Tripods need a permit.",
            id="letter",
        ),
        pytest.param(
            [reply("The hall is in room 4 ", "2 bags are allowed for everyone.", ". Ask inside.")],
            "The hall is in room 4. 2 bags are allowed for everyone. Ask inside.",
            id="digit",
        ),
        pytest.param(
            [reply("Prices are low", " Children pay **nothing** at all.", ". Ask inside.")],
            "Prices are low. Children pay nothing at all. Ask inside.",
            id="formatting-signs",
        ),
        pytest.param(
            [reply("The shop has rules\n\n", "Bags stay outside the shop.", ". Ask inside.")],
            "The shop has rules.\n\nBags stay outside the shop. Ask inside.",
            id="line-break-kept",
        ),
        pytest.param(
            [reply("The rule is short", " Keep all of it dry.", "", ". Ask inside.")],
            "The rule is short. Keep all of it dry. Ask inside.",
            id="an-empty-block",
        ),
        pytest.param(
            [reply("The rule is short", " Keep all of it dry.", ".")],
            "The rule is short. Keep all of it dry.",
            id="end-of-the-report",
        ),
        pytest.param(
            [
                reply("The garden opens early", " Dogs stay outside the gate.", stop="pause_turn"),
                reply(". Bring a coat."),
            ],
            "The garden opens early. Dogs stay outside the gate. Bring a coat.",
            id="paused-turn",
        ),
    ],
)
def test_a_sentence_set_inside_another_is_kept_apart(
    claude: FakeClaude, tmp_path: Path, replies: list[Body], expected: str
) -> None:
    assert report(claude, tmp_path, replies) == expected


# BRES-AC1, BRES-AC3, AC 4
@pytest.mark.parametrize(
    "replies",
    [
        pytest.param([reply("It is run by ", "Acme Holdings plc.", ", a map firm.")], id="a-name"),
        pytest.param(
            [reply("The hall is called ", "Museum am Fluss.", ". It is free.")],
            id="a-name-and-a-full-stop",
        ),
        pytest.param(
            [reply("The project cost ", "3 million euros.", ", the council says.")], id="an-amount"
        ),
        pytest.param([reply("The doors open at ", "5 p.m.", ", not before.")], id="a-time"),
        pytest.param(
            [reply("The motto is ", "Always be ready.", ", as the page says.")], id="a-motto"
        ),
        pytest.param(
            [reply("The motto is ", "Always be ready for the rain.", ", as the page says.")],
            id="a-comma-after-a-sentence",
        ),
        pytest.param(
            [reply("The library lends tools", " Members pay nothing for a week.", "; others pay.")],
            id="a-semicolon-after-a-sentence",
        ),
        pytest.param(
            [reply("Entry is possible", " Children go in for free.", ": bring a card.")],
            id="a-colon-after-a-sentence",
        ),
        pytest.param(
            [reply("Prices are low", " Children pay nothing at all.", "\n", ". Ask inside.")],
            id="white-space-after-a-sentence",
        ),
        pytest.param(
            [reply("The museum is called ", "Museum of the Seven Clouds.", " It opens at ten.")],
            id="no-sign-after-a-sentence",
        ),
        pytest.param(
            [reply("The page says ", "it is for use in examples.", ". It also says more.")],
            id="a-quotation-in-small-letters",
        ),
        pytest.param(
            [reply("The sign says, ", "Towels are not lent to guests.", ".")], id="after-a-comma"
        ),
        pytest.param(
            [reply("The notice says:", " Keep out of the garden.", ". It adds more.")],
            id="after-a-colon",
        ),
        pytest.param(
            [reply('The notice says "', "Keep out of the garden.", '." It adds more.')],
            id="after-a-quotation-mark",
        ),
        pytest.param(
            [reply("Opening times (", "Closed on Mondays and Tuesdays.", ". See above).")],
            id="after-a-bracket",
        ),
        pytest.param(
            [reply("It is open.", " Entry is free for all.", ". They say so.")],
            id="after-a-sentence-end",
        ),
        pytest.param(
            [reply("Flash is not allowed inside.", ". Tripods need a permit.")],
            id="no-words-before-the-sentence",
        ),
        pytest.param(
            [
                reply(THINKING, search(), found(), "The hall is ", stop="pause_turn"),
                reply("open daily."),
            ],
            id="paused-mid-sentence",
        ),
    ],
)
def test_blocks_of_one_sentence_are_joined_as_written(
    claude: FakeClaude, tmp_path: Path, replies: list[Body]
) -> None:
    written = "".join(
        block["text"] for turn in replies for block in turn["content"] if block["type"] == "text"
    )

    assert report(claude, tmp_path, replies) == written


# BRES-AC5, AC 5
def test_the_researcher_is_told_to_quote_within_its_own_sentences(
    claude: FakeClaude, tmp_path: Path
) -> None:
    report(claude, tmp_path, [reply("Fine.")])

    assert re.search(
        r"words that you take from a page in quotation marks, as a part of a sentence of your own",
        system_text(claude.of("research")[0]),
    )


# BRES-AC4
def test_a_task_without_words_says_that_no_report_was_made(
    claude: FakeClaude, tmp_path: Path
) -> None:
    searching = itertools.repeat(reply(search(), found(), stop="pause_turn"))

    assert report(claude, tmp_path, searching) == limits.NO_REPORT
