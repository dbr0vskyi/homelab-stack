"""Tests for `homespeaker eval` (agent-evaluation.spec.md, AEV-B1 to AEV-B11).

The model is replaced by replacing `agent.make_client`, and each test writes a
small case file of its own where the command looks for suites.
"""

from __future__ import annotations

import hashlib
import json
import logging
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import UTC, datetime, tzinfo
from pathlib import Path
from typing import Any

# The SDK is built on `httpx2`, the successor of `httpx`.
import httpx2 as httpx
import pytest
from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export import SpanExporter, SpanExportResult
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from homespeaker import agent, prompts, tracing
from homespeaker.agent_evaluation import PRICES
from homespeaker.brain.client import Reply as BrainReply
from homespeaker.cli import EXIT_BAD_SETTINGS, EXIT_OK, main
from homespeaker.evaluation.report import Price
from homespeaker.fixed_trams import fixed_departures
from homespeaker.hand_over_tool import INSTRUCTION_LINE, ask_smart_agent
from homespeaker.settings import MASK
from homespeaker.trams.board import DepartureBoard
from tests.fake_feeds import FakeWeb
from tests.test_agent import API_KEY, FakeClaude, Reply, asks, message, text, use, words
from tests.test_brain_client import Recording, serving
from tests.test_tracing import PHOENIX_KEY

EXIT_FAILED = 1
MODEL = "claude-test-model"
CASES = """\
suite: voice-agent
cases:
  - id: greet
    question: Say hello.
    runs: 2
    expect:
      - contains: hello
  - id: part
    question: Say goodbye.
    runs: 1
    expect:
      - contains: bye
"""
MISHEARD = "suite: misheard\nprompts: [voice-agent, spoken-lines]\n" + CASES.removeprefix(
    "suite: voice-agent\n"
)
# Replies with which the three runs of `CASES` all pass.
PASSING = (words("hello"), words("hello"), words("bye"))
# At `DEAR`, a run that takes 1000 input tokens costs 1 dollar.
DEAR = Price(1000.0, 0.0)
DOLLAR_RUN = (1000, 0)


@pytest.fixture
def folder(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A working directory with a key, a model with a price and the small suite."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    monkeypatch.setenv("SPEAKER_LLM_MODEL", MODEL)
    monkeypatch.setitem(PRICES, MODEL, Price(1.0, 1.0))
    (clean_env / "evals").mkdir()
    (clean_env / "evals" / "golden.yaml").write_text(CASES, encoding="utf-8")
    return clean_env


def answer_with(monkeypatch: pytest.MonkeyPatch, *replies: Reply) -> FakeClaude:
    """Make the next command talk to a fake model that gives these replies."""
    claude = FakeClaude(*replies)
    monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)
    return claude


def report_in(folder: Path, name: str = "latest.json") -> dict[str, Any]:
    path = folder / "evals" / "reports" / name
    report: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return report


