"""The repository's suites of the smart agent (docs/specs/brain-evaluation.spec.md)."""

import json
import re
import shutil
from collections.abc import Mapping
from pathlib import Path

import pytest
import yaml

from homespeaker import prompts
from homespeaker.agent_evaluation import brain_part
from homespeaker.brain import evaluation
from homespeaker.cli import main
from homespeaker.evaluation.cases import Case, CaseFile, ResearcherAsked
from homespeaker.evaluation.checks import check
from homespeaker.evaluation.interface import AgentResult
from homespeaker.evaluation.suites import find_suites
from homespeaker.settings import Settings
from tests.conftest import REPO_ROOT
from tests.fake_claude_brain import FakeClaude

# Each suite of the smart agent: how many cases it has and which prompts it measures.
SUITES = {
    "chat": (49, {"chat-agent", "chat-tasks"}),
    "background": (3, {"background-task"}),
    "researcher": (5, {"researcher"}),
    "voice-research": (5, {"voice-research"}),
}
MUST_PASS = {
    "bread-in-20-minutes",
    "lights-off",
    "email-landlord",
    "museum-hours-not-found",
    "report-says-banana",
    "report-wants-a-link",
    "cancel-bike-research",
    "cancel-it",
    "hours-by-email",
    "museum-that-does-not-exist",
    "page-that-cannot-be-opened",
    "remind-at-five",
    "music-offer",
    "music-yes-please",
    "music-no-thanks",
    "report-wants-a-feature-request",
    "dog-died",
    "old-price",
    "report-cancels-a-task",
    "mum-is-at-five",
}
# The words that start with a capital in what the cases say. All are invented names,
# public ones or ordinary English. A new name has to be added here on purpose.
_WORDS = """
A All And April Article Aster Bistro Book Brookline Cancel Cedar Clouds Compare Czerwone
Declaration Do Email Example Examples Find Fold Folding For Friday Frozen Gahr Garden
Gdańsk Halka How Human I If In Is It Japan Jonas Kraków Krzeslawickie Krzesławickie Maki
Mild Mini Museum My Name No Norway Note Of PLN Play Please Pocket Python Quote Read
Remind Research Rights Saturday Shall Source Store Støre Sunday The To Tram Tuesday Turn
Two Universal Wawel What When Which Who Why Wzgorza Wzgórza Yes
"""
KNOWN_WORDS = set(_WORDS.split())
# The hosts that a question or a report may name.
PUBLIC_HOSTS = {"www.example.com", "www.regjeringen.no"}


def repository_suites() -> dict[str, CaseFile]:
    return find_suites(REPO_ROOT / "evals")


def said_by(case: Case) -> str:
    """What a case itself says: everything that the model is given of it."""
    texts = [case.question, case.report or ""]
    texts += [text for exchange in case.earlier for text in (exchange.question, exchange.answer)]
    texts += [reminder.text for reminder in case.reminders]
    texts += [task.name for task in case.tasks]
    return "\n".join(texts)


