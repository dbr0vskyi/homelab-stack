"""Tests of `conversation-reading-evaluation.spec.md`: the cases and `homespeaker reading-eval`.

The model is replaced at HTTP level, so no test asks the real one.
"""

from __future__ import annotations

import json
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Any

# The SDK is built on `httpx2`, the successor of `httpx`.
import httpx2 as httpx
import pytest
import yaml

from homespeaker import agent, cli
from homespeaker.reading.evaluation import load_cases
from tests.conftest import REPO_ROOT
from tests.test_agent import API_KEY, FakeClaude, Reply, message, text, words

MODEL = "claude-haiku-5-5"  # a model with a held price
UNPRICED = "claude-test-model"
CALL_TOKENS = (100_000, 0)  # $0.0100 at the held price of MODEL, with no long-prompt price
CASE_FILE = Path("evals/conversation-readings.yaml")
THANKS = "thanks after a bad answer"
NO_BAD_SORTS = (
    "change of topic",
    "joke",
    "complaint about something else",
    "builds on a good answer",
)


# RDEV-AC1, AC 12
def test_the_repository_holds_enough_conversation_cases() -> None:
    cases = load_cases(REPO_ROOT / CASE_FILE)

    assert len(cases) >= 40
    assert len({case.id for case in cases}) == len(cases)
    for case in cases:
        assert len(case.exchanges) >= 2  # fewer are not read
        assert all(one.question.strip() and one.answer.strip() for one in case.exchanges)
        for expected in case.expect:
            # A verdict that a reading can give: a later exchange holds the sign, or the
            # answer was itself interrupted.
            assert (
                expected.answer < len(case.exchanges)
                or case.exchanges[expected.answer - 1].interrupted
            ), case.id
    exchanges = [one for case in cases for one in case.exchanges]
    assert {one.spoken for one in exchanges} == {True, False}
    assert any(one.interrupted for one in exchanges)
    assert all(one.spoken for one in exchanges if one.interrupted)


# RDEV-AC1, AC 1
def test_a_cut_off_last_answer_with_nothing_after_it_expects_no_bad_verdict() -> None:
    cases = {case.id: case for case in load_cases(REPO_ROOT / CASE_FILE)}

    assert all(expected.verdict != "bad" for expected in cases["interrupted-last-answer"].expect)


# RDEV-AC2, AC 12
def test_the_cases_hold_the_hard_conversations() -> None:
    cases = load_cases(REPO_ROOT / CASE_FILE)

    for sort in (THANKS, *NO_BAD_SORTS):
        assert any(case.sort == sort for case in cases), sort
    for case in cases:
        verdicts = {expected.verdict for expected in case.expect}
        if case.sort == THANKS:
            assert "bad" in verdicts, case.id
        elif case.sort in NO_BAD_SORTS:
            assert "bad" not in verdicts, case.id


def exchange(name: str, **marks: bool) -> dict[str, Any]:
    return {
        "question": f"Question {name}?",
        "answer": f"Answer {name}.",
        "spoken": False,
        "interrupted": False,
    } | marks


def reading_case(case_id: str, *bad: int, exchanges: int = 3) -> dict[str, Any]:
    """A case that expects `bad` for the answers given."""
    return {
        "id": case_id,
        "sort": "joke",
        "exchanges": [exchange(f"{case_id}-{number}") for number in range(1, exchanges + 1)],
        "expect": [{"answer": answer, "verdict": "bad"} for answer in bad],
    }


def reading(
    *bad: int, good: tuple[int, ...] = (), tokens: tuple[int, int] = CALL_TOKENS
) -> dict[str, Any]:
    """A reply that judges these answers, each by the exchange after it."""
    findings: list[dict[str, Any]] = [
        {
            "answer": answer,
            "verdict": verdict,
            "kind": "corrected" if verdict == "bad" else "thanked",
            "reasons": [],
            "sign": answer + 1,
        }
        for verdict, answers in (("bad", bad), ("good", good))
        for answer in answers
    ]
    return words(json.dumps({"findings": findings, "conversation": "It went so."}), tokens)


@pytest.fixture
def folder(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    monkeypatch.setenv("SPEAKER_LLM_MODEL", MODEL)
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(clean_env / "data"))
    (clean_env / "evals").mkdir()
    return clean_env


def write_cases(folder: Path, *cases: dict[str, Any]) -> None:
    (folder / CASE_FILE).write_text(yaml.safe_dump({"cases": list(cases)}), encoding="utf-8")


def use_model(monkeypatch: pytest.MonkeyPatch, *replies: Reply) -> FakeClaude:
    claude = FakeClaude(*replies)
    monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)
    return claude


