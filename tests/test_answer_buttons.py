"""The buttons of answer-buttons.spec.md, through the bot and a fake Telegram."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import signal
import threading
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from telegram.error import NetworkError
from telegram.request import RequestData

from homespeaker import outbox
from homespeaker.brain.client import Reply
from homespeaker.brain.messages import Request
from homespeaker.conversation import Exchange
from homespeaker.marked import store as marked_store
from homespeaker.marked.answers import (
    Details,
    Finding,
    KeptAnswer,
    Reason,
    SignKind,
    Verdict,
    details_of,
)
from homespeaker.marked.store import AnswerStore
from homespeaker.records import Carried, ModelCall, ToolCall
from homespeaker.settings import Settings
from homespeaker.telegram import bot, buttons
from homespeaker.unanswered import WayIn
from tests import fake_claude_brain
from tests.test_agent import FakeClaude
from tests.test_brain_service import brain_in_a_thread
from tests.test_telegram_bot import (
    OWNER,
    START,
    STRANGER,
    TOKEN,
    FakeBrain,
    FakeTelegram,
    Rows,
    alerting,
    environment,  # noqa: F401 (a fixture that runs for every test here too)
    failure,
    logged_at_info,
    press,
    quick_tries,
    rows_of,
    run,
    update,
)

CHAT = f"telegram-{OWNER}"
QUESTION, ANSWER = "Where is the Quagga?", "The Narwhal is near."
UNKNOWN_ID = "20260101-000000-deadbeef"
TOO_OLD = "This answer is too old to mark."
NOT_KEPT = "That was not kept. Please try again later."
IGNORED = "Ignored a press of a button that is not allowed"
PHOTO = [{"file_id": "a", "file_unique_id": "b", "width": 1, "height": 1}]
# What Telegram is asked while the bot only looks for updates.
LOOKING = {"getMe", "getUpdates", "deleteWebhook", "getWebhookInfo"}


def details(question: str = QUESTION) -> Details:
    return details_of(
        asked_at=datetime.now(UTC),
        way_in=WayIn.TELEGRAM,
        question=question,
        earlier=[],
        tool_calls=[],
        model_calls=[],
    )


def keep(chat: str = CHAT, ago: timedelta = timedelta()) -> str:
    """Keep an answer as the bot does when it sends one, `ago` before now."""
    store = AnswerStore(Settings(), now=lambda: datetime.now(UTC) - ago)
    answer_id = store.keep(details(), answer=ANSWER, chat=chat)
    assert answer_id is not None
    return answer_id


def held(answer_id: str) -> KeptAnswer | None:
    return AnswerStore(Settings()).get(answer_id)


def files() -> list[Path]:
    return sorted((Settings().data_dir / marked_store.FOLDER).glob("*"))


def presses(answer_id: str, *actions: str) -> list[dict[str, Any]]:
    """One press for each action, in this order, under the same message."""
    return [press(number, f"mark:{action}:{answer_id}") for number, action in enumerate(actions, 1)]


def pressed(
    monkeypatch: pytest.MonkeyPatch, telegram: FakeTelegram, claude: FakeClaude | None = None
) -> FakeTelegram:
    """Run the bot on the updates that wait at `telegram`."""
    assert run(monkeypatch, telegram, claude or FakeClaude()) == 0
    return telegram


def notices(telegram: FakeTelegram) -> list[str | None]:
    """The words of each reply to a press, `None` for a reply without."""
    return [data.get("text") for name, data in telegram.calls if name == "answerCallbackQuery"]


def redraws(telegram: FakeTelegram) -> list[Rows]:
    return [rows_of(data) for name, data in telegram.calls if name == "editMessageReplyMarkup"]


def labels(rows: Rows) -> list[list[str]]:
    return [[label for label, _ in row] for row in rows]


THUMBS = [["👍", "👎"]]
GOOD = [["👍 Marked good", "↩ Take back"]]


def bad(*chosen: str) -> list[list[str]]:
    reasons = ["Wrong facts", "Didn't help", "Wrong tone", "Too long"]
    shown = [f"✓ {reason}" if reason in chosen else reason for reason in reasons]
    return [["👎 Marked bad", "↩ Take back"], shown[:2], shown[2:]]


def id_under(rows: Rows) -> str:
    """The id of the answer that both thumbs name."""
    [[(up, good), (down, not_good)]] = rows
    assert (up, down) == ("👍", "👎")
    answer_id = good.removeprefix("mark:good:")
    assert not_good == f"mark:bad:{answer_id}"
    return answer_id


# BTN-AC1, MARK-AC21, AC 1
def test_an_answer_has_thumbs_under_its_last_part_and_is_kept(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    long = "tram " * 1000 + "end"
    limit, back = "I stopped at a limit.", "Which stop do you mean?"
    call = ToolCall("tram_departures", {"line": "4"}, "Line 4 soon.", False, 1, 2)
    brain = FakeBrain(
        Reply(long, tool_calls=(call,), every_tool_call=True, earlier=Exchange("One?", "Two.")),
        limit,
        back,
    )
    telegram = FakeTelegram(
        update(1, text="Long?"), update(2, text="Limit?"), update(3, text="Back?")
    )

    assert run(monkeypatch, telegram, FakeClaude(), brain=brain) == 0

    first, last, *others = telegram.sent_buttons
    assert first[1] == []
    assert [text for text, _ in others] == [limit, back]
    ids = [id_under(rows) for _, rows in (last, *others)]
    answers = [kept for answer_id in ids if (kept := held(answer_id)) is not None]
    assert [(kept.question, kept.answer) for kept in answers] == [
        ("Long?", long),
        ("Limit?", limit),
        ("Back?", back),
    ]
    detailed = answers[0]
    assert (detailed.way_in, detailed.chat, detailed.verdict) == (WayIn.TELEGRAM, CHAT, None)
    assert [(each.question, each.answer) for each in detailed.earlier] == [("One?", "Two.")]
    assert detailed.tool_calls is not None
    assert [each.name for each in detailed.tool_calls] == ["tram_departures"]
    assert answers[1].tool_calls is None  # the reply does not say that it holds every one
    # Still kept after another start of the bot, with no press.
    pressed(monkeypatch, FakeTelegram())
    assert all(held(answer_id) is not None for answer_id in ids)


# MARK-AC7, AC 4
def test_a_kept_answer_holds_the_prompts_and_models_of_its_reply(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = (
        ModelCall("claude-test-one", 10, 5, 0, 0, carried=(Carried("brain", "aaa"),)),
        ModelCall("claude-test-two", 10, 5, 0, 0, carried=(Carried("researcher", "bbb"),)),
    )
    brain = FakeBrain(Reply(ANSWER, model_calls=calls))
    telegram = FakeTelegram(update(1, text=QUESTION))

    assert run(monkeypatch, telegram, FakeClaude(), brain=brain) == 0

    [(_, rows)] = telegram.sent_buttons
    kept = held(id_under(rows))
    assert kept is not None
    assert kept.prompts == {"brain": "aaa", "researcher": "bbb"}
    assert kept.models == ["claude-test-one", "claude-test-two"]


# MARK-AC5, AC 7: the real brain remembers both earlier questions of the chat.
def test_a_kept_written_answer_holds_only_the_exchange_just_before_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    claude = fake_claude_brain.FakeClaude(monkeypatch)
    replies = iter(["First answer.", "Second answer.", "Third answer."])
    claude.script = lambda body: fake_claude_brain.reply(next(replies))
    # One run of the bot for each question, so that each is answered before the next.
    runs = [
        FakeTelegram(update(number, text=question))
        for number, question in enumerate(("First?", "Second?", "Third?"), 1)
    ]

    with brain_in_a_thread(tmp_path):
        for telegram in runs:
            assert run(monkeypatch, telegram, FakeClaude()) == 0

    [(_, rows)] = runs[-1].sent_buttons
    kept = held(id_under(rows))
    assert kept is not None
    assert kept.question == "Third?"
    assert [(each.question, each.answer) for each in kept.earlier] == [
        ("Second?", "Second answer.")
    ]


# BTN-AC1, MARK-AC21, AC 1
def test_a_late_answer_of_the_outbox_has_thumbs_and_is_kept(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A late answer and a background task's answer are both such a message.
    long = "a" * 4096 + "b"
    outbox.send(Settings(), long, details=details())

    telegram = pressed(monkeypatch, FakeTelegram())

    first, (_, rows) = telegram.sent_buttons
    assert first[1] == []
    kept = held(id_under(rows))
    assert kept is not None
    assert (kept.question, kept.answer, kept.chat) == (QUESTION, long, CHAT)


# BTN-AC2, OUT-AC17, OUT-AC18, AC 1
def test_other_messages_have_no_button(monkeypatch: pytest.MonkeyPatch) -> None:
    outbox.send(Settings(), "A reminder.")
    folder = Settings().data_dir / outbox.FOLDER
    unreadable = {"text": "Unreadable details.", "details": {"question": 1}}
    (folder / "99999999999999999999-x.json").write_text(json.dumps(unreadable), "utf-8")
    alerting(monkeypatch, "An alert.")
    brain = FakeBrain(failure("Sorry."), Reply("Later.", pending=True))
    telegram = FakeTelegram(
        update(1, text="One?"),
        update(2, text="Two?"),
        update(3, **START),
        update(4, photo=PHOTO),
    )
    telegram.done = lambda: len(telegram.sent) == 7

    assert run(monkeypatch, telegram, FakeClaude(), brain=brain) == 0

    assert sorted(text for text, _ in telegram.sent_buttons) == sorted(
        [
            "A reminder.",
            "Unreadable details.",
            "An alert.",
            "Sorry.",
            "Later.",
            bot.GREETING,
            bot.TEXT_ONLY,
        ]
    )
    assert [rows for _, rows in telegram.sent_buttons] == [[]] * 7
    assert files() == []


@pytest.mark.parametrize("why", ["store cannot write", "zero days"])
# BTN-AC3, AC 10
def test_an_answer_that_is_not_kept_arrives_whole_without_buttons(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, why: str
) -> None:
    outbox.send(Settings(), "A late answer.", details=details())
    if why == "zero days":
        monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")
    else:  # a file where the folder of the answers would be
        (Settings().data_dir / marked_store.FOLDER).write_text("", "utf-8")
    telegram = FakeTelegram(update(1, text="One?"))
    telegram.done = lambda: len(telegram.sent) == 2

    assert run(monkeypatch, telegram, FakeClaude(), brain=FakeBrain(ANSWER)) == 0

    assert sorted(telegram.sent_buttons) == sorted([("A late answer.", []), (ANSWER, [])])
    warned = [
        record.getMessage()
        for record in caplog.records
        if record.name == marked_store.__name__ and record.levelno == logging.WARNING
    ]
    # One for each answer that could not be kept.
    assert len(warned) == (0 if why == "zero days" else 2)
    assert all("Narwhal" not in line for line in warned)


# The codes of BTN-B5, with which Telegram refuses a message.
@pytest.mark.parametrize("code", [400, 401, 403, 404, 409, 429])
# BTN-AC4, AC 3
def test_an_answer_with_a_refused_part_is_not_kept(
    monkeypatch: pytest.MonkeyPatch, code: int
) -> None:
    long = "a" * 4096 + "b"
    telegram = FakeTelegram(update(1, text="One?"))
    telegram.answer_for = lambda chat, text: code if text == "b" else None

    assert run(monkeypatch, telegram, FakeClaude(), brain=FakeBrain(long)) == 0

    assert len(telegram.sent) == 1
    assert files() == []


# BTN-AC4, AC 3
def test_a_late_answer_that_is_not_taken_is_kept_only_once_it_is(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    quick_tries(monkeypatch)
    outbox.send(Settings(), ANSWER, details=details())
    telegram = FakeTelegram()
    telegram.answer_for = lambda chat, text: 429 if telegram.send_attempts <= 2 else None
    telegram.done = lambda: len(telegram.sent) == 1
    # What is kept after each refused try. All tries use one id, so the end state
    # alone would look the same if a refused try left its answer behind.
    kept_after_refusals: list[list[Path]] = []

    class AfterEachTry(logging.Handler):
        # The bot logs this line once a try has ended and before the next one begins.
        def emit(self, record: logging.LogRecord) -> None:
            if record.getMessage().startswith("A message is not delivered yet"):
                kept_after_refusals.append(files())

    handler = AfterEachTry()
    logging.getLogger(bot.__name__).addHandler(handler)
    try:
        pressed(monkeypatch, telegram)
    finally:
        logging.getLogger(bot.__name__).removeHandler(handler)

    assert kept_after_refusals == [[], []]
    assert telegram.send_attempts == 3
    [(_, rows)] = telegram.sent_buttons
    assert [file.stem for file in files()] == [id_under(rows)]


# BTN-AC16, AC 3
def test_a_cancelled_send_keeps_the_answer() -> None:
    async def cancelled(text: str, markup: object) -> None:
        raise asyncio.CancelledError

    store = AnswerStore(Settings())
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(buttons.send_answer(cancelled, [ANSWER], store, details(), CHAT))

    assert len(files()) == 1


def thumb_up(rows: Rows) -> str:
    return f"mark:good:{id_under(rows)}"


# BTN-AC16, MARK-AC21, AC 3
def test_an_answer_that_arrived_and_timed_out_can_be_marked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked = FakeTelegram(update(1, text="One?"))
    asked.timing_out = {1}
    assert run(monkeypatch, asked, FakeClaude(), brain=FakeBrain(ANSWER)) == 0
    [(_, rows)] = asked.sent_buttons
    # Held with its details after another start of the bot, with no press.
    pressed(monkeypatch, FakeTelegram())
    kept = held(id_under(rows))
    assert kept is not None
    assert (kept.question, kept.answer) == ("One?", ANSWER)
    assert (kept.way_in, kept.chat, kept.verdict) == (WayIn.TELEGRAM, CHAT, None)

    pressed(monkeypatch, FakeTelegram(press(2, thumb_up(rows))))

    [answer] = AnswerStore(Settings()).marked()
    assert (answer.answer, answer.verdict) == (ANSWER, Verdict.GOOD)


@pytest.mark.parametrize(
    ("answer", "code"),
    [(ANSWER, 0), ("a" * 4096 + "b", 500)],
    ids=["lost connection", "server error on the first of two parts"],
)
# BTN-AC16, AC 3
def test_an_answer_whose_sending_ends_with_no_word_is_kept(
    monkeypatch: pytest.MonkeyPatch, answer: str, code: int
) -> None:
    telegram = FakeTelegram(update(1, text="One?"))
    telegram.answer_for = lambda chat, text: code

    assert run(monkeypatch, telegram, FakeClaude(), brain=FakeBrain(answer)) == 0

    assert telegram.sent_buttons == []
    [file] = files()
    kept = held(file.stem)
    assert kept is not None
    assert kept.answer == answer


# BTN-AC16, AC 3
def test_a_late_answer_sent_again_after_a_time_out_is_one_kept_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    quick_tries(monkeypatch)
    outbox.send(Settings(), ANSWER, details=details())
    telegram = FakeTelegram()
    telegram.timing_out = {1}
    telegram.done = lambda: len(telegram.sent_buttons) == 2

    pressed(monkeypatch, telegram)

    [(_, first), (_, second)] = telegram.sent_buttons
    answer_id = id_under(first)
    assert id_under(second) == answer_id
    assert [file.stem for file in files()] == [answer_id]
    for number, (rows, verdict) in enumerate(((first, Verdict.GOOD), (second, Verdict.BAD)), 1):
        data = f"mark:{verdict}:{id_under(rows)}"
        pressed(monkeypatch, FakeTelegram(press(number, data, message_id=100 + number)))
        kept = held(answer_id)
        assert kept is not None
        assert kept.verdict is verdict


# BTN-AC16, AC 3
def test_a_refusal_after_a_time_out_keeps_the_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    quick_tries(monkeypatch)
    outbox.send(Settings(), ANSWER, details=details())
    telegram = FakeTelegram()
    telegram.timing_out = {1}
    telegram.answer_for = lambda chat, text: 400 if telegram.send_attempts > 1 else None
    telegram.done = lambda: not list(outbox.waiting(Settings()))

    pressed(monkeypatch, telegram)

    assert telegram.send_attempts == 2
    [(_, rows)] = telegram.sent_buttons
    assert [file.stem for file in files()] == [id_under(rows)]


@pytest.mark.parametrize(
    ("actions", "verdict", "reasons", "shown"),
    [
        (["good"], Verdict.GOOD, [], GOOD),
        (["bad"], Verdict.BAD, [], bad()),
        (["good", "wrong_facts"], Verdict.GOOD, [], GOOD),
        (
            ["bad", "too_long", "not_helpful"],
            Verdict.BAD,
            [Reason.NOT_HELPFUL, Reason.TOO_LONG],
            bad("Didn't help", "Too long"),
        ),
        (["bad", "wrong_tone", "wrong_tone"], Verdict.BAD, [], bad()),
        (["bad", "wrong_facts", "undo"], None, [], THUMBS),
        (["bad", "wrong_facts", "undo", "good"], Verdict.GOOD, [], GOOD),
    ],
)
# BTN-AC5, BTN-AC6, BTN-AC7, BTN-AC8, AC 2, AC 3
def test_presses_mark_an_answer_and_show_the_mark(
    monkeypatch: pytest.MonkeyPatch,
    actions: list[str],
    verdict: Verdict | None,
    reasons: list[Reason],
    shown: list[list[str]],
) -> None:
    answer_id = keep()
    claude = FakeClaude()

    telegram = pressed(monkeypatch, FakeTelegram(*presses(answer_id, *actions)), claude)

    kept = held(answer_id)
    assert kept is not None
    assert (kept.verdict, kept.reasons) == (verdict, reasons)
    assert labels(telegram.shown[9]) == shown
    # Telegram refuses a message whose button holds more than 64 bytes of data.
    # The longest data names a reason: the cases that end at `bad` show all four.
    datas = [data for rows in redraws(telegram) for row in rows for _, data in row]
    assert all(len(data.encode()) <= 64 for data in datas)
    assert notices(telegram) == [None] * len(actions)
    assert telegram.attempts == []
    assert claude.requests == []


# BTN-AC6, BTN-AC7, AC 3
def test_with_zero_days_a_mark_can_be_changed_and_taking_it_back_deletes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    answer_id = keep()
    AnswerStore(Settings()).mark(answer_id, Verdict.BAD)
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")

    telegram = pressed(monkeypatch, FakeTelegram(*presses(answer_id, "too_long")))
    kept = held(answer_id)
    assert kept is not None
    assert kept.reasons == [Reason.TOO_LONG]
    assert labels(telegram.shown[9]) == bad("Too long")

    telegram = pressed(monkeypatch, FakeTelegram(*presses(answer_id, "undo")))
    assert telegram.shown[9] == []
    assert notices(telegram) == [None]
    assert files() == []


@pytest.mark.parametrize("reply_taken", [True, False], ids=["reply", "reply refused"])
# BTN-AC13, AC 6
def test_a_press_under_an_answer_that_is_not_kept_is_told_it_is_too_old(
    monkeypatch: pytest.MonkeyPatch, reply_taken: bool
) -> None:
    telegram = FakeTelegram(*presses(UNKNOWN_ID, "bad"))
    telegram.replies_to_presses_work = reply_taken

    pressed(monkeypatch, telegram)

    assert notices(telegram) == [TOO_OLD]
    assert telegram.sent == ([] if reply_taken else [(OWNER, TOO_OLD)])
    assert redraws(telegram) == [[]]
    assert files() == []


def full_disk(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object) -> None:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(marked_store, "write_whole", refuse)


@pytest.mark.parametrize("reply_taken", [True, False], ids=["reply", "reply refused"])
@pytest.mark.parametrize(
    ("marked_before", "action", "shown"),
    [(None, "good", THUMBS), (Verdict.BAD, "too_long", bad())],
    ids=["thumb", "reason"],
)
# BTN-AC14, AC 10
def test_a_press_that_cannot_be_kept_is_told_and_the_buttons_show_what_is_kept(
    monkeypatch: pytest.MonkeyPatch,
    reply_taken: bool,
    marked_before: Verdict | None,
    action: str,
    shown: list[list[str]],
) -> None:
    answer_id = keep()
    if marked_before:
        AnswerStore(Settings()).mark(answer_id, marked_before)
    full_disk(monkeypatch)
    telegram = FakeTelegram(*presses(answer_id, action))
    telegram.replies_to_presses_work = reply_taken

    pressed(monkeypatch, telegram)

    assert notices(telegram) == [NOT_KEPT]
    assert telegram.sent == ([] if reply_taken else [(OWNER, NOT_KEPT)])
    assert labels(telegram.shown[9]) == shown


class HeldSleeps:
    """Stands in for the waits before a change of buttons: each lasts until the test ends it."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.waits: list[float] = []  # the seconds of each wait, in the order they began
        self._held: list[tuple[asyncio.AbstractEventLoop, asyncio.Event]] = []
        monkeypatch.setattr(buttons, "_sleep", self._sleep)

    async def _sleep(self, seconds: float) -> None:
        end = asyncio.Event()
        self._held.append((asyncio.get_running_loop(), end))
        self.waits.append(seconds)
        await end.wait()

    @property
    def held(self) -> bool:
        return bool(self._held)

    def end(self) -> None:
        """End every wait that is held, also from another thread than the bot's."""
        while self._held:
            loop, end = self._held.pop(0)
            loop.call_soon_threadsafe(end.set)


