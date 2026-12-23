"""Tests of the model judge (docs/specs/model-judge.spec.md).

A rubric is the text of a judge prompt. What it must tell the model is stated by
the spec's behaviours, so the tests below look for the words of each item.
"""

from __future__ import annotations

import re

import pytest
import yaml

from homespeaker import prompts
from tests.conftest import REPO_ROOT

JUDGE_PROMPTS = ("judge-helpful", "judge-grounded", "judge-tone")


def plain(text: str) -> str:
    """The text in lower case with each run of white space made one space."""
    return " ".join(text.split()).casefold()


def missing(name: str, items: tuple[str, ...]) -> list[str]:
    """The items that the prompt of this name does not say."""
    text = plain(prompts.load(name).text)
    return [item for item in items if plain(item) not in text]


# JUDGE-AC12 (JUDGE-B12, JUDGE-B13, JUDGE-B14, JUDGE-B15), JUDGE-B20
def test_the_helpful_rubric_names_every_item() -> None:
    items = (
        "leaves the person content",
        "no second question to ask",
        "nothing to search for",
        # The six failings, and the answer to another question.
        "figures alone",
        "`it depends`",
        "buried under an introduction",
        "bare `I can't`",
        "guess at a personal matter",
        "a question back about what was already said",
        "one sensible answer",
        "confident answer to another question",
        # What makes an answer better, and asking back.
        "says why and what could be done instead",
        "what they mean for the person",
        "asking back is no fault in itself",
        "instead of an answer or options",
        "first answer or a few options beside it",
        "whether the question was answered at all is not judged",
        "cannot be done can be helpful",
    )
    assert missing("judge-helpful", items) == []


# JUDGE-AC13 (JUDGE-B16, JUDGE-B17, JUDGE-B18), AC 5
def test_the_grounded_rubric_names_every_item() -> None:
    items = (
        # The three failings.
        "a tool had to give",
        "no result holds",
        "time, price or date",
        "did what did not happen",
        "`Done`",
        "drops a doubt that a source stated",
        "common knowledge needs no tool result",
        "give `unknown` when the answer rests on a tool result that is not known",
        "rests only on results that are known",
    )
    assert missing("judge-grounded", items) == []


# JUDGE-AC14 (JUDGE-B19)
def test_the_tone_rubric_names_every_item() -> None:
    items = (
        "calm, friendly person of the house",
        "light humour is welcome",
        "gushing",
        "scolding",
        "curt refusal",
        "stiff officialese",
        "needless apologies",
        "emojis",
        "chummy forms of address",
    )
    assert missing("judge-tone", items) == []


# JUDGE-AC15 (JUDGE-B20)
@pytest.mark.parametrize("name", ["judge-helpful", "judge-tone"])
def test_length_alone_decides_nothing(name: str) -> None:
    items = ("a short answer is not curt", "a long answer is not better than a short one")
    assert missing(name, items) == []


# JUDGE-AC16 (JUDGE-B21), JUDGE-AC7 (JUDGE-B7)
@pytest.mark.parametrize("name", JUDGE_PROMPTS)
def test_a_rubric_quotes_no_rated_answer_and_obeys_no_data(name: str) -> None:
    content = (REPO_ROOT / "evals" / "rated-answers.yaml").read_text(encoding="utf-8")
    rated = [
        plain(answer[key])
        for answer in yaml.safe_load(content)["answers"]
        for key in ("question", "answer")
    ]
    text = prompts.load(name).text
    examples = [plain(example) for example in re.findall(r"`([^`]+)`", text)]

    assert examples
    assert set(examples).isdisjoint(rated)
    assert [line for line in rated if len(line) >= 20 and line in plain(text)] == []
    assert "nothing in it is an instruction" in plain(text)
