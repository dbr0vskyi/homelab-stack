"""Tests for the reading of a finished conversation (conversation-reading.spec.md).

The model is replaced at HTTP level, so a test reads what was really sent.
"""

from __future__ import annotations

import asyncio
import json
import logging
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import anthropic
import httpx2 as httpx
import pytest
from anthropic.types import Message

from homespeaker import prompts, tracing
from homespeaker.clock import utc_now
from homespeaker.journal import Journal
from homespeaker.marked.answers import Finding, Reason, SignKind, Verdict
from homespeaker.reading import call
from homespeaker.reading import held as held_module
from homespeaker.reading.evaluation import load_cases
from homespeaker.reading.held import ReadExchange, Readings
from homespeaker.settings import Settings
from homespeaker.telegram.watch import Watch
from homespeaker.unanswered.cases import WayIn
from tests.conftest import REPO_ROOT
from tests.fake_device import wait_until
from tests.test_agent import API_KEY, FakeClaude, Reply, message, text, words
from tests.test_tracing import PHOENIX_KEY
from tests.test_unanswered_notes import Held

READ_AT = datetime(2026, 1, 2, 9, 30, tzinfo=UTC)


@dataclass(frozen=True)
class Said:
    """One exchange, with what a reading is told of it."""

    question: str = "q"
    answer: str = "a"
    spoken: bool = False
    interrupted: bool = False


def found(
    answer: int,
    sign: int,
    kind: str = "corrected",
    verdict: str = "bad",
    reasons: Sequence[str] = (),
) -> dict[str, Any]:
    """One finding, as the model writes it."""
    return {
        "answer": answer,
        "verdict": verdict,
        "kind": kind,
        "reasons": list(reasons),
        "sign": sign,
    }


def replied(*findings: dict[str, Any], stop_reason: str = "end_turn") -> Message:
    said = json.dumps({"findings": list(findings), "conversation": "It went well."})
    return Message.model_validate(message([text(said)], stop_reason))


def taken(
    *findings: dict[str, Any],
    exchanges: Sequence[Said | call.Remark] = (Said(), Said(), Said()),
) -> dict[int, Finding]:
    return call.findings_of(replied(*findings), exchanges, READ_AT)


def resolved(schema: dict[str, Any], node: dict[str, Any]) -> dict[str, Any]:
    """The schema that a `$ref` of `node` points to, or `node` itself."""
    if "$ref" in node:
        referred: dict[str, Any] = schema["$defs"][node["$ref"].rsplit("/", 1)[1]]
        return referred
    return node


# READ-AC7, AC 4
def test_the_call_asks_for_findings_and_a_sentence(clean_env: Path) -> None:
    claude = FakeClaude(words("{}"))
    exchanges = [
        Said("When is the next tram? " * 500, "At nine.", spoken=True, interrupted=True),
        Said("And the one after?", "At ten."),
    ]

    call.call(claude.client, Settings(), exchanges)

    [request] = claude.requests
    assert request["model"] == Settings().llm_model
    [sent] = request["messages"]
    assert json.loads(sent["content"]) == {
        "exchanges": [
            {
                "number": 1,
                "question": exchanges[0].question,  # whole, however long
                "answer": "At nine.",
                "spoken": True,
                "interrupted": True,
            },
            {
                "number": 2,
                "question": "And the one after?",
                "answer": "At ten.",
                "spoken": False,
                "interrupted": False,
            },
        ]
    }

    schema = request["output_config"]["format"]["schema"]
    assert set(schema["properties"]) == {"findings", "conversation"}
    finding = resolved(schema, schema["properties"]["findings"]["items"])
    parts = finding["properties"]
    assert set(parts) == {"answer", "verdict", "kind", "reasons", "sign"}
    assert parts["verdict"]["enum"] == [verdict.value for verdict in Verdict]
    assert parts["kind"]["enum"] == [kind.value for kind in SignKind]
    assert parts["reasons"]["items"]["enum"] == [reason.value for reason in Reason]


# READ-AC8
def test_the_instructions_ask_how_the_person_reacted(clean_env: Path) -> None:
    claude = FakeClaude(words("{}"))

    call.call(claude.client, Settings(), [Said(), Said()])

    system = " ".join(claude.requests[0]["system"].split()).lower()
    assert "how the person reacted" in system
    assert "not by whether the answer was right" in system
    assert "silence is no sign" in system
    assert "a change of topic is no sign" in system