# RDEV-AC3, RDEV-AC5, RDEV-AC7, AC 5, AC 12
def test_reading_eval_reads_each_case_as_the_home_does_and_leaves_nothing(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("GITHUB_ISSUES_TOKEN", "github-fake-token")  # gitleaks:allow
    sent: list[object] = []
    monkeypatch.setattr(urllib.request, "urlopen", lambda *args, **kwargs: sent.append(args))
    cut = reading_case("cut", exchanges=2)
    cut["exchanges"][0] |= {"spoken": True, "interrupted": True}
    write_cases(folder, cut, reading_case("plain", 1, exchanges=2))
    claude = use_model(monkeypatch, reading(), reading(1))

    assert cli.main(["reading-eval"]) == 0

    assert capsys.readouterr().out.splitlines() == [
        "Read: 2",
        "Wrong bad: none",
        "Missed bad: none",
        "No result: none",
        "Cost: $0.0200",
    ]
    assert [request["model"] for request in claude.requests] == [MODEL, MODEL]
    first, second = (json.loads(one["messages"][0]["content"]) for one in claude.requests)
    assert first["exchanges"] == [
        {"number": 1} | exchange("cut-1", spoken=True, interrupted=True),
        {"number": 2} | exchange("cut-2"),
    ]
    assert [one["question"] for one in second["exchanges"]] == [
        "Question plain-1?",
        "Question plain-2?",
    ]
    assert not [path for path in (folder / "data").rglob("*") if path.is_file()]
    assert sent == []


# RDEV-AC4, AC 12
def test_reading_eval_lists_wrong_and_missed_bad_verdicts_apart(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    good_expected = reading_case("good-expected")
    good_expected["expect"] = [{"answer": 1, "verdict": "good"}]
    write_cases(
        folder,
        reading_case("wrong"),
        reading_case("missed", 1, 2),
        good_expected,
        reading_case("cut-off", 2),
        reading_case("unreachable"),
    )
    use_model(
        monkeypatch,
        reading(2),
        reading(1, good=(2,)),
        reading(1),
        message([text("{")], "max_tokens", CALL_TOKENS),
        httpx.ConnectError("no connection"),
    )

    assert cli.main(["reading-eval"]) == 1

    assert capsys.readouterr().out.splitlines() == [
        "Read: 5",
        "Wrong bad: wrong (answer 2), good-expected (answer 1)",
        "Missed bad: missed (answer 2), cut-off (answer 2)",
        "No result: cut-off, unreachable",
        # Four replies state tokens (the cut-off one too); the unreachable call adds nothing.
        "Cost: $0.0400",
    ]


# RDEV-AC7, AC 5
def test_reading_eval_says_that_the_cost_is_not_known_for_a_model_with_no_price(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("SPEAKER_LLM_MODEL", UNPRICED)
    write_cases(folder, reading_case("plain"))
    use_model(monkeypatch, reading())

    assert cli.main(["reading-eval"]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert lines[-1] == f"Cost: not known (no price is held for {UNPRICED})"


# RDEV-AC7
def test_reading_eval_counts_no_cost_for_a_failed_call(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    write_cases(folder, reading_case("unreachable"))
    use_model(monkeypatch, httpx.ConnectError("no connection"))

    assert cli.main(["reading-eval"]) == 1

    assert capsys.readouterr().out.splitlines()[-1] == "Cost: $0.0000"


# RDEV-AC3: a long case is read from its latest exchanges, as in the home.
def test_reading_eval_reads_the_latest_exchanges_of_a_long_case(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    write_cases(folder, reading_case("long", 3, exchanges=22))
    claude = use_model(monkeypatch, reading(1))  # the case's third answer

    assert cli.main(["reading-eval"]) == 0

    given = json.loads(claude.requests[0]["messages"][0]["content"])["exchanges"]
    assert len(given) == 20
    assert given[0]["question"] == "Question long-3?"
    assert "Missed bad: none" in capsys.readouterr().out


def test_reading_eval_without_the_api_key_exits_2(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # RDEV-AC3
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    write_cases(folder, reading_case("plain"))
    claude = use_model(monkeypatch)

    assert cli.main(["reading-eval"]) == 2

    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err
    assert claude.requests == []


@pytest.mark.parametrize(
    "content",
    [
        None,  # no file
        "cases: [",  # not YAML
        yaml.safe_dump({"cases": [reading_case("twice"), reading_case("twice")]}),
        yaml.safe_dump({"cases": [reading_case("short", exchanges=1)]}),
        yaml.safe_dump({"cases": [reading_case("no-such-answer", 4)]}),
        yaml.safe_dump({"cases": [reading_case("judged-twice", 1, 1)]}),
    ],
)
def test_reading_eval_with_a_file_it_cannot_load_exits_2_and_names_it(
    folder: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    content: str | None,
) -> None:
    # RDEV-AC3
    if content is not None:
        (folder / CASE_FILE).write_text(content, encoding="utf-8")
    claude = use_model(monkeypatch)

    assert cli.main(["reading-eval"]) == 2

    assert str(CASE_FILE) in capsys.readouterr().err
    assert claude.requests == []


# RDEV-AC4: the page on evaluations is where the cases and the report are read about.
def test_the_page_on_evaluations_describes_the_cases_and_the_report() -> None:
    page = (REPO_ROOT / "evals" / "README.md").read_text(encoding="utf-8")
    # The page has check cases too, with fields of the same names.
    section = page.split("\n## Conversation cases\n")[1].split("\n## ")[0]

    for needed in (
        "conversation-readings.yaml",
        "uv run homespeaker reading-eval",
        "`id`",
        "`sort`",
        "`exchanges`",
        "`question`",
        "`answer`",
        "`spoken`",
        "`interrupted`",
        "`expect`",
        "`verdict`",
        "`Read`",
        "`Wrong bad`",
        "`Missed bad`",
        "`No result`",
    ):
        assert needed in section


# A fresh interpreter: the tests above have loaded the evaluation into this one.
_SERVICES = """
import sys
import homespeaker.brain.service
import homespeaker.gateway.service
import homespeaker.telegram.bot
print("loaded:", "homespeaker.reading.evaluation" in sys.modules)
"""


# RDEV-AC6, AC 12
def test_neither_the_checks_nor_a_service_runs_the_evaluation() -> None:
    done = subprocess.run(
        [sys.executable, "-c", _SERVICES], capture_output=True, text=True, check=True, timeout=60
    )
    assert "loaded: False" in done.stdout

    checks = [REPO_ROOT / "Makefile", *(REPO_ROOT / ".github/workflows").glob("*.yml")]
    for path in checks:
        assert "reading-eval" not in path.read_text(encoding="utf-8"), path.name
