"""Judging real answers in the background (docs/specs/answer-judging.spec.md).

Chance is off (`no_pick` in conftest) unless a test requests `picking`. The bot, the
gateway and the brain run with the fakes of their own tests.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import secrets
import shutil
import stat
import tempfile
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from zoneinfo import ZoneInfo

import httpx2
import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from telegram.ext import ApplicationBuilder

from homespeaker import agent, cli, journal, outbox, tracing
from homespeaker.brain.client import Reply, ask
from homespeaker.brain.messages import Incoming, Source
from homespeaker.clock import utc_now
from homespeaker.evaluation import judge
from homespeaker.evaluation.interface import ToolCall
from homespeaker.evaluation.report import ReportedExchange
from homespeaker.feedback import history
from homespeaker.journal import Journal
from homespeaker.judging import brain as brain_judging
from homespeaker.judging import ledger, traces, waiting
from homespeaker.marked.answers import (
    Details,
    Finding,
    KeptToolCall,
    Reason,
    SignKind,
    Verdict,
    details_of,
)
from homespeaker.marked.store import AnswerStore
from homespeaker.reading.held import Readings
from homespeaker.settings import Settings
from homespeaker.telegram import bot, sessions
from homespeaker.unanswered import WayIn
from homespeaker.unanswered.store import ID_PATTERN, CaseStore
from tests.conftest import REPO_ROOT
from tests.fake_claude_brain import FakeClaude as BrainClaude
from tests.fake_claude_brain import reply as brain_reply
from tests.fake_claude_brain import service_on_socket
from tests.fake_device import LabelledVoice, gateway, tone, wait_until
from tests.fake_phoenix import FakeAnnotations, FakeSpans
from tests.test_agent import API_KEY, FakeClaude, asks, use, words
from tests.test_brain_client import Recording, serving
from tests.test_brain_noting import pending, service
from tests.test_brain_service import outbox_holds
from tests.test_brain_tasks import asked, chat_and_tasks, until
from tests.test_gateway_command import Fakes, fakes, gateway_env, running_gateway
from tests.test_gateway_follow_up import follow_up, talking, turn
from tests.test_gateway_memory import SENTENCES, answer_started, finish, wake_word
from tests.test_gateway_reading import LongerAfterTheFirst
from tests.test_telegram_bot import (
    OWNER,
    START,
    TOKEN,
    FakeBrain,
    FakeTelegram,
    failure,
    journalled,
    quick_tries,
    run,
    update,
)
from tests.test_tracing import PHOENIX_KEY, refused
from tests.test_unanswered_notes import Held, verdict

__all__ = ["fakes", "gateway_env"]  # fixtures

HAND_OVER = asks(use("ask_smart_agent", {}))
NOT_ANSWERED = verdict(False, "could not help", "weather", "No data.")
# Taken before any test replaces it.
REAL_PICKED = waiting.picked
HOUR = 3600


@pytest.fixture(autouse=True)
def home(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """The keys, and a home folder whose path is short enough for a Unix socket."""
    folder = Path(tempfile.mkdtemp(prefix="hs-", dir="/tmp"))
    monkeypatch.setenv("HOME", str(folder))
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", TOKEN)
    monkeypatch.setenv("TELEGRAM_ACCOUNTS", str(OWNER))
    yield
    shutil.rmtree(folder, ignore_errors=True)


def waiting_files() -> list[dict[str, Any]]:
    folder = Settings().data_dir / "waiting"
    return [json.loads(file.read_text()) for file in sorted(folder.glob("*.json"))]


def name_of(asked_at: str) -> str:
    """The file name of a written question's answer: its key's digest."""
    at = datetime.fromisoformat(asked_at).astimezone(UTC).isoformat()
    return hashlib.sha256(f"{at}|Telegram".encode()).hexdigest()[:32]


def details(question: str = "A question?") -> Details:
    return details_of(
        asked_at=datetime(2026, 12, 22, 6, 0, tzinfo=UTC),
        way_in=WayIn.TELEGRAM,
        question=question,
        earlier=(),
        tool_calls=(),
        model_calls=(),
    )


def put_old(relative: str, hours: float) -> Path:
    """A file of the data folder that was last written this many hours ago."""
    file = Settings().data_dir / relative
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text("{}")
    then = time.time() - hours * HOUR
    os.utime(file, (then, then))
    return file


# AJUD-AC11
def test_a_left_answer_is_a_private_file_with_the_keys_masked() -> None:
    kept = details(f"Is {API_KEY} a key?")

    waiting.leave(Settings(), kept, f"It is {API_KEY}.", waiting.ChosenFor.RANDOM)
    # A second wish to judge it changes nothing: a random pick stays `random`.
    waiting.leave(Settings(), kept, "Other.", waiting.ChosenFor.BAD_SIGN)

    [file] = (Settings().data_dir / "waiting").iterdir()
    assert file.name == f"{name_of('2026-12-22T06:00:00+00:00')}.json"
    assert stat.S_IMODE(file.stat().st_mode) == 0o600
    [left] = waiting_files()
    assert API_KEY not in file.read_text()
    assert left["question"] == "Is ********** a key?"
    assert left["answer"] == "It is **********."
    assert left["chosen_for"] == "random"
    assert ID_PATTERN.fullmatch(left["id"])
    assert set(left) == {*Details.model_fields, "id", "answer", "chosen_for"}


# AJUD-AC13
def test_with_keeping_off_nothing_is_left(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")

    waiting.leave(Settings(), details(), "An answer.", waiting.ChosenFor.RANDOM)

    assert waiting_files() == []


# AJUD-AC11
def test_a_failed_write_is_warned_about_by_its_type(caplog: pytest.LogCaptureFixture) -> None:
    Settings().data_dir.mkdir(parents=True)
    (Settings().data_dir / "waiting").write_text("a file where the folder belongs")

    waiting.leave(Settings(), details("Narwhal?"), "Quokka.", waiting.ChosenFor.RANDOM)

    [record] = [one for one in caplog.records if one.levelno >= logging.WARNING]
    assert re.search(r"\w+Error$", record.getMessage())
    for private in ("Narwhal", "Quokka", str(Settings().data_dir)):
        assert private not in record.getMessage()


OLD_FILES = ["waiting/a.json", "waiting/a.tmp", "judging/cases/a", "judging/sent/a"]


# AJUD-AC12
def test_what_waited_for_48_hours_is_deleted_and_no_younger_file() -> None:
    old = [put_old(name, 49) for name in OLD_FILES]
    young = [put_old(name.replace("/a", "/b"), 47) for name in OLD_FILES]

    waiting.tidy(Settings())

    assert [file.exists() for file in old] == [False] * len(old)
    assert [file.exists() for file in young] == [True] * len(young)


# AJUD-AC12
def test_the_bot_deletes_old_files_without_the_brain(monkeypatch: pytest.MonkeyPatch) -> None:
    old = put_old("waiting/a.json", 49)

    assert run(monkeypatch, FakeTelegram(), FakeClaude()) == 0

    assert not old.exists()


# AJUD-AC12
def test_the_gateway_deletes_old_files_without_the_brain(fakes: Fakes) -> None:
    old = put_old("waiting/a.json", 49)

    async def scenario() -> None:
        async with running_gateway(fakes):
            assert not old.exists()

    asyncio.run(scenario())


# AJUD-AC2
def test_one_answer_in_ten_is_picked(monkeypatch: pytest.MonkeyPatch) -> None:
    drawn = iter(range(10))

    def draw(bound: int) -> int:
        assert bound == 10
        return next(drawn)

    monkeypatch.setattr(secrets, "randbelow", draw)

    assert sum(REAL_PICKED() for _ in range(10)) == 1


# AJUD-AC2, AJUD-AC11
@pytest.mark.usefixtures("picking")
def test_a_sent_answer_that_is_picked_waits_as_random(monkeypatch: pytest.MonkeyPatch) -> None:
    brain = FakeBrain(Reply("Noon.", trace_id="ab" * 16))
    telegram = FakeTelegram(update(1, text="When?"))

    assert run(monkeypatch, telegram, FakeClaude(), brain=brain) == 0

    [left] = waiting_files()
    assert (left["question"], left["answer"], left["chosen_for"]) == ("When?", "Noon.", "random")
    assert (left["way_in"], left["trace_id"]) == ("Telegram", "ab" * 16)


# AC 2, AJUD-AC2
@pytest.mark.usefixtures("noting")
@pytest.mark.parametrize("chance", ["picked", "not picked"])
@pytest.mark.parametrize("case", ["by the check", "by rule"])
def test_a_case_of_a_sent_answer_leaves_it_as_bad_sign_unless_picked(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch, chance: str, case: str
) -> None:
    if chance == "picked":
        monkeypatch.setattr(waiting, "picked", lambda: True)
    by_check = case == "by the check"
    answer = "No idea." if by_check else agent.COULD_NOT_FINISH
    claude = FakeClaude(*([NOT_ANSWERED] if by_check else []))
    telegram = FakeTelegram(update(1, text="Rain?"))
    telegram.done = lambda: CaseStore(Settings()).kept() and waiting_files()

    assert run(monkeypatch, telegram, claude, brain=FakeBrain(answer)) == 0

    [left] = waiting_files()
    assert left["answer"] == answer
    assert left["chosen_for"] == ("random" if chance == "picked" else "bad_sign")


# AJUD-AC4, AJUD-AC2
@pytest.mark.usefixtures("noting", "picking")
def test_no_failed_pending_undelivered_or_unasked_message_waits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    quick_tries(monkeypatch)
    outbox.send(Settings(), "Reminder: water the Quagga")
    brain = FakeBrain(failure(), Reply("Wait.", pending=True), "Unsent.")
    telegram = FakeTelegram(
        update(1, **START),
        update(2, text="Fails?"),
        update(3, text="Slow?"),
        update(4, text="Lost?"),
    )
    telegram.answer_for = lambda chat, text: 400 if text == "Unsent." else None
    telegram.done = lambda: len(journalled()) == 2 and not list(outbox.waiting(Settings()))

    assert run(monkeypatch, telegram, FakeClaude(), brain=brain) == 0

    assert waiting_files() == []


# AJUD-AC13
@pytest.mark.usefixtures("picking")
def test_with_keeping_off_no_sent_answer_waits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")
    outbox.send(Settings(), "Late.", conversation=f"telegram-{OWNER}", details=details())
    telegram = FakeTelegram(update(1, text="When?"))

    assert run(monkeypatch, telegram, FakeClaude(), brain=FakeBrain("Noon.")) == 0

    assert waiting_files() == []
    assert not (Settings().data_dir / "judging").exists()


# AJUD-AC1, AJUD-AC2
@pytest.mark.usefixtures("picking")
@pytest.mark.parametrize("traced", [True, False], ids=["traced", "not traced"])
def test_a_spoken_answer_waits_once_it_was_sent_whole(
    traced: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    exporter = InMemorySpanExporter()
    if traced:
        monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
        monkeypatch.setattr(tracing, "make_exporter", lambda settings: exporter)

    async def scenario() -> None:
        # Long enough that the turn cannot end before the look at the folder.
        voice = LabelledVoice(seconds=2.0)
        async with gateway(FakeClaude(words("Noon.")), voice=voice) as rig:
            await answer_started(rig, "When?")
            assert waiting_files() == []  # it is still being played
            await rig.device.turns_ended(1)
            await wait_until(waiting_files)

    asyncio.run(scenario())

    [left] = waiting_files()
    assert (left["question"], left["answer"], left["spoken"]) == ("When?", "Noon.", "Noon.")
    assert (left["way_in"], left["chosen_for"]) == ("speaker", "random")
    turns = [
        f"{span.context.trace_id:032x}"
        for span in exporter.get_finished_spans()
        if span.name == "turn" and span.context
    ]
    assert [left["trace_id"]] == (turns if traced else [None])


# AJUD-AC2
@pytest.mark.usefixtures("noting")
def test_a_spoken_answer_whose_question_is_a_case_waits_as_bad_sign() -> None:
    async def scenario() -> None:
        async with gateway(FakeClaude(words("No idea."), NOT_ANSWERED)) as rig:
            await turn(rig, "Rain?")
            await wait_until(waiting_files)

    asyncio.run(scenario())

    [left] = waiting_files()
    assert (left["answer"], left["chosen_for"]) == ("No idea.", "bad_sign")


# AJUD-AC1, AJUD-AC2
@pytest.mark.usefixtures("picking")
def test_an_answer_cut_by_a_wake_word_waits_with_the_sentences_sent_whole() -> None:
    async def scenario() -> None:
        voice = LongerAfterTheFirst()
        claude = FakeClaude(words(SENTENCES), words("Short."))
        async with gateway(claude, voice=voice) as rig:
            voice.seconds = 0.1
            before = len(rig.device.sent_audio)
            await answer_started(rig, "Second?")
            await wait_until(lambda: len(rig.device.sent_audio) > before + len(tone("", 0.1)))
            await wake_word(rig, "reported")
            await finish(rig, rig.device.events.count("RUN_END"))

    asyncio.run(scenario())

    spoken = {left["answer"]: left["spoken"] for left in waiting_files()}
    assert spoken == {SENTENCES: "The first sentence.", "Short.": "Short."}


# AJUD-AC4, AJUD-AC1
@pytest.mark.usefixtures("picking")
@pytest.mark.parametrize("kind", ["failed", "pending", "not meant", "not sent"])
def test_a_spoken_turn_without_a_sent_answer_leaves_nothing(kind: str) -> None:
    later = Reply(text="A longer text", spoken="I will send it by Telegram", pending=True)
    scripts: dict[str, list[Any]] = {
        "failed": [refused("no")],
        "pending": [HAND_OVER],
        "not meant": [words("Noon."), words("SILENT")],
        "not sent": [words("Noon.")],
    }

    async def scenario() -> None:
        voice = LabelledVoice(seconds=3.0 if kind == "not sent" else 0.1)
        async with talking(FakeClaude(*scripts[kind]), voice=voice) as rig:
            if kind == "not sent":
                await answer_started(rig, "When?")
                await rig.device.stop_request()
            else:
                await turn(rig, "When?")
            if kind == "not meant":
                await follow_up(rig, "Talk that was not for the speaker")

    with serving(Recording(later)):
        asyncio.run(scenario())

    expected = ["Noon."] if kind == "not meant" else []
    assert [left["answer"] for left in waiting_files()] == expected


# AJUD-AC2
@pytest.mark.usefixtures("picking")
def test_an_answer_given_without_the_brain_waits() -> None:
    async def scenario() -> None:
        async with gateway(FakeClaude(HAND_OVER, words("My own answer."))) as rig:
            await turn(rig, "When?")

    asyncio.run(scenario())  # no brain serves: the reply fails at the connection

    assert [left["answer"] for left in waiting_files()] == ["My own answer."]


def brain_claude(monkeypatch: pytest.MonkeyPatch) -> BrainClaude:
    fake = BrainClaude(monkeypatch)
    fake.script = chat_and_tasks
    return fake


async def deliver_now(telegram: FakeTelegram) -> None:
    """One round of the bot's delivery, while the brain of the test still runs."""
    app = ApplicationBuilder().token(TOKEN).request(telegram).get_updates_request(telegram)
    readings = Readings(
        Settings(),
        FakeClaude().client,
        Journal(Settings()),
        WayIn.TELEGRAM,
        60.0,
        lambda exchange, finding: None,
    )
    async with app.build().bot as sender:
        await bot.deliver(
            Settings(),
            sender,
            {},
            {},
            readings,
            sessions.ChatSessions(bot.CONVERSATION_QUIET_SECONDS),
        )