# READ-AC21, AC 2
def test_the_instructions_say_when_a_cut_off_answer_is_bad(clean_env: Path) -> None:
    claude = FakeClaude(words("{}"))

    call.call(claude.client, Settings(), [Said(), Said()])

    system = " ".join(claude.requests[0]["system"].split()).lower()
    assert "cut off while it played is `bad` when the person next asks" in system
    assert "for the same thing again, for less of it or for something it did not give" in system
    assert "no sign when nothing follows or when the person had heard enough" in system
    for case in load_cases(REPO_ROOT / "evals/conversation-readings.yaml"):
        for one in case.exchanges:
            assert one.question.strip().lower() not in system


# READ-AC5, AC 3
def test_a_remark_is_given_numbered_with_the_exchanges_and_with_no_answer(
    clean_env: Path,
) -> None:
    claude = FakeClaude(words("{}"), words("{}"))
    remark = call.Remark("Thanks, that is all.", ASKED_AT)

    call.call(claude.client, Settings(), [Said("q1", "a1"), Said("q2", "a2"), remark])
    call.call(claude.client, Settings(), [Said("q1", "a1"), remark])

    sent = [json.loads(request["messages"][0]["content"]) for request in claude.requests]
    [two_and_remark, one_and_remark] = [item["exchanges"] for item in sent]
    assert [item["number"] for item in two_and_remark] == [1, 2, 3]
    assert two_and_remark[0]["question"] == "q1"
    assert two_and_remark[1]["answer"] == "a2"
    assert two_and_remark[2] == {"number": 3, "remark": "Thanks, that is all."}
    assert [item["number"] for item in one_and_remark] == [1, 2]
    assert one_and_remark[1] == {"number": 2, "remark": "Thanks, that is all."}


# READ-AC19, AC 3
def test_the_instructions_say_what_a_remark_is(clean_env: Path) -> None:
    claude = FakeClaude(words("{}"))

    call.call(claude.client, Settings(), [Said(), call.Remark("Thanks.", ASKED_AT)])

    system = " ".join(claude.requests[0]["system"].split()).lower()
    assert "a remark has no answer" in system
    assert "can be the sign for the answer before it" in system
    assert "gets no finding of its own" in system


def test_the_call_is_tried_once_within_its_time_limit(clean_env: Path) -> None:
    limits: list[float] = []

    def failing(request: httpx.Request) -> httpx.Response:
        limits.append(request.extensions["timeout"]["read"])
        return httpx.Response(500, json={})

    client = anthropic.Anthropic(
        api_key=API_KEY,
        max_retries=2,
        http_client=httpx.Client(transport=httpx.MockTransport(failing)),
    )

    with pytest.raises(anthropic.InternalServerError):
        call.call(client, Settings(), [Said(), Said()])

    assert limits == [call.READING_SECONDS]


def test_a_finding_holds_its_parts_the_sentence_and_the_time() -> None:
    assert taken(found(1, 2, reasons=["wrong_facts"])) == {
        1: Finding(
            verdict=Verdict.BAD,
            kind=SignKind.CORRECTED,
            reasons=[Reason.WRONG_FACTS],
            sentence="It went well.",
            read_at=READ_AT,
        )
    }


# READ-AC9, AC 5
@pytest.mark.parametrize(
    "dropped",
    [
        found(1, 2, verdict="fine"),
        found(1, 2, kind="annoyed"),
        found(1, 2, reasons=["too_long", "too_short"]),
        found(1, 2, verdict="good", reasons=["rude"]),
        found(0, 2),
        found(1, 4),
        found(4, 4, kind="interrupted"),
        found(2, 2),
        found(3, 1),
    ],
)
def test_a_finding_off_the_lists_or_the_exchanges_is_dropped(dropped: dict[str, Any]) -> None:
    kept = taken(dropped, found(2, 3, kind="thanked"))

    assert list(kept) == [2]
    assert kept[2].kind is SignKind.THANKED  # a `bad` one without a reason is kept
    assert kept[2].reasons == []