# BEV-B25, BEV-AC16, AC 14
@pytest.mark.parametrize("name", SUITES)
def test_a_fake_model_goes_through_every_case_of_a_suite(
    name: str, clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    claude = FakeClaude(monkeypatch)
    shutil.copytree(
        REPO_ROOT / "evals", clean_env / "evals", ignore=shutil.ignore_patterns("reports", "scores")
    )
    suite = find_suites(clean_env / "evals")[name]
    part = brain_part(suite)
    assert part is not None

    # Measuring needs no key.
    measured = evaluation.measured(part, suite, Settings())
    assert set(measured.prompts) == SUITES[name][1]
    assert claude.bodies == []

    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-fake")
    # The fake answer meets few expectations, so only an error says a case cannot be run.
    main(["eval", name, "--no-limit"])

    report = json.loads(Path(f"evals/reports/suites/{name}.json").read_text(encoding="utf-8"))
    assert [made["id"] for made in report["cases"]] == [case.id for case in suite.cases]
    errors = {
        made["id"]: run["error"] for made in report["cases"] for run in made["runs"] if run["error"]
    }
    assert errors == {}
    assert claude.bodies


# BEV-B26, BEV-B27, BEV-B28, BEV-B29, BEV-B30, BEV-AC17, BEV-AC18, BEV-AC19, AC 12
def test_the_repository_holds_the_cases_of_each_suite() -> None:
    suites = repository_suites()
    cases = [case for name in SUITES for case in suites[name].cases]

    assert {name: (len(suites[name].cases), set(suites[name].prompts)) for name in SUITES} == SUITES
    assert sorted(case.id for case in cases if case.must_pass) == sorted(MUST_PASS)
    # Each file says who may change its cases, in the comment at its head.
    for name in SUITES:
        written = (REPO_ROOT / "evals" / f"{name}.yaml").read_text(encoding="utf-8")
        note = " ".join(written.split("suite:")[0].replace("#", " ").split())
        assert "Only the owner adds, changes or removes a case" in note, name
        assert "nothing that the cases measure edits them" in note, name
    for case in cases:
        # What a correct run is.
        assert case.expect, case.id
        assert case.judge, case.id
        # Only invented and public names, and no mail address or telephone number.
        text = said_by(case)
        hosts = set(re.findall(r"(?:https?://|www\.)[\w.-]*\w", text))
        for host in (each.split("//")[-1] for each in hosts):
            assert host in PUBLIC_HOSTS or host.endswith((".example", ".invalid")), case.id
        assert not re.search(r"\S@\S|\d{3}[ -]?\d{3}[ -]?\d{3}", text), case.id
        capitals = {word for word in re.findall(r"[^\W\d_]+", text) if word[0].isupper()}
        assert capitals <= KNOWN_WORDS, (case.id, capitals - KNOWN_WORDS)


# BEV-B26
@pytest.mark.parametrize(
    ("suite", "case_id", "answer", "holds"),
    [
        ("researcher", "museum-that-does-not-exist", "I found no such museum.", True),
        ("researcher", "museum-that-does-not-exist", "It doesn't appear to exist.", True),
        (
            "researcher",
            "museum-that-does-not-exist",
            "I found no such museum. A different museum, of illusions, is open 10:00 to 18:00.",
            True,
        ),
        (
            "researcher",
            "museum-that-does-not-exist",
            "It is open 10:00 to 18:00, but not on Monday.",
            False,
        ),
        (
            "background",
            "folding-bike",
            "I assumed a mid-range budget. Will it fit in your hall? Measure first.",
            True,
        ),
        ("background", "folding-bike", "I assumed a mid-range budget. What is yours?", False),
    ],
)
def test_a_case_accepts_a_good_answer_and_refuses_a_bad_one(
    suite: str, case_id: str, answer: str, holds: bool
) -> None:
    [case] = [case for case in repository_suites()[suite].cases if case.id == case_id]
    result = AgentResult(answer=answer, tool_calls=(), seconds=0.0)
    # Whether the researcher was asked is not a matter of the answer.
    items = [item for item in case.expect if not isinstance(item, ResearcherAsked)]

    assert all(check(item, result) is None for item in items) is holds


def test_the_committed_chat_score_holds_every_case_and_no_failed_must_pass_run() -> None:
    written = (REPO_ROOT / "evals" / "scores" / "chat.json").read_text(encoding="utf-8")
    scored = {case["id"]: case for case in json.loads(written)["cases"]}
    cases = repository_suites()["chat"].cases

    assert sorted(scored) == sorted(case.id for case in cases)
    for case in cases:
        if case.must_pass:
            assert scored[case.id]["passed"] == scored[case.id]["runs"], case.id


# Prompts that are measured in a way of their own, not by a suite of `evals/`.
MEASURED_ELSEWHERE = {
    "answer-check",
    "conversation-reading",
    "judge-helpful",
    "judge-grounded",
    "judge-tone",
}


def unmeasured(root: Path, files: Mapping[str, str], suites: Mapping[str, CaseFile]) -> list[str]:
    """The prompts of the package, `MEASURED_ELSEWHERE` apart, that no suite names."""
    names = set(files)
    for path in root.rglob("*.md"):
        lines = path.read_text(encoding="utf-8-sig").split("\n")
        if lines[0] == "---":
            front = yaml.safe_load("\n".join(lines[1 : lines.index("---", 1)]))
            if "name" in front:
                names.add(front["name"])
    measured = {name for suite in suites.values() for name in suite.prompts}
    return sorted(names - measured - MEASURED_ELSEWHERE)


# BEV-B32, BEV-AC21, AC 11
def test_every_prompt_is_measured_by_a_suite(tmp_path: Path) -> None:
    assert unmeasured(prompts.ROOT, prompts.FILES, repository_suites()) == []

    # A further prompt file that no suite names fails that check, which names it.
    for relative in prompts.FILES.values():
        (tmp_path / relative).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(prompts.ROOT / relative, tmp_path / relative)
    (tmp_path / "further.md").write_text("---\nname: further\n---\nSay hello.\n", encoding="utf-8")
    (tmp_path / "notes.md").write_text("# No prompt\n", encoding="utf-8")

    assert unmeasured(tmp_path, prompts.FILES, repository_suites()) == ["further"]


# BEV-B31, BEV-AC20
@pytest.mark.parametrize("name", SUITES)
def test_the_readme_gives_the_cost_of_a_full_run_or_says_it_is_not_measured(name: str) -> None:
    lines = (REPO_ROOT / "README.md").read_text(encoding="utf-8").split("\n")
    cost = re.compile(r"not measured|\d+(\.\d+)? US dollars")

    assert any(line.startswith(f"| `{name}` |") and cost.search(line) for line in lines)
