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
                    " Flash is not allowed.",
                    ". Tripods need a permit.",
                )
            ],
            "Visitors may take photos. Flash is not allowed. Tripods need a permit.",
            id="full-stop",
        ),
        pytest.param(
            [
                reply(
                    "The library lends tools ",
                    " Members pay nothing.",
                    "; others pay a deposit.",
                )
            ],
            "The library lends tools. Members pay nothing. others pay a deposit.",
            id="semicolon",
        ),
        pytest.param(
            [reply("The rules are short", " 2 bags are allowed.", ", no more.")],
            "The rules are short. 2 bags are allowed. no more.",
            id="comma-and-digit",
        ),
        pytest.param(
            [reply("Entry is possible", " It is free!", ": bring a card.")],
            "Entry is possible. It is free! bring a card.",
            id="colon",
        ),
        pytest.param(
            [reply("Prices are low", " Children pay **nothing**.", ". Ask inside.")],
            "Prices are low. Children pay nothing. Ask inside.",
            id="formatting-signs",
        ),
        pytest.param(
            [
                reply("The garden opens early", " Dogs stay outside.", stop="pause_turn"),
                reply(". Bring a coat."),
            ],
            "The garden opens early. Dogs stay outside. Bring a coat.",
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
        pytest.param(
            [reply("The shop is called ", "Blue Lantern Ltd.", " It sells maps.")],
            id="a-name-with-a-full-stop",
        ),
        pytest.param(
            [reply("The museum is called ", "Museum of Clouds.", " It opens at ten.")],
            id="a-name-in-capitals",
        ),
        pytest.param(
            [reply("The page says ", "it is for use in examples", ". It also says more.")],
            id="a-quotation-in-small-letters",
        ),
        pytest.param(
            [reply("The notice says:", " Keep out.", ", it adds.")],
            id="after-a-colon",
        ),
        pytest.param(
            [reply('The notice says "', "Keep out.", ", and no more.")],
            id="after-a-quotation-mark",
        ),
        pytest.param(
            [reply("Opening times (", "Closed on Mondays.", "; see above).")],
            id="after-a-bracket",
        ),
        pytest.param(
            [reply("It is open.", " Entry is free.", ", they say.")],
            id="after-a-sentence-end",
        ),
        pytest.param(
            [reply("They wrote", ' He said "no."', ", then left.")],
            id="a-block-that-ends-in-a-quotation-mark",
        ),
        pytest.param(
            [
                reply(
                    "Visitors may take photos",
                    " Flash is not allowed.",
                    " Tripods are allowed.",
                    ". Bring a permit.",
                )
            ],
            id="two-sentences-before-the-sign",
        ),
        pytest.param(
            [reply("Flash is not allowed.", ". Tripods need a permit.")],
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
