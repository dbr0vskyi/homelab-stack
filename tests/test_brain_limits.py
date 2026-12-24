"""What one message may use and spend (brain-limits.spec.md)."""

from __future__ import annotations

import asyncio
import tempfile
from collections.abc import Awaitable, Callable, Iterator
from datetime import date, datetime, timedelta
from pathlib import Path

import httpx2
import pytest

from homespeaker.agent_evaluation import PRICES
from homespeaker.brain.client import Incoming, Reply, Source, ask
from homespeaker.brain.limits import (
    BOUNDS,
    TASK_SECONDS,
    LimitReached,
    answering_closing_after,
    closing_after_cost,
    most_cost,
)
from homespeaker.brain.messages import Request
from homespeaker.brain.service import BrainService
from homespeaker.conversation import Exchange
from homespeaker.costs import calls_cost
from homespeaker.journal import Journal
from homespeaker.records import ToolCall
from homespeaker.settings import Settings
from homespeaker.trams.live import LIVE_URL
from homespeaker.trams.timetable import TIMETABLE_URL, WARSAW
from tests.fake_claude_brain import (
    Block,
    Body,
    Brain,
    FakeClaude,
    billed_most,
    brain,
    closing,
    found,
    moving_clock,
    refused_read,
    refused_use,
    reply,
    role,
    search,
    sent,
    service_on_socket,
    task,
    tool_names,
    tool_results,
    use,
)
from tests.fake_feeds import FakeWeb, live_feed, timetable_zip
from tests.test_brain_tasks import (
    COULD_NOT_DO,
    Gate,
    about,
    arrives,
    asked,
    chat_and_tasks,
    current,
    left,
    of_task,
    settled,
    start,
    tasks_kept,
    until,
)

AT_LIMIT = "A limit was reached, so this answer may be incomplete."


def journalled_costs() -> list[float]:
    """What each entry of the journal cost."""
    today = date.today()
    entries = Journal(Settings()).read(today - timedelta(days=1), today + timedelta(days=1))
    return [calls_cost(entry.usage) for entry in entries]


