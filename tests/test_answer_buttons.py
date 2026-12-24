"""The buttons of answer-buttons.spec.md, through the bot and a fake Telegram."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from telegram.request import RequestData

from homespeaker import outbox
from homespeaker.brain.client import Reply
from homespeaker.brain.messages import Request
from homespeaker.conversation import Exchange
from homespeaker.marked import store as marked_store
from homespeaker.marked.answers import Details, KeptAnswer, Reason, Verdict, details_of
from homespeaker.marked.store import AnswerStore
from homespeaker.records import ToolCall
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
LOOKING = {"getMe", "getUpdates", "deleteWebhook"}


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

    pressed(monkeypatch, telegram)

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


# BTN-AC16, AC 3
def test_an_answer_that_arrived_and_timed_out_can_be_marked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked = FakeTelegram(update(1, text="One?"))
    asked.timing_out = {1}
    assert run(monkeypatch, asked, FakeClaude(), brain=FakeBrain(ANSWER)) == 0
    [(_, rows)] = asked.sent_buttons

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


@pytest.mark.parametrize(
    ("errors", "tries", "shown"),
    [
        ([400], 1, None),
        ([500, 0], 3, GOOD),
        ([500] * 10, 4, None),
    ],
    ids=["refused for good", "away for a moment", "away"],
)
# BTN-AC5, AC 2
def test_a_change_of_buttons_that_fails_is_tried_again_unless_refused(
    monkeypatch: pytest.MonkeyPatch,
    errors: list[int],
    tries: int,
    shown: list[list[str]] | None,
) -> None:
    monkeypatch.setattr(buttons, "_REDRAW_WAITS", (0.0, 0.0, 0.0))
    answer_id = keep()
    telegram = FakeTelegram(*presses(answer_id, "good"))
    telegram.edit_errors = list(errors)

    pressed(monkeypatch, telegram)

    assert len(redraws(telegram)) == tries
    assert (labels(telegram.shown[9]) if 9 in telegram.shown else None) == shown
    kept = held(answer_id)
    assert kept is not None
    assert kept.verdict is Verdict.GOOD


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