def marks(kind: str) -> list[str]:
    return [file.name for file in (Settings().data_dir / "judging" / kind).glob("*")]


# AJUD-AC2, AJUD-AC11
@pytest.mark.usefixtures("noting")
@pytest.mark.parametrize("first", ["the case mark", "the sent mark"])
def test_a_late_answer_that_is_a_case_is_left_as_bad_sign_by_the_bot(
    first: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    brain_claude(monkeypatch)
    check = FakeClaude(NOT_ANSWERED)
    gate = Held(check)

    async def scenario() -> None:
        async with service(tmp_path, check) as running:
            await running.handle(pending("late question", f"telegram-{OWNER}"))
            await outbox_holds(1)
            await until(lambda: gate.gates)
            if first == "the sent mark":
                await deliver_now(FakeTelegram())
                assert marks("sent")
                assert marks("cases") == []
                assert waiting_files() == []
            gate.release(0)
            await until(lambda: marks("cases"))

    asyncio.run(scenario())

    telegram = FakeTelegram()
    telegram.done = waiting_files
    assert run(monkeypatch, telegram, FakeClaude()) == 0  # a bot that starts only now

    [left] = waiting_files()
    assert (left["question"], left["answer"]) == ("late question", "An answer.")
    assert left["chosen_for"] == "bad_sign"
    assert marks("cases") == []


# AJUD-AC2, AJUD-AC11
@pytest.mark.usefixtures("noting")
def test_a_tasks_answer_that_is_a_case_is_left_as_bad_sign_by_the_bot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    brain_claude(monkeypatch)
    check = FakeClaude(NOT_ANSWERED)

    async def scenario() -> None:
        async with service(tmp_path, check) as running:
            await running.handle(asked("start:boats", f"telegram-{OWNER}"))
            await until(lambda: marks("cases"))
            await outbox_holds(1)

    asyncio.run(scenario())

    telegram = FakeTelegram()
    telegram.done = waiting_files
    assert run(monkeypatch, telegram, FakeClaude()) == 0

    [left] = waiting_files()
    assert (left["question"], left["chosen_for"]) == ("tell me about boats", "bad_sign")
    assert "All about boats." in left["answer"]


# AJUD-AC2
@pytest.mark.usefixtures("picking")
def test_a_delivered_late_answer_that_is_picked_waits_as_random(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    outbox.send(Settings(), "Late.", conversation=f"telegram-{OWNER}", details=details())

    assert run(monkeypatch, FakeTelegram(), FakeClaude()) == 0

    [left] = waiting_files()
    assert (left["answer"], left["chosen_for"]) == ("Late.", "random")
    assert marks("sent") == [name_of(left["asked_at"])]
    assert AnswerStore(Settings()).all()


# The brain's judging. The judge is a `FakeClaude` that the test scripts.

ASKED = datetime(2026, 12, 22, 6, 0, tzinfo=UTC)


def said(
    verdict: str = "pass", tokens: tuple[int, int] = (10, 5), why: str = "Fine."
) -> dict[str, Any]:
    """A reply of the judge."""
    return words(json.dumps({"explanation": why, "verdict": verdict}), tokens)


def judge_claude(
    replies: int = 0,
    verdict: str = "pass",
    tokens: tuple[int, int] = (10, 5),
    why: str = "Fine.",
) -> FakeClaude:
    return FakeClaude(*(said(verdict, tokens, why) for _ in range(replies)))


def noon(monkeypatch: pytest.MonkeyPatch, days: int = 0) -> None:
    """Set the clock to noon in Warsaw, this many days from today, so no test crosses midnight."""
    now = datetime.now(ZoneInfo("Europe/Warsaw"))
    shift = now.replace(hour=12, minute=0) + timedelta(days=days) - now
    shifted = SimpleNamespace(now=lambda zone: datetime.now(zone) + shift)
    monkeypatch.setattr("homespeaker.clock.datetime", shifted)


def judge_pass(claude: FakeClaude) -> None:
    brain_judging.pass_once(Settings(), claude.client)


def answered(question: str, minute: int = 0, **changes: object) -> Details:
    kept = details(question)
    return kept.model_copy(update={"asked_at": ASKED + timedelta(minutes=minute), **changes})


def wait_for_judge(
    question: str, minute: int = 0, chosen_for: str = "random", **changes: object
) -> None:
    kept = answered(question, minute, **changes)
    waiting.leave(Settings(), kept, f"Answer to {question}", waiting.ChosenFor(chosen_for))


def keep(question: str, minute: int = 0, **changes: object) -> str:
    """A kept answer."""
    answer_id = AnswerStore(Settings()).keep(
        answered(question, minute, **changes), answer=f"Answer to {question}", chat="chat-1"
    )
    assert answer_id is not None
    return answer_id


def thumbs_down(answer_id: str) -> None:
    store = AnswerStore(Settings())
    store.mark(answer_id, Verdict.BAD)
    store.toggle_reason(answer_id, Reason.TOO_LONG)


def bad_finding(answer_id: str) -> None:
    finding = Finding(
        verdict=Verdict.BAD,
        kind=SignKind.CORRECTED,
        reasons=[Reason.WRONG_FACTS],
        sentence="They corrected the pangolin.",
        read_at=utc_now(),
    )
    AnswerStore(Settings()).add_finding(answer_id, finding)


def sent_data(claude: FakeClaude) -> list[dict[str, Any]]:
    """What each judge call held."""
    return [json.loads(request["messages"][0]["content"]) for request in claude.requests]


def judged_questions(claude: FakeClaude) -> list[str]:
    """The question of each judged answer, in the order judged: three calls each."""
    return [data["question"] for data in sent_data(claude)][::3]


def brain_warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [one.getMessage() for one in caplog.records if one.levelno >= logging.WARNING]


def until_warned(claude: FakeClaude, caplog: pytest.LogCaptureFixture) -> None:
    """Run the brain's judging until it has warned."""
    with brain_judging.judging(Settings(), claude.client):
        asyncio.run(wait_until(lambda: brain_warnings(caplog)))


# AC 4, AJUD-AC8
def test_a_judge_call_holds_what_a_kept_answer_holds_and_no_reaction() -> None:
    judge_pass(judge_claude())  # judging begins before the answer is marked
    calls = [
        KeptToolCall(name="forecast", arguments={"day": 1}, result="Rain", result_cut=True),
        KeptToolCall(name="clock", arguments={}, result="12:00", result_cut=False),
    ]
    answer_id = keep(
        "And tomorrow?",
        earlier=[ReportedExchange(question="Today?", answer="Sun.")],
        tool_calls=calls,
    )
    thumbs_down(answer_id)
    bad_finding(answer_id)
    claude = judge_claude(3)

    judge_pass(claude)

    helpful, grounded, tone_data = sent_data(claude)
    assert datetime.fromisoformat(tone_data.pop("asked_at")) == ASKED
    held = {
        "question": "And tomorrow?",
        "earlier": [{"question": "Today?", "answer": "Sun."}],
        "spoken": False,
        "answer": "Answer to And tomorrow?",
    }
    assert tone_data == held
    assert helpful.pop("notes") == []
    assert set(helpful) == {*held, "asked_at"}
    assert [(call["result"], call["result_known"]) for call in grounded["tool_calls"]] == [
        (None, False),
        ("12:00", True),
    ]
    sent = json.dumps(claude.requests)
    for reaction in ("too_long", "corrected the pangolin", "bad_sign", "wrong_facts"):
        assert reaction not in sent


# AJUD-AC9, AJUD-AC8
@pytest.mark.parametrize(
    ("spoken", "answer", "as_spoken"),
    [
        (None, "Answer to Q?", False),
        ("The first sentence.", "The first sentence.", True),
        ("", "Answer to Q?", True),
    ],
    ids=["written", "cut short", "no sentence sent whole"],
)
def test_an_answer_read_aloud_is_judged_by_the_words_read(
    spoken: str | None, answer: str, as_spoken: bool
) -> None:
    wait_for_judge("Q?", spoken=spoken, tool_calls=None)
    claude = judge_claude(3)

    judge_pass(claude)

    helpful, grounded, _ = sent_data(claude)
    assert (helpful["answer"], helpful["spoken"], helpful["earlier"]) == (answer, as_spoken, [])
    assert grounded["tool_calls"] is None


def gone_entry() -> ledger.Entry:
    """An unfinished ledger entry whose words are gone: no waiting file, no kept answer."""
    entry = ledger.Entry(asked_at=ASKED, way_in=WayIn.SPEAKER, brain_started_at=ASKED, done=False)
    with ledger.locked(Settings()):
        ledger.write(Settings(), entry)
    return entry


# AJUD-AC22, AC 6
def test_an_entry_whose_words_are_gone_is_finished_from_what_is_read_under_the_lock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    judge_pass(judge_claude())  # the first pass notes the baseline
    entry = gone_entry()
    rejudged = entry.model_copy(
        update={
            "results": [
                ledger.Result(
                    quality=judge.QUALITIES[0],
                    model="judge-model",
                    prompt_version="v1",
                    verdict=None,
                    cost=0.5,
                    at=ASKED,
                )
            ]
        }
    )
    real_read_all = ledger.read_all
    reads: list[int] = []

    def read_then_get_rejudged(settings: Settings) -> dict[str, ledger.Entry]:
        found = real_read_all(settings)
        reads.append(1)
        if len(reads) == 1:  # the rejudging command writes after the pass's first read
            with ledger.locked(settings):
                ledger.write(settings, rejudged)
        return found

    monkeypatch.setattr(ledger, "read_all", read_then_get_rejudged)

    judge_pass(judge_claude())

    [after] = real_read_all(Settings()).values()
    assert after.done
    assert [result.cost for result in after.results] == [0.5]


# AJUD-AC22
def test_the_brain_writes_the_ledger_only_under_its_lock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    judge_pass(judge_claude())
    gone_entry()
    wait_for_judge("Q?")
    held = []
    outside: list[str] = []
    real_locked = ledger.locked
    real_write = ledger.write

    @contextmanager
    def locked(settings: Settings) -> Iterator[None]:
        with real_locked(settings):
            held.append(1)
            try:
                yield
            finally:
                held.pop()

    def write(settings: Settings, entry: ledger.Entry) -> None:
        if not held:
            outside.append(entry.name)
        real_write(settings, entry)

    monkeypatch.setattr(ledger, "locked", locked)
    monkeypatch.setattr(ledger, "write", write)

    judge_pass(judge_claude(3))

    assert outside == []
    assert all(entry.done for entry in ledger.read_all(Settings()).values())
    assert len(ledger.read_all(Settings())) == 2


def left_out_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [one.getMessage() for one in caplog.records if "left out" in one.getMessage()]


# AC 3, AJUD-AC5, AJUD-AC7
def test_ten_answers_are_judged_a_day_and_the_left_out_ones_are_counted(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    noon(monkeypatch)
    caplog.set_level(logging.INFO)
    judge_pass(judge_claude())
    for number in range(11):
        wait_for_judge(f"Q{number}?", number)
    eleventh = keep("Q10?", 10)
    claude = judge_claude(30)

    judge_pass(claude)

    assert len(claude.requests) == 30
    assert waiting_files() == []
    [line] = left_out_lines(caplog)
    assert "day" in line
    assert "1 left out" in line

    # A restart keeps both the count of the day and that of what was left out.
    wait_for_judge("Q11?", 11)
    judge_pass(claude)
    assert "2 left out" in left_out_lines(caplog)[1]

    noon(monkeypatch, days=1)
    judge_pass(claude)  # nothing was held over
    assert len(claude.requests) == 30

    thumbs_down(eleventh)  # a new sign chooses it again
    claude.replies = [said() for _ in range(3)]
    judge_pass(claude)
    assert judged_questions(claude)[-1] == "Q10?"


# AC 3, AJUD-AC6, AJUD-AC7
@pytest.mark.parametrize("journal_full", [False, True], ids=["journal", "full journal"])
def test_judging_stops_for_the_month_once_it_cost_7_50_dollars(
    journal_full: bool, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    noon(monkeypatch)
    caplog.set_level(logging.INFO)
    if journal_full:
        monkeypatch.setattr(journal, "MAX_FILE_BYTES", -1)
    # An answer costs 3.696 dollars: two cost 7.392, so the third is still judged.
    for number in range(3):
        wait_for_judge(f"Q{number}?", number)
    claude = judge_claude(12, tokens=(308_000, 0))

    judge_pass(claude)
    judge_pass(claude)  # as after a restart

    assert len(claude.requests) == 9
    wait_for_judge("Q3?", 3)
    judge_pass(claude)
    assert len(claude.requests) == 9
    [line] = left_out_lines(caplog)
    assert "month" in line
    assert "1 left out" in line

    noon(monkeypatch, days=32)
    wait_for_judge("Q4?", 4)
    judge_pass(claude)
    assert judged_questions(claude) == ["Q0?", "Q1?", "Q2?", "Q4?"]


# AJUD-AC14
def test_a_judge_model_without_a_price_judges_nothing_and_is_named(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("SPEAKER_JUDGE_MODEL", "claude-without-a-price")
    wait_for_judge("Q?")
    claude = judge_claude()

    until_warned(claude, caplog)

    [warning] = brain_warnings(caplog)
    assert "claude-without-a-price" in warning
    assert claude.requests == []
    assert len(waiting_files()) == 1


def test_an_unreadable_ledger_entry_means_nothing_is_judged(
    caplog: pytest.LogCaptureFixture,
) -> None:
    entry = Settings().data_dir / "judging" / "answers" / "broken.json"
    entry.parent.mkdir(parents=True)
    entry.write_text("cut short")
    wait_for_judge("Q?")
    claude = judge_claude()

    until_warned(claude, caplog)

    assert claude.requests == []
    assert len(waiting_files()) == 1
    assert len(brain_warnings(caplog)) == 1


# AJUD-AC2, AJUD-AC11
def test_bad_signs_choose_kept_and_waiting_answers_and_go_first() -> None:
    judge_pass(judge_claude())
    wait_for_judge("random?", 0)
    thumbs_down(keep("thumb?", 2))
    bad_finding(keep("finding?", 3))
    AnswerStore(Settings()).mark(keep("good?", 1), Verdict.GOOD)
    wait_for_judge("case?", 4, "bad_sign")
    claude = judge_claude(12)

    judge_pass(claude)

    assert judged_questions(claude) == ["thumb?", "finding?", "case?", "random?"]
    assert waiting_files() == []


# AJUD-AC3, AJUD-AC11
def test_a_judged_answer_is_not_judged_again(monkeypatch: pytest.MonkeyPatch) -> None:
    judge_pass(judge_claude())
    answer_id = keep("Q?")
    wait_for_judge("Q?")
    claude = judge_claude(3)
    judge_pass(claude)

    thumbs_down(answer_id)
    wait_for_judge("Q?", chosen_for="bad_sign")
    monkeypatch.setenv("SPEAKER_JUDGE_MODEL", "claude-sonnet-5-6")
    judge_pass(claude)

    assert len(claude.requests) == 3
    assert waiting_files() == []


class PowerCut(BaseException):
    """Ends the program in the middle of a call."""


# AJUD-AC3
@pytest.mark.parametrize("words_from", ["the waiting file", "the kept answer"])
def test_a_judging_that_was_cut_short_asks_the_missing_qualities_only(words_from: str) -> None:
    judge_pass(judge_claude())
    keep("Q?")
    wait_for_judge("Q?")
    claude = judge_claude(4)

    def cut() -> None:
        if len(claude.requests) == 2:
            raise PowerCut

    claude.on_call = cut
    with pytest.raises(PowerCut):
        judge_pass(claude)
    if words_from == "the kept answer":
        shutil.rmtree(Settings().data_dir / "waiting")
    claude.on_call = lambda: None

    judge_pass(claude)
    judge_pass(claude)

    helpful, _, grounded, tone_data = sent_data(claude)
    assert "notes" in helpful
    assert "tool_calls" in grounded
    assert set(tone_data) == {"question", "earlier", "asked_at", "spoken", "answer"}
    assert waiting_files() == []


# AJUD-AC10
def test_what_was_marked_before_judging_began_is_not_judged() -> None:
    old = keep("old?", 0)
    thumbs_down(old)
    bad_finding(old)
    later = keep("later?", 1)
    claude = judge_claude(3)

    judge_pass(claude)
    assert claude.requests == []

    thumbs_down(later)
    judge_pass(claude)
    assert judged_questions(claude) == ["later?"]


# AC 16, AJUD-AC13
def test_a_start_with_keeping_off_empties_the_folder_and_judges_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    thumbs_down(keep("Q?"))
    for name in ("waiting/a.json", "waiting/a.tmp", "judging/cases/a", "judging/sent/a"):
        put_old(name, 0)
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")
    claude = judge_claude()

    with brain_judging.judging(Settings(), claude.client):
        for folder in ("waiting", "judging/cases", "judging/sent"):
            assert list((Settings().data_dir / folder).iterdir()) == []

    assert claude.requests == []


# AJUD-AC15
def test_a_verdict_changes_nothing() -> None:
    judge_pass(judge_claude())
    answer_id = keep("Q?")
    thumbs_down(answer_id)
    file = Settings().data_dir / "marked" / f"{answer_id}.json"
    before = file.read_bytes()

    judge_pass(judge_claude(3, verdict="fail"))

    assert file.read_bytes() == before
    assert CaseStore(Settings()).kept() == []
    assert list(outbox.waiting(Settings())) == []


# AC 1, AJUD-AC1
def test_the_brain_answers_and_stops_while_a_judge_call_is_under_way(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(tracing, "make_exporter", lambda settings: InMemorySpanExporter())
    brain = BrainClaude(monkeypatch)
    brain.script = lambda body: brain_reply("Fine.")
    under_way, release, returned = threading.Event(), threading.Event(), threading.Event()
    claude = judge_claude(3)

    def held() -> None:
        under_way.set()
        release.wait(30)
        returned.set()

    claude.on_call = held
    monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)
    wait_for_judge("Q?")

    async def scenario() -> str:
        async with service_on_socket():
            assert await asyncio.to_thread(under_way.wait, 10)
            answer = await ask(Incoming("Hello.", "chat-1", Source.TELEGRAM))
        return answer.text

    try:
        assert asyncio.run(scenario()) == "Fine."
        assert not returned.is_set()  # the brain stopped without the call's reply
    finally:
        release.set()
        returned.wait(10)


# AC 15, BPRV-AC4
def test_no_word_of_a_judged_answer_is_logged_above_debug(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    wait_for_judge("Narwhal?")
    judge_pass(judge_claude(3, verdict="fail", why="The quokka is wrong."))

    def fail() -> None:
        msg = "Narwhal quokka"
        raise OSError(msg)

    wait_for_judge("Narwhal?", 1)
    monkeypatch.setattr(judge, "load_prompts", fail)
    until_warned(judge_claude(), caplog)

    [warning] = brain_warnings(caplog)
    assert "OSError" in warning
    logged = " ".join(one.getMessage() for one in caplog.records if one.levelno > logging.DEBUG)
    for word in ("narwhal", "quokka"):
        assert word not in logged.lower()


# What the rejudging command reads from the traces that Phoenix holds.


def traced(
    phoenix: FakeSpans,
    trace_id: str,
    source: str = "telegram",
    *,
    question: str = "Q?",
    answer: str | None = "A.",
    minute: int = 0,
    earlier: object = None,
) -> None:
    """The root `turn` span of one trace."""
    attributes: dict[str, Any] = {
        "input.value": question,
        "metadata.source": source,
        "metadata.prompts.assistant": "v1",
    }
    if earlier is not None:
        attributes["metadata.earlier_exchanges"] = earlier
    if answer is not None:
        attributes["output.value"] = answer
    phoenix.add(
        trace_id,
        f"{trace_id}-root",
        "turn",
        started=ASKED + timedelta(minutes=minute),
        attributes=attributes,
    )


def tool_span(
    phoenix: FakeSpans, trace_id: str, name: str, second: int, parent: str = "root"
) -> None:
    phoenix.add(
        trace_id,
        f"{trace_id}-{name}",
        name,
        kind="TOOL",
        parent=f"{trace_id}-{parent}",
        started=ASKED + timedelta(seconds=second),
        attributes={"input.value": '{"day": 1}', "output.value": f"{name} said"},
    )


def brain_run(phoenix: FakeSpans, trace_id: str, answer: str, earlier: int | None = None) -> None:
    """The brain's own `turn`, below the entry of the hand-over."""
    held: dict[str, object] = {"prompts": {"smart": "v2"}}
    if earlier is not None:
        held["earlier_exchanges"] = earlier
    phoenix.add(
        trace_id,
        f"{trace_id}-run",
        "turn",
        parent=f"{trace_id}-ask_smart_agent",
        started=ASKED + timedelta(seconds=2),
        attributes={"output.value": answer, "metadata": json.dumps(held)},
    )
    phoenix.add(
        trace_id,
        f"{trace_id}-model",
        "main",
        kind="LLM",
        parent=f"{trace_id}-run",
        started=ASKED + timedelta(seconds=3),
        attributes={"llm.model_name": "model-a"},
    )


def read_traces() -> dict[str, traces.Answer]:
    found = traces.answers(Settings(), ASKED - timedelta(days=1), ASKED + timedelta(days=1))
    return {one.trace_id: one for one in found}


@pytest.mark.parametrize("in_context", [True, False], ids=["ids in context", "ids on the span"])
# TRACE-AC22
def test_the_real_answers_of_the_traces_are_read(
    in_context: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    phoenix = FakeSpans(monkeypatch)
    phoenix.ids_in_context = in_context
    traced(phoenix, "plain", question="Background task: Count them.", earlier=2)
    tool_span(phoenix, "plain", "clock", 1)
    traced(phoenix, "spoken", "voice", minute=1)
    traced(phoenix, "handed", "voice", answer="One moment.", minute=2)
    tool_span(phoenix, "handed", "forecast", 1)
    tool_span(phoenix, "handed", "ask_smart_agent", 2)
    brain_run(phoenix, "handed", "Rain.", earlier=1)
    tool_span(phoenix, "handed", "search", 3, parent="run")
    traced(phoenix, "no run", "voice", minute=3)
    tool_span(phoenix, "no run", "ask_smart_agent", 1)
    traced(phoenix, "odd", earlier="many", minute=4)
    traced(phoenix, "from the terminal", "terminal")
    traced(phoenix, "failed", answer=None)
    traced(phoenix, "too late", minute=60 * 48)

    found = read_traces()

    assert set(found) == {"plain", "spoken", "handed", "odd"}
    plain = found["plain"]
    assert (plain.way_in, plain.question, plain.answer) == (WayIn.TELEGRAM, "Count them.", "A.")
    assert (plain.background, plain.spoken, plain.asked_at) == (True, False, ASKED)
    assert plain.tool_calls == [ToolCall("clock", {"day": 1}, "clock said")]
    assert (found["spoken"].spoken, found["spoken"].tool_calls) == (True, [])
    assert (found["spoken"].way_in, found["spoken"].background) == (WayIn.SPEAKER, False)
    handed = found["handed"]
    assert (handed.answer, handed.spoken) == ("Rain.", None)
    assert handed.tool_calls is not None
    assert [(call.name, call.result) for call in handed.tool_calls] == [
        ("forecast", "forecast said"),
        ("ask_smart_agent", "Rain."),
        ("search", "search said"),
    ]
    assert (handed.prompts, handed.models) == ({"assistant": "v1", "smart": "v2"}, ["model-a"])
    # TRACE-AC22: the number of earlier exchanges is the root's, else the run's,
    # and none for an older trace or a value that is no whole number.
    assert (plain.earlier, found["spoken"].earlier, handed.earlier) == (2, None, 1)
    assert found["odd"].earlier is None
    assert {sent.authorization for sent in phoenix.requests} == {f"Bearer {PHOENIX_KEY}"}
    assert all(PHOENIX_KEY not in sent.url for sent in phoenix.requests)


# The rejudging command.


@pytest.fixture
def spans(monkeypatch: pytest.MonkeyPatch) -> FakeSpans:
    """A Phoenix that holds the spans a test adds and takes the annotations."""
    monkeypatch.setenv("PHOENIX_API_KEY", PHOENIX_KEY)
    FakeAnnotations(monkeypatch)
    return FakeSpans(monkeypatch)


def use_judge(monkeypatch: pytest.MonkeyPatch, claude: FakeClaude) -> FakeClaude:
    monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)
    return claude


def rejudge(*options: str) -> int:
    day = ASKED.date().isoformat()
    return cli.main(["rejudge", "--since", day, "--until", day, *options])


def quality_lines() -> list[tuple[str, str, str | None]]:
    """The name, verdict and `chosen_for` of each result of the history."""
    return [
        (line.name, str(line.verdict), None if line.chosen_for is None else line.chosen_for.value)
        for line in history.read(Settings())
    ]


# AC 12, AJUD-AC16
def test_rejudge_says_how_many_and_what_at_most_before_it_asks(
    spans: FakeSpans, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    traced(spans, "one", question="One?")
    traced(spans, "two", question="Two?", minute=1)
    traced(spans, "from the terminal", "terminal")
    traced(spans, "failed", answer=None)
    traced(spans, "too late", minute=60 * 48)
    claude = use_judge(monkeypatch, judge_claude(6))
    before: list[str] = []

    def agree(prompt: str) -> str:
        assert claude.requests == []
        before.append(capsys.readouterr().out + prompt)
        return "y"

    monkeypatch.setattr("builtins.input", agree)

    assert rejudge() == 0

    [said_before] = before
    assert "Answers to judge: 2" in said_before
    assert "Calls to make: 6" in said_before
    # 8000 output tokens a call at 20 dollars a million are 0.96 dollars for 6 calls,
    # and the input of each comes on top.
    most = re.search(r"At most \$(\d+\.\d\d)", said_before)
    assert most is not None
    assert 0.96 < float(most[1]) < 2
    assert judged_questions(claude) == ["One?", "Two?"]


# AJUD-AC16
@pytest.mark.parametrize("reply", ["n", "", None], ids=["no", "nothing typed", "no input"])
def test_rejudge_judges_nothing_without_a_yes(
    reply: str | None, spans: FakeSpans, monkeypatch: pytest.MonkeyPatch
) -> None:
    traced(spans, "one")
    claude = use_judge(monkeypatch, judge_claude())

    def answer(prompt: str) -> str:
        if reply is None:
            raise EOFError
        return reply

    monkeypatch.setattr("builtins.input", answer)

    assert rejudge() == 0

    assert claude.requests == []


# AJUD-AC16, AJUD-AC13, AJUD-AC14
@pytest.mark.parametrize(
    ("kind", "named", "code"),
    [
        ("no judge key", "ANTHROPIC_API_KEY", 2),
        ("no Phoenix key", "PHOENIX_API_KEY", 2),
        ("keeping off", "SPEAKER_CASE_DAYS", 2),
        ("no price", "claude-without-a-price", 2),
        ("Phoenix cannot be read", "Phoenix refused the key", 1),
        ("no answer", "No answer to judge", 0),
    ],
)
def test_rejudge_says_why_it_makes_no_call(
    kind: str,
    named: str,
    code: int,
    spans: FakeSpans,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    if kind != "no answer":
        traced(spans, "one")
    if kind == "no judge key":
        monkeypatch.delenv("ANTHROPIC_API_KEY")
    elif kind == "no Phoenix key":
        monkeypatch.delenv("PHOENIX_API_KEY")
    elif kind == "keeping off":
        monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")
    elif kind == "no price":
        monkeypatch.setenv("SPEAKER_JUDGE_MODEL", "claude-without-a-price")
    elif kind == "Phoenix cannot be read":
        spans.fault = 401
    claude = use_judge(monkeypatch, judge_claude())

    assert rejudge("--yes") == code

    said_now = capsys.readouterr()
    assert named in said_now.out + said_now.err
    assert claude.requests == []


# AJUD-AC17
def test_rejudge_keeps_why_an_answer_was_chosen(
    spans: FakeSpans, monkeypatch: pytest.MonkeyPatch
) -> None:
    judge_pass(judge_claude())
    wait_for_judge("chosen?", trace_id="chosen")
    judge_pass(judge_claude(3))
    thumbs_down(keep("marked?", 1, trace_id="marked"))
    traced(spans, "chosen", question="chosen?")
    traced(spans, "marked", question="marked?", minute=1)
    monkeypatch.setenv("SPEAKER_JUDGE_MODEL", "claude-sonnet-5-6")
    use_judge(monkeypatch, judge_claude(6))

    assert rejudge("--yes") == 0

    again = quality_lines()[3:]
    assert [chosen for _, _, chosen in again] == ["random"] * 3 + ["rejudged"] * 3


# AJUD-AC3, AJUD-AC17
def test_rejudge_asks_no_quality_again_that_has_a_verdict_of_this_judge(
    spans: FakeSpans, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    traced(spans, "one")
    failed = httpx2.Response(500, json={"type": "error"})
    use_judge(monkeypatch, FakeClaude(said(), failed, said()))
    assert rejudge("--yes") == 1
    assert "1 of 3 calls failed." in capsys.readouterr().out

    again = use_judge(monkeypatch, judge_claude(1))
    assert rejudge("--yes") == 0
    assert len(again.requests) == 1
    assert quality_lines()[-1] == ("grounded", "pass", "rejudged")

    assert rejudge("--yes") == 0
    assert len(again.requests) == 1
    assert "No answer to judge" in capsys.readouterr().out


# AJUD-AC17, AJUD-AC20, AJUD-AC21, AJUD-AC23, AC 7
def test_rejudge_gives_the_judge_what_the_trace_holds(
    spans: FakeSpans, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    keep("Count them.", trace_id="plain", earlier=[ReportedExchange(question="E?", answer="E.")])
    traced(spans, "plain", question="Background task: Count them.")
    tool_span(spans, "plain", "clock", 1)
    traced(spans, "spoken", "voice", question="Spoken?", minute=1)
    traced(spans, "handed", "voice", question="Handed?", answer="One moment.", minute=2)
    tool_span(spans, "handed", "ask_smart_agent", 1)
    brain_run(spans, "handed", "Rain.")
    traced(spans, "no run", "voice", question="Lost?", minute=3)
    tool_span(spans, "no run", "ask_smart_agent", 1)
    claude = use_judge(monkeypatch, judge_claude(9))

    assert rejudge("--yes") == 0

    assert "Answers to judge: 3." in capsys.readouterr().out
    held = sent_data(claude)
    helpful, grounded = held[0::3], held[1::3]
    assert [one["question"] for one in helpful] == ["Count them.", "Spoken?", "Handed?"]
    assert [one["answer"] for one in helpful] == ["A.", "A.", "Rain."]
    assert [one["earlier"] for one in held] == [None] * 9
    assert datetime.fromisoformat(helpful[0]["asked_at"]) == ASKED
    assert [one["spoken"] for one in helpful] == [False, True, None]
    assert [
        None if one["tool_calls"] is None else [call["name"] for call in one["tool_calls"]]
        for one in grounded
    ] == [["clock"], [], ["ask_smart_agent"]]


# AJUD-AC23
def test_rejudge_judges_the_handed_over_answer_once_the_run_has_joined(
    spans: FakeSpans, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    traced(spans, "late", "voice", question="Lost?", answer="One moment.", minute=3)
    tool_span(spans, "late", "ask_smart_agent", 1)
    claude = use_judge(monkeypatch, judge_claude(3))

    assert rejudge("--yes") == 0
    assert "No answer to judge" in capsys.readouterr().out
    assert claude.requests == []

    brain_run(spans, "late", "Rain.")

    assert rejudge("--yes") == 0
    assert "Answers to judge: 1." in capsys.readouterr().out
    assert [one["answer"] for one in sent_data(claude)[0::3]] == ["Rain."]


# AJUD-AC18
def test_rejudge_stops_at_the_months_limit_and_says_how_many_are_left(
    spans: FakeSpans, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    noon(monkeypatch)
    for number in range(5):
        traced(spans, f"t{number}", question=f"Q{number}?", minute=number)
    # An answer costs 3.696 dollars: the fourth would start at 11.09.
    claude = use_judge(monkeypatch, judge_claude(15, tokens=(308_000, 0)))

    assert rejudge("--yes") == 0

    assert len(claude.requests) == 9
    out = capsys.readouterr().out
    assert "month's limit is reached" in out
    assert "Answers left: 2" in out
    wait_for_judge("Later?")
    judge_pass(claude)  # the brain counts the same month
    assert len(claude.requests) == 9


# AJUD-AC18
def test_the_answers_of_rejudge_count_towards_no_day(
    spans: FakeSpans, monkeypatch: pytest.MonkeyPatch
) -> None:
    noon(monkeypatch)
    judge_pass(judge_claude())
    traced(spans, "one")
    use_judge(monkeypatch, judge_claude(3))
    assert rejudge("--yes") == 0

    for number in range(10):
        wait_for_judge(f"Q{number}?", number + 1)
    claude = judge_claude(30)
    judge_pass(claude)

    assert len(claude.requests) == 30


# AJUD-AC19
def test_the_setup_guide_says_what_reaches_the_judge_and_its_limits() -> None:
    guide = (REPO_ROOT / "docs" / "setup-guide.md").read_text(encoding="utf-8")
    part = guide.split("\n## Judging real answers\n")[1].split("\n## ")[0]

    for needed in (
        "`SPEAKER_JUDGE_MODEL`",
        "at random",
        "bad sign",
        "`rejudge`",
        "tool results",
        "guests",
        "10 answers a day",
        "7.50 US dollars",
    ):
        assert needed in part