# AEV-AC1, AC 6
def test_each_case_takes_its_runs_in_turns_with_the_set_model(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A case without `runs`, which a suite runs three times.
    without_runs = (
        "  - id: thank\n    question: Say thanks.\n    expect:\n      - contains: thanks\n"
    )
    (folder / "evals" / "golden.yaml").write_text(CASES + without_runs, encoding="utf-8")
    claude = answer_with(monkeypatch, *PASSING, *[words("thanks")] * 3)

    assert main(["eval"]) == EXIT_OK

    asked = [request["messages"][0]["content"] for request in claude.requests]
    assert asked == ["Say hello."] * 2 + ["Say goodbye."] + ["Say thanks."] * 3
    assert {request["model"] for request in claude.requests} == {MODEL}


# AEV-AC1, AC 9
def test_a_case_gives_its_earlier_exchanges_to_the_turn(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (folder / "evals" / "golden.yaml").write_text(
        """\
suite: voice-agent
cases:
  - id: follow
    question: And after that?
    runs: 1
    earlier:
      - question: Say hello.
        answer: hello
    expect:
      - contains: bye
  - id: part
    question: Say goodbye.
    runs: 1
    expect:
      - contains: bye
""",
        encoding="utf-8",
    )
    claude = answer_with(monkeypatch, words("bye"), words("bye"))

    assert main(["eval"]) == EXIT_OK

    follow, part = (request["messages"] for request in claude.requests)
    assert follow == [
        {"role": "user", "content": "Say hello."},
        {"role": "assistant", "content": "hello"},
        {"role": "user", "content": "And after that?"},
    ]
    assert part == [{"role": "user", "content": "Say goodbye."}]


@pytest.mark.parametrize(
    ("last", "code", "verdict"),
    [("bye", EXIT_OK, "PASS part"), ("no", EXIT_FAILED, "FAIL part")],
    ids=["all pass", "one fails"],
)
# AEV-AC7, AEV-AC10, AC 6
def test_the_report_is_printed_and_written_and_gives_the_exit_code(
    folder: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    last: str,
    code: int,
    verdict: str,
) -> None:
    answer_with(monkeypatch, words("hello"), words("hello"), words(last))
    assert main(["eval"]) == code
    out = capsys.readouterr().out
    assert verdict in out
    cases = report_in(folder)["cases"]
    assert [case["id"] for case in cases] == ["greet", "part"]
    assert cases[1]["passed"] is (code == EXIT_OK)
    for failure in cases[1]["runs"][0]["failures"]:
        assert f"expected: {failure['expected']}" in out
        assert f"seen: {failure['seen']}" in out


# AEV-AC10, AC 6
def test_a_rejected_key_still_runs_every_case(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    refused = httpx.Response(401, json={"type": "error", "error": {"message": "no"}})
    claude = answer_with(monkeypatch, refused, refused, refused)
    assert main(["eval"]) == EXIT_FAILED
    assert len(claude.requests) == 3
    assert "the Claude API rejected the key" in capsys.readouterr().out


@pytest.mark.parametrize("fault", ["no case file", "broken case file", "no reports folder"])
# AEV-B1: without its cases and a place for the report, nothing is run.
def test_a_file_that_cannot_be_used_exits_2_with_no_run(
    folder: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    fault: str,
) -> None:
    cases = folder / "evals" / "golden.yaml"
    named = "evals/golden.yaml"
    if fault == "no case file":
        cases.unlink()
        named = "Unknown suite: voice-agent"
    elif fault == "broken case file":
        cases.write_text("suite: voice-agent\ncases: []\n", encoding="utf-8")
    else:
        (folder / "evals" / "reports").write_text("in the way", encoding="utf-8")
        named = "evals/reports"
    claude = answer_with(monkeypatch)
    assert main(["eval"]) == EXIT_BAD_SETTINGS
    captured = capsys.readouterr()
    assert named in captured.err
    assert captured.out == ""
    assert claude.requests == []


@pytest.mark.parametrize(
    ("last", "code"), [("bye", EXIT_OK), ("no", EXIT_FAILED)], ids=["pass", "fail"]
)
# AEV-AC10, AC 6
def test_a_report_that_cannot_be_written_keeps_the_verdict(
    folder: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    last: str,
    code: int,
) -> None:
    # A folder where the file should be.
    (folder / "evals" / "reports" / "latest.json").mkdir(parents=True)
    answer_with(monkeypatch, words("hello"), words("hello"), words(last))
    assert main(["eval"]) == code
    captured = capsys.readouterr()
    assert "greet" in captured.out
    assert "evals/reports/latest.json" in captured.err


# AEV-AC2, AC 8
def test_eval_without_the_api_key_exits_2_and_runs_no_case(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    claude = answer_with(monkeypatch)
    assert main(["eval"]) == EXIT_BAD_SETTINGS
    assert "Missing setting: ANTHROPIC_API_KEY" in capsys.readouterr().err
    assert claude.requests == []


# CFG-B5: a provider's error and a library's log line may both hold the key.
def test_eval_shows_no_key_in_its_output_logs_or_report(
    folder: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    refused = httpx.Response(500, json={"type": "error", "error": {"message": f"bad {API_KEY}"}})
    claude = answer_with(monkeypatch, refused, refused, refused)
    # Logged while the model call runs, as the SDK or a library under it would.
    claude.on_call = lambda: logging.getLogger("a.library").warning("calling with %s", API_KEY)

    assert main(["eval"]) == EXIT_FAILED

    captured = capsys.readouterr()
    report = (folder / "evals" / "reports" / "latest.json").read_text(encoding="utf-8")
    assert MASK in captured.out
    assert MASK in report
    assert f"calling with {MASK}" in caplog.messages
    assert API_KEY not in captured.out + captured.err + caplog.text + report


def evaluate_tools(monkeypatch: pytest.MonkeyPatch, *calls: dict[str, Any]) -> list[str]:
    """Run one evaluation whose first run calls these tools. Return their results."""
    claude = answer_with(monkeypatch, asks(*calls), *PASSING)
    main(["eval"])
    return [result["content"] for result in claude.results(1)]


# The task's description of the hand-over tool, line breaks included.
HAND_OVER_DESCRIPTION = """\
Look something up on the web with a slower and more thorough assistant.

Use it when the answer needs information that you do not surely know or that may have changed since you were trained: news, opening hours, prices, results, events, traffic, who holds an office now, someone's age, a product, a search or a comparison. Use it instead of saying that you do not know or cannot look something up.
Do not use it for what your other tools answer, for general knowledge, advice, ideas, sums or small talk, nor for doing something, such as music, lights, timers, reminders, messages, mail or a calendar: it cannot do that either.
It is slow and costly. Its answer is given to the person directly."""  # noqa: E501

# The line on speech recognition, as TURN-B40 quotes it.
SPEECH_LINE = (
    "The question was written down by speech recognition, which often puts a wrong word"
    " that sounds alike. When its words do not fit together, or name a thing that people"
    " do not speak of, take the everyday question that sounds the same: 'set the tie burr'"
    " is 'set the timer', 'a bed thyme story' is 'a bedtime story'. Answer that question"
    " without a word about the mistake. When you cannot tell what was meant, ask back in"
    " one short question. Take a question that makes sense just as it is written. Give a"
    " tool the name of a stop or place as it was heard, however odd it is."
)


# AEV-AC3, AC 11
def test_eval_offers_the_tools_of_ask_and_the_hand_over(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked = answer_with(monkeypatch, words())
    main(["ask", "What day is it?"])
    evaluated = answer_with(monkeypatch, *PASSING)
    main(["eval"])
    *of_ask, hand_over = evaluated.requests[0]["tools"]
    assert of_ask == asked.requests[0]["tools"]
    assert "weather" in [tool["name"] for tool in of_ask]
    assert hand_over["name"] == "ask_smart_agent"
    assert hand_over["input_schema"]["properties"] == {}
    assert hand_over["description"] == HAND_OVER_DESCRIPTION


# AEV-AC25, AC 11
def test_a_run_that_hands_over_ends_there_and_is_reported_as_handed_over(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (folder / "evals" / "golden.yaml").write_text(
        """\
suite: voice-agent
cases:
  - id: news
    question: What is in the news today?
    runs: 1
    expect:
      - handed_over: true
      - matches: '\\A\\Z'  # holds for an empty answer only
  - id: greet
    question: Say hello.
    runs: 1
    expect:
      - handed_over: false
""",
        encoding="utf-8",
    )
    # Words beside the call, which must not become the answer.
    hands_over = message(
        [text("Let me ask."), use("ask_smart_agent", {})], "tool_use", tokens=(1000, 100)
    )
    claude = answer_with(monkeypatch, hands_over, words("hello", tokens=(2000, 300)))

    assert main(["eval"]) == EXIT_OK

    # One model call for the handed-over run and one for the other.
    assert len(claude.requests) == 2
    report = report_in(folder)
    assert [case["passed"] for case in report["cases"]] == [True, True]
    [handed_over] = report["cases"][0]["runs"]
    assert (handed_over["input_tokens"], handed_over["output_tokens"]) == (1000, 100)
    assert (report["input_tokens"], report["output_tokens"]) == (3000, 400)


# AEV-AC29, AC 3, AC 4
def test_eval_runs_the_cases_of_the_named_suite_and_no_other(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (folder / "evals" / "other.yaml").write_text(
        """\
suite: travel
cases:
  - id: other
    question: Say thanks.
    runs: 1
    expect:
      - contains: thanks
""",
        encoding="utf-8",
    )
    # Names no suite: its cases are never run.
    (folder / "evals" / "sample.yaml").write_text(
        CASES.removeprefix("suite: voice-agent\n"), encoding="utf-8"
    )
    claude = answer_with(monkeypatch, words("thanks"))

    assert main(["eval", "travel"]) == EXIT_OK

    assert [request["messages"][0]["content"] for request in claude.requests] == ["Say thanks."]
    assert [case["id"] for case in report_in(folder)["cases"]] == ["other"]

    # With no suite named, the golden cases run.
    claude = answer_with(monkeypatch, *PASSING)

    assert main(["eval"]) == EXIT_OK

    asked = [request["messages"][0]["content"] for request in claude.requests]
    assert asked == ["Say hello.", "Say hello.", "Say goodbye."]


# AEV-AC32, AC 5
def test_an_unknown_suite_exits_2_and_lists_every_suite(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (folder / "evals" / "misheard.yaml").write_text(MISHEARD, encoding="utf-8")
    claude = answer_with(monkeypatch)

    assert main(["eval", "travel"]) == EXIT_BAD_SETTINGS

    error = capsys.readouterr().err
    assert "travel" in error
    assert "misheard" in error
    assert "voice-agent" in error
    assert claude.requests == []
    assert not (folder / "evals" / "reports" / "latest.json").exists()


@pytest.mark.parametrize("content", [None, "---\nnever closed\n"], ids=["missing", "unclosed"])
# PRM-B9: the evaluation fails before it asks a model.
def test_an_unreadable_voice_prompt_exits_2_with_no_run(
    folder: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    content: str | None,
) -> None:
    prompt = folder / "instructions.md"
    if content is not None:
        prompt.write_text(content, encoding="utf-8")
    monkeypatch.setitem(prompts.FILES, "voice-agent", str(prompt))
    earlier_report = folder / "evals" / "reports" / "suites" / "voice-agent.json"
    earlier_report.parent.mkdir(parents=True)
    earlier_report.write_text("an earlier report", encoding="utf-8")
    claude = answer_with(monkeypatch)

    assert main(["eval"]) == EXIT_BAD_SETTINGS

    assert "Cannot read the prompt voice-agent" in capsys.readouterr().err
    assert claude.requests == []
    # Nothing was run, so the report of the evaluation before is still there.
    assert earlier_report.read_text(encoding="utf-8") == "an earlier report"


# AEV-B39, AEV-AC45
def test_a_suite_with_a_prompt_that_is_not_measured_makes_no_model_call(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (folder / "evals" / "misheard.yaml").write_text(
        MISHEARD.replace("spoken-lines", "spoken_lines"), encoding="utf-8"
    )
    claude = answer_with(monkeypatch)

    assert main(["eval", "misheard"]) == EXIT_BAD_SETTINGS

    error = capsys.readouterr().err
    assert "misheard" in error
    assert "spoken_lines" in error
    assert claude.requests == []


# AEV-AC30, AC 24
def test_the_misheard_suite_sends_the_instructions_of_a_spoken_question(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (folder / "evals" / "misheard.yaml").write_text(MISHEARD, encoding="utf-8")
    claude = answer_with(monkeypatch, *PASSING)

    assert main(["eval", "misheard"]) == EXIT_OK

    # As the gateway sends for a spoken question that is no follow-up.
    spoken = prompts.load("voice-agent").text + f"{SPEECH_LINE}\n{INSTRUCTION_LINE}\n"
    assert [request["system"] for request in claude.requests] == [spoken] * 3


# AEV-AC8, AC 2
def test_the_fingerprint_covers_the_lines_of_a_spoken_question(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (folder / "evals" / "misheard.yaml").write_text(MISHEARD, encoding="utf-8")
    fingerprints = []
    for command in (["eval"], ["eval", "misheard"]):
        answer_with(monkeypatch, *PASSING)
        main(command)
        fingerprints.append(report_in(folder)["instructions_fingerprint"])
    assert None not in fingerprints
    assert fingerprints[0] != fingerprints[1]


# AEV-AC26, AEV-AC27, AC 11
def test_eval_sends_the_instructions_of_ask_and_asks_no_brain(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked = answer_with(monkeypatch, words())
    main(["ask", "What day is it?"])
    brain = Recording(BrainReply(text="Found.", spoken="Found."))
    # A home whose path is short enough for a Unix socket.
    with tempfile.TemporaryDirectory(prefix="hs-", dir="/tmp") as home:
        monkeypatch.setenv("HOME", home)
        evaluated = answer_with(monkeypatch, asks(use("ask_smart_agent", {})), *PASSING[1:])
        with serving(brain):
            main(["eval"])

    system = evaluated.requests[0]["system"]
    assert system == asked.requests[0]["system"]
    assert "ask_smart_agent" not in system
    assert "speech recognition" not in system
    assert brain.requests == []


def set_today(monkeypatch: pytest.MonkeyPatch, day: int) -> None:
    """Make the real clock say a day of June 2030."""

    class Clock(datetime):
        @classmethod
        def now(cls, tz: tzinfo | None = None) -> Clock:
            return cls(2030, 6, day, 8, 0, tzinfo=UTC)

    monkeypatch.setattr("homespeaker.clock.datetime", Clock)


# AEV-AC4, AEV-AC5, AC 6
def test_tools_answer_from_one_fixed_moment_and_fixed_tram_data(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = (
        use("current_date_and_time", {}, "toolu_1"),
        use("tram_departures", {"stop": "lagiewniki"}, "toolu_2"),
    )
    set_today(monkeypatch, 1)
    first = evaluate_tools(monkeypatch, *calls)
    set_today(monkeypatch, 2)
    assert evaluate_tools(monkeypatch, *calls) == first

    assert first[0] == "Tuesday, 10 March 2026, 12:00"
    departure = json.loads(first[1])["departures"][0]
    assert (departure["line"], departure["departure_time"], departure["minutes_from_now"]) == (
        "8",
        "12:06",
        6,
    )


# AEV-AC6, AC 6; AC 9 of weather-tool
def test_eval_requests_no_tram_data(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(folder / "data"))
    web = FakeWeb(monkeypatch)
    results = evaluate_tools(
        monkeypatch,
        use("tram_departures", {"stop": "Wawel"}, "toolu_1"),
        use("weather", {"when": "now", "place": "Paris"}, "toolu_2"),
    )
    assert json.loads(results[0])["departures"]
    assert json.loads(results[1])["place"]["name"] == "Paris"
    assert web.requests == []


# AEV-AC22, AC 9
def test_eval_gives_the_same_fixed_weather_everywhere(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = (
        use("weather", {"when": "week"}, "toolu_1"),
        use("weather", {"when": "today", "place": "Gdansk"}, "toolu_2"),
        use("weather", {"when": "now", "place": "Atlantis"}, "toolu_3"),
    )
    set_today(monkeypatch, 1)
    without_position = evaluate_tools(monkeypatch, *calls)
    set_today(monkeypatch, 2)
    monkeypatch.setenv("SPEAKER_HOME_POSITION", "52.52,13.41")

    assert evaluate_tools(monkeypatch, *calls) == without_position

    week, gdansk, unknown = (json.loads(result) for result in without_position)
    assert week["today"] == "Tuesday"
    assert len(week["days"]) == 7
    assert gdansk["place"] == {
        "name": "Gdańsk",
        "region": "Pomeranian Voivodeship",
        "country": "Poland",
    }
    assert gdansk["blocks"]
    assert unknown == {"message": "No place of this name was found."}


# AEV-AC47, AC 7
def test_the_fixed_weather_feels_colder_than_it_is(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The fixed days are Warsaw days, so the tool must cut them in that zone.
    monkeypatch.setenv("SPEAKER_TIMEZONE", "Europe/Warsaw")

    results = evaluate_tools(
        monkeypatch,
        use("weather", {"when": "now"}, "toolu_1"),
        use("weather", {"when": "week"}, "toolu_2"),
        use("weather", {"when": "today"}, "toolu_3"),
    )

    present, week, today = (json.loads(result) for result in results)
    assert (present["temperature"], present["feels_like"]) == (6, 2)
    felt = {
        day["day"]: {key: value for key, value in day.items() if key.startswith("feels")}
        for day in week["days"]
    }
    assert {name: values for name, values in felt.items() if values} == {
        "Saturday": {"feels_lowest": -14, "feels_highest": -7}
    }
    [saturday] = [day for day in week["days"] if day["day"] == "Saturday"]
    assert (saturday["lowest"], saturday["highest"]) == (-8, -1)
    assert today["blocks"]
    assert not [key for block in today["blocks"] for key in block if key.startswith("feels")]


# AEV-AC9, AEV-AC11, AC 7
def test_compare_prints_what_changed_and_fails_on_a_newly_failing_case(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answer_with(monkeypatch, words("hello"), words("hello"), words("no"))
    main(["eval"])
    earlier = folder / "earlier.json"
    report = report_in(folder) | {"median_seconds": 100.0}
    earlier.write_text(json.dumps(report), encoding="utf-8")
    capsys.readouterr()

    answer_with(monkeypatch, words("no"), words("no"), words("bye"))
    assert main(["eval", "--compare", "earlier.json"]) == EXIT_FAILED
    lines = capsys.readouterr().out.splitlines()
    assert "Compared with earlier.json:" in lines
    assert "Newly failing: greet" in lines
    assert "Newly passing: part" in lines
    assert any(line.startswith("Change in median time: -") for line in lines)


# AEV-AC11, AEV-B9, AC 7
def test_compare_with_the_latest_report_reads_the_earlier_run(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    command = ["eval", "--compare", "evals/reports/latest.json"]
    answer_with(monkeypatch, *PASSING)
    main(["eval"])
    capsys.readouterr()

    answer_with(monkeypatch, *PASSING)
    assert main(command) == EXIT_OK
    assert "Newly failing: none" in capsys.readouterr().out.splitlines()

    answer_with(monkeypatch, words("hello"), words("hello"), words("no"))
    assert main(command) == EXIT_FAILED
    assert "Newly failing: part" in capsys.readouterr().out.splitlines()


@pytest.mark.parametrize("content", [None, "not a report"], ids=["missing", "not a report"])
# AEV-AC44: with no earlier report there is nothing to compare with.
def test_an_unreadable_earlier_report_exits_2_with_no_run(
    folder: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    content: str | None,
) -> None:
    if content is not None:
        (folder / "earlier.json").write_text(content, encoding="utf-8")
    claude = answer_with(monkeypatch)
    assert main(["eval", "--compare", "earlier.json"]) == EXIT_BAD_SETTINGS
    assert "earlier.json" in capsys.readouterr().err
    assert claude.requests == []
    assert not (folder / "evals" / "reports" / "latest.json").exists()


# AEV-AC8, AC 11, AC 7
def test_the_report_names_the_model_and_fingerprints_the_instructions(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = [("first", "Be brief."), ("other", "Be brief."), ("first", "Be very brief.")]
    fingerprints = []
    for number, (purpose, instructions) in enumerate(files):
        path = folder / f"instructions-{number}.md"
        path.write_text(f"---\npurpose: {purpose}\n---\n{instructions}", encoding="utf-8")
        monkeypatch.setitem(prompts.FILES, "voice-agent", str(path))
        answer_with(monkeypatch, *PASSING)
        main(["eval"])
        report = report_in(folder)
        assert report["model"] == MODEL
        fingerprints.append(report["instructions_fingerprint"])
        assert report["instructions_fingerprint"].startswith(prompts.load("voice-agent").version)
    brief, same_text, very_brief = fingerprints
    assert brief == same_text != very_brief


# AEV-AC21
def test_the_report_gives_the_tokens_and_the_cost_of_a_known_model(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    replies = (words("hello", tokens=(1000, 100)), words("hello", tokens=(1000, 100)))
    # A turn of two model calls: both count.
    third = (asks(use("say_hello", {}), tokens=(1000, 100)), words("bye", tokens=(2000, 300)))
    monkeypatch.delitem(PRICES, MODEL)
    for model, cost in ((MODEL, None), ("claude-haiku-5-5", pytest.approx(0.0008))):
        monkeypatch.setenv("SPEAKER_LLM_MODEL", model)
        answer_with(monkeypatch, *replies, *third)
        main(["eval", "--no-limit"])
        report = report_in(folder)
        assert (report["input_tokens"], report["output_tokens"]) == (5000, 600)
        assert report["cost_dollars"] == cost
        shown = "price not known" if cost is None else "$0.0008"
        assert f"Tokens: 5000 in, 600 out ({shown})" in capsys.readouterr().out


# AEV-AC28, AC 5
def test_the_report_counts_a_long_call_alone_at_the_long_prices(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SPEAKER_LLM_MODEL", "claude-haiku-5-5")
    short = words("hello", tokens=(1000, 100))
    # The long call shares its turn with a short one.
    long = asks(use("say_hello", {}), tokens=(100_001, 100))
    answer_with(monkeypatch, short, short, long, words("bye", tokens=(2000, 300)))

    main(["eval"])

    at_long_prices = 100_001 * 0.50 + 100 * 2.50
    at_short_prices = 4000 * 0.10 + 500 * 0.50
    cost = (at_long_prices + at_short_prices) / 1_000_000
    assert report_in(folder)["cost_dollars"] == pytest.approx(cost)


# AEV-AC12, AC 4
# TRACE-AC1, AC 3
# TRACE-AC10, AC 3
def test_every_run_sends_one_trace_to_the_evaluations_project(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    exporter = InMemorySpanExporter()
    monkeypatch.setattr(tracing, "make_exporter", lambda settings: exporter)
    answer_with(monkeypatch, words("hello"), httpx.ConnectError("no route"), words("bye"))
    main(["eval"])
    spans = exporter.get_finished_spans()
    turns = [span for span in spans if span.name == "turn"]
    assert len(turns) == 3
    assert len({span.context.trace_id for span in turns if span.context}) == 3
    sources = [json.loads(str((span.attributes or {})["metadata"]))["source"] for span in turns]
    assert sources == ["evaluation"] * 3
    assert {span.resource.attributes["openinference.project.name"] for span in spans} == {
        "homespeaker-evaluation"
    }
    # Each is a trace of its own, in no session.
    assert [span.parent for span in turns] == [None] * 3
    assert not [span for span in spans if "session.id" in (span.attributes or {})]


# EREP-B18, EREP-B19, EREP-AC17, EREP-AC18, AC 13
def test_a_run_whose_model_call_fails_keeps_its_answered_calls_and_is_marked(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    exporter = InMemorySpanExporter()
    monkeypatch.setattr(tracing, "make_exporter", lambda settings: exporter)
    monkeypatch.setitem(PRICES, MODEL, DEAR)
    # The first run makes a tool call, and its second model request fails.
    replies = (
        asks(use("say_hello", {}), tokens=DOLLAR_RUN),
        httpx.ConnectError("no route"),
        words("hello"),
        words("bye"),
    )
    answer_with(monkeypatch, *replies)

    assert main(["eval"]) == EXIT_FAILED

    report = report_in(folder)
    failed, made = report["cases"][0]["runs"]
    assert (failed["input_tokens"], failed["output_tokens"]) == DOLLAR_RUN
    # One dollar for the answered call of the failed run, one cent for each other run.
    assert report["cost_dollars"] == pytest.approx(1.02)
    assert failed["model_unasked"] is True
    assert failed["error"].startswith("ModelCallError: ")
    assert made["model_unasked"] is False
    assert "could not be asked" in capsys.readouterr().out
    assert len([span for span in exporter.get_finished_spans() if span.name == "turn"]) == 3

    assert main(["eval-accept", "voice-agent"]) == EXIT_FAILED
    assert "could not be asked. Evaluate again" in capsys.readouterr().err
    assert not (folder / "evals" / "scores").exists()

    # The failed run's dollar counts toward the limit: without it a third run would start.
    answer_with(monkeypatch, *replies)
    main(["eval", "--limit", "1.005"])
    stopped = report_in(folder)
    assert stopped["stopped_at_limit"] is True
    assert sum(len(case["runs"]) for case in stopped["cases"]) == 2


# AEV-AC13, AC 3
def test_nothing_is_sent_without_the_phoenix_key(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    exporter = InMemorySpanExporter()
    monkeypatch.setattr(tracing, "make_exporter", lambda settings: exporter)
    answer_with(monkeypatch, *PASSING)
    assert main(["eval"]) == EXIT_OK
    assert exporter.get_finished_spans() == ()


class SlowExporter(SpanExporter):
    """A Phoenix that takes 3 seconds of the test's clock to accept a trace."""

    def __init__(self, pass_time: Callable[[float], None]) -> None:
        self.pass_time = pass_time

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        self.pass_time(3.0)
        return SpanExportResult.SUCCESS


# AEV-AC24, AC 5
def test_the_time_of_a_run_leaves_out_the_sending_of_its_trace(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    # Longer than any send here takes, so each one ends before `send_trace` returns.
    monkeypatch.setattr(tracing, "SEND_TIMEOUT_SECONDS", 30)
    # A clock that moves only when the test moves it. It replaces the clocks of the
    # `time` module, so a duration measured by any module of the program reads it.
    now = [0.0]

    def pass_time(seconds: float) -> None:
        now[0] += seconds

    monkeypatch.setattr(time, "monotonic", lambda: now[0])
    monkeypatch.setattr(time, "perf_counter", lambda: now[0])
    monkeypatch.setattr(tracing, "make_exporter", lambda settings: SlowExporter(pass_time))
    claude = answer_with(monkeypatch, *PASSING)
    claude.on_call = lambda: pass_time(1.0)

    assert main(["eval"]) == EXIT_OK

    report = report_in(folder)
    assert [run["seconds"] for case in report["cases"] for run in case["runs"]] == [1.0] * 3
    assert (report["median_seconds"], report["p95_seconds"]) == (1.0, 1.0)
    # 3 model calls of 1 second and 3 sends of 3 seconds: every trace was held.
    assert now[0] == 12.0


def fingerprint_of(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


# AEV-AC35, AC 6, AC 24
def test_the_report_fingerprints_the_prompts_of_its_suite(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (folder / "evals" / "misheard.yaml").write_text(MISHEARD, encoding="utf-8")

    def evaluate() -> tuple[dict[str, Any], dict[str, Any]]:
        reports = []
        for suite in ("voice-agent", "misheard"):
            answer_with(monkeypatch, *PASSING)
            main(["eval", suite])
            reports.append(report_in(folder))
        return reports[0], reports[1]

    voice, misheard = evaluate()

    own = prompts.load("voice-agent").fingerprint
    lines = fingerprint_of(f"{SPEECH_LINE}\n{INSTRUCTION_LINE}\n")
    assert (voice["suite"], misheard["suite"]) == ("voice-agent", "misheard")
    assert voice["prompts"] == {"voice-agent": own}
    assert misheard["prompts"] == {"voice-agent": own, "spoken-lines": lines}
    assert voice["models"] == misheard["models"] == {"SPEAKER_LLM_MODEL": MODEL}

    # An edit to the line on speech recognition.
    monkeypatch.setattr(
        "homespeaker.agent_evaluation.SPOKEN_LINES", ("Listen well.", INSTRUCTION_LINE)
    )
    voice_later, misheard_later = evaluate()

    assert voice_later["prompts"] == voice["prompts"]
    edited = fingerprint_of(f"Listen well.\n{INSTRUCTION_LINE}\n")
    assert misheard_later["prompts"] == {"voice-agent": own, "spoken-lines": edited}


# AEV-AC36, AC 6
def test_the_fingerprint_of_the_tools_follows_their_descriptions(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fingerprints = []
    for description in (None, None, "Ask somebody else."):
        if description is not None:
            monkeypatch.setattr(ask_smart_agent, "__doc__", description)
        answer_with(monkeypatch, *PASSING)
        main(["eval"])
        fingerprints.append(report_in(folder)["tools_fingerprint"])
    first, same, changed = fingerprints
    assert None not in fingerprints
    assert first == same != changed


def tool_calls_of_first_run(folder: Path) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = report_in(folder)["cases"][0]["runs"][0]["tool_calls"]
    return calls


# AEV-AC37, AC 6
def test_a_tool_call_of_the_report_holds_what_the_model_was_given(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def departures_with_a_key(stop: str, line: str | None) -> DepartureBoard:
        board = fixed_departures(stop, line)
        return replace(
            board, departures=tuple(replace(one, headsign=API_KEY) for one in board.departures)
        )

    monkeypatch.setattr("homespeaker.agent_evaluation.fixed_departures", departures_with_a_key)
    given = evaluate_tools(
        monkeypatch,
        use("current_date_and_time", {}, "toolu_1"),
        use("tram_departures", {"stop": "Wawel"}, "toolu_2"),
    )

    time_result, tram_result = (call["result"] for call in tool_calls_of_first_run(folder))
    assert time_result == given[0]
    assert API_KEY in given[1]
    assert tram_result == given[1].replace(API_KEY, MASK)


# AEV-AC37, AC 6
def test_a_result_that_no_model_call_held_is_null(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    earlier_reply = asks(use("current_date_and_time", {}, "toolu_1"))
    # The turn ends at this reply, so neither of its results reaches the model.
    hands_over = asks(
        use("ask_smart_agent", {}, "toolu_2"), use("current_date_and_time", {}, "toolu_3")
    )
    answer_with(monkeypatch, earlier_reply, hands_over, *PASSING[1:])

    main(["eval"])

    results = [call["result"] for call in tool_calls_of_first_run(folder)]
    assert results == ["Tuesday, 10 March 2026, 12:00", None, None]


@pytest.mark.parametrize(
    ("zone", "told"),
    [(None, "2026-03-10T12:00:00+01:00"), ("Asia/Tokyo", "2026-03-10T20:00:00+09:00")],
    ids=["default zone", "another zone"],
)
# AEV-AC38, AC 6
def test_every_run_is_dated_by_the_fixed_moment(
    folder: Path, monkeypatch: pytest.MonkeyPatch, zone: str | None, told: str
) -> None:
    if zone is not None:
        monkeypatch.setenv("SPEAKER_TIMEZONE", zone)
    for day in (1, 2):
        set_today(monkeypatch, day)
        answer_with(monkeypatch, *PASSING)
        main(["eval"])
        cases = report_in(folder)["cases"]
        assert [run["asked_at"] for case in cases for run in case["runs"]] == [told] * 3


def write_score(folder: Path, passed: dict[str, tuple[int, int]]) -> None:
    """A score of `voice-agent`: for each case, how many of how many runs passed."""
    score = {
        "suite": "voice-agent",
        "prompts": {"voice-agent": "0" * 64},
        "cases_fingerprint": "0" * 64,
        "tools_fingerprint": "0" * 64,
        "models": {"SPEAKER_LLM_MODEL": MODEL},
        "made_on": "2026-01-02",
        "cost_dollars": None,
        "reason": None,
        "cases": [
            {"id": case_id, "must_pass": False, "runs": runs, "passed": count}
            for case_id, (count, runs) in passed.items()
        ],
    }
    (folder / "evals" / "scores").mkdir(exist_ok=True)
    path = folder / "evals" / "scores" / "voice-agent.json"
    path.write_text(json.dumps(score), encoding="utf-8")


@pytest.mark.parametrize(
    ("score", "runs_of_greet"),
    [({"greet": (2, 2)}, 5), (None, 2), ({"part": (1, 1)}, 2)],
    ids=["did worse", "no score file", "case not in the score"],
)
# AEV-AC39, AC 18
def test_a_case_that_did_worse_than_its_accepted_score_runs_3_more_times(
    folder: Path,
    monkeypatch: pytest.MonkeyPatch,
    score: dict[str, tuple[int, int]] | None,
    runs_of_greet: int,
) -> None:
    if score is not None:
        write_score(folder, score)
    # The second run of `greet` fails.
    replies = [words("hello"), words("no")] + [words("hello")] * (runs_of_greet - 2)
    claude = answer_with(monkeypatch, *replies, words("bye"))

    assert main(["eval"]) == EXIT_FAILED

    assert len(claude.requests) == runs_of_greet + 1
    greet = report_in(folder)["cases"][0]
    assert len(greet["runs"]) == runs_of_greet
    assert greet["share_passed"] == (runs_of_greet - 1) / runs_of_greet


@pytest.mark.parametrize("content", ["not a score", '{"suite": "voice-agent"}', None])
# AEV-AC39, AC 18: a score that cannot be used must not be passed over in silence.
def test_a_file_that_is_no_score_exits_2_with_no_run(
    folder: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    content: str | None,
) -> None:
    path = folder / "evals" / "scores" / "voice-agent.json"
    if content is None:
        path.mkdir(parents=True)
    else:
        path.parent.mkdir()
        path.write_text(content, encoding="utf-8")
    claude = answer_with(monkeypatch)

    assert main(["eval"]) == EXIT_BAD_SETTINGS

    assert "evals/scores/voice-agent.json" in capsys.readouterr().err
    assert claude.requests == []


@pytest.mark.parametrize(
    ("options", "made", "code"),
    [
        ([], 2, EXIT_FAILED),
        (["--limit", "1"], 1, EXIT_FAILED),
        (["--limit", "3.5"], 3, EXIT_OK),
        (["--no-limit"], 3, EXIT_OK),
    ],
    ids=["2 dollars by default", "a lower limit", "a higher limit", "no limit"],
)
# AEV-AC40, AEV-AC41, AEV-AC43, AC 9
def test_no_run_starts_once_the_cost_limit_is_reached(
    folder: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    options: list[str],
    made: int,
    code: int,
) -> None:
    monkeypatch.setitem(PRICES, MODEL, DEAR)
    replies = [words("hello", tokens=DOLLAR_RUN)] * 2 + [words("bye", tokens=DOLLAR_RUN)]
    claude = answer_with(monkeypatch, *replies)

    assert main(["eval", *options]) == code

    assert len(claude.requests) == made
    assert report_in(folder)["stopped_at_limit"] is (made < 3)
    assert ("Stopped at the cost limit" in capsys.readouterr().out) is (made < 3)


@pytest.mark.parametrize(
    "options",
    [["--limit", "1", "--no-limit"], ["--limit", "inf"], ["--limit", "nan"], ["--limit", "much"]],
    ids=["both", "infinite", "not a number", "a word"],
)
# A limit that is no finite number, or that comes with --no-limit, is refused.
def test_a_limit_that_cannot_be_used_exits_2_with_no_run(
    folder: Path, monkeypatch: pytest.MonkeyPatch, options: list[str]
) -> None:
    claude = answer_with(monkeypatch)

    with pytest.raises(SystemExit) as stopped:
        main(["eval", *options])

    assert stopped.value.code == EXIT_BAD_SETTINGS
    assert claude.requests == []


# AEV-AC42, AEV-AC43, AC 9
def test_a_model_without_a_price_is_refused_unless_no_limit_is_asked(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delitem(PRICES, MODEL)
    claude = answer_with(monkeypatch, *PASSING)

    assert main(["eval"]) == EXIT_BAD_SETTINGS

    error = capsys.readouterr().err
    assert f"The price of {MODEL} is not known" in error
    assert "--no-limit" in error
    assert claude.requests == []

    assert main(["eval", "--no-limit"]) == EXIT_OK
    assert len(claude.requests) == 3


# AEV-AC34, AC 10
def test_each_suite_keeps_its_latest_report(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (folder / "evals" / "misheard.yaml").write_text(MISHEARD, encoding="utf-8")
    for suite in ("voice-agent", "misheard"):
        answer_with(monkeypatch, *PASSING)
        main(["eval", suite])

    assert report_in(folder, "suites/voice-agent.json")["suite"] == "voice-agent"
    assert report_in(folder, "suites/misheard.json")["suite"] == "misheard"
    assert report_in(folder)["suite"] == "misheard"


# AEV-AC34, AC 10: an evaluation that breaks off must leave nothing to accept.
def test_the_suites_earlier_report_is_removed_before_the_runs(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = folder / "evals" / "reports" / "suites" / "voice-agent.json"
    path.parent.mkdir(parents=True)
    path.write_text("an earlier report", encoding="utf-8")
    there: list[bool] = []
    claude = answer_with(monkeypatch, *PASSING)
    claude.on_call = lambda: there.append(path.exists())

    main(["eval"])

    assert there == [False] * 3


# AEV-AC34, AC 10
def test_a_suite_report_that_cannot_be_written_keeps_the_verdict(
    folder: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = folder / "evals" / "reports" / "suites" / "voice-agent.json"
    claude = answer_with(monkeypatch, *PASSING)
    # A folder where the file should be, made while the runs go on.
    claude.on_call = lambda: path.mkdir(exist_ok=True)

    assert main(["eval"]) == EXIT_OK

    assert "evals/reports/suites/voice-agent.json" in capsys.readouterr().err
    assert report_in(folder)["suite"] == "voice-agent"