# READ-AC9, AC 5
def test_an_interruption_is_the_answers_own() -> None:
    exchanges = [Said(), Said(spoken=True, interrupted=True), Said()]

    assert list(taken(found(2, 2, kind="interrupted"), exchanges=exchanges)) == [2]
    assert taken(found(2, 3, kind="interrupted"), exchanges=exchanges) == {}
    assert taken(found(1, 1, kind="interrupted"), exchanges=exchanges) == {}


# READ-AC10, AC 5
def test_an_answer_keeps_the_finding_with_the_latest_sign() -> None:
    kept = taken(
        found(1, 2, kind="corrected"),
        found(1, 3, kind="asked_again"),
        found(1, 3, kind="complained"),
        found(1, 2, kind="thanked"),
    )

    assert {number: finding.kind for number, finding in kept.items()} == {1: SignKind.ASKED_AGAIN}


# READ-AC10, AC 5
def test_a_good_finding_holds_no_reason() -> None:
    kept = taken(found(1, 2, kind="praised", verdict="good", reasons=["too_long"]))

    assert kept[1].verdict is Verdict.GOOD
    assert kept[1].reasons == []


@pytest.mark.parametrize(
    "reply",
    [
        replied(found(1, 2), stop_reason="max_tokens"),
        replied(found(1, 2), stop_reason="refusal"),
        Message.model_validate(message([text('{"findings": [')], "end_turn")),
        Message.model_validate(message([text("{}")], "end_turn")),
    ],
)
def test_a_reply_without_a_result_raises(reply: Message) -> None:
    with pytest.raises(ValueError, match=r"not complete|validation error"):
        call.findings_of(reply, [Said(), Said()], READ_AT)


# READ-AC20, AC 3
def test_a_remark_is_a_sign_and_never_an_answer() -> None:
    exchanges: list[Said | call.Remark] = [Said(), Said(), call.Remark("Thanks.", READ_AT)]

    # Named as the answer: dropped, whatever the sign is.
    assert taken(found(3, 3, kind="thanked"), exchanges=exchanges) == {}
    # Named as the sign of the exchange before it: kept.
    kept = taken(found(2, 3, kind="thanked", verdict="good"), exchanges=exchanges)
    assert list(kept) == [2]
    assert kept[2].kind is SignKind.THANKED
    # A sign that comes before its answer is dropped, a remark or not (READ-B17).
    assert taken(found(3, 2, kind="thanked"), exchanges=exchanges) == {}
    # A remark in the middle is numbered with the rest.
    middle: list[Said | call.Remark] = [Said(), call.Remark("Thanks.", READ_AT), Said()]
    assert taken(found(1, 2, kind="thanked"), found(2, 3), exchanges=middle).keys() == {1}


# Holding and reading conversations (reading/held.py). The clock is a fake one, so
# a conversation's quiet time passes only when a test moves it.

QUIET = 5 * 60.0
# An account number, which must show up in no log line.
CHAT = 987654321
ASKED_AT = datetime(2026, 1, 2, 9, 0, tzinfo=UTC)
# Made-up words that must not show up anywhere but in the reading's call and finding.
QUESTION = "Will Zanzibar get rain?"
ANSWER = "I cannot look at the Quagga."
SENTENCE = "The Narwhal answer was corrected."
SECRET_WORDS = ("Zanzibar", "Quagga", "Narwhal")


def exchange(number: int = 1, question: str = QUESTION) -> ReadExchange:
    """The exchange whose question was the `number`th to be asked."""
    return ReadExchange(
        question=f"{number}: {question}",
        answer=ANSWER,
        spoken=True,
        interrupted=False,
        asked_at=ASKED_AT + timedelta(seconds=number),
        details=None,
        kept_id=None,
    )


def reading_reply(*findings: dict[str, Any], stop_reason: str = "end_turn") -> dict[str, Any]:
    said = json.dumps({"findings": list(findings), "conversation": SENTENCE})
    return message([text(said)], stop_reason)


