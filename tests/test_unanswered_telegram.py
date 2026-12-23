"""Tests for the bot's noting of questions, as question-cases.spec.md states it.

The bot stops only once a test has seen what it waits for, so that no check is
dropped by the stop before the test saw its verdict. The brain is replaced at its
socket, and the fake Claude answers checks only.
"""

from __future__ import annotations

import asyncio
import logging
import os
import shutil
import signal
import tempfile
from collections.abc import Callable, Iterator
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest

from homespeaker.brain.client import Reply
from homespeaker.brain.messages import Request, failed
from homespeaker.clock import utc_now
from homespeaker.conversation import Exchange
from homespeaker.records import ToolCall
from homespeaker.settings import Settings
from homespeaker.telegram import bot
from homespeaker.telegram.watch import Watch
from homespeaker.unanswered import WayIn, store
from homespeaker.unanswered.cases import Ability, Case, Cause
from homespeaker.unanswered.store import CaseStore
from tests.conftest import set_clock
from tests.test_agent import API_KEY
from tests.test_telegram_bot import (
    BEFORE_NINE,
    OWNER,
    START,
    STRANGER,
    TOKEN,
    FakeBrain,
    FakeTelegram,
    run,
    update,
)
from tests.test_unanswered_gateway import (
    SortingClaude,
    cases,
    lines,
    questions_journalled,
    questions_on_disk,
)
from tests.test_unanswered_notes import ANSWER, EXPLANATION, NOT_ANSWERED, verdict

pytestmark = pytest.mark.usefixtures("noting")

LINE = "Question answered:"


@pytest.fixture(autouse=True)
def environment(
    clean_env: object, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> Iterator[None]:
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", TOKEN)
    monkeypatch.setenv("TELEGRAM_ACCOUNTS", str(OWNER))
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "INFO")
    caplog.set_level(logging.INFO)
    # Short enough for a Unix socket, and so that no test reaches a brain of this machine.
    home = Path(tempfile.mkdtemp(prefix="hs-", dir="/tmp"))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(bot, "utc_now", lambda: BEFORE_NINE)
    yield
    shutil.rmtree(home, ignore_errors=True)


class Until(FakeTelegram):
    """A Telegram that does not stop the bot before `done` says so, or 10 seconds."""

    def __init__(self, *updates: dict[str, Any], done: Callable[[], object]) -> None:
        super().__init__(*updates)
        self.done = done


def seen(caplog: pytest.LogCaptureFixture, count: int) -> Callable[[], bool]:
    return lambda: len(lines(caplog)) >= count


