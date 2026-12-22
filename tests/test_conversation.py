"""The short memory of a conversation."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from homespeaker.conversation import Conversation, Exchange
from tests.test_agent import SteppingClock


def exchange(number: int) -> Exchange:
    return Exchange(question=f"Question {number}?", answer=f"Answer {number}.")


# CONV-AC1, AC 8
def test_an_exchange_gives_its_question_and_answer() -> None:
    made = Exchange("Is it raining?", "No, it is dry.")

    assert made.question == "Is it raining?"
    assert made.answer == "No, it is dry."


# CONV-AC2
def test_a_conversation_gives_its_four_latest_exchanges_oldest_first() -> None:
    conversation = Conversation(300.0)
    assert conversation.exchanges() == ()

    for number in range(1, 6):
        conversation.add(exchange(number))

    assert conversation.exchanges() == (exchange(2), exchange(3), exchange(4), exchange(5))


# CONV-AC3
def test_a_quiet_time_empties_a_conversation() -> None:
    clock = SteppingClock()
    conversation = Conversation(300.0, clock=clock.monotonic)
    conversation.add(exchange(1))
    clock.advance(200.0)
    conversation.add(exchange(2))

    clock.advance(300.0)
    assert conversation.exchanges() == (exchange(1), exchange(2))

    clock.advance(1.0)
    assert conversation.exchanges() == ()


# CONV-AC3
def test_an_exchange_added_after_the_quiet_time_is_the_only_one() -> None:
    clock = SteppingClock()
    conversation = Conversation(300.0, clock=clock.monotonic)
    conversation.add(exchange(1))
    clock.advance(200.0)
    conversation.add(exchange(2))

    # Nothing reads the conversation before the next add.
    clock.advance(301.0)
    conversation.add(exchange(3))

    assert conversation.exchanges() == (exchange(3),)


# CONV-AC4, AC 8
def test_an_emptied_conversation_gives_only_what_is_added_afterwards() -> None:
    conversation = Conversation(300.0)
    conversation.add(exchange(1))
    conversation.add(exchange(2))

    conversation.clear()
    assert conversation.exchanges() == ()

    conversation.add(exchange(3))
    assert conversation.exchanges() == (exchange(3),)


# CONV-AC5, AC 8
def test_two_conversations_share_nothing() -> None:
    first = Conversation(300.0)
    second = Conversation(300.0)

    first.add(exchange(1))
    assert second.exchanges() == ()

    second.add(exchange(2))
    first.clear()
    assert second.exchanges() == (exchange(2),)


# CONV-AC6, AC 7
def test_exchanges_reach_no_file_and_no_log_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.chdir(tmp_path)
    caplog.set_level(logging.INFO)
    conversation = Conversation(300.0)

    conversation.add(Exchange("Is it raining?", "No, it is dry."))
    conversation.exchanges()

    assert list(tmp_path.iterdir()) == []
    assert "raining" not in caplog.text
    assert "dry" not in caplog.text


# CONV-AC7, AC 7
def test_printing_shows_no_words() -> None:
    made = Exchange("Is it raining?", "No, it is dry.")
    conversation = Conversation(300.0)
    conversation.add(made)

    for printed in (repr(made), str(made), repr(conversation), str(conversation)):
        for word in ("raining", "dry"):
            assert word not in printed