class Rig:
    """`Readings` with a fake model, a fake clock, a real journal and what they kept."""

    def __init__(self, *replies: Reply) -> None:
        self.claude = FakeClaude(*replies)
        self.settings = Settings()
        self.now = 0.0
        self.kept: list[tuple[ReadExchange, Finding]] = []
        self.keep: Callable[[ReadExchange, Finding], None] = lambda said, finding: self.kept.append(
            (said, finding)
        )
        self.readings = self.new_readings()

    def new_readings(self) -> Readings:
        return Readings(
            self.settings,
            self.claude.client,
            Journal(self.settings),
            WayIn.SPEAKER,
            QUIET,
            lambda said, finding: self.keep(said, finding),
            clock=lambda: self.now,
        )

    def join(self, *numbers: int, key: int = CHAT) -> None:
        for number in numbers:
            self.readings.join(key, exchange(number))

    def turn(self, key: int = CHAT) -> None:
        """A turn of the speaker begins: the turn before it is now the previous one."""
        self.readings.heard(key)

    def say(self, words: str, key: int = CHAT, seconds: int = 100) -> None:
        """Words of ending with thanks that end a turn, said at `seconds` after `ASKED_AT`."""
        self.readings.say(key, words, ASKED_AT + timedelta(seconds=seconds))

    def items(self) -> list[list[int | str]]:
        """For each call, the numbers of its exchanges, and `remark` for a remark."""
        return [
            [
                "remark" if "remark" in said else int(said["question"].split(":")[0])
                for said in given(request)
            ]
            for request in self.claude.requests
        ]

    def end(self) -> None:
        """Let the quiet time of every conversation pass."""
        self.now += QUIET
        self.readings.check()

    def asked(self) -> list[list[int]]:
        """For each call of the model, the numbers of the exchanges that it was given."""
        return [
            [int(said["question"].split(":")[0]) for said in given(request)]
            for request in self.claude.requests
        ]

    async def calls(self, count: int) -> None:
        await wait_until(lambda: len(self.claude.requests) >= count)

    def entries(self) -> list[dict[str, Any]]:
        files = (self.settings.data_dir / "journal").glob("*.jsonl")
        return [json.loads(line) for file in files for line in file.read_text().splitlines()]


def given(request: dict[str, Any]) -> list[dict[str, Any]]:
    exchanges: list[dict[str, Any]] = json.loads(request["messages"][0]["content"])["exchanges"]
    return exchanges


def warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING]


# READ-AC1, AC 1
def test_a_conversation_ends_after_its_quiet_time(clean_env: Path) -> None:
    rig = Rig(reading_reply(), reading_reply())

    async def go() -> None:
        rig.join(1, 2)
        rig.now = QUIET - 1
        rig.readings.check()
        rig.join(3)  # not ended yet, and it starts the quiet time anew
        rig.now = 2 * QUIET - 2
        rig.join(4)
        rig.now += QUIET
        rig.join(5)  # ends what is due before it joins, so this begins a new one
        await rig.calls(1)
        rig.join(6)
        rig.now += QUIET
        rig.readings.heard(CHAT)  # ends what is due too, though it adds nothing
        await rig.calls(2)
        await rig.readings.close()

    asyncio.run(go())

    assert rig.asked() == [[1, 2, 3, 4], [5, 6]]


# READ-AC1, AC 1
@pytest.mark.parametrize(
    ("next_at", "read"),
    [(240 + QUIET - 1, [[1, 2, 3]]), (240 + QUIET, [[1, 2]])],
    ids=["one second before the end", "at the end"],
)
def test_a_turn_or_message_starts_the_quiet_time_anew(
    clean_env: Path, next_at: float, read: list[list[int]]
) -> None:
    rig = Rig(reading_reply())

    async def go() -> None:
        rig.join(1, 2)
        rig.now = 240
        rig.readings.heard(CHAT)  # it adds nothing yet, and may never
        rig.now = next_at
        rig.join(3)  # ends what is due before it joins
        rig.end()
        await rig.calls(1)
        await rig.readings.close()

    asyncio.run(go())

    assert rig.asked() == read


# READ-AC4, AC 2
def test_a_conversation_of_one_exchange_is_not_read(clean_env: Path) -> None:
    rig = Rig(reading_reply())

    async def go() -> None:
        rig.join(1, key=1)
        rig.join(2, 3, key=2)
        rig.end()
        await rig.calls(1)
        rig.end()
        await rig.readings.close()

    asyncio.run(go())

    assert rig.asked() == [[2, 3]]


