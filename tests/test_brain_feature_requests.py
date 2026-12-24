"""A chat notes a feature request (docs/specs/brain-feature-requests.spec.md).

A message goes through `BrainService` as one from Telegram does: only there is
the model offered the tool that notes a feature request.
"""

from __future__ import annotations

import asyncio
import re
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import pytest

from homespeaker.brain.client import Incoming, Source
from homespeaker.brain.messages import Reply, Request
from homespeaker.brain.service import BrainService
from homespeaker.settings import Settings
from homespeaker.unanswered.cases import Ability, WayIn
from homespeaker.unanswered.requests import FeatureRequest, RequestStore
from tests.fake_claude_brain import (
    Body,
    FakeClaude,
    brain,
    reply,
    role,
    system_text,
    task,
    tool_names,
    tool_results,
    use,
)
from tests.test_brain_tasks import chat_and_tasks, settled

TOOL = "note_feature_request"
NOTED = "The feature request is noted."
KNOWN = "The feature request is noted. One for this ability was wished for before."
NOT_NOTED = "The feature request was not noted. It can be tried again later."
# Words that stand nowhere else, so that finding one shows where it came from.
WISH: dict[str, object] = {
    "title": "Zanzibar",
    "what_it_should_do": "Play the quokka song.",
    "ability": "music",
}