# CASE-AC3, AC 1; JRN-AC13
def test_an_answer_that_telegram_does_not_take_is_a_case(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    claude = SortingClaude()
    telegram = Until(update(1, text="Trams?"), done=seen(caplog, 1))
    telegram.failing_sends = {2}
    brain = FakeBrain("tram " * 1000)

    assert run(monkeypatch, telegram, claude, brain=brain) == 0

    [case] = cases()
    assert (case.way_in, case.cause) == (WayIn.TELEGRAM, Cause.NOT_DELIVERED)
    assert (case.stage, case.kind) == ("sending the answer", "NetworkError")
    assert case.question == "Trams?"
    assert claude.checks == []
    [entry] = questions_journalled()
    assert "failed_stage" not in entry


# CASE-AC3, AC 1
def test_a_failed_question_with_an_untaken_apology_is_the_brains_case(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    telegram = Until(update(1, text="Trams?"), done=seen(caplog, 1))
    telegram.failing_sends = {1}
    brain = FakeBrain(failed("Sorry.", "brain", "SomeError"))

    assert run(monkeypatch, telegram, SortingClaude(), brain=brain) == 0

    [case] = cases()
    assert (case.cause, case.stage, case.answer) == (Cause.FAILED, "brain", None)


@pytest.mark.parametrize(
    ("reply", "stage", "kind"),
    [
        (failed("Sorry.", "brain", "limit"), "brain", "limit"),
        (None, "connection", "FileNotFoundError"),
    ],
    ids=["failed run", "no brain"],
)
# CASE-AC33, CASE-AC19, AC 8
def test_a_reply_that_names_a_failure_is_a_case_without_a_check(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    reply: Reply | None,
    stage: str,
    kind: str,
) -> None:
    # Made here: a brain gives each reply once, and `--clock` runs this test once an hour.
    brain = None if reply is None else FakeBrain(reply)
    claude = SortingClaude()
    telegram = Until(update(1, text="Trams?"), done=seen(caplog, 1))

    assert run(monkeypatch, telegram, claude, brain=brain) == 0

    [case] = cases()
    assert (case.way_in, case.cause) == (WayIn.TELEGRAM, Cause.FAILED)
    assert (case.stage, case.kind) == (stage, kind)
    assert (case.question, case.answer) == ("Trams?", None)
    assert claude.checks == []
    assert lines(caplog) == [f"{LINE} no ({Cause.FAILED}); tools: unknown"]


# CASE-AC17, CASE-AC20, AC 8
def test_a_pending_question_is_no_case_and_its_line_says_pending(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    claude = SortingClaude()
    telegram = Until(update(1, text="Trams?"), done=seen(caplog, 1))

    assert run(monkeypatch, telegram, claude, brain=FakeBrain(Reply("Later.", pending=True))) == 0

    assert cases() == []
    assert claude.checks == []
    assert lines(caplog) == [f"{LINE} pending; tools: unknown"]


@pytest.mark.parametrize("hint_sent", [True, False], ids=["hint sent", "hint not sent"])
# CASE-AC5, AC 1
def test_a_message_that_is_not_text_is_a_case_of_its_kind(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, hint_sent: bool
) -> None:
    voice = {"file_id": "a", "file_unique_id": "b", "duration": 1}
    photo = [{"file_id": "c", "file_unique_id": "d", "width": 1, "height": 1}]
    telegram = Until(
        update(1, voice=voice),
        update(2, photo=photo, caption="Quagga"),
        update(3, **START),
        update(4, STRANGER, voice=voice),
        done=seen(caplog, 2),
    )
    if not hint_sent:
        telegram.answer_for = lambda chat, text: 500

    assert run(monkeypatch, telegram, SortingClaude()) == 0

    kept: list[Case] = sorted(cases(), key=lambda case: case.message_kind or "")
    assert [case.message_kind for case in kept] == ["photo", "voice message"]
    for case in kept:
        assert (case.way_in, case.cause) == (WayIn.TELEGRAM, Cause.NOT_TEXT)
        assert case.ability is Ability.READING
        assert (case.question, case.answer) == (None, None)
        assert "Quagga" not in case.model_dump_json()


# CASE-AC5, AC 6
def test_a_service_message_gets_the_hint_and_is_no_case(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    pinned = {
        "message_id": 1,
        "date": 1_797_000_000,
        "chat": {"id": OWNER, "type": "private"},
        "text": "Quagga",
    }
    telegram = Until(
        update(1, pinned_message=pinned),
        update(2, message_auto_delete_timer_changed={"message_auto_delete_time": 86400}),
        update(3, voice={"file_id": "a", "file_unique_id": "b", "duration": 1}),
        update(4, photo=[{"file_id": "c", "file_unique_id": "d", "width": 1, "height": 1}]),
        done=seen(caplog, 2),
    )

    assert run(monkeypatch, telegram, SortingClaude()) == 0

    assert telegram.sent == [(OWNER, bot.TEXT_ONLY)] * 4
    assert sorted(case.message_kind or "" for case in cases()) == ["photo", "voice message"]
    assert len(lines(caplog)) == 2


# CASE-AC6, AC 2; CASE-AC7, CASE-AC19, AC 8
def test_an_answered_text_is_checked_once_after_it_arrived(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    claude = SortingClaude(verdicts=(verdict(), verdict()))
    telegram = Until(update(1, text="Time?"), update(2, text="Date?"), done=seen(caplog, 2))
    arrived: list[list[str]] = []
    claude.on_check = lambda: arrived.append([text for _, text in telegram.sent])

    brain = FakeBrain(Reply("Noon.", every_tool_call=True), Reply("One.", every_tool_call=True))

    assert run(monkeypatch, telegram, claude, brain=brain) == 0

    assert len(claude.checks) == 2
    assert "Noon." in arrived[0]
    assert "One." in arrived[1]
    checked = {claude.given(n)["question"]: claude.given(n) for n in range(2)}
    assert [given["earlier"] for given in checked.values()] == [None, None]
    assert [given["tools"] for given in checked.values()] == [[], []]
    assert checked["Time?"]["answer"] == "Noon."
    assert cases() == []
    assert lines(caplog) == [f"{LINE} yes; tools: none"] * 2


# CHK-AC1, CASE-AC34, AC 2, AC 3
def test_the_check_holds_what_the_brains_reply_holds_of_its_basis(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    claude = SortingClaude(verdicts=(verdict(), verdict()))
    telegram = Until(update(1, text="Open?"), update(2, text="Sure?"), done=seen(caplog, 2))
    rests_on = Reply(
        "At nine.",
        tool_calls=(ToolCall("web_search", {"query": "quokka"}, "Quokka office", False, 1, 2),),
        every_tool_call=True,
        earlier=Exchange("Where is it?", "Downtown."),
    )
    brain = FakeBrain(rests_on, Reply("Yes."))  # the second names nothing, as an older brain does

    assert run(monkeypatch, telegram, claude, brain=brain) == 0

    checked = {claude.given(n)["question"]: claude.given(n) for n in range(2)}
    first, second = checked["Open?"], checked["Sure?"]
    assert first["tools"] == [{"name": "web_search", "result": "Quokka office"}]
    assert first["earlier"] == {"question": "Where is it?", "answer": "Downtown."}
    assert "tools_incomplete" not in first
    assert (second["earlier"], second["tools"], second["tools_incomplete"]) == (None, None, True)
    assert lines(caplog) == [f"{LINE} yes; tools: web_search", f"{LINE} yes; tools: unknown"]


# CASE-AC21, AC 7
def test_the_basis_of_a_reply_goes_to_its_check_and_to_nobody_else(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    claude = SortingClaude(verdicts=(NOT_ANSWERED,))
    telegram = Until(update(1, text="Open?"), done=seen(caplog, 1))
    reply = Reply(
        "At nine.",
        tool_calls=(ToolCall("web_search", {"query": "Zanzibar"}, "Quagga hours", False, 1, 2),),
        every_tool_call=True,
        earlier=Exchange("Ocelot?", "Tapir."),
    )

    assert run(monkeypatch, telegram, claude, brain=FakeBrain(reply)) == 0

    given = claude.given(0)
    assert given["tools"] == [{"name": "web_search", "result": "Quagga hours"}]
    assert given["earlier"] == {"question": "Ocelot?", "answer": "Tapir."}
    assert telegram.sent == [(OWNER, "At nine.")]
    files = (Settings().data_dir / "journal").glob("*.jsonl")
    logged = [r.getMessage() for r in caplog.records if r.levelno > logging.DEBUG]
    outside = "\n".join([*(file.read_text() for file in files), *logged])
    for word in ("Zanzibar", "Quagga", "Ocelot", "Tapir"):
        assert word not in outside


# CASE-AC13, AC 2
def test_a_held_check_delays_no_answer_of_the_same_chat(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    claude = SortingClaude(verdicts=(verdict(), verdict()))
    claude.gate.clear()
    telegram = Until(update(1, text="One?"), update(2, text="Two?"), done=seen(caplog, 2))
    held_when_answered: list[bool] = []

    def on_send(_: int) -> None:
        if telegram.sent[-1][1] == "Second.":
            held_when_answered.append(not claude.released)
            claude.gate.set()

    telegram.on_send = on_send

    assert run(monkeypatch, telegram, claude, brain=FakeBrain("First.", "Second.")) == 0

    assert held_when_answered == [True]
    assert len(claude.checks) == 2


# CASE-AC15, AC 2
def test_a_stop_sends_the_answer_and_does_not_wait_for_its_check(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    claude = SortingClaude(verdicts=(NOT_ANSWERED,))
    claude.gate.clear()

    async def brain(_: Request) -> Reply:
        os.kill(os.getpid(), signal.SIGTERM)  # as `docker compose stop` does
        await asyncio.sleep(0.3)
        return Reply("Done.", every_tool_call=True)

    telegram = FakeTelegram(update(1, text="Hello?"))

    assert run(monkeypatch, telegram, claude, brain=brain) == 0
    waited = list(claude.released)
    claude.gate.set()

    assert waited == []
    assert telegram.sent == [(OWNER, "Done.")]
    assert cases() == []
    assert lines(caplog) == [f"{LINE} unchecked; tools: none"]


# CASE-AC10, AC 3; CASE-AC21, STORE-AC3, AC 6
def test_a_text_found_not_answered_is_a_case_and_its_words_stay_out_of_journal_and_log(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    question = "Will Zanzibar get rain?"
    claude = SortingClaude(verdicts=(NOT_ANSWERED,))
    telegram = Until(update(1, text=f"{question} {API_KEY}"), done=seen(caplog, 1))
    before = utc_now()

    assert run(monkeypatch, telegram, claude, brain=FakeBrain(ANSWER)) == 0

    [case] = cases()
    assert before <= case.at <= utc_now()
    assert (case.way_in, case.cause) == (WayIn.TELEGRAM, Cause.COULD_NOT_HELP)
    assert (case.question, case.answer) == (f"{question} **********", ANSWER)
    assert (case.ability, case.explanation) == (Ability.WEATHER, EXPLANATION)
    files = (Settings().data_dir / "journal").glob("*.jsonl")
    logged = [r.getMessage() for r in caplog.records if r.levelno > logging.DEBUG]
    outside = "\n".join([*(file.read_text() for file in files), *logged])
    for word in ("Zanzibar", "Quagga", "Narwhal", API_KEY):
        assert word not in outside


def keep_case(question: str, *, days_old: int) -> None:
    then = utc_now() - timedelta(days=days_old)
    CaseStore(Settings(), now=lambda: then).add(
        way_in=WayIn.TELEGRAM, cause=Cause.FAILED, question=question
    )


@pytest.mark.parametrize("at", ["08:00", "10:00"])
# DEV-AC11 (DEV-B11), AC 1, AC 2
def test_the_hour_changes_no_message_of_a_test_of_the_bot(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, at: str
) -> None:
    set_clock(monkeypatch, at)
    keep_case("Rain?", days_old=1)  # what the bot would tell on its own from 9:00
    checks: list[None] = []
    check = Watch.check

    async def checked(watch: Watch) -> None:
        await check(watch)
        checks.append(None)

    monkeypatch.setattr(Watch, "check", checked)
    voice = {"file_id": "a", "file_unique_id": "b", "duration": 1}
    # Stopped only after a whole check, so that a message of its own had its chance.
    telegram = Until(update(1, voice=voice), done=lambda: bool(checks) and seen(caplog, 1)())

    assert run(monkeypatch, telegram, SortingClaude()) == 0

    assert checks
    assert telegram.sent == [(OWNER, bot.TEXT_ONLY)]


# ALR-AC8, AC 11
def test_a_long_message_about_cases_arrives_whole_in_parts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TELEGRAM_ACCOUNTS", f"{OWNER}, 1002")
    # After 9:00 in the home's time zone, whenever the test runs.
    noon = utc_now().replace(hour=12)
    monkeypatch.setattr(bot, "utc_now", lambda: noon)
    explanations = [f"Recipe number {number} was asked for. " * 8 for number in range(30)]
    for explanation in explanations:
        CaseStore(Settings(), now=lambda: noon).add(
            way_in=WayIn.TELEGRAM,
            cause=Cause.LACKED,
            ability=Ability.OTHER,
            explanation=explanation,
        )
    telegram = Until(done=lambda: "number 29 " in "".join(text for _, text in telegram.sent))

    assert run(monkeypatch, telegram, SortingClaude()) == 0

    assert len(telegram.sent) > 1
    assert {account for account, _ in telegram.sent} == {OWNER}
    assert all(len(text) <= 4096 for _, text in telegram.sent)
    message = "".join(text for _, text in telegram.sent)
    assert all(explanation in message for explanation in explanations)


# STORE-AC4, AC 5
def test_the_running_bot_deletes_old_cases(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(store, "TIDY_SECONDS", 0.01)
    kept: list[bool] = []

    def old_case_gone() -> bool:
        # Asked while the bot polls, so the cases come after its start.
        if not kept:
            keep_case("young", days_old=29)
            keep_case("old", days_old=31)
            kept.append(True)
        return questions_on_disk() == ["young"]

    assert run(monkeypatch, Until(done=old_case_gone), SortingClaude()) == 0

    assert questions_on_disk() == ["young"]


@pytest.mark.parametrize(
    ("days", "arguments", "left"),
    [
        ("30", (), ["young"]),
        ("0", (), []),
        ("0", ("--list-accounts",), ["old", "young"]),
    ],
    ids=["30 days", "no days", "listing accounts"],
)
# STORE-AC5, AC 5
def test_a_bot_that_starts_deletes_what_is_too_old(
    monkeypatch: pytest.MonkeyPatch, days: str, arguments: tuple[str, ...], left: list[str]
) -> None:
    monkeypatch.setenv("SPEAKER_CASE_DAYS", days)
    keep_case("young", days_old=29)
    keep_case("old", days_old=31)

    assert run(monkeypatch, FakeTelegram(), SortingClaude(), *arguments) == 0

    assert questions_on_disk() == left
