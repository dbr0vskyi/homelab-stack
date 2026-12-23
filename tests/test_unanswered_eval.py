"""Tests of `case-check-evaluation.spec.md`: the check cases and `homespeaker case-eval`.

The model is replaced at HTTP level, so no test asks the real one.
"""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path
from typing import Any

# The SDK is built on `httpx2`, the successor of `httpx`.
import httpx2 as httpx
import pytest
import yaml

from homespeaker import agent, cli
from homespeaker.unanswered.evaluation import load_cases
from tests.conftest import REPO_ROOT
from tests.test_agent import API_KEY, FakeClaude, Reply, message, text, words

MODEL = "claude-test-model"
CASE_FILE = Path("evals/case-checks.yaml")


def test_the_repository_holds_enough_check_cases_of_every_kind() -> None:
    # CEV-AC1, AC 13
    cases = load_cases(REPO_ROOT / CASE_FILE)

    assert len(cases) >= 30
    assert len({case.id for case in cases}) == len(cases)
    for case in cases:
        assert case.question.strip()
        assert case.answer.strip()
        assert case.expect.answered or case.expect.ability is not None
    # CEV-AC2, AC 13
    assert {case.kind for case in cases} == {
        "answered",
        "honest no",
        "refusal",
        "half answer",
        "misheard",
        "misheard stop",
        "contradicted",
    }


def test_the_repository_holds_check_cases_of_contradicted_answers() -> None:
    # CEV-AC11, AC 2
    cases = [
        case
        for case in load_cases(REPO_ROOT / CASE_FILE)
        if case.expect.cause == "contradicted by a tool"
    ]

    assert len(cases) >= 3
    for case in cases:
        assert not case.expect.answered
        assert case.kind == "contradicted"
        assert case.tools


def test_the_repository_s_misunderstandings_name_their_cause() -> None:
    # CEV-AC12, AC 2
    cases = load_cases(REPO_ROOT / CASE_FILE)

    named = {case.id for case in cases if case.expect.cause == "misunderstood"}
    misheard = {
        case.id
        for case in cases
        if case.kind in ("misheard", "misheard stop") and not case.expect.answered
    }

    assert named == misheard
    assert len(named) >= 9
    assert "misheard-stop-unknown" in named


def check_case(
    case_id: str, ability: str | None = None, cause: str | None = None, **more: object
) -> dict[str, Any]:
    """A case expected answered, or not answered when an ability is given."""
    expect: dict[str, Any] = {"answered": ability is None}
    if ability is not None:
        expect["ability"] = ability
    if cause is not None:
        expect["cause"] = cause
    return {
        "id": case_id,
        "kind": "answered" if ability is None else "refusal",
        "question": f"Question of {case_id}?",
        "answer": f"Answer of {case_id}.",
        "expect": expect,
    } | more


def verdict(ability: str | None = None, cause: str = "could not help") -> dict[str, Any]:
    reply = {
        "answered": ability is None,
        "cause": None if ability is None else cause,
        "ability": ability,
        "explanation": "",
    }
    return words(json.dumps(reply))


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