def changes(telegram: FakeTelegram, message_id: int = 9) -> list[list[list[str]]]:
    """The labels of each change of the buttons under one message, whether taken or not."""
    return [
        labels(rows_of(data))
        for name, data in telegram.calls
        if name == "editMessageReplyMarkup" and int(data["message_id"]) == message_id
    ]


def marker(number: int) -> dict[str, Any]:
    """A press under another message of the owner.

    Presses of a chat are done one at a time, so once this one has its reply, the
    ones before it are done with.
    """
    return press(number, f"mark:good:{UNKNOWN_ID}", message_id=10)


def end_waits_after(
    telegram: FakeTelegram, sleeps: HeldSleeps, replies: int, tries: int
) -> list[int]:
    """End each wait once `replies` presses have theirs, and stop after `tries` changes.

    Returns how many changes there were each time a wait was ended.
    """
    before: list[int] = []

    def done() -> bool:
        if sleeps.held and len(notices(telegram)) >= replies:
            before.append(len(changes(telegram)))
            sleeps.end()
        return len(changes(telegram)) == tries

    telegram.done = done
    return before


def warned(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        record.getMessage()
        for record in caplog.records
        if record.name == buttons.__name__ and record.levelno == logging.WARNING
    ]


@pytest.mark.parametrize(
    ("errors", "waits", "tries", "shown", "warnings"),
    [
        ([500] * 10, [1.0, 2.0, 5.0], 4, None, 1),
        ([500, 0], [1.0, 2.0], 3, GOOD, 0),
        # A wait that Telegram asks for neither uses up nor restarts the three.
        ([500, 429, 500, 500, 500], [1.0, 30.0, 2.0, 5.0], 5, None, 1),
    ],
    ids=["away", "away for a moment", "asked to wait in between"],
)
# BTN-AC5, BTN-AC17, AC 2
def test_a_change_of_buttons_that_fails_is_tried_again_unless_refused(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    errors: list[int],
    waits: list[float],
    tries: int,
    shown: list[list[str]] | None,
    warnings: int,
) -> None:
    sleeps = HeldSleeps(monkeypatch)
    answer_id = keep()
    telegram = FakeTelegram(*presses(answer_id, "good"))
    telegram.edit_errors = list(errors)
    end_waits_after(telegram, sleeps, 1, tries)

    pressed(monkeypatch, telegram)

    assert sleeps.waits == waits
    assert len(redraws(telegram)) == tries
    assert (labels(telegram.shown[9]) if 9 in telegram.shown else None) == shown
    # The whole line, so that nothing of the chat or the message is in it. A 500 is
    # a `NetworkError`.
    assert warned(caplog) == ["The buttons of an answer cannot be changed: NetworkError"] * warnings
    kept = held(answer_id)
    assert kept is not None
    assert kept.verdict is Verdict.GOOD