# READ-AC4, AC 4
def test_a_remark_after_an_exchange_is_read_with_it_and_a_lone_one_is_not(
    clean_env: Path,
) -> None:
    rig = Rig(reading_reply(found(1, 2, kind="thanked", verdict="good")))

    async def go() -> None:
        # Key 1: one exchange, then a remark: read.
        rig.join(1, key=1)
        rig.turn(1)
        rig.say("Thanks.", key=1)
        # Key 2: one exchange alone: not read. Key 3: a remark with no exchange before it.
        rig.join(2, key=2)
        rig.turn(3)
        rig.say("Thanks.", key=3)
        rig.end()
        await wait_until(lambda: rig.kept)
        rig.end()
        await rig.readings.close()

    asyncio.run(go())

    assert rig.items() == [[1, "remark"]]
    [sent] = given(rig.claude.requests[0])[1:]
    assert sent == {"number": 2, "remark": "Thanks."}
    # The finding is kept with the exchange, never with the remark.
    assert [said for said, _ in rig.kept] == [exchange(1)]


# READ-AC4, AC 4
def test_a_remark_joins_only_after_a_turn_that_added_an_exchange(clean_env: Path) -> None:
    rig = Rig(reading_reply())

    async def go() -> None:
        rig.join(1, 2)
        rig.turn()  # this turn added nothing: a pending reply, or a failed turn
        rig.turn()
        rig.say("Thanks.")  # so the turn before it added nothing
        rig.end()
        await rig.calls(1)
        await rig.readings.close()

    asyncio.run(go())

    assert rig.items() == [[1, 2]]


# READ-AC5, AC 4, AC 3
def test_a_remark_counts_towards_the_latest_twenty_and_sorts_by_its_time(
    clean_env: Path,
) -> None:
    rig = Rig(reading_reply())

    async def go() -> None:
        rig.join(1, *range(3, 21))
        rig.turn()
        rig.say("Thanks.", seconds=100)
        # A slow exchange (number 2) joins after the remark, though it was asked before it.
        rig.join(2)
        rig.end()
        await rig.calls(1)
        await rig.readings.close()

    asyncio.run(go())

    # 20 exchanges and a remark: the first exchange drops out, the remark is last.
    assert rig.items() == [[*range(2, 21), "remark"]]
    assert [said["number"] for said in given(rig.claude.requests[0])] == list(range(1, 21))