@pytest.fixture
def claude(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> FakeClaude:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-fake")
    return FakeClaude(monkeypatch)


@pytest.fixture
def socket_home(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """A home folder whose path is short enough for a Unix socket."""
    with tempfile.TemporaryDirectory(prefix="hs-", dir="/tmp") as folder:
        monkeypatch.setenv("HOME", folder)
        yield


def run(folder: Path, steps: Callable[[Brain], Awaitable[object]]) -> None:
    async def scenario() -> None:
        async with brain(folder) as home:
            await steps(home)

    asyncio.run(scenario())


def keeps_asking(body: Body) -> Body:
    """Every agent asks for a tool for as long as it may."""
    if closing(body):
        return reply(f"Closing words of {role(body)}.")
    if role(body) == "research":
        return reply(search(), found(), stop="pause_turn")
    return reply(use("current_date_and_time", call=str(len(body["messages"]))))


def assert_closing(body: Body, output: int) -> None:
    last = body["messages"][-1]
    assert last["role"] == "user"
    assert "could not be checked" in str(last["content"])
    assert body["max_tokens"] <= output


# BLIM-AC1, BLIM-AC16, BLIM-AC11
def test_the_twelfth_text_request_closes_and_leaves_nothing_in_memory(
    claude: FakeClaude, tmp_path: Path
) -> None:
    claude.script = keeps_asking
    answers: list[str] = []

    async def steps(home: Brain) -> None:
        answers.append(await home.text("Go on."))
        claude.script = lambda body: reply("Again.")
        await home.text("Next.")

    run(tmp_path, steps)

    first_run = claude.bodies[:-1]
    assert len(first_run) == 12
    assert [closing(body) for body in first_run] == [False] * 11 + [True]
    assert tool_names(first_run[-1]) == tool_names(first_run[0])
    assert answers == ["Closing words of text."]
    assert_closing(first_run[-1], 4_000)
    assert all(body["max_tokens"] <= 8_000 for body in claude.bodies)
    assert "could not be checked" not in sent(claude.bodies[-1])


# BLIM-AC1
def test_a_summary_counts_among_the_twelve_requests(claude: FakeClaude, tmp_path: Path) -> None:
    summary = {"input_tokens": 777, "output_tokens": 20}  # a number no other request is billed
    replies: list[Reply] = []

    async def steps(home: Brain) -> None:
        claude.script = lambda body: reply("Fine.")
        # Sized so that the chat, instructions included, is summarized once in the run.
        for number in range(6):
            await home.text(f"note-{number} " + "word " * 3_400)
        claude.bodies.clear()
        claude.script = lambda body: (
            reply("SUMMARY", usage=summary) if role(body) == "summary" else keeps_asking(body)
        )
        service = BrainService(home.assistant)
        incoming = Incoming("Go on.", "chat-1", Source.TELEGRAM)
        replies.append(await service.handle(Request(incoming)))
        await service.close()

    run(tmp_path, steps)

    assert claude.of("summary")
    assert len(claude.bodies) == 12
    assert closing(claude.bodies[-1])
    # The reply holds every request, the summary's included (BREC-B1).
    billed = [call.input_tokens for call in replies[0].model_calls]
    assert len(billed) == 12
    assert billed.count(777) == 1
    assert replies[0].text == f"Closing words of text.\n\n{AT_LIMIT}"


# BLIM-AC4, BLIM-AC5, BLIM-AC11, BLIM-AC12, BLIM-AC16, BLIM-AC29
def test_the_fifth_voice_request_closes(claude: FakeClaude, tmp_path: Path) -> None:
    claude.script = keeps_asking
    answers: list[str] = []

    async def steps(home: Brain) -> None:
        answers.append(await home.voice("Go on."))

    run(tmp_path, steps)

    assert [closing(body) for body in claude.bodies] == [False] * 4 + [True]
    assert tool_names(claude.bodies[-1]) == tool_names(claude.bodies[0])
    assert answers == ["Closing words of voice."]
    assert_closing(claude.bodies[-1], 2_000)
    assert all(body["max_tokens"] <= 4_000 for body in claude.bodies)
    assert {body["output_config"]["effort"] for body in claude.bodies} == {"low"}
    web = {tool["name"]: tool for tool in claude.bodies[0]["tools"]}
    assert web["web_search"]["max_uses"] == 2
    assert web["web_fetch"]["max_uses"] == 2
    assert web["web_fetch"]["max_content_tokens"] == 2_500
    assert web["web_search"]["allowed_callers"] == ["direct"]
    assert web["web_fetch"]["allowed_callers"] == ["direct"]


# BLIM-AC3, BLIM-AC5, BLIM-AC12, BLIM-AC29, AC 2, AC 4
def test_the_sixth_request_of_a_research_task_closes_and_its_words_are_the_report(
    claude: FakeClaude, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        if role(body) == "research":
            return keeps_asking(body)
        return reply("Done.") if tool_results(body) else reply(task())

    claude.script = script

    async def steps(home: Brain) -> None:
        assert await home.text("Research.") == "Done."

    run(tmp_path, steps)

    research = claude.of("research")
    assert [closing(body) for body in research] == [False] * 5 + [True]
    assert_closing(research[-1], 4_000)
    assert "Closing words of research." in sent(claude.bodies[-1])
    web = {tool["name"]: tool for tool in research[0]["tools"]}
    assert web["web_search"]["max_uses"] == 4
    assert web["web_fetch"]["max_uses"] == 3
    assert web["web_fetch"]["max_content_tokens"] == 25_000
    assert web["web_search"]["allowed_callers"] == ["direct"]
    assert web["web_fetch"]["allowed_callers"] == ["direct"]
    assert all(body["max_tokens"] <= 8_000 for body in claude.bodies)


# BLIM-AC5
def test_a_web_use_that_the_api_refuses_ends_nothing(claude: FakeClaude, tmp_path: Path) -> None:
    claude.script = lambda body: reply(search(), refused_use(), "Answered anyway.")

    async def steps(home: Brain) -> None:
        assert await home.voice("Search.") == "Answered anyway."

    run(tmp_path, steps)


# BLIM-AC25, AC 8
def test_a_page_read_refused_for_its_address_ends_nothing(
    claude: FakeClaude, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        if role(body) != "research":
            return reply("Done.") if tool_results(body) else reply(task())
        if len(claude.of("research")) == 1:
            return reply(*refused_read(), stop="pause_turn")
        return reply("The report.")

    claude.script = script

    async def steps(home: Brain) -> None:
        assert await home.text("Research.") == "Done."

    run(tmp_path, steps)

    research = claude.of("research")
    assert len(research) == 2
    for body in research:
        web = {tool["name"]: tool for tool in body["tools"]}
        assert web["web_fetch"]["max_uses"] == 3
    assert "The report." in sent(claude.bodies[-1])


# BLIM-AC2
def test_a_fourth_research_task_does_not_run(claude: FakeClaude, tmp_path: Path) -> None:
    def script(body: Body) -> Body:
        if role(body) == "research":
            return reply("A report.")
        if closing(body):
            return reply("Answer from three reports.")
        number = len(tool_results(body))
        return reply(task(f"Task {number}", call=str(number)))

    claude.script = script
    recorded: list[ToolCall] = []

    async def steps(home: Brain) -> None:
        assert await home.text("Research.") == "Answer from three reports."
        recorded.extend(home.recorder.all_tool_calls(0))

    run(tmp_path, steps)

    assert len(claude.of("research")) == 3
    last = claude.of("text")[-1]
    assert closing(last)
    assert len(tool_results(last)) == 4
    assert "not run" in str(tool_results(last)[-1]["content"])
    # The refused call is part of the run's record, as a failed one.
    assert [(call.name, call.failed) for call in recorded] == [("task", False)] * 3 + [
        ("task", True)
    ]
    assert "Task 3" in str(recorded[-1].arguments)


def test_a_task_that_not_even_a_closing_request_fits_is_refused(
    claude: FakeClaude, tmp_path: Path
) -> None:
    dear = {"input_tokens": 100, "output_tokens": 96_000}  # 0.96 of the 1.06 dollars
    claude.script = lambda body: (
        reply("From what I have.") if closing(body) else reply(task(), usage=dear)
    )

    recorded: list[ToolCall] = []

    async def steps(home: Brain) -> None:
        assert await home.text("Research.") == "From what I have."
        recorded.extend(home.recorder.all_tool_calls(0))

    run(tmp_path, steps)

    assert not claude.of("research")
    assert "not run" in str(tool_results(claude.bodies[-1])[0]["content"])
    assert [(call.name, call.failed) for call in recorded] == [("task", True)]


@pytest.mark.parametrize(
    ("voice", "left", "closes", "output"),
    [
        # On each side of the 60 seconds of a text message and the 30 of a voice question.
        (False, 59.0, True, 4_000),
        (False, 62.0, False, 8_000),
        (True, 29.0, True, 2_000),
        (True, 32.0, False, 4_000),
    ],
)
# BLIM-AC16
def test_a_request_due_in_the_last_seconds_is_a_closing_one(
    claude: FakeClaude, tmp_path: Path, voice: bool, left: float, closes: bool, output: int
) -> None:
    claude.script = lambda body: reply("Words.")

    async def steps(home: Brain) -> None:
        deadline = asyncio.get_running_loop().time() + left
        await (home.voice if voice else home.text)("Go on.", deadline=deadline)

    run(tmp_path, steps)

    (only,) = claude.bodies
    assert closing(only) is closes
    assert only["max_tokens"] == output
    if closes:
        assert_closing(only, output)


@pytest.mark.parametrize(("left", "closes", "output"), [(59.0, True, 4_000), (62.0, False, 8_000)])
# BLIM-AC16
def test_a_request_of_a_task_due_in_its_last_seconds_is_a_closing_one(
    claude: FakeClaude, tmp_path: Path, left: float, closes: bool, output: int
) -> None:
    claude.script = chat_and_tasks

    async def steps(home: Brain) -> None:
        # The message keeps its own time: only the task has this little.
        service = BrainService(home.assistant, task_seconds=left)
        await service.handle(asked("start:boats"))
        await settled()
        await service.close()

    run(tmp_path, steps)

    (only,) = claude.of("background")
    assert closing(only) is closes
    assert only["max_tokens"] == output
    if closes:
        assert_closing(only, output)


# BLIM-AC3
def test_a_paused_closing_reply_is_not_continued(claude: FakeClaude, tmp_path: Path) -> None:
    def script(body: Body) -> Body:
        if role(body) != "research":
            return reply("Done.") if tool_results(body) else reply(task())
        if closing(body):
            return reply(search("9"), stop="pause_turn")
        return reply(search(), found(), stop="pause_turn")

    claude.script = script

    async def steps(home: Brain) -> None:
        assert await home.text("Research.") == "Done."

    run(tmp_path, steps)

    assert len(claude.of("research")) == 6
    assert closing(claude.of("research")[-1])
    assert "No report" in str(tool_results(claude.bodies[-1])[0]["content"])


@pytest.mark.parametrize(("source", "requests"), [(Source.TELEGRAM, 12), (Source.VOICE, 5)])
@pytest.mark.parametrize(
    "last",
    [
        reply({"type": "text", "text": " "}),
        reply("Half a", stop="max_tokens"),
        reply("No.", stop="refusal"),
        reply("So far", stop="pause_turn"),
    ],
    ids=["wordless", "cut off", "refused", "paused"],
)
# BLIM-AC7, AC 8
def test_a_closing_request_without_an_answer_could_not_finish(
    claude: FakeClaude, socket_home: None, last: Body, source: Source, requests: int
) -> None:
    claude.script = lambda body: last if closing(body) else keeps_asking(body)

    async def scenario() -> Reply:
        async with service_on_socket():
            return await ask(Incoming("Go on.", "chat-1", source))

    result = asyncio.run(scenario())

    assert len(claude.bodies) == requests  # the limit, lower for voice
    assert result.failure is not None
    assert result.failure.kind == "limit"
    assert "could not finish" in result.text
    assert not any(words in result.text for words in ("Half a", "No.", "So far"))
    assert result.spoken == result.text


# BLIM-AC7
def test_a_run_that_no_closing_request_fits_could_not_finish(
    claude: FakeClaude, socket_home: None
) -> None:
    dear = {"input_tokens": 100, "output_tokens": 100_000}
    claude.script = lambda body: reply("Half an answer", use("current_date_and_time"), usage=dear)

    async def scenario() -> Reply:
        async with service_on_socket():
            return await ask(Incoming("Go on.", "chat-1", Source.VOICE))

    result = asyncio.run(scenario())

    assert len(claude.bodies) == 1
    assert result.failure is not None
    assert result.failure.kind == "limit"
    assert "could not finish" in result.text
    assert "Half an answer" not in result.text
    assert result.spoken == result.text


def test_the_most_cost_is_that_of_the_decision_record() -> None:
    price = PRICES["claude-sonnet-5-6"]
    research = most_cost(
        price, 50_000, 8_000, searches=4, pages=3, page_tokens=5_000, read_again=0.11
    )
    voice = most_cost(price, 16_000, 4_000, searches=2, pages=2, page_tokens=2_500, read_again=0.03)
    assert research == pytest.approx(0.4925)
    assert voice == pytest.approx(0.1925)
    assert most_cost(price, 113_000, 4_000) == pytest.approx(0.3225)
    assert most_cost(price, 47_000, 2_000) == pytest.approx(0.1375)


# BLIM-B12: the sum kept for closing, at the page limit in force
def test_the_cost_kept_for_the_closing_requests_follows_the_page_limit() -> None:
    price = PRICES["claude-sonnet-5-6"]
    research = closing_after_cost(
        price, 50_000, BOUNDS["research"], searches=4, pages=3, has_tools=False
    )
    voice = closing_after_cost(price, 16_000, BOUNDS["voice"], searches=2, pages=2, has_tools=True)
    # After a research request the answering model's closing is kept too: its
    # last input and output, 2,000 for tool results and 8,000 for the report to come.
    answering = answering_closing_after(
        price, last_input=10_000, last_output=1_000, report_tokens=0, tasks_due=1
    )
    assert research == pytest.approx(0.4725)
    assert voice == pytest.approx(0.1375)
    assert answering == pytest.approx(0.0925)


SONNET, HAIKU = "claude-sonnet-5-6", "claude-haiku-5-5"


@pytest.mark.parametrize(
    ("answering", "researcher", "billed", "closes"),
    [
        # 0.60 dollars spent: room for a research request at Haiku's prices.
        (SONNET, HAIKU, 300_000, False),
        # 0.70 dollars: none for one at Sonnet's, whatever the answering model costs.
        (HAIKU, SONNET, 1_400_000, True),
        # 0.70 dollars: the answering model's closing request is priced at Sonnet's.
        # Priced at Haiku's, the research request would still be sent.
        (SONNET, HAIKU, 350_000, True),
        # 0.13 dollars: no room for a research request at Sonnet's prices, with the
        # 0.11 dollars that it can read again of pages of 25,000 tokens.
        (SONNET, SONNET, 66_500, True),
    ],
)
# BLIM-AC26, AC 6
def test_each_request_is_priced_at_the_model_it_goes_to(
    claude: FakeClaude,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    answering: str,
    researcher: str,
    billed: int,
    closes: bool,
) -> None:
    monkeypatch.setenv("SPEAKER_BRAIN_MODEL", answering)
    monkeypatch.setenv("SPEAKER_RESEARCHER_MODEL", researcher)
    spent = {"input_tokens": billed, "output_tokens": 20}

    def script(body: Body) -> Body:
        if role(body) == "research":
            return reply("A report.")
        return reply("Done.") if tool_results(body) else reply(task(), usage=spent)

    claude.script = script

    async def steps(home: Brain) -> None:
        assert await home.text("Research.") == "Done."

    run(tmp_path, steps)

    (research,) = claude.of("research")
    assert closing(research) is closes


def cache_written(tokens: int, output: int) -> Body:
    """The bill of a request whose whole input was written to the cache."""
    return {
        "input_tokens": 0,
        "output_tokens": output,
        "cache_creation_input_tokens": tokens,
        "cache_creation": {
            "ephemeral_5m_input_tokens": tokens,
            "ephemeral_1h_input_tokens": 0,
        },
    }


@pytest.mark.parametrize("answering", [SONNET, HAIKU])
@pytest.mark.parametrize(
    ("tasks", "summarized", "left", "closes"),
    [
        (1, False, None, False),
        # The highest case: what is spent and what is kept free come to about 0.96 dollars.
        (3, True, None, False),
        (1, False, 50.0, True),
    ],
    ids=["one task", "three tasks after a summary", "50 seconds left"],
)
# BLIM-AC30, AC 3
def test_a_first_research_request_on_haiku_is_sent_as_an_ordinary_one(
    claude: FakeClaude,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    answering: str,
    tasks: int,
    summarized: bool,
    left: float | None,
    closes: bool,
) -> None:
    monkeypatch.setenv("SPEAKER_BRAIN_MODEL", answering)
    monkeypatch.setenv("SPEAKER_RESEARCHER_MODEL", HAIKU)
    handed_over = reply(
        *(task(f"Task {n}", call=str(n)) for n in range(tasks)),
        usage=cache_written(50_000, 8_000),
    )

    async def steps(home: Brain) -> None:
        if summarized:
            claude.script = lambda body: reply("Fine.")
            for number in range(6):
                await home.text(f"note-{number} " + "word " * 3_800)
            claude.bodies.clear()
        forward = moving_clock(monkeypatch)

        def script(body: Body) -> Body:
            if role(body) == "summary":
                return reply("SUMMARY", usage=cache_written(32_000, 8_000))
            if role(body) == "research":
                return reply("A report.")
            if tool_results(body):
                return reply("Done.")
            if left is not None:
                forward(300 - left)  # of the 300 seconds of a message
            return handed_over

        claude.script = script
        # After a summary, a message that brings the request close to 50,000 tokens.
        words = "word " * 32_000 if summarized else "Research."
        assert await home.text(words) == "Done."

    run(tmp_path, steps)

    assert bool(claude.of("summary")) is summarized
    first = claude.of("research")[0]
    assert closing(first) is closes
    assert {tool["name"] for tool in first["tools"]} == {"web_search", "web_fetch"}


@pytest.mark.parametrize(
    ("counted", "output", "searches", "pages", "read_again", "dollars"),
    [
        # A research request that can send 105,000 tokens, and one of 95,000.
        (50_000, 8_000, 4, 3, 0.08, 0.205625),
        (40_000, 8_000, 4, 3, 0.08, 0.135875),
        (100_000, 4_000, 0, 0, 0.0, 0.0145),
        (100_001, 4_000, 0, 0, 0.0, 0.072500625),
    ],
)
# BLIM-AC27
def test_a_request_that_can_be_long_is_priced_wholly_as_long(
    counted: int, output: int, searches: int, pages: int, read_again: float, dollars: float
) -> None:
    cost = most_cost(
        PRICES[HAIKU],
        counted,
        output,
        searches=searches,
        pages=pages,
        page_tokens=5_000,
        read_again=read_again,
    )
    assert cost == pytest.approx(dollars)


def greedy(body: Body) -> Body:
    """Ask for as much as can be asked for, billed at the most."""
    if closing(body) or role(body) == "research":
        return billed_most(body, reply("Words."))
    number = str(len(body["messages"]))
    if role(body) in ("text", "background"):
        return billed_most(body, reply(*(task(call=f"{number}-{n}") for n in range(3))))
    return billed_most(body, reply(use("current_date_and_time", call=number)))


@pytest.mark.parametrize(("voice", "dollars"), [(False, 1.06), (True, 0.34)])
@pytest.mark.parametrize("researcher", sorted(PRICES))
# BLIM-AC9, BLIM-AC13, AC 6
def test_billed_at_the_most_a_run_stays_within_its_spending_and_still_answers(
    claude: FakeClaude,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    researcher: str,
    voice: bool,
    dollars: float,
) -> None:
    monkeypatch.setenv("SPEAKER_RESEARCHER_MODEL", researcher)
    claude.script = greedy
    claude.linger = 0.1  # a second request, were one sent, arrives meanwhile
    spent: list[float] = []

    async def steps(home: Brain) -> None:
        assert await (home.voice if voice else home.text)("Spend it all.") == "Words."
        spent.append(calls_cost(home.recorder.model_calls))

    run(tmp_path, steps)

    assert spent[0] <= dollars
    assert closing(claude.bodies[-1])
    assert claude.most_under_way == 1


@pytest.mark.parametrize(
    ("voice", "billed", "asker", "dollars"),
    [
        # 0.275 dollars spent by the first reply: the second voice request has to close.
        (True, 550_000, "voice", 0.34),
        # 0.87 dollars spent: the researcher's first request has to close.
        (False, 1_740_000, "research", 1.06),
    ],
    ids=["voice", "text"],
)
# BLIM-AC9, BLIM-AC28, AC 6
def test_a_web_request_that_the_sum_may_count_as_long_is_not_sent_at_the_edge(
    claude: FakeClaude,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    voice: bool,
    billed: int,
    asker: str,
    dollars: float,
) -> None:
    # Haiku's web request adds up its passes, so the sum can take the long prices
    # although the request was estimated below 100,000 tokens. That is so in the
    # `voice` case only: a research request is now estimated over 100,000 tokens.
    monkeypatch.setenv("SPEAKER_BRAIN_MODEL", HAIKU)
    first = use("current_date_and_time") if voice else task()
    spent = {"input_tokens": billed, "output_tokens": 20}

    def script(body: Body) -> Body:
        if len(claude.bodies) == 1:
            return reply(first, usage=spent)
        return billed_most(body, reply("Words."))

    claude.script = script

    async def steps(home: Brain) -> None:
        if voice:
            earlier = (Exchange("word " * 9_000, "Fine."),)
            assert await home.voice("Go on.", earlier=earlier) == "Words."
        else:
            assert await home.text("Research.") == "Words."
        assert calls_cost(home.recorder.model_calls) <= dollars

    run(tmp_path, steps)

    assert role(claude.bodies[1]) == asker
    assert closing(claude.bodies[1])


@pytest.fixture
def trams(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A fake timetable: at 10:00 one tram leaves `Rondo Mogilskie`, at 10:15."""
    now = datetime(2026, 12, 22, 10, 0, tzinfo=WARSAW)
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(clean_env / "data"))
    monkeypatch.setattr("homespeaker.trams.board.utc_now", lambda: now)
    web = FakeWeb(monkeypatch)
    web.answers[TIMETABLE_URL] = timetable_zip(
        stops=[("a", "Rondo Mogilskie"), ("b", "Bronowice")],
        routes=[("4", "4")],
        trips=[("t1", "4", "daily", "Bronowice")],
        stop_times=[("t1", "10:15:00", "10:15:00", "a", 1), ("t1", "11:00:00", "11:00:00", "b", 2)],
        calendar=[("daily", "1111111", "20260101", "20271231")],
    )
    web.answers[LIVE_URL] = live_feed([], timestamp=now)


# BLIM-AC9
def test_a_voice_question_that_searched_twice_still_gets_the_trams(
    claude: FakeClaude, trams: None, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        if tool_results(body):
            return reply("The tram comes soon.")
        answer = reply(
            search("1"),
            found("1"),
            search("2"),
            found("2"),
            use("tram_departures", {"stop": "Rondo Mogilskie"}),
        )
        usage = {
            "input_tokens": 9_000,
            "output_tokens": 500,
            "server_tool_use": {"web_search_requests": 2},
        }
        return {**answer, "usage": {**usage, "cache_creation_input_tokens": 20_000}}

    claude.script = script

    async def steps(home: Brain) -> None:
        assert await home.voice("Find it, then the tram.") == "The tram comes soon."

    run(tmp_path, steps)
    (times,) = tool_results(claude.bodies[-1])
    assert "10:15" in str(times["content"])


# BLIM-AC10
def test_reports_that_fill_the_next_request_close_the_run(
    claude: FakeClaude, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        if role(body) == "research":
            return reply("fact " * 45_000)
        if closing(body):
            return reply("Closed.")
        return reply(task())

    claude.script = script

    async def steps(home: Brain) -> None:
        assert await home.text("Research.") == "Closed."

    run(tmp_path, steps)
    assert len(claude.of("text")) == 2


@pytest.mark.parametrize(("voice", "tokens"), [(False, 60_000), (True, 17_000)])
# BLIM-AC10
def test_a_first_request_over_its_bound_is_not_sent(
    claude: FakeClaude, tmp_path: Path, voice: bool, tokens: int
) -> None:
    text = "word " * (tokens * 4 // 5)

    async def steps(home: Brain) -> None:
        for number in range(6):
            await home.text(f"note-{number} " + "word " * 5_000)
        claude.bodies.clear()
        await (home.voice if voice else home.text)(text)

    with pytest.raises(LimitReached):
        run(tmp_path, steps)
    assert not claude.bodies


# BLIM-AC13
def test_research_tasks_handed_out_at_once_never_overlap(
    claude: FakeClaude, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        if role(body) == "research" or tool_results(body):
            return reply("Words.")
        return reply(task("One", call="1"), task("Two", call="2"))

    claude.script = script
    claude.linger = 0.1  # a second request, were one sent, arrives meanwhile
    run(tmp_path, lambda home: home.text("Research both."))

    assert len(claude.of("research")) == 2
    assert claude.most_under_way == 1


def test_a_web_call_left_open_counts_as_one_more_use(claude: FakeClaude, tmp_path: Path) -> None:
    # 0.34 dollars less what was spent leaves room for a further request, but
    # not for one that may still run a search: that one has to close.
    def closes_after(first: Body) -> bool:
        claude.bodies.clear()
        claude.script = lambda body: (
            reply("Words.") if closing(body) or len(claude.bodies) > 1 else first
        )
        run(tmp_path, lambda home: home.voice("Search."))
        return closing(claude.bodies[-1])

    usage = {"input_tokens": 100, "output_tokens": 4_000}
    assert not closes_after(reply(search(), found(), stop="pause_turn", usage=usage))
    assert closes_after(reply(search(), stop="pause_turn", usage=usage))


def open_call(name: str) -> Block:
    """A search or a page read that a reply asked for and has no result of yet."""
    return {"type": "server_tool_use", "id": "srvtoolu_9", "name": name, "input": {}}


def assert_closing_behind_an_open_call(body: Body, output: int) -> None:
    assert closing(body)
    assert body["max_tokens"] == output
    assert "could not be checked" not in str(body["messages"][-1]["content"])


# BLIM-AC17, BLIM-AC16
def test_behind_an_open_search_beside_our_own_call_only_its_result_is_sent(
    claude: FakeClaude, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        if closing(body):
            return reply("From what I have.")
        if len(claude.bodies) < 4:
            return keeps_asking(body)
        return reply(search("9"), use("current_date_and_time", call="9"))

    claude.script = script

    async def steps(home: Brain) -> None:
        assert await home.voice("Go on.") == "From what I have."

    run(tmp_path, steps)

    last = claude.bodies[-1]
    assert_closing_behind_an_open_call(last, 2_000)
    assert last["messages"][-1]["role"] == "user"
    assert [block["type"] for block in last["messages"][-1]["content"]] == ["tool_result"]


# BLIM-AC17, BLIM-AC16
def test_a_paused_voice_reply_with_an_open_search_is_closed_with_nothing_added(
    claude: FakeClaude, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        if closing(body):
            return reply("From what I have.")
        if len(claude.bodies) < 4:
            return keeps_asking(body)
        return reply(search("9"), stop="pause_turn")

    claude.script = script

    async def steps(home: Brain) -> None:
        assert await home.voice("Go on.") == "From what I have."

    run(tmp_path, steps)

    last = claude.bodies[-1]
    assert_closing_behind_an_open_call(last, 2_000)
    assert last["messages"][-1]["role"] == "assistant"
    assert last["messages"][-1]["content"][-1]["type"] == "server_tool_use"


# BLIM-AC17, BLIM-AC16
def test_a_paused_research_reply_with_an_open_page_read_is_closed_with_nothing_added(
    claude: FakeClaude, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        if role(body) != "research":
            return reply("Done.") if tool_results(body) else reply(task())
        if closing(body):
            return reply("The report.")
        if len(claude.of("research")) < 5:
            return keeps_asking(body)
        return reply(open_call("web_fetch"), stop="pause_turn")

    claude.script = script

    async def steps(home: Brain) -> None:
        assert await home.text("Research.") == "Done."

    run(tmp_path, steps)

    last = claude.of("research")[-1]
    assert_closing_behind_an_open_call(last, 4_000)
    assert last["messages"][-1]["role"] == "assistant"
    assert last["messages"][-1]["content"][-1]["name"] == "web_fetch"
    assert "The report." in sent(claude.bodies[-1])


@pytest.mark.parametrize(
    ("behind", "status"),
    [
        ([{"role": "user", "content": [{"type": "text", "text": "Answer now."}]}], 400),
        ([{"role": "user", "content": "Answer now."}], 400),
        ([{"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t"}]}], 200),
        ([], 200),
    ],
    ids=["text block", "user message", "tool result", "nothing"],
)
# BLIM-AC17
def test_the_stand_in_refuses_our_words_behind_an_open_web_call(
    claude: FakeClaude, behind: list[Body], status: int
) -> None:
    messages = [{"role": "assistant", "content": [open_call("web_search")]}, *behind]
    body = {"messages": messages, "tool_choice": {"type": "none"}}

    async def post() -> int:
        async with httpx2.AsyncClient() as client:
            answer = await client.post("https://api.anthropic.com/v1/messages", json=body)
            return answer.status_code

    assert asyncio.run(post()) == status


def handled(service: BrainService, text: str, source: Source = Source.TELEGRAM) -> Awaitable[Reply]:
    return service.handle(Request(Incoming(text, "chat-1", source)))


# BLIM-AC18
def test_the_reply_of_a_closing_request_says_that_a_limit_was_reached(
    claude: FakeClaude, tmp_path: Path
) -> None:
    replies: list[Reply] = []

    async def steps(home: Brain) -> None:
        claude.script = keeps_asking
        service = BrainService(home.assistant)
        replies.append(await handled(service, "Go on."))
        claude.script = lambda body: reply("Again.")
        replies.append(await handled(service, "Next."))
        await service.close()

    run(tmp_path, steps)

    assert replies[0].text == f"Closing words of text.\n\n{AT_LIMIT}"
    assert replies[0].spoken == ""
    assert replies[1].text == "Again."
    assert "limit was reached" not in sent(claude.bodies[-1])


@pytest.mark.parametrize(
    ("words", "spoken"),
    [("It is soon", "It is soon."), ("Is it soon?", "Is it soon?"), ("Soon!", "Soon!")],
)
# BLIM-AC18
def test_by_voice_both_parts_of_a_closing_answer_say_so(
    claude: FakeClaude, tmp_path: Path, words: str, spoken: str
) -> None:
    claude.script = lambda body: reply(f"{words}\n\nThe full answer.")
    replies: list[Reply] = []

    async def steps(home: Brain) -> None:
        # With less than 30 seconds in all, the first request is a closing one.
        service = BrainService(home.assistant, voice_seconds=20)
        replies.append(await handled(service, "When?", Source.VOICE))
        await service.close()

    run(tmp_path, steps)

    assert replies[0].spoken == f"{spoken} {AT_LIMIT}"
    assert replies[0].text == f"The full answer.\n\n{AT_LIMIT}"


# BLIM-AC18
def test_a_reply_whose_researcher_alone_closed_does_not_say_so(
    claude: FakeClaude, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        if role(body) == "research":
            return keeps_asking(body)
        return reply("Done.") if tool_results(body) else reply(task())

    claude.script = script
    replies: list[Reply] = []

    async def steps(home: Brain) -> None:
        service = BrainService(home.assistant)
        replies.append(await handled(service, "Research."))
        await service.close()

    run(tmp_path, steps)

    assert closing(claude.of("research")[-1])
    assert replies[0].text == "Done."


# The most a request can cost assumes a cache write of the 5-minute lifetime.
def test_every_request_carries_a_short_cache_marker(claude: FakeClaude, tmp_path: Path) -> None:
    def script(body: Body) -> Body:
        if role(body) == "summary":
            return reply("SUMMARY")
        if role(body) == "research":
            return keeps_asking(body)
        # "long-" marks the long messages: the instructions themselves say "long".
        return reply("Done.") if tool_results(body) or "long-" in sent(body) else reply(task())

    claude.script = script

    async def steps(home: Brain) -> None:
        await home.text("Research.")
        for number in range(8):
            await home.text(f"long-{number} " + "word " * 4_000)
        await home.voice("Question.")

    run(tmp_path, steps)

    assert {role(body) for body in claude.bodies} == {"text", "research", "summary", "voice"}
    for body in claude.bodies:
        marker = body.get("cache_control")
        assert marker is not None
        assert marker.get("ttl", "5m") == "5m"
        assert '"1h"' not in str(body)


# BLIM-AC14
def test_a_memory_too_long_is_sent_shortened(claude: FakeClaude, tmp_path: Path) -> None:
    claude.script = lambda body: reply("Fine.")

    async def steps(home: Brain) -> None:
        await home.text("opening " + "word " * 36_000)  # about 45,000 tokens
        with pytest.raises(LimitReached):
            await home.text("word " * 48_000)
        assert await home.text("middle " + "word " * 8_000) == "Fine."

    run(tmp_path, steps)

    last = sent(claude.bodies[-1])
    assert "opening" in last
    assert "too long to send whole" in last
    assert "word " * 36_000 not in last
    assert "middle " + "word " * 8_000 in last


# BLIM-AC14
def test_tool_calls_and_the_summary_request_survive_the_cut(
    claude: FakeClaude, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        if role(body) == "summary":
            return reply("SUMMARY")
        if role(body) == "research":
            return reply("fact " * 36_000)
        return reply("Done.") if tool_results(body) else reply(task())

    claude.script = script

    async def steps(home: Brain) -> None:
        await home.text("Research.")
        claude.script = lambda body: reply("SUMMARY" if role(body) == "summary" else "Fine.")
        assert await home.text("middle " + "word " * 12_000) == "Fine."
        shortened = claude.bodies[-1]
        assert "too long to send whole" in sent(shortened)
        assert len(tool_results(shortened)) == 1
        for number in range(12):
            await home.text(f"note-{number}")

    run(tmp_path, steps)

    summaries = [sent(body) for body in claude.of("summary")]
    assert any("too long to send whole" in summary for summary in summaries)
    assert not any("word " * 12_000 in summary for summary in summaries)
    # The request after the summary is the summarized one, not the whole memory.
    last = sent(claude.of("text")[-1])
    assert "SUMMARY" in last
    assert "] Research." not in last  # the first message is only in the summary


# BLIM-AC19, AC 3
def test_voice_questions_are_begun_beside_three_messages_and_two_tasks(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    claude.script = chat_and_tasks
    gate = Gate(monkeypatch)

    async def steps(home: Brain) -> None:
        first = gate.hold(of_task("alpha"))
        others = [gate.hold(of_task()), gate.hold(current("written")), gate.hold(current("spoken"))]
        service = BrainService(home.assistant)
        await service.handle(asked("start:alpha start:beta", "chat-0"))
        await service.handle(asked("start:gamma", "chat-9"))
        running = [
            await arrives(service, asked(f"written {number}", f"chat-{number}"))
            for number in (1, 2, 3)
        ]
        for words in ("spoken one", "spoken two"):
            running.append(await arrives(service, asked(words, voice=True)))
        await until(
            lambda: (
                len(gate.of(current("written"))) == 3
                and len(gate.of(current("spoken"))) == 2
                and len(gate.of(of_task())) == 2
            )
        )
        assert not gate.of(of_task("gamma"))
        first.set()
        await until(lambda: gate.of(of_task("gamma")))
        for released in others:
            released.set()
        await asyncio.gather(*running)
        await settled()
        await service.close()

    run(tmp_path, steps)


# BLIM-AC20, BLIM-AC24, AC 3
def test_a_task_too_many_is_not_started_and_waiting_ones_begin_in_order(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    claude.script = chat_and_tasks
    gate = Gate(monkeypatch)
    names = ["alpha", "beta", "delta", "epsilon", "zeta"]

    def results(word: str) -> list[tuple[bool, str]]:
        """What the model was told of the tasks it asked for in the message with `word`."""
        *_, body = [body for body in claude.of("text") if word in sent(body)]
        return [
            (bool(result.get("is_error")), str(result["content"])) for result in tool_results(body)
        ]

    async def steps(home: Brain) -> None:
        released = {name: gate.hold(of_task(name)) for name in names}
        service = BrainService(home.assistant)
        await service.handle(asked("start:alpha start:beta start:gamma", "chat-1"))
        await service.handle(asked("start:delta start:epsilon", "chat-2"))
        await service.handle(asked("start:zeta", "chat-3"))
        await service.handle(asked("start:eta", "chat-4"))

        async def ends_and_begins(ended: str, begun: str) -> None:
            await until(lambda: len(gate.of(of_task())) == names.index(begun))
            released[ended].set()
            await until(lambda: gate.of(of_task(begun)))

        await ends_and_begins("alpha", "delta")
        await ends_and_begins("beta", "epsilon")
        await ends_and_begins("delta", "zeta")
        for event in released.values():
            event.set()
        await settled()
        await service.close()

    run(tmp_path, steps)

    third_of_a_message = results("start:gamma")
    assert [failed for failed, _ in third_of_a_message] == [False, False, True]
    assert "not started" in third_of_a_message[-1][1]
    [(failed, told)] = results("start:eta")
    assert failed
    assert "not started" in told
    begun = [str(body["messages"][0]["content"]) for body in claude.of("background")]
    assert [next(name for name in names if name in text) for text in begun] == names
    assert len(left()) == len(names)


# BLIM-AC24
def test_a_waiting_task_is_not_begun_once_a_stop_is_asked(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    claude.script = chat_and_tasks
    gate = Gate(monkeypatch)

    async def steps(home: Brain) -> None:
        forward = moving_clock(monkeypatch)
        first = gate.hold(of_task("alpha"))
        gate.hold(of_task("beta"))  # never released: the stop cuts it
        service = BrainService(home.assistant)
        await service.handle(asked("start:alpha start:beta"))
        await service.handle(asked("start:gamma", "chat-2"))  # it waits
        await until(lambda: len(gate.of(of_task())) == 2)
        closing = asyncio.create_task(service.close(grace=1_000))
        await asyncio.sleep(0)  # the stop has been asked
        first.set()  # a place becomes free within the grace
        await until(lambda: len(left()) == 1)
        # The place passed on before that message was sent, so it had its chance to begin.
        assert {kept.name: kept.state for kept in tasks_kept()}["gamma"] == "waiting"
        forward(1_001)
        await closing
        assert not gate.of(of_task("gamma"))
        assert len(left()) == 3  # the stop itself has told of the two it cut

    run(tmp_path, steps)


@pytest.mark.parametrize("researcher", sorted(PRICES))
# BLIM-AC21, AC 9, AC 3
def test_billed_at_the_most_a_message_and_its_two_tasks_stay_within_their_spending(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, researcher: str
) -> None:
    monkeypatch.setenv("SPEAKER_RESEARCHER_MODEL", researcher)

    def script(body: Body) -> Body:
        if role(body) == "text" and not tool_results(body):
            return billed_most(body, reply(start("alpha"), start("beta")))
        return greedy(body)

    claude.script = script
    replies: list[Reply] = []

    async def steps(home: Brain) -> None:
        service = BrainService(home.assistant)
        replies.append(await service.handle(asked("Spend it all.")))
        await settled()
        await service.close()

    run(tmp_path, steps)

    tasks = journalled_costs()
    assert len(tasks) == 2
    assert all(0 < spent <= 1.06 for spent in tasks)
    assert sum(tasks) + calls_cost(replies[0].model_calls) <= 3.18
    # Each task was still answered, by the words of its closing request.
    answers = [text for text, _ in left()]
    assert len(answers) == 2
    assert all("Words." in text for text in answers)


# BLIM-AC22, AC 9
def test_a_task_has_its_own_requests_and_research_and_starts_no_task(
    claude: FakeClaude, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        if role(body) == "research":
            return reply("A report.")
        if closing(body):
            return reply("Words.")
        done = len(tool_results(body))
        number = str(len(body["messages"]))
        if role(body) == "background":
            if "study" in str(body["messages"][0]):
                return reply(task("for the study", call=f"study-{number}"))
            return reply(use("current_date_and_time", call=f"loop-{number}"))
        if done < 3:
            return reply(task("for the message", call=f"message-{number}"))
        return reply("Started.") if done > 3 else reply(start("study"), start("loop"))

    claude.script = script

    async def steps(home: Brain) -> None:
        service = BrainService(home.assistant)
        await service.handle(asked("Do a lot."))
        await settled()
        await service.close()

    run(tmp_path, steps)

    tasks = claude.of("background")
    loop = [body for body in tasks if "loop" in str(body["messages"][0])]
    assert [closing(body) for body in loop] == [False] * 11 + [True]
    researched = [str(body["messages"][0]) for body in claude.of("research")]
    assert sum("for the message" in text for text in researched) == 3
    assert sum("for the study" in text for text in researched) == 3
    assert all("start_background_task" not in tool_names(body) for body in tasks)


# BLIM-AC23, AC 9
def test_a_task_ends_at_900_seconds_of_work_not_counting_its_wait(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    claude.script = chat_and_tasks
    gate = Gate(monkeypatch)

    async def steps(home: Brain) -> None:
        forward = moving_clock(monkeypatch)
        for name in ("alpha", "beta", "delta"):
            gate.hold(of_task(name))  # never released: only time ends them
        gamma = gate.hold(of_task("gamma"))
        service = BrainService(home.assistant)
        await service.handle(asked("start:alpha start:beta"))
        await service.handle(asked("start:gamma", "chat-2"))
        await until(lambda: len(gate.of(of_task())) == 2)
        forward(1_000)  # the two end at their limit, and the third has waited for so long
        await until(lambda: gate.of(of_task("gamma")))
        assert TASK_SECONDS == 900  # pinned here: the clock also runs in real time
        forward(800)
        await service.handle(asked("meanwhile", "chat-3"))  # time enough for a limit to strike
        gamma.set()
        await until(lambda: len(left()) == 3)
        await service.handle(asked("start:delta", "chat-4"))
        await until(lambda: gate.of(of_task("delta")))
        forward(901)
        await settled()
        await service.close()

    run(tmp_path, steps)

    assert sorted(left()) == sorted(
        [
            (about("alpha", COULD_NOT_DO), "chat-1"),
            (about("beta", COULD_NOT_DO), "chat-1"),
            (about("gamma"), "chat-2"),
            (about("delta", COULD_NOT_DO), "chat-4"),
        ]
    )


# BLIM-AC18
def test_only_the_message_of_a_closing_answer_says_that_a_limit_was_reached(
    claude: FakeClaude, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        if role(body) == "background" and "alpha" in str(body["messages"][0]):
            return keeps_asking(body)
        return chat_and_tasks(body)

    claude.script = script

    async def steps(home: Brain) -> None:
        service = BrainService(home.assistant)
        await service.handle(asked("start:alpha start:beta"))
        await settled()
        await service.close()

    run(tmp_path, steps)

    assert sorted(left()) == [
        (about("alpha", f"Closing words of background.\n\n{AT_LIMIT}"), "chat-1"),
        (about("beta"), "chat-1"),
    ]