# BTN-AC18, AC 2
def test_a_change_of_buttons_refused_as_a_bad_request_is_let_be(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    answer_id = keep()
    telegram = FakeTelegram(*presses(answer_id, "good"))
    telegram.edit_errors = [400, 400]

    pressed(monkeypatch, telegram)

    assert len(redraws(telegram)) == 1
    assert warned(caplog) == []
    kept = held(answer_id)
    assert kept is not None
    assert kept.verdict is Verdict.GOOD


# BTN-AC19, AC 2
def test_one_change_after_a_wait_shows_what_the_last_press_left(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sleeps = HeldSleeps(monkeypatch)
    answer_id = keep()
    telegram = FakeTelegram(*presses(answer_id, "bad", "wrong_tone", "too_long"), marker(4))
    telegram.edit_errors = [429]
    before = end_waits_after(telegram, sleeps, 4, 2)

    pressed(monkeypatch, telegram)

    assert sleeps.waits == [30.0]
    assert before == [1]
    assert changes(telegram) == [bad(), bad("Wrong tone", "Too long")]
    assert labels(telegram.shown[9]) == bad("Wrong tone", "Too long")


# BTN-AC19, AC 2
def test_each_further_wait_that_telegram_asks_for_is_kept(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sleeps = HeldSleeps(monkeypatch)
    answer_id = keep()
    telegram = FakeTelegram(*presses(answer_id, "good"))
    telegram.edit_errors = [429, 429]
    before = end_waits_after(telegram, sleeps, 1, 3)

    pressed(monkeypatch, telegram)

    assert sleeps.waits == [30.0, 30.0]
    assert before == [1, 2]
    assert labels(telegram.shown[9]) == GOOD


# BTN-AC19, AC 2
def test_a_mark_taken_back_with_zero_days_during_a_wait_removes_the_buttons(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sleeps = HeldSleeps(monkeypatch)
    answer_id = keep()
    AnswerStore(Settings()).mark(answer_id, Verdict.BAD)
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")
    telegram = FakeTelegram(*presses(answer_id, "too_long", "undo"), marker(3))
    telegram.edit_errors = [429]
    before = end_waits_after(telegram, sleeps, 3, 2)

    pressed(monkeypatch, telegram)

    assert before == [1]
    assert changes(telegram)[-1] == []
    assert telegram.shown[9] == []


# BTN-AC19, AC 2
def test_the_buttons_of_an_unknown_answer_are_removed_after_a_wait(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sleeps = HeldSleeps(monkeypatch)
    telegram = FakeTelegram(*presses(UNKNOWN_ID, "bad"))
    telegram.edit_errors = [429]
    before = end_waits_after(telegram, sleeps, 1, 2)

    pressed(monkeypatch, telegram)

    assert sleeps.waits == [30.0]
    assert before == [1]
    assert telegram.shown[9] == []


class HeldLateChange(FakeTelegram):
    """Holds the second change of buttons, the one after a wait, until `go` is set."""

    def __init__(self, *updates: dict[str, Any]) -> None:
        super().__init__(*updates)
        self.begun = 0
        self.go = asyncio.Event()

    async def do_request(
        self,
        url: str,
        method: str,
        request_data: RequestData | None = None,
        *args: object,
        **kwargs: object,
    ) -> tuple[int, bytes]:
        if url.endswith("/editMessageReplyMarkup"):
            self.begun += 1
            if self.begun == 2:
                await self.go.wait()
        return await super().do_request(url, method, request_data, *args, **kwargs)


# BTN-AC19, AC 2
def test_a_press_while_the_late_change_is_under_way_is_shown_by_one_more(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sleeps = HeldSleeps(monkeypatch)
    answer_id = keep()
    telegram = HeldLateChange(*presses(answer_id, "good"))
    telegram.edit_errors = [429]
    sent_press = False

    def done() -> bool:
        nonlocal sent_press
        sleeps.end()
        if telegram.begun == 2 and not sent_press:
            sent_press = True
            telegram.updates += [press(2, f"mark:bad:{answer_id}"), marker(3)]
        if len(notices(telegram)) == 3:
            telegram.go.set()
        # The first try, the one held and the one more; the marker's is under message 10.
        return len(changes(telegram)) == 3

    telegram.done = done

    pressed(monkeypatch, telegram)

    assert changes(telegram) == [GOOD, GOOD, bad()]
    assert labels(telegram.shown[9]) == bad()


# BTN-AC20, AC 2
def test_a_wait_holds_up_no_press_question_or_message(monkeypatch: pytest.MonkeyPatch) -> None:
    quick_tries(monkeypatch)
    sleeps = HeldSleeps(monkeypatch)
    answer_id, other = keep(), keep("telegram-1002")
    telegram = FakeTelegram(*presses(answer_id, "bad"))
    telegram.edit_errors = [429]
    sent_more = False
    during_the_wait: list[bool] = []

    def all_done() -> bool:
        mine, theirs = held(answer_id), held(other)
        assert mine is not None
        assert theirs is not None
        return (
            mine.reasons == [Reason.TOO_LONG]
            and theirs.verdict is Verdict.GOOD
            and {(OWNER, ANSWER), (OWNER, "A reminder.")} <= set(telegram.sent)
        )

    def done() -> bool:
        nonlocal sent_more
        if sleeps.held and not sent_more:
            sent_more = True
            telegram.updates += [
                press(2, f"mark:too_long:{answer_id}"),
                press(3, f"mark:good:{other}", 1002),
                update(4, text=QUESTION),
            ]
            outbox.send(Settings(), "A reminder.")
        if sent_more and not during_the_wait and all_done():
            during_the_wait.append(sleeps.held)
            sleeps.end()
        return bool(during_the_wait) and len(changes(telegram)) >= 3

    telegram.done = done

    assert run(monkeypatch, telegram, FakeClaude(), brain=FakeBrain(ANSWER)) == 0

    assert during_the_wait == [True]


# BTN-AC21, AC 2
def test_a_stop_during_a_wait_gives_the_change_up(monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps = HeldSleeps(monkeypatch)
    answer_id = keep()
    telegram = FakeTelegram(*presses(answer_id, "good"))
    telegram.edit_errors = [429]
    telegram.done = lambda: sleeps.held

    pressed(monkeypatch, telegram)

    assert sleeps.waits == [30.0]
    assert changes(telegram) == [GOOD]
    assert 9 not in telegram.shown
    kept = held(answer_id)
    assert kept is not None
    assert kept.verdict is Verdict.GOOD


class Stopping(FakeTelegram):
    """Says when the bot's stop has begun: the library then asks once more, with no wait."""

    def __init__(self, *updates: dict[str, Any]) -> None:
        super().__init__(*updates)
        self.stopping = threading.Event()

    async def do_request(
        self,
        url: str,
        method: str,
        request_data: RequestData | None = None,
        *args: object,
        **kwargs: object,
    ) -> tuple[int, bytes]:
        asked = {} if request_data is None else request_data.json_parameters
        if url.endswith("/getUpdates") and float(asked.get("timeout", 0)) == 0:
            self.stopping.set()
        return await super().do_request(url, method, request_data, *args, **kwargs)


# BTN-AC21, AC 2
def test_a_wait_that_ends_during_a_stop_brings_no_change(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sleeps = HeldSleeps(monkeypatch)
    answer_id = keep()
    telegram = Stopping(*presses(answer_id, "good"), update(2, text=QUESTION))
    telegram.edit_errors = [429]
    telegram.done = lambda: False
    in_order: list[bool] = []

    async def brain(_: Request) -> Reply:
        while not sleeps.held:
            await asyncio.sleep(0.01)
        os.kill(os.getpid(), signal.SIGTERM)  # as `docker compose stop` does
        in_order.append(await asyncio.to_thread(telegram.stopping.wait, 5))
        sleeps.end()
        await asyncio.sleep(0.2)  # time in which a change would be made
        return Reply(ANSWER)

    assert run(monkeypatch, telegram, FakeClaude(), brain=brain) == 0

    assert in_order == [True]
    assert telegram.sent == [(OWNER, ANSWER)]
    assert changes(telegram) == [GOOD]


# BTN-AC15, AC 2
def test_a_change_made_after_a_wait_puts_no_word_into_the_log(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "DEBUG")
    caplog.set_level(logging.DEBUG)
    sleeps = HeldSleeps(monkeypatch)
    answer_id = keep()
    text = f"{QUESTION} {ANSWER}"
    telegram = FakeTelegram(press(1, f"mark:good:{answer_id}", text=text))
    telegram.edit_errors = [429]
    telegram.edited_text = text
    end_waits_after(telegram, sleeps, 1, 2)

    pressed(monkeypatch, telegram)

    assert labels(telegram.shown[9]) == GOOD  # the change that gave the words back
    lines = logging.Formatter()
    logged = "\n".join(lines.format(record) for record in caplog.records)
    assert "getUpdates" in logged  # the library did write its DEBUG lines
    for word in ("Quagga", "Narwhal"):
        assert word not in logged


class SlowRedraw(FakeTelegram):
    """Holds the first change of buttons until a second one arrives, or half a second.

    A bot that keeps the order of presses sends no second one meanwhile. One that does
    not would have its first, older change applied last.
    """

    def __init__(self, *updates: dict[str, Any]) -> None:
        super().__init__(*updates)
        self.redrawing = 0
        self.second = asyncio.Event()

    async def do_request(
        self,
        url: str,
        method: str,
        request_data: RequestData | None = None,
        *args: object,
        **kwargs: object,
    ) -> tuple[int, bytes]:
        if url.endswith("/editMessageReplyMarkup"):
            self.redrawing += 1
            if self.redrawing == 1:
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self.second.wait(), 0.5)
            else:
                self.second.set()
        return await super().do_request(url, method, request_data, *args, **kwargs)


@pytest.mark.parametrize(
    ("marked_before", "actions"),
    [(None, ["good", "bad"]), (Verdict.BAD, ["wrong_facts", "wrong_facts"])],
    ids=["other thumb", "reason twice"],
)
# BTN-AC9, AC 3
def test_quick_presses_count_in_their_order(
    monkeypatch: pytest.MonkeyPatch, marked_before: Verdict | None, actions: list[str]
) -> None:
    answer_id = keep()
    if marked_before:
        AnswerStore(Settings()).mark(answer_id, marked_before)

    telegram = pressed(monkeypatch, SlowRedraw(*presses(answer_id, *actions)))

    kept = held(answer_id)
    assert kept is not None
    assert (kept.verdict, kept.reasons) == (Verdict.BAD, [])
    assert labels(telegram.shown[9]) == bad()


# BTN-AC10, AC 11
def test_a_press_is_shown_while_an_answer_is_made_in_the_chat(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    answer_id = keep()
    redrawn = threading.Event()
    waited: list[bool] = []

    class Redrawn(FakeTelegram):
        async def do_request(
            self,
            url: str,
            method: str,
            request_data: RequestData | None = None,
            *args: object,
            **kwargs: object,
        ) -> tuple[int, bytes]:
            result = await super().do_request(url, method, request_data, *args, **kwargs)
            if url.endswith("/editMessageReplyMarkup"):
                redrawn.set()
            return result

    telegram = Redrawn(update(1, text="Slow?"))

    async def brain(_: Request) -> Reply:
        # The press is made once the question is being worked on.
        telegram.updates.append(press(2, f"mark:good:{answer_id}"))
        waited.append(await asyncio.to_thread(redrawn.wait, 5))
        return Reply("Done.")

    telegram.done = lambda: len(telegram.sent) == 1

    assert run(monkeypatch, telegram, FakeClaude(), brain=brain) == 0

    assert waited == [True]


def refused_presses(own: str) -> list[dict[str, Any]]:
    """Presses that are not allowed, under the owner's answer `own`."""
    good = f"mark:good:{own}"
    return [
        press(1, good, STRANGER, text=ANSWER),
        press(2, good, chat="group", text=ANSWER),
        press(3, good, 1002, text=ANSWER),  # another approved account, in its own chat
        press(4, good, chat_id=1002, text=ANSWER),  # a chat that is not the presser's
        press(5, good, with_message=False),
        press(6, None, text=ANSWER),
        press(7, "Quagga", text=ANSWER),
        press(8, f"mark:maybe:{own}", text=ANSWER),
        press(9, "mark:good:../../Quagga", text=ANSWER),
        press(10, f"other:good:{own}", text=ANSWER),
    ]


# BTN-AC11, TGB-AC31, AC 4, AC 13
def test_a_press_that_is_not_allowed_changes_and_sends_nothing(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "INFO")
    caplog.set_level(logging.INFO)
    answer_id = keep()
    before = [file.read_bytes() for file in files()]
    waiting = refused_presses(answer_id)

    telegram = pressed(monkeypatch, FakeTelegram(*waiting))

    assert {name for name, _ in telegram.calls} <= LOOKING
    assert [file.read_bytes() for file in files()] == before
    assert [record.getMessage() for record in caplog.records].count(IGNORED) == len(waiting)
    logged = logged_at_info(caplog)
    for private in ("Quagga", "Narwhal", str(OWNER), str(STRANGER), "1002", answer_id):
        assert private not in logged


# TGB-AC11, AC 13
def test_questions_and_a_press_leave_no_words_above_debug(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "INFO")
    caplog.set_level(logging.INFO)
    brain = FakeBrain("Zanzibar.", failure("Sorry, no Narwhal."))
    asked = FakeTelegram(update(1, text="Quagga?"), update(2, text="Quagga again?"))
    assert run(monkeypatch, asked, FakeClaude(), brain=brain) == 0
    [answer_id] = [file.stem for file in files()]
    telegram = FakeTelegram(press(3, f"mark:bad:{answer_id}", text="Zanzibar."))
    telegram.edited_text = "Zanzibar."

    pressed(monkeypatch, telegram)

    assert held(answer_id) is not None
    logged = logged_at_info(caplog)
    assert logged
    for private in ("Quagga", "Zanzibar", "Narwhal", str(OWNER), TOKEN):
        assert private not in logged


class UnreadablePress(FakeTelegram):
    """Answers the first request for updates with no JSON that quotes a press."""

    broken = True

    async def do_request(
        self,
        url: str,
        method: str,
        request_data: RequestData | None = None,
        *args: object,
        **kwargs: object,
    ) -> tuple[int, bytes]:
        if self.broken and url.endswith("/getUpdates"):
            self.broken = False
            return 200, b'<html>"callback_query": the Okapi answer</html>'
        return await super().do_request(url, method, request_data, *args, **kwargs)


# BTN-AC15, AC 13
def test_presses_put_no_word_into_the_log_at_debug(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "DEBUG")
    caplog.set_level(logging.DEBUG)
    answer_id = keep()
    text = f"{QUESTION} {ANSWER}"
    telegram = UnreadablePress(
        press(1, f"mark:bad:{answer_id}", text=text),
        press(2, f"mark:too_long:{answer_id}", text=text),
        press(3, f"mark:undo:{answer_id}", text=text),
        press(4, f"mark:good:{UNKNOWN_ID}", text=text),
        press(5, f"mark:good:{answer_id}", STRANGER, text=text),
    )
    telegram.edited_text = text

    pressed(monkeypatch, telegram)

    assert len(redraws(telegram)) == 4
    lines = logging.Formatter()
    logged = "\n".join(lines.format(record) for record in caplog.records)
    assert "getUpdates" in logged  # the library did write its DEBUG lines
    for word in ("Quagga", "Narwhal", "Okapi"):
        assert word not in logged


# BTN-AC12, AC 5
def test_a_thumb_of_an_answer_sent_before_a_restart_marks_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked = FakeTelegram(update(1, text="One?"))
    assert run(monkeypatch, asked, FakeClaude(), brain=FakeBrain(ANSWER)) == 0
    [(_, [[(_, good), _]])] = asked.sent_buttons

    pressed(monkeypatch, FakeTelegram(press(2, good)))

    [answer] = AnswerStore(Settings()).marked()
    assert (answer.answer, answer.verdict) == (ANSWER, Verdict.GOOD)


# BTN-AC12, AC 5
def test_a_waiting_press_is_done_also_when_no_reply_to_it_is_taken(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    answer_id = keep(ago=timedelta(hours=2))
    telegram = FakeTelegram(*presses(answer_id, "bad"))
    telegram.replies_to_presses_work = False

    pressed(monkeypatch, telegram)

    kept = held(answer_id)
    assert kept is not None
    assert kept.verdict is Verdict.BAD
    assert labels(telegram.shown[9]) == bad()
    assert telegram.sent == []


# BTN-AC12, AC 5: the answer was young enough when the press was made, and is past
# its 48 hours by the time the bot starts.
def test_a_waiting_press_marks_an_answer_that_grew_old_while_the_bot_was_stopped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    answer_id = keep(ago=timedelta(hours=50))

    telegram = pressed(monkeypatch, FakeTelegram(*presses(answer_id, "good")))

    kept = held(answer_id)
    assert kept is not None
    assert kept.verdict is Verdict.GOOD
    assert labels(telegram.shown[9]) == GOOD


@pytest.mark.parametrize(
    ("days", "unmarked_stays"), [("0", False), ("1", True)], ids=["zero days", "one day"]
)
# MARK-AC13, MARK-AC14, AC 9
def test_a_start_of_the_bot_deletes_by_the_days_and_keeps_marks(
    monkeypatch: pytest.MonkeyPatch, days: str, unmarked_stays: bool
) -> None:
    year = timedelta(days=365)
    old = keep(ago=year)
    AnswerStore(Settings(), now=lambda: datetime.now(UTC) - year).mark(old, Verdict.GOOD)
    unmarked = keep()
    monkeypatch.setenv("SPEAKER_CASE_DAYS", days)

    pressed(monkeypatch, FakeTelegram())

    assert held(old) is not None
    assert (held(unmarked) is not None) is unmarked_stays


# FIND-AC6, AC 11
def test_with_zero_days_a_start_of_the_bot_deletes_the_unmarked_findings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    unmarked, marked = keep(), keep()
    store = AnswerStore(Settings())
    for answer_id in (unmarked, marked):
        store.add_finding(
            answer_id,
            Finding(
                verdict=Verdict.BAD,
                kind=SignKind.CORRECTED,
                reasons=[],
                sentence="The person corrected the answer.",
                read_at=datetime.now(UTC),
            ),
        )
    store.mark(marked, Verdict.GOOD)
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")

    pressed(monkeypatch, FakeTelegram())

    assert held(unmarked) is None
    kept = held(marked)
    assert kept is not None
    assert kept.verdict is Verdict.GOOD
    assert kept.finding is not None


class FirstAskFails(FakeTelegram):
    """Does not take the first question about how many updates wait."""

    failed = False

    async def do_request(
        self,
        url: str,
        method: str,
        request_data: RequestData | None = None,
        *args: object,
        **kwargs: object,
    ) -> tuple[int, bytes]:
        if url.endswith("/getWebhookInfo") and not self.failed:
            self.failed = True
            raise NetworkError("Telegram cannot be reached")
        return await super().do_request(url, method, request_data, *args, **kwargs)


@pytest.mark.parametrize("fake", [FakeTelegram, FirstAskFails], ids=["at once", "asked again"])
# MARK-AC22, AC 1
def test_a_start_deletes_the_old_answers_that_nobody_marked(
    monkeypatch: pytest.MonkeyPatch, fake: type[FakeTelegram]
) -> None:
    if fake is FirstAskFails:
        monkeypatch.setattr(bot, "_ASK_AGAIN_SECONDS", 0.01)
    age = timedelta(hours=50)
    old, young, marked = keep(ago=age), keep(ago=timedelta(hours=47)), keep(ago=age)
    AnswerStore(Settings()).mark(marked, Verdict.GOOD)
    taken_back = keep(ago=age)
    AnswerStore(Settings()).mark(taken_back, Verdict.GOOD)
    AnswerStore(Settings()).take_back(taken_back)
    telegram = fake()
    telegram.done = lambda: held(old) is None

    pressed(monkeypatch, telegram)

    assert held(old) is None
    assert all(held(answer_id) is not None for answer_id in (young, marked, taken_back))


def watch_deletion(monkeypatch: pytest.MonkeyPatch) -> threading.Event:
    """An event that is set once a deletion of old answers has run."""
    ran = threading.Event()
    tidy = AnswerStore.tidy

    def tidy_and_tell(store: AnswerStore, *args: bool, **kwargs: bool) -> None:
        tidy(store, *args, **kwargs)
        ran.set()

    monkeypatch.setattr(AnswerStore, "tidy", tidy_and_tell)
    return ran


# BTN-AC12, AC 1: a deletion that does not wait for the press would run first.
def test_the_start_deletes_only_after_a_waiting_press_is_done(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    age = timedelta(hours=50)
    answer_id, other = keep(ago=age), keep(ago=age)
    deleted = watch_deletion(monkeypatch)
    mark = AnswerStore.mark

    def held_mark(store: AnswerStore, marked_id: str, verdict: Verdict) -> KeptAnswer | None:
        deleted.wait(0.5)
        return mark(store, marked_id, verdict)

    monkeypatch.setattr(AnswerStore, "mark", held_mark)
    telegram = FakeTelegram(*presses(answer_id, "good"))
    telegram.done = lambda: held(other) is None

    pressed(monkeypatch, telegram)

    kept = held(answer_id)
    assert kept is not None
    assert kept.verdict is Verdict.GOOD
    assert held(other) is None


class HeldSecondFetch(FakeTelegram):
    """Holds the second request for updates until a deletion ran, or half a second."""

    def __init__(self, deleted: threading.Event, *updates: dict[str, Any]) -> None:
        super().__init__(*updates)
        self.deleted = deleted
        self.fetches = 0

    async def do_request(
        self,
        url: str,
        method: str,
        request_data: RequestData | None = None,
        *args: object,
        **kwargs: object,
    ) -> tuple[int, bytes]:
        if url.endswith("/getUpdates"):
            self.fetches += 1
            if self.fetches == 2:
                await asyncio.to_thread(self.deleted.wait, 0.5)
        return await super().do_request(url, method, request_data, *args, **kwargs)


# BTN-AC12, AC 1: Telegram gives at most 100 updates at a time.
def test_the_start_deletes_only_after_more_waiting_presses_than_one_fetch_gives(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    age = timedelta(hours=50)
    answer_id, other = keep(ago=age), keep(ago=age)
    markers = [marker(number) for number in range(1, 101)]
    last = press(101, f"mark:good:{answer_id}")
    telegram = HeldSecondFetch(watch_deletion(monkeypatch), *markers, last)
    telegram.done = lambda: held(other) is None

    pressed(monkeypatch, telegram)

    kept = held(answer_id)
    assert kept is not None
    assert kept.verdict is Verdict.GOOD
    assert held(other) is None


class OutOfReachWhile(FakeTelegram):
    """Cannot be reached with a question about updates while `away` says so."""

    def __init__(self, away: Callable[[], bool], *updates: dict[str, Any]) -> None:
        super().__init__(*updates)
        self.away = away

    async def do_request(
        self,
        url: str,
        method: str,
        request_data: RequestData | None = None,
        *args: object,
        **kwargs: object,
    ) -> tuple[int, bytes]:
        if url.endswith(("/getUpdates", "/getWebhookInfo")) and self.away():
            raise NetworkError("Telegram cannot be reached")
        return await super().do_request(url, method, request_data, *args, **kwargs)


# MARK-AC23, AC 1
def test_the_hourly_deletion_needs_no_telegram(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(marked_store, "TIDY_SECONDS", 0.01)
    monkeypatch.setattr(bot, "_ASK_AGAIN_SECONDS", 0.01)
    old = keep(ago=timedelta(hours=50))
    telegram = OutOfReachWhile(lambda: held(old) is not None, *presses(old, "good"))

    pressed(monkeypatch, telegram)

    assert held(old) is None
    assert notices(telegram) == [TOO_OLD]


# MARK-AC14, AC 1
def test_with_zero_days_a_waiting_press_is_told_that_it_is_too_old(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    answer_id = keep()
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")

    telegram = pressed(monkeypatch, FakeTelegram(*presses(answer_id, "good")))

    assert notices(telegram) == [TOO_OLD]
    assert files() == []