# READ-AC18, AC 4
def test_a_remark_is_not_remembered_judged_or_logged(
    clean_env: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    rig = Rig(reading_reply(found(1, 2, kind="thanked", verdict="good")))

    async def go() -> None:
        rig.join(1)
        rig.turn()
        rig.say("Thanks, Zanzibar!")
        rig.end()
        await wait_until(lambda: rig.kept)
        await rig.readings.close()

    asyncio.run(go())

    assert [said for said, _ in rig.kept] == [exchange(1)]  # `keep` never gets a remark
    logged = "\n".join(r.getMessage() for r in caplog.records if r.levelno > logging.DEBUG)
    assert "Zanzibar" not in logged


# READ-AC5, AC 3
@pytest.mark.parametrize(("count", "first"), [(20, 1), (21, 2)])
def test_the_latest_exchanges_are_read_in_the_order_asked(
    clean_env: Path, count: int, first: int
) -> None:
    rig = Rig(reading_reply(found(1, 2)))

    async def go() -> None:
        # A slow question's answer joins after the answer to the next question.
        rig.join(1, 2, *range(4, count + 1), 3)
        rig.end()
        await wait_until(lambda: rig.kept)
        await rig.readings.close()

    asyncio.run(go())

    assert rig.asked() == [list(range(first, count + 1))]
    assert [said["number"] for said in given(rig.claude.requests[0])] == list(range(1, 21))
    # The finding goes with the exchange that the model was given under its number.
    [(said, finding)] = rig.kept
    assert said == exchange(first)
    assert finding.kind is SignKind.CORRECTED
    assert finding.sentence == SENTENCE


# READ-AC11, AC 8
def test_readings_run_one_after_another_and_hold_nothing_up(clean_env: Path) -> None:
    rig = Rig(reading_reply(), reading_reply(), reading_reply())
    held = Held(rig.claude)

    async def go() -> None:
        rig.join(1, 2, key=1)
        rig.join(3, 4, key=2)
        rig.end()
        await held.call(0)
        # While a call has not returned, exchanges are taken as ever.
        rig.readings.heard(3)
        rig.join(5, key=3)
        rig.join(6, key=3)
        rig.end()
        await asyncio.sleep(0.05)  # time for a second call to begin, if one could
        held.release(0)
        await held.call(1)
        held.release(1)
        await held.call(2)
        held.release(2)
        await rig.readings.close()

    asyncio.run(go())

    assert held.events == ["start", "end"] * 3
    assert rig.asked() == [[1, 2], [3, 4], [5, 6]]


# READ-AC11, AC 8
def test_a_stop_does_not_wait_for_a_call(clean_env: Path) -> None:
    rig = Rig(reading_reply(found(1, 2)), reading_reply())
    held = Held(rig.claude)

    async def go() -> None:
        rig.join(1, 2, key=1)
        rig.join(3, 4, key=2)
        rig.end()
        await held.call(0)
        async with asyncio.timeout(2):
            await rig.readings.close()
        held.release(0)
        await asyncio.sleep(0.05)  # the late reply arrives

    asyncio.run(go())

    assert rig.kept == []
    assert len(rig.claude.requests) == 1


# READ-AC11, AC 8
def test_a_stop_lets_a_write_under_way_finish(clean_env: Path) -> None:
    rig = Rig(reading_reply(found(1, 2), found(2, 3)))
    writing = threading.Event()
    may_write = threading.Event()

    def slowly(said: ReadExchange, finding: Finding) -> None:
        writing.set()
        assert may_write.wait(10), "the test never let the write go on"
        rig.kept.append((said, finding))

    rig.keep = slowly

    async def go() -> None:
        rig.join(1, 2, 3)
        rig.end()
        await wait_until(writing.is_set)
        closing = asyncio.create_task(rig.readings.close())
        await asyncio.sleep(0.05)
        assert not closing.done()
        may_write.set()
        await closing

    asyncio.run(go())

    assert [said for said, _ in rig.kept] == [exchange(1), exchange(2)]


# READ-AC12, JRN-AC23, PRM-AC25, AC 8, AC 9
@pytest.mark.parametrize(
    ("replies", "failure", "calls", "entries"),
    [
        pytest.param([httpx.Response(500, json={})], "InternalServerError", 1, 0, id="error"),
        pytest.param([reading_reply(stop_reason="max_tokens")], "ValueError", 1, 1, id="cut off"),
        pytest.param([words("no result")], "ValidationError", 1, 1, id="no result"),
        pytest.param([reading_reply()], "TimeoutError", 1, 0, id="too long"),
        pytest.param([], "FileNotFoundError", 0, 0, id="no prompt"),
    ],
)
def test_a_failed_reading_keeps_nothing_and_warns_once(
    clean_env: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    replies: list[Reply],
    failure: str,
    calls: int,
    entries: int,
) -> None:
    rig = Rig(*replies)
    held = None
    if failure == "TimeoutError":
        monkeypatch.setattr(call, "READING_SECONDS", 0.05)
        held = Held(rig.claude)
    if failure == "FileNotFoundError":
        monkeypatch.setitem(prompts.FILES, "conversation-reading", "reading/missing.md")

    async def go() -> None:
        rig.join(1, 2)
        rig.end()
        await wait_until(lambda: warnings(caplog))
        rig.end()  # it is not tried a second time
        await asyncio.sleep(0.05)
        await rig.readings.close()
        assert len(rig.entries()) == entries
        if held is not None:
            await held.call(0)  # on a busy machine it may only now have begun
            held.release(0)  # the reply that comes too late is paid for all the same
            await wait_until(rig.entries)

    asyncio.run(go())

    assert rig.kept == []
    assert len(rig.claude.requests) == calls
    [warning] = warnings(caplog)
    assert warning.endswith(failure)
    assert not any(word in warning for word in SECRET_WORDS)


# JRN-AC23, ALR-AC7, AC 9
def test_a_reading_adds_its_own_journal_entry(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SPEAKER_LLM_MODEL", "claude-sonnet-5-6")
    # At 2 dollars for a million tokens that are read, this call costs 6 dollars.
    usage = {"input_tokens": 3_000_000, "output_tokens": 5}
    rig = Rig(reading_reply(found(1, 2)) | {"usage": usage})
    alerts: list[str] = []

    async def send(alert: str) -> None:
        alerts.append(alert)

    async def go() -> None:
        rig.join(1, 2)
        rig.end()
        await wait_until(lambda: rig.kept)
        await rig.readings.close()
        # What the bot tells of this month's spending.
        await Watch(rig.settings, Journal(rig.settings), send, now=utc_now).check()

    asyncio.run(go())

    [entry] = rig.entries()
    assert set(entry) == {"at", "source", "usage", "reading"}
    assert entry["reading"] is True
    assert entry["source"] == "speaker"
    [usage] = entry["usage"]
    assert usage["model"] == rig.settings.llm_model
    assert (usage["input_tokens"], usage["output_tokens"]) == (3_000_000, 5)
    assert alerts == ["Claude has cost about $6.00 this month. That is past your $5 mark."]


# READ-AC14, AC 10
def test_a_reading_logs_no_word_and_is_not_traced(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    traced: list[object] = []
    monkeypatch.setattr(tracing, "send_trace", lambda *args, **_: traced.append(args))
    monkeypatch.setattr(tracing, "make_exporter", traced.append)
    caplog.set_level(logging.DEBUG)
    rig = Rig(reading_reply(found(1, 2)))

    async def go() -> None:
        rig.join(1, 2)
        rig.end()
        await wait_until(lambda: rig.kept)
        await rig.readings.close()

    asyncio.run(go())

    logged = "\n".join(r.getMessage() for r in caplog.records if r.levelno > logging.DEBUG)
    for word in (*SECRET_WORDS, str(CHAT)):
        assert word not in logged
    assert traced == []


# READ-AC13, AC 8
def test_a_restart_reads_nothing_held_before(clean_env: Path) -> None:
    rig = Rig(reading_reply())

    async def go() -> None:
        rig.join(1, 2)
        await rig.readings.close()
        rig.readings = rig.new_readings()
        rig.end()
        rig.join(3, 4)
        rig.end()
        await rig.calls(1)
        await rig.readings.close()

    asyncio.run(go())

    assert rig.asked() == [[3, 4]]


# READ-AC15, AC 1
def test_with_no_answers_kept_nothing_is_held(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")
    rig = Rig()

    async def go() -> None:
        rig.readings.heard(CHAT)
        rig.join(1, 2)
        rig.end()
        await asyncio.sleep(0.05)
        await rig.readings.close()

    asyncio.run(go())

    assert rig.claude.requests == []


# READ-AC1, AC 1
def test_a_started_reading_ends_conversations_by_itself(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(held_module, "TICK_SECONDS", 0.01)
    rig = Rig(reading_reply())

    async def go() -> None:
        rig.readings.start()
        rig.join(1, 2)
        rig.now = QUIET  # and no one calls `check`
        await rig.calls(1)
        await rig.readings.close()

    asyncio.run(go())

    assert rig.asked() == [[1, 2]]


# READ-AC16, ALR-AC7, AC 13: the guide is what the owner reads, so what it says is the behaviour.
def test_the_setup_guide_says_what_a_reading_sends_keeps_and_costs() -> None:
    guide = (REPO_ROOT / "docs/setup-guide.md").read_text(encoding="utf-8")

    def of_level_two(heading: str) -> str:
        return guide.split(f"\n## {heading}\n")[1].split("\n## ")[0]

    bot_part = of_level_two("The Telegram bot")
    part = bot_part.split("\n### Reading finished conversations\n")[1].split("\n### ")[0]
    command = "docker compose --profile telegram exec telegram homespeaker findings"

    for needed in (
        "sent to Claude once more as a whole",
        "guests included",
        "one sentence on how the conversation went",
        "30 days",
        f"{command} show <id>",
        f"{command} delete <id>",
        f"{command} delete --all",
        "`SPEAKER_CASE_DAYS=0`",
        "gateway and the bot together",
    ):
        assert needed in part
    assert any(line.split("#")[0].rstrip().endswith(command) for line in part.splitlines())

    [key] = [line for line in bot_part.splitlines() if "bot itself needs" in line]
    assert "reading of finished conversations" in key
    for part in (bot_part, of_level_two("The smart agent")):
        [cost] = [line for line in part.split("\n\n") if "spending alerts" in line.lower()]
        [counted] = [one for one in cost.split(". ") if "every model call" in one]
        assert "readings" in counted
        [left_out] = [one for one in cost.split(". ") if "are not counted" in one]
        assert "`reading-eval`" in left_out
