"""Tests for the reading of a finished conversation (conversation-reading.spec.md).

The model is replaced at HTTP level, so a test reads what was really sent.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import anthropic
import httpx2 as httpx
import pytest
from anthropic.types import Message

from homespeaker.marked.answers import Finding, Reason, SignKind, Verdict
from homespeaker.reading import call
from homespeaker.settings import Settings
from tests.test_agent import API_KEY, FakeClaude, message, text, words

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
    *findings: dict[str, Any], exchanges: Sequence[Said] = (Said(), Said(), Said())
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
    assert "silence" in system
    assert "change of topic" in system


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
