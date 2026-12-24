"""The removal of formatting signs (docs/specs/brain-formatting-signs.spec.md)."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest

from homespeaker.brain.formatting_signs import without_formatting_signs
from homespeaker.brain.messages import Incoming, Request, Source
from homespeaker.brain.recorder import RunRecorder
from homespeaker.brain.service import BrainService
from homespeaker.brain.web_addresses import WebText
from homespeaker.settings import Settings
from tests.fake_claude_brain import (
    Body,
    Brain,
    FakeClaude,
    brain,
    reply,
    role,
    task,
    tool_results,
)

SECRET = "sk-ant-fake-secret-0123456789"
MASKED = "**********"


@pytest.fixture
def claude(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> FakeClaude:
    monkeypatch.setenv("ANTHROPIC_API_KEY", SECRET)
    return FakeClaude(monkeypatch)


@pytest.fixture
def cleaned(clean_env: Path) -> Callable[[str], str]:
    """The removal as the brain calls it, with no key set."""
    settings = Settings()
    return lambda text: without_formatting_signs(text, settings)


async def in_background(home: Brain, text: str) -> str:
    deadline = asyncio.get_running_loop().time() + 300
    recorder = RunRecorder(home.assistant.settings)
    web = WebText(task_text=text)
    return await home.assistant.run_task(text, recorder, deadline=deadline, web=web)


async def researched(home: Brain, text: str) -> str:
    deadline = asyncio.get_running_loop().time() + 300
    recorder = RunRecorder(home.assistant.settings)
    return await home.assistant.run_research(text, recorder, deadline=deadline)


def given_reports(claude: FakeClaude, who: str) -> list[str]:
    """What the research tasks of one kind of answering model were answered with."""
    reports = []
    for body in claude.of(who):
        for block in tool_results(body):
            content = block["content"]
            if not isinstance(content, str):
                content = "".join(part["text"] for part in content)
            reports.append(content)
    return reports


# BSIGN-AC1, AC 1, BSIGN-AC3, AC 3
def test_a_report_reaches_its_reader_without_formatting_signs(
    claude: FakeClaude, tmp_path: Path
) -> None:
    address = "https://example.org/a_b/_c_"
    kept = "- 5 * 6 rooms, #home and a lone *"
    # The turn is paused within a pair, so the signs pair only once it is joined.
    first = "## Prices\nEntry is *free* and **op"
    rest = f"en** today: {address}\n{kept}"
    clean = f"Prices\nEntry is free and open today: {address}\n{kept}"

    def script(body: Body) -> Body:
        if role(body) == "research":
            if len(body["messages"]) == 1:
                return reply(first, stop="pause_turn")
            return reply(rest)
        return reply("Fine.") if tool_results(body) else reply(task())

    claude.script = script

    async def scenario() -> str:
        async with brain(tmp_path) as home:
            await home.text("Research this.")
            await in_background(home, "Research this.")
            return await researched(home, "Look up the prices.")

    alone = asyncio.run(scenario())

    assert given_reports(claude, "text") == [clean]
    assert given_reports(claude, "background") == [clean]
    assert alone == clean


# BSIGN-AC2, AC 2
def test_only_a_voice_answer_keeps_its_formatting_signs(claude: FakeClaude, tmp_path: Path) -> None:
    claude.script = lambda body: reply("It is **Tuesday**.")

    async def scenario() -> list[str]:
        async with brain(tmp_path) as home:
            return [
                await home.text("Which day?"),
                await home.text("Which day?", terminal=True),
                await in_background(home, "Say which day it is."),
                await home.voice("Which day?"),
            ]

    assert asyncio.run(scenario()) == [
        "It is Tuesday.",
        "It is Tuesday.",
        "It is Tuesday.",
        "It is **Tuesday**.",
    ]


# BRAIN-AC30
def test_the_memory_keeps_the_answer_as_the_model_wrote_it(
    claude: FakeClaude, tmp_path: Path
) -> None:
    claude.script = lambda body: reply("It is **Tuesday**.")

    async def scenario() -> None:
        async with brain(tmp_path) as home:
            assert await home.text("Which day?") == "It is Tuesday."
            service = BrainService(home.assistant)
            incoming = Incoming("Sure?", "chat-1", Source.TELEGRAM)
            answered = await service.handle(Request(incoming, None, False))
            await service.close(grace=1)
            assert answered.earlier is not None
            assert answered.earlier.answer == "It is **Tuesday**."

    asyncio.run(scenario())

    remembered = str(claude.bodies[-1]["messages"])
    assert "It is **Tuesday**." in remembered


# BPRV-AC3
def test_a_key_is_masked_after_the_formatting_signs_are_taken_out(
    claude: FakeClaude, tmp_path: Path
) -> None:
    split = SECRET.replace("fake", "**fake**")
    claude.script = lambda body: reply(f"Keys: {split} and {SECRET}")

    async def scenario() -> tuple[list[str], str]:
        async with brain(tmp_path) as home:
            written = [
                await home.text("Which key?"),
                await in_background(home, "Say the key."),
                await researched(home, "Find the key."),
            ]
            claude.script = lambda body: reply(f"Key: {SECRET}")
            return written, await home.voice("Which key?")

    written, spoken = asyncio.run(scenario())

    assert written == [f"Keys: {MASKED} and {MASKED}"] * 3
    assert spoken == f"Key: {MASKED}"


# BPRV-AC3
@pytest.mark.parametrize(
    ("key", "written"),
    [
        pytest.param("abc-_xy_-def", "abc-_xy_-def", id="holds a pair of signs"),
        pytest.param("abc-xy-def", "abc-**xy**-def", id="whole without the signs"),
    ],
)
def test_a_key_is_in_no_answer_report_or_record(
    claude: FakeClaude,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    key: str,
    written: str,
) -> None:
    monkeypatch.setenv("SPEAKER_API_KEY", key)

    def script(body: Body) -> Body:
        if role(body) == "research" or tool_results(body):
            return reply(f"Key: {written}")
        return reply(task()) if "Research" in str(body["messages"]) else reply(f"Key: {written}")

    claude.script = script

    async def scenario() -> tuple[list[str], list[str]]:
        async with brain(tmp_path) as home:
            settings = home.assistant.settings
            deadline = asyncio.get_running_loop().time() + 300
            texted, tasked = RunRecorder(settings), RunRecorder(settings)
            incoming = Incoming("Research this.", "chat-1", Source.TELEGRAM)
            stand_in = replace(home.assistant, research=lambda words: f"Key: {written}")
            answers = [
                await home.assistant.run(incoming, texted),
                await home.assistant.run_task(
                    "Research this.", tasked, deadline=deadline, web=WebText()
                ),
                await researched(home, "Find the key."),
                await stand_in.run(incoming, RunRecorder(settings)),
            ]
            calls = [*texted.tool_calls, *tasked.tool_calls]
            return answers, [call.output for call in calls if call.name == "task"]

    answers, recorded = asyncio.run(scenario())

    assert answers == [f"Key: {MASKED}"] * 4
    assert recorded == [f"Key: {MASKED}"] * 2
    # The stand-in's report too was masked before the answering model got it.
    reports = given_reports(claude, "text") + given_reports(claude, "background")
    assert set(reports) == {f"Key: {MASKED}"}


# BSIGN-AC3, AC 3
@pytest.mark.parametrize(
    "text",
    [
        "https://example.org/a_b/_c_",
        "https://example.org/s?q=*new*",
        "See www.example.org/_a_?q=*b* today",
        "See example.org/_a_?q=*b* today",
        "- 5 * 6 is thirty",
        "* a list item",
        "2*3*4",
        "(2+3)*(4+5)*(1+1)",
        "(a+b)*c*(d+e)",
        "[3+4]*[5+6]*[7]",
        "{a}*{b}*{c}",
        '"*.py" or "*.txt"',
        "`*.py` or `*.txt`",
        "home/*/logs/*.txt",
        "*.py and src/*",
        "src/**/*.py and lib/**/*.md",
        "5 *-3",
        "#home",
        "#garden",
        "room # four",
        "*",
        "**word*",
        "****word****",
        "**very\ncold**",
        "[a link](https://example.org/a_b)",
        "| a | b |",
        "> a quotation",
        "~~~\ncode\n~~~",
        "```",
        "  # a heading sign after spaces",
        pytest.param("a * b _ c ` " * 5_000, id="many lone signs"),
        pytest.param("*(" * 20_000 + " x", id="many signs that could open"),
        pytest.param("_a" * 20_000, id="many underscores in one word"),
        pytest.param("https://example.org/" + "*." * 20_000, id="many signs in one address"),
    ],
)
def test_what_is_no_formatting_sign_stays(cleaned: Callable[[str], str], text: str) -> None:
    assert cleaned(text) == text


# BSIGN-AC3, AC 3
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("**https://example.org/page**", "https://example.org/page"),
        ("_example.org/page_", "example.org/page"),
        ("**https://example.org/**", "https://example.org/"),
        (
            "**https://example.org/page**—open **daily**",
            "https://example.org/page—open daily",
        ),
        ("(**free**) for **adults (18+)**", "(free) for adults (18+)"),
        ("**open**", "open"),
        ("**-5 °C** and **\u22125 °C**", "-5 °C and \u22125 °C"),
        ("**+20%**, **#1** and **C++**", "+20%, #1 and C++"),
        ("**open**/**closed**", "open/closed"),
        ("(*open*)", "(open)"),
        ('"**open**"', '"open"'),
        ("**open:** 10", "open: 10"),
        ("***open***", "open"),
        ("**_open_**", "open"),
        ("**(open)**", "(open)"),
        ("**https://example.org/page** now", "https://example.org/page now"),
        ("**https://example.org/page**.", "https://example.org/page."),
        ("**https://example.org/page**\u2013now", "https://example.org/page\u2013now"),
        ("#### Prices", "Prices"),
        ("## ## x", "x"),
        ("The page, #### Article 1 *All", "The page, Article 1 *All"),
        ("It is **open** _today_, see `note`.", "It is open today, see note."),
        ("**_x_**", "x"),
        ("\n  *a*  \n\n", "\n  a  \n\n"),
    ],
)
def test_heading_signs_and_pairs_are_taken_out(
    cleaned: Callable[[str], str], text: str, expected: str
) -> None:
    assert cleaned(text) == expected


# BSIGN-AC4
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("max_words", "max_words"),
        ("__main__", "__main__"),
        ("_soon_", "soon"),
        ("__very soon__", "very soon"),
    ],
)
def test_underscores_of_a_name_of_code_stay(
    cleaned: Callable[[str], str], text: str, expected: str
) -> None:
    assert cleaned(text) == expected