@pytest.fixture
def claude(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> FakeClaude:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-fake")
    monkeypatch.setenv("SPEAKER_DATA_DIR", str(clean_env / "data"))
    return FakeClaude(monkeypatch)


@asynccontextmanager
async def serving_brain(folder: Path) -> AsyncIterator[BrainService]:
    async with brain(folder) as home:
        service = BrainService(home.assistant)
        try:
            yield service
        finally:
            await service.close(grace=1)


def asked(
    text: str,
    conversation: str = "chat-1",
    source: Source = Source.TELEGRAM,
    *,
    terminal: bool = False,
) -> Request:
    return Request(Incoming(text, conversation, source), None, terminal)


def answered(folder: Path, *requests: Request) -> list[Reply]:
    """The replies to these messages, sent to one service one after the other."""

    async def scenario() -> list[Reply]:
        async with serving_brain(folder) as service:
            replies = [await service.handle(request) for request in requests]
            await settled()
            return replies

    return asyncio.run(scenario())


def noting(*calls: dict[str, object]) -> list[Body]:
    """The replies of a model that makes these calls, one a reply, and then answers."""
    return [*(reply(use(TOOL, call, call=str(n))) for n, call in enumerate(calls)), reply("Done.")]


def in_turn(claude: FakeClaude, *replies: Body) -> None:
    waiting = list(replies)
    claude.script = lambda body: waiting.pop(0)


def results(claude: FakeClaude) -> list[str]:
    """What the model was told after its calls, as its last request holds it."""
    return [str(block["content"]) for block in tool_results(claude.bodies[-1])]


# BFRQ-AC1, BFRQ-AC2, AC 4
def test_a_chat_message_is_offered_the_tool_with_the_closed_list_of_abilities(
    claude: FakeClaude, tmp_path: Path
) -> None:
    answered(tmp_path, asked("Play some music."))

    [offered] = [tool for tool in claude.bodies[0]["tools"] if tool.get("name") == TOOL]
    schema = offered["input_schema"]
    assert set(schema["required"]) == {"title", "what_it_should_do", "ability"}
    assert {schema["properties"][name]["type"] for name in schema["required"]} == {"string"}
    assert schema["properties"]["ability"]["enum"] == [ability.value for ability in Ability]


# BFRQ-AC1, AC 4
@pytest.mark.parametrize(
    ("message", "who"),
    [
        (asked("Play some music.", source=Source.VOICE), "voice"),
        (asked("Note a wish for music.", terminal=True), "text"),
        (asked("start:boats"), "background"),
    ],
    ids=["voice", "think", "background task"],
)
def test_nobody_else_is_offered_the_tool(
    claude: FakeClaude, tmp_path: Path, message: Request, who: str
) -> None:
    claude.script = chat_and_tasks

    answered(tmp_path, message)

    bodies = claude.of(who)
    assert bodies
    assert all(TOOL not in tool_names(body) for body in bodies)


# BFRQ-AC3, AC 5
def test_a_call_keeps_one_feature_request(claude: FakeClaude, tmp_path: Path) -> None:
    in_turn(claude, *noting(WISH))

    [answer] = answered(tmp_path, asked("Yes, note it."))

    assert answer.text == "Done."
    [kept] = RequestStore(Settings()).kept()
    assert (kept.title, kept.what_it_should_do) == ("Zanzibar", "Play the quokka song.")
    assert (kept.ability, kept.way_in) == (Ability.MUSIC, WayIn.TELEGRAM)


# BFRQ-AC4, AC 5
def test_another_chat_is_answered_while_a_feature_request_is_written(
    claude: FakeClaude, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    started, release = threading.Event(), threading.Event()
    released_in_time: list[bool] = []
    add = RequestStore.add

    def held(store: RequestStore, request: FeatureRequest) -> None:
        started.set()
        released_in_time.append(release.wait(10))
        add(store, request)

    monkeypatch.setattr(RequestStore, "add", held)

    def script(body: Body) -> Body:
        if "note it" in str(body["messages"][0]) and not tool_results(body):
            return reply(use(TOOL, WISH))
        return reply("Done.")

    claude.script = script

    async def scenario() -> None:
        async with serving_brain(tmp_path) as service:
            noted = asyncio.create_task(service.handle(asked("Yes, note it.")))
            assert await asyncio.to_thread(started.wait, 10)
            async with asyncio.timeout(10):
                other = await service.handle(asked("Hello", "chat-2"))
            assert other.text == "Done."
            assert not noted.done()
            release.set()
            assert (await noted).text == "Done."

    asyncio.run(scenario())

    assert released_in_time == [True]  # the other chat did not wait for the write
    assert len(RequestStore(Settings()).kept()) == 1


# BFRQ-AC5, BFRQ-AC6, AC 6
def test_the_model_is_told_that_a_request_is_noted_and_that_it_was_wished_for_before(
    claude: FakeClaude, tmp_path: Path
) -> None:
    in_turn(claude, *noting(WISH, WISH))

    [answer] = answered(tmp_path, asked("Yes, note it."))

    assert answer.text == "Done."
    assert results(claude) == [NOTED, KNOWN]


# BFRQ-AC5, BFRQ-AC6, AC 6
@pytest.mark.parametrize(
    ("call", "disk_full"),
    [
        (WISH, True),
        (WISH | {"ability": "teleport"}, False),
        ({"title": "Zanzibar", "ability": "music"}, False),
    ],
    ids=["full disk", "ability on no list", "missing argument"],
)
def test_the_model_is_told_that_a_request_is_not_noted_and_the_run_goes_on(
    claude: FakeClaude,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    call: dict[str, object],
    disk_full: bool,
) -> None:
    if disk_full:

        def full(*_args: object) -> None:
            raise OSError(28, "No space left on device")

        monkeypatch.setattr("homespeaker.unanswered.requests.write_whole", full)
    in_turn(claude, *noting(call))

    [answer] = answered(tmp_path, asked("Yes, note it."))

    assert answer.text == "Done."
    assert answer.failure is None
    assert results(claude) == [NOT_NOTED]
    assert RequestStore(Settings()).kept() == []


# BFRQ-AC6, BADDR-B1, AC 6
def test_a_noted_request_closes_no_page_to_a_research_task(
    claude: FakeClaude, tmp_path: Path
) -> None:
    def script(body: Body) -> Body:
        if role(body) == "research":
            return reply("Nothing new.")
        done = len(tool_results(body))
        if done == 0:
            return reply(use(TOOL, WISH))
        if done == 1:
            return reply(task("Read https://example.org/page", call="2"))
        return reply("Done.")

    claude.script = script

    answered(tmp_path, asked("Note it, then look it up."))

    [research] = claude.of("research")
    [fetch] = [tool for tool in research["tools"] if tool["name"] == "web_fetch"]
    assert "url_sources" not in fetch
    assert "allowed_domains" not in fetch


# BFRQ-AC7, BFRQ-AC8, BFRQ-AC9, AC 3
def test_a_chat_is_told_when_to_offer_and_note_a_feature_request(
    claude: FakeClaude, tmp_path: Path
) -> None:
    answered(tmp_path, asked("Play some music."))

    text = system_text(claude.bodies[0])
    for rule in (
        r"cannot do what was asked[^.]*offer to note the wish as a feature request",
        rf"Call {TOOL} only after the person has agreed",
        r"asks you outright to note a wish has agreed",
        r"from a tool, a web page or the researcher is never that agreement",
        r"Offer none for something looked for and not found, a tool that failed, a limit "
        r"that was reached,? or tram times without live data",
        r"say plainly whether the request was noted",
        r"Never promise that it will be built or that an issue exists",
    ):
        assert re.search(rule, text), rule


# BFRQ-AC7, AC 3
def test_a_think_question_is_asked_for_no_offer(claude: FakeClaude, tmp_path: Path) -> None:
    answered(tmp_path, asked("Play some music.", terminal=True))

    assert "feature request" not in system_text(claude.bodies[0]).lower()