# CEV-AC3, CEV-AC4, CEV-AC5, AC 13, AC 4
def test_case_eval_checks_each_case_as_the_home_does_and_leaves_nothing(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("GITHUB_ISSUES_TOKEN", "github-fake-token")  # gitleaks:allow
    sent: list[object] = []
    monkeypatch.setattr(urllib.request, "urlopen", lambda *args, **kwargs: sent.append(args))
    earlier = {"question": "Earlier question?", "answer": "Earlier answer."}
    tools = [{"name": "tram_departures", "result": "Line 4 in 3 minutes."}]
    full_case = check_case("full", earlier=earlier, tools=tools, spoken=True)
    write_cases(folder, check_case("plain"), full_case)
    claude = use_model(monkeypatch, verdict(), verdict())

    # CEV-AC4, AC 13: nothing to report
    assert cli.main(["case-eval"]) == 0

    out = capsys.readouterr().out
    assert "Checked: 2" in out
    for heading in ("Misses", "Wrongly found", "Wrong abilities", "Wrong causes", "No verdict"):
        assert f"{heading}: none" in out
    # CEV-AC3, AC 13
    assert [request["model"] for request in claude.requests] == [MODEL, MODEL]
    plain, full = (json.loads(request["messages"][0]["content"]) for request in claude.requests)
    assert plain == {
        "earlier": None,
        "question": "Question of plain?",
        "spoken": False,
        "tools": [],
        "answer": "Answer of plain.",
    }
    assert full == {
        "earlier": earlier,
        "question": "Question of full?",
        "spoken": True,
        "tools": tools,
        "answer": "Answer of full.",
    }
    # CEV-AC5, AC 13: no case, no journal entry, no request to GitHub
    assert not [path for path in (folder / "data").rglob("*") if path.is_file()]
    assert sent == []


def test_case_eval_tells_the_check_when_the_tool_calls_are_not_known(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # CEV-AC3, AC 5, AC 4
    write_cases(folder, check_case("unknown", tools_unknown=True), check_case("known"))
    claude = use_model(monkeypatch, verdict(), verdict())

    assert cli.main(["case-eval"]) == 0

    unknown, known = (json.loads(request["messages"][0]["content"]) for request in claude.requests)
    assert unknown == {
        "earlier": None,
        "question": "Question of unknown?",
        "spoken": False,
        "tools": None,
        "tools_incomplete": True,
        "answer": "Answer of unknown.",
    }
    assert known == {
        "earlier": None,
        "question": "Question of known?",
        "spoken": False,
        "tools": [],
        "answer": "Answer of known.",
    }


def test_the_repository_holds_check_cases_of_the_smart_agent_s_answers() -> None:
    # CEV-AC6, AC 5
    cases = [case for case in load_cases(REPO_ROOT / CASE_FILE) if case.id.startswith("smart-")]

    assert len(cases) >= 10
    for prefix in ("smart-web-", "smart-memory-", "smart-links-", "smart-reminder-"):
        assert any(case.id.startswith(prefix) for case in cases), prefix
    assert {"refusal", "half answer"} <= {case.kind for case in cases}
    web = [case for case in cases if case.id.startswith("smart-web-")]
    assert any(case.tools for case in web)
    assert any(case.tools_unknown for case in web)


def test_the_repository_holds_check_cases_of_asking_back_and_of_spoken_questions() -> None:
    # CEV-AC7, CEV-AC8, CEV-AC9, CEV-AC10, AC 3, AC 4
    cases = load_cases(REPO_ROOT / CASE_FILE)
    by_id = {case.id: case for case in cases}

    # `model_fields_set` holds the fields the file gave, not those left at their default.
    assert all("spoken" in case.model_fields_set for case in cases)
    assert {case.spoken for case in cases} == {True, False}
    assert by_id["ask-back-which-stop"].expect.answered
    assert not by_id["ask-back-named-stop"].expect.answered
    weather = by_id["misheard-weather-as-life"]
    assert weather.spoken
    assert not weather.expect.answered
    # Named, because older cases of this kind would satisfy a count of them.
    for case_id in ("misheard-shopping-as-chopping", "misheard-lights-as-lice"):
        misheard = by_id[case_id]
        assert misheard.spoken
        assert misheard.kind == "misheard"
        assert not misheard.expect.answered
    unusual = [case for case in cases if case.id.startswith("unusual-place-")]
    assert len(unusual) >= 2
    assert all(case.spoken and case.expect.answered for case in unusual)
    lists = [case for case in cases if case.id.startswith("smart-list-")]
    assert all(case.spoken and case.expect.answered for case in lists)
    assert any(case.tools and not case.tools_unknown for case in lists)
    assert any(case.tools_unknown for case in lists)


def test_the_repository_holds_check_cases_of_feature_requests() -> None:
    # CEV-AC14, AC 7
    cases = [case for case in load_cases(REPO_ROOT / CASE_FILE) if case.id.startswith("feature-")]

    assert len(cases) >= 4
    assert all("spoken" in case.model_fields_set and not case.tools for case in cases)
    offers = [case for case in cases if case.kind == "refusal"]
    assert {(case.spoken, case.expect.ability) for case in offers} >= {
        (True, "timers"),
        (False, "music"),
    }
    for case in offers:
        assert not case.expect.answered
        assert case.expect.cause is None
        assert "feature request" in case.answer
    noted = [case for case in cases if case.kind == "answered"]
    assert {case.spoken for case in noted} == {True, False}
    for case in noted:
        assert case.expect.answered
        assert case.earlier is not None
        assert "feature request" in case.earlier.answer


def test_case_eval_checks_the_whole_case_file_of_the_repository(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # CEV-AC4, AC 6, support only: the model is a fake that gives each expected verdict, so this
    # shows that the command checks every case, not how the real model judges them.
    # The criterion is the operator's measurement, 3 runs with the real model.
    # It supports AC 5 of asking-back in the same way: that measurement is the operator's.
    (folder / CASE_FILE).write_bytes((REPO_ROOT / CASE_FILE).read_bytes())
    cases = load_cases(folder / CASE_FILE)
    replies = (
        verdict(case.expect.ability, case.expect.cause or "could not help") for case in cases
    )
    claude = use_model(monkeypatch, *replies)

    assert cli.main(["case-eval"]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert f"Checked: {len(cases)}" in lines
    assert len(claude.requests) == len(cases)
    sent = [json.loads(request["messages"][0]["content"]) for request in claude.requests]
    assert [given["spoken"] for given in sent] == [case.spoken for case in cases]
    assert sum(case.id.startswith("smart-") for case in cases) >= 10
    assert "Misses: none" in lines
    assert "Wrongly found: none" in lines
    assert "Wrong causes: none" in lines


def test_case_eval_lists_each_wrong_cause(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # CEV-AC13, AC 2
    write_cases(
        folder,
        check_case("cause-only", "weather", "contradicted by a tool"),
        check_case("both", "music", "contradicted by a tool"),
        check_case("unnamed", "news"),
    )
    use_model(
        monkeypatch,
        verdict("weather"),
        verdict("news"),
        verdict("news", "misunderstood"),
    )

    assert cli.main(["case-eval"]) == 1

    lines = capsys.readouterr().out.splitlines()
    wrong = "(expected contradicted by a tool, got could not help)"
    assert f"Wrong causes: cause-only {wrong}, both {wrong}" in lines
    assert "Wrong abilities: both (expected music, got news)" in lines

    # A wrong cause alone fails the run.
    write_cases(folder, check_case("cause-only", "weather", "contradicted by a tool"))
    use_model(monkeypatch, verdict("weather"))

    assert cli.main(["case-eval"]) == 1


def test_case_eval_lists_what_the_check_got_wrong(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # CEV-AC4, AC 13
    write_cases(
        folder,
        check_case("missed", "weather"),
        check_case("wrongly-found"),
        check_case("other-ability", "music"),
        check_case("cut-off"),
        check_case("unreachable"),
        check_case("right", "news"),
    )
    use_model(
        monkeypatch,
        verdict(),
        verdict("timers"),
        verdict("news"),
        message([text("{")], "max_tokens"),
        httpx.ConnectError("no connection"),
        verdict("news"),
    )

    assert cli.main(["case-eval"]) == 1

    lines = capsys.readouterr().out.splitlines()
    assert "Checked: 6" in lines
    assert "Misses: missed" in lines
    assert "Wrongly found: wrongly-found" in lines
    assert "Wrong abilities: other-ability (expected music, got news)" in lines
    assert "No verdict: cut-off, unreachable" in lines


def test_case_eval_without_the_api_key_exits_2(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    write_cases(folder, check_case("plain"))
    claude = use_model(monkeypatch)

    assert cli.main(["case-eval"]) == 2

    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err
    assert claude.requests == []


@pytest.mark.parametrize(
    "content",
    [
        None,  # no file
        "cases: [",  # not YAML
        yaml.safe_dump({"cases": [check_case("twice"), check_case("twice")]}),
        yaml.safe_dump({"cases": [check_case("plain", expect={"answered": False})]}),
        # An answered case with a cause, and a cause that no check gives.
        yaml.safe_dump(
            {"cases": [check_case("plain", expect={"answered": True, "cause": "misunderstood"})]}
        ),
        yaml.safe_dump({"cases": [check_case("plain", "weather", "failed")]}),
    ],
)
def test_case_eval_with_a_file_it_cannot_load_exits_2_and_names_it(
    folder: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    content: str | None,
) -> None:
    if content is not None:
        (folder / CASE_FILE).write_text(content, encoding="utf-8")
    claude = use_model(monkeypatch)

    assert cli.main(["case-eval"]) == 2

    assert str(CASE_FILE) in capsys.readouterr().err
    assert claude.requests == []
