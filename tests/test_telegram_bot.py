"""The chat of telegram-bot.spec.md.

Telegram is replaced below python-telegram-bot's network layer, so the library's
own fetching, filters and message objects are part of what is tested. The brain is
replaced at its socket.
"""

from __future__ import annotations

import asyncio
import functools
import itertools
import json
import logging
import os
import re
import shutil
import signal
import tempfile
import threading
import time
import urllib.request
from collections.abc import Awaitable, Callable, Iterator
from contextlib import nullcontext
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx2
import pytest
from telegram.error import NetworkError, TimedOut
from telegram.ext import ApplicationBuilder
from telegram.request import BaseRequest, RequestData

from homespeaker import agent, cli, outbox
from homespeaker.brain import server
from homespeaker.brain.client import Reply, Source
from homespeaker.brain.messages import NOT_REACHED, Request, failed
from homespeaker.journal import FOLDER, Journal
from homespeaker.marked.answers import Verdict, details_of
from homespeaker.marked.store import AnswerStore
from homespeaker.reading import held
from homespeaker.records import ModelCall
from homespeaker.settings import Settings
from homespeaker.telegram import bot, buttons, sessions
from homespeaker.telegram.watch import Watch
from homespeaker.unanswered import WayIn
from tests.conftest import REPO_ROOT
from tests.test_agent import API_KEY, FakeClaude
from tests.test_brain_client import serving
from tests.test_conversation_reading import SENTENCE, found, reading_reply
from tests.test_unanswered_issues import FakeGitHub
from tests.test_unanswered_notes import verdict

TOKEN = "123456:fake-token-for-tests"  # gitleaks:allow (fake value for tests)
OWNER, STRANGER = 1001, 2002
NAME = "Testname"
SETTINGS = ["TELEGRAM_BOT_TOKEN", "TELEGRAM_ACCOUNTS", "ANTHROPIC_API_KEY"]
START: dict[str, Any] = {
    "text": "/start",
    "entities": [{"type": "bot_command", "offset": 0, "length": 6}],
}
CALL = ModelCall("claude-sonnet-5-6", 10, 5, 1, 2)
# The time the bot's watch gets, so that what it tells from 9:00 does not depend on the
# hour of the test run.
BEFORE_NINE = datetime(2026, 12, 22, 6, 0, tzinfo=UTC)  # 7:00 in Warsaw


def update(
    number: int, account: int = OWNER, chat: str = "private", **content: object
) -> dict[str, Any]:
    chat_id = account if chat == "private" else -5
    return {
        "update_id": number,
        "message": {
            "message_id": number,
            "date": 1_797_000_000,
            "chat": {"id": chat_id, "type": chat, "title": "Group"},
            "from": {"id": account, "is_bot": False, "first_name": NAME},
            **content,
        },
    }


def press(
    number: int,
    data: str | None,
    account: int = OWNER,
    chat: str = "private",
    *,
    chat_id: int | None = None,
    message_id: int = 9,
    text: str = "An answer.",
    with_message: bool = True,
) -> dict[str, Any]:
    """A press of a button under a message of the bot, as Telegram gives it."""
    if chat_id is None:
        chat_id = account if chat == "private" else -5
    query: dict[str, Any] = {
        "id": str(number),
        "from": {"id": account, "is_bot": False, "first_name": NAME},
        "chat_instance": "1",
    }
    if data is None:
        query["game_short_name"] = "game"
    else:
        query["data"] = data
    if with_message:
        query["message"] = {
            "message_id": message_id,
            "date": 1_797_000_000,
            "chat": {"id": chat_id, "type": chat, "title": "Group"},
            "from": {"id": 1, "is_bot": True, "first_name": "Bot"},
            "text": text,
        }
    else:
        query["inline_message_id"] = "inline"
    return {"update_id": number, "callback_query": query}


# The buttons under a message: rows of (label, data).
type Rows = list[list[tuple[str, str]]]


def rows_of(data: dict[str, Any]) -> Rows:
    """The buttons that a request holds, none where it names none."""
    markup = json.loads(data.get("reply_markup", '{"inline_keyboard": []}'))
    return [
        [(button["text"], button["callback_data"]) for button in row]
        for row in markup["inline_keyboard"]
    ]


class FakeTelegram(BaseRequest):
    """Keeps the updates as Telegram does and what is sent, then stops the bot with SIGTERM."""

    def __init__(self, *updates: dict[str, Any], token_works: bool = True) -> None:
        self.updates = list(updates)
        self.token_works = token_works
        self.send_failures = 0
        self.failing_sends: set[int] = set()  # the sends to refuse, counted from 1
        self.send_attempts = 0
        # The sends that are taken and then time out, counted from 1: the message
        # arrives, but the bot does not learn that it did.
        self.timing_out: set[int] = set()
        # Answer a send with no JSON, quoting its text, as an error page might.
        self.unreadable_sends = False
        # The chat and text of each send, whether Telegram took it or not.
        self.attempts: list[tuple[int, str]] = []
        # The error code for a send, 0 for no connection, `None` for no error of its own.
        self.answer_for: Callable[[int, str], int | None] = lambda chat, text: None
        self.network_failures = 0  # the first requests that do not reach Telegram
        self.typing_works = True
        self.on_send: Callable[[int], None] = lambda chat: None
        # Whether the bot may be stopped once no update is left, and until when to wait for it.
        self.done: Callable[[], object] = lambda: True
        self.deadline = time.monotonic() + 10
        self.idle = 0  # requests for updates when there was none left
        self.calls: list[tuple[str, dict[str, Any]]] = []
        # The text and buttons of each send that was taken.
        self.sent_buttons: list[tuple[str, Rows]] = []
        # The buttons under each message that this fake sent or was told to change.
        self.shown: dict[int, Rows] = {}
        self.last_message = 100
        self.replies_to_presses_work = True
        # The error code of each next change of buttons, 0 for no connection.
        self.edit_errors: list[int] = []
        self.retry_after = 30  # the wait that a 429 of `edit_errors` asks for
        # The text of the message that a change of buttons gives back.
        self.edited_text = "x"

    @property
    def sent(self) -> list[tuple[int, str]]:
        return [
            (int(data["chat_id"]), data["text"])
            for name, data in self.calls
            if name == "sendMessage"
        ]

    @property
    def read_timeout(self) -> float | None:
        return 5.0

    async def initialize(self) -> None: ...

    async def shutdown(self) -> None: ...

    async def do_request(
        self,
        url: str,
        method: str,
        request_data: RequestData | None = None,
        *_args: object,
        **_kwargs: object,
    ) -> tuple[int, bytes]:
        name = url.rsplit("/", 1)[1]
        data = {} if request_data is None else request_data.json_parameters
        if self.network_failures:
            self.network_failures -= 1
            raise NetworkError("Telegram cannot be reached")
        self.calls.append((name, dict(data)))
        if not self.token_works:
            return 401, b'{"ok": false, "error_code": 401, "description": "Unauthorized"}'
        result: object = True
        if name == "getMe":
            result = {"id": 1, "is_bot": True, "first_name": "Bot", "username": "test_bot"}
        elif name == "getWebhookInfo":
            result = {
                "url": "",
                "has_custom_certificate": False,
                "pending_update_count": len(self.updates),
            }
        elif name == "getUpdates":
            # An update waits until an offset drops it.
            offset = int(data.get("offset", 0))
            if offset > 0:
                self.updates = [each for each in self.updates if each["update_id"] >= offset]
            elif offset < 0:
                self.updates = self.updates[offset:]
            result = self.updates[: int(data.get("limit", 100))]
            if not result:
                await asyncio.sleep(0.05)
                # Every message is handled before the library stops.
                self.idle = self.idle + 1 if self.done() or time.monotonic() > self.deadline else 0
                if self.idle == 5:
                    os.kill(os.getpid(), signal.SIGTERM)
        elif name == "sendMessage":
            self.send_attempts += 1
            chat = int(data["chat_id"])
            self.attempts.append((chat, data["text"]))
            if self.unreadable_sends:
                self.calls.pop()
                return 200, f"<html>{data['text']}</html>".encode()
            code = self.answer_for(chat, data["text"])
            if code is not None:
                self.calls.pop()
                if code == 0:
                    raise NetworkError("Telegram cannot be reached")
                error: dict[str, object] = {"ok": False, "error_code": code, "description": "no"}
                if code == 429:
                    error["parameters"] = {"retry_after": 5}
                return code, json.dumps(error).encode()
            if self.send_failures or self.send_attempts in self.failing_sends:
                self.send_failures = max(self.send_failures - 1, 0)
                self.calls.pop()
                return 500, b'{"ok": false, "error_code": 500, "description": "no"}'
            if not data["text"].strip():  # as Telegram does
                self.calls.pop()
                return 400, b'{"ok": false, "error_code": 400, "description": "text is empty"}'
            self.last_message += 1
            self.shown[self.last_message] = rows_of(data)
            self.sent_buttons.append((data["text"], rows_of(data)))
            result = {
                "message_id": self.last_message,
                "date": 0,
                "chat": {"id": 1, "type": "private"},
                "text": "x",
            }
            self.on_send(int(data["chat_id"]))
            if self.send_attempts in self.timing_out:
                raise TimedOut
        elif name == "answerCallbackQuery" and not self.replies_to_presses_work:
            return 400, b'{"ok": false, "error_code": 400, "description": "query is too old"}'
        elif name == "editMessageReplyMarkup":
            if self.edit_errors:
                code = self.edit_errors.pop(0)
                if code == 0:
                    raise NetworkError("Telegram cannot be reached")
                refusal: dict[str, object] = {"ok": False, "error_code": code, "description": "no"}
                if code == 429:
                    refusal["parameters"] = {"retry_after": self.retry_after}
                return code, json.dumps(refusal).encode()
            self.shown[int(data["message_id"])] = rows_of(data)
            result = {
                "message_id": int(data["message_id"]),
                "date": 0,
                "chat": {"id": int(data["chat_id"]), "type": "private"},
                "text": self.edited_text,
            }
        elif name == "sendChatAction" and not self.typing_works:
            return 500, b'{"ok": false, "error_code": 500, "description": "no"}'
        return 200, json.dumps({"ok": True, "result": result}).encode()


class FakeBrain:
    """The handler of the brain's socket: it keeps the requests and gives set replies.

    A reply is the text to answer, a `Reply`, or an exception to raise.
    `asyncio.CancelledError` closes the connection without a reply, as a brain that goes away does.
    """

    def __init__(self, *replies: str | Reply | BaseException) -> None:
        self.replies = list(replies)
        self.requests: list[Request] = []

    async def __call__(self, request: Request) -> Reply:
        self.requests.append(request)
        reply = self.replies.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        return Reply(reply) if isinstance(reply, str) else reply

    @property
    def texts(self) -> list[str]:
        return [request.incoming.text for request in self.requests if request.incoming]


def failure(text: str = "Sorry, I could not answer that.", kind: str = "SomeError") -> Reply:
    """What the brain says about a run that failed."""
    return failed(text, "brain", kind)


@pytest.fixture(autouse=True)
def environment(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", TOKEN)
    monkeypatch.setenv("TELEGRAM_ACCOUNTS", f"{OWNER}, 1002")
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)
    # Short enough for a Unix socket, and so that no test reaches a brain of this machine.
    home = Path(tempfile.mkdtemp(prefix="hs-", dir="/tmp"))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(bot, "utc_now", lambda: BEFORE_NINE)
    yield
    shutil.rmtree(home, ignore_errors=True)


def run(
    monkeypatch: pytest.MonkeyPatch,
    telegram: FakeTelegram,
    claude: FakeClaude,
    *arguments: str,
    brain: server.Handler | None = None,
) -> int:
    """`homespeaker telegram` with a fake Telegram, a fake Claude and `brain` on the socket."""

    def builder(settings: Settings) -> ApplicationBuilder[Any, Any, Any, Any, Any, Any]:
        return ApplicationBuilder().token(TOKEN).request(telegram).get_updates_request(telegram)

    monkeypatch.setattr(bot, "_builder", builder)
    monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)
    with nullcontext() if brain is None else serving(brain):
        return cli.main(["telegram", *arguments])


def quick_tries(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make the bot look into the outbox, and try a failed send again, at once."""
    monkeypatch.setattr(bot, "_OUTBOX_SECONDS", 0.01)
    monkeypatch.setattr(bot, "_RETRY_SECONDS", 0.01)


def alerting(monkeypatch: pytest.MonkeyPatch, text: str, *, again: bool = False) -> None:
    """Have the bot send `text` as an alert, through its own sending to the owner.

    A real alert needs set cases and a time of day, and none holds a link. With
    `again`, a send that fails is made once more, as `Watch` does at its next check.
    """

    class Alerting:
        def __init__(
            self,
            settings: Settings,
            journal: Journal,
            send: Callable[[str], Awaitable[None]],
            now: Callable[[], datetime],
        ) -> None:
            self.send = send

        async def run(self) -> None:
            try:
                await self.send(text)
            except NetworkError:
                if not again:
                    raise
                await self.send(text)

    monkeypatch.setattr(bot, "Watch", Alerting)


def journalled() -> list[dict[str, Any]]:
    """The entries of the journal, all of one month."""
    folder = Settings().data_dir / FOLDER
    files = list(folder.glob("*.jsonl"))
    return [json.loads(line) for file in files for line in file.read_text().splitlines()]


# TGB-AC1, AC 2
@pytest.mark.parametrize(
    "missing",
    [[name] for name in SETTINGS] + [SETTINGS],
    ids=[*SETTINGS, "all three"],
)
def test_a_missing_setting_is_named(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], missing: list[str]
) -> None:
    for name in missing:
        monkeypatch.delenv(name)
    telegram = FakeTelegram()
    assert run(monkeypatch, telegram, FakeClaude()) == cli.EXIT_BAD_SETTINGS
    assert capsys.readouterr().err == "".join(f"Missing setting: {name}\n" for name in missing)
    assert telegram.calls == []


@pytest.mark.parametrize(
    ("model", "warnings"), [("claude-test-model", 1), (None, 0)], ids=["unpriced", "default"]
)
# ALR-AC3
def test_an_unpriced_model_is_warned_about_at_start(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    model: str | None,
    warnings: int,
) -> None:
    if model:
        monkeypatch.setenv("SPEAKER_LLM_MODEL", model)

    assert run(monkeypatch, FakeTelegram(), FakeClaude()) == 0

    named = [
        record.getMessage()
        for record in caplog.records
        if record.levelname == "WARNING" and Settings().llm_model in record.getMessage()
    ]
    assert len(named) == warnings
    # Only the tokens: the web searches of such a model are still counted (ALR-B1).
    assert all("the tokens of its calls count as costing nothing" in text for text in named)


# TGB-AC2, AC 1
def test_an_approved_account_gets_the_whole_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    long = "tram " * 1000 + "end"
    brain = FakeBrain("It is noon.", long)
    telegram = FakeTelegram(update(1, text="What time is it?"), update(2, text="And trams?"))

    assert run(monkeypatch, telegram, FakeClaude(), brain=brain) == 0

    assert brain.texts == ["What time is it?", "And trams?"]
    assert telegram.sent[0] == (OWNER, "It is noon.")
    assert {chat for chat, _ in telegram.sent[1:]} == {OWNER}
    assert "".join(part for _, part in telegram.sent[1:]) == long
    assert all(len(part) <= 4096 and part.strip() for _, part in telegram.sent[1:])
    asked = next(data for name, data in telegram.calls if name == "getUpdates" and data)
    assert json.loads(asked["allowed_updates"]) == ["message", "callback_query"]


# TGB-AC3, AC 2
# MARK-AC22, AC 1: updates that the bot ignores count among those that waited too,
# so the start still gets to delete the old answers.
def test_strangers_and_groups_get_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    claude, brain = FakeClaude(), FakeBrain()
    long_ago = datetime.now(UTC) - timedelta(hours=50)
    details = details_of(
        asked_at=long_ago,
        way_in=WayIn.TELEGRAM,
        question="Where is the Quagga?",
        earlier=[],
        tool_calls=[],
        model_calls=[],
    )
    old = AnswerStore(Settings(), now=lambda: long_ago).keep(
        details, answer="The Narwhal is near.", chat=f"telegram-{OWNER}"
    )
    assert old is not None
    telegram = FakeTelegram(
        update(1, STRANGER, text="Hello?"),
        update(2, STRANGER, **START),
        update(3, OWNER, chat="group", text="Hello?"),
        update(4, STRANGER, photo=[]),
    )
    telegram.done = lambda: AnswerStore(Settings()).get(old) is None
    assert run(monkeypatch, telegram, claude, brain=brain) == 0
    assert AnswerStore(Settings()).get(old) is None
    assert claude.requests == []
    assert brain.requests == []
    # No answer and no typing sign either.
    looking = {"getMe", "getUpdates", "deleteWebhook", "getWebhookInfo"}
    assert {name for name, _ in telegram.calls} <= looking
    assert not (Settings().data_dir / FOLDER).exists()


# TGB-AC6
def test_a_command_and_a_photo_get_their_sentence(monkeypatch: pytest.MonkeyPatch) -> None:
    claude, brain = FakeClaude(), FakeBrain()
    photo = [{"file_id": "a", "file_unique_id": "b", "width": 1, "height": 1}]
    sticker = {
        "file_id": "c",
        "file_unique_id": "d",
        "width": 1,
        "height": 1,
        "is_animated": False,
        "is_video": False,
        "type": "regular",
    }
    telegram = FakeTelegram(
        update(1, **START),
        update(2, photo=photo, caption="What is this?"),
        update(3, sticker=sticker),
    )
    assert run(monkeypatch, telegram, claude, brain=brain) == 0
    assert telegram.sent == [(OWNER, bot.GREETING), (OWNER, bot.TEXT_ONLY), (OWNER, bot.TEXT_ONLY)]
    assert claude.requests == []
    assert brain.requests == []
    assert "sendChatAction" not in [name for name, _ in telegram.calls]
    assert not (Settings().data_dir / FOLDER).exists()


@pytest.mark.parametrize(
    ("cause", "expected"),
    [
        (None, NOT_REACHED),
        (asyncio.CancelledError(), NOT_REACHED),
        (failed("Sorry, not finished.", "brain", "CancelledError"), "Sorry, not finished."),
        (failure("Sorry, the run failed.", "Quagga"), "Sorry, the run failed."),
    ],
    ids=["no brain", "gone during the question", "stopped during the question", "failed run"],
)
# TGB-AC5, AC 2
def test_a_question_the_brain_cannot_answer_gets_its_sentence(
    monkeypatch: pytest.MonkeyPatch, cause: BaseException | Reply | None, expected: str
) -> None:
    brain = FakeBrain(*([] if cause is None else [cause]), "Fine.")
    telegram = FakeTelegram(update(1, text="One?"))
    started = serving(brain)

    def ask_again(_: int) -> None:
        """Once the first question is answered, start an absent brain and ask again."""
        if len(telegram.attempts) == 1:
            if cause is None:
                started.__enter__()
            telegram.updates.append(update(2, text="Two?"))

    telegram.on_send = ask_again
    telegram.done = lambda: len(telegram.sent) == 2
    handler = None if cause is None else brain

    try:
        assert run(monkeypatch, telegram, FakeClaude(), brain=handler) == 0
    finally:
        if cause is None:
            started.__exit__(None, None, None)

    assert telegram.sent == [(OWNER, expected), (OWNER, "Fine.")]


@pytest.mark.parametrize("send_failures", [0, 100], ids=["sent", "not sent"])
# JRN-AC3, AC 3
def test_each_reply_that_is_not_pending_adds_one_entry(
    monkeypatch: pytest.MonkeyPatch, send_failures: int
) -> None:
    failed_reply = failed("Sorry.", "brain", "limit")
    brain = FakeBrain(
        Reply("Sorry.", failure=failed_reply.failure, model_calls=(CALL,)),
        Reply("Zanzibar.", model_calls=(CALL, CALL)),
    )
    photo = [{"file_id": "a", "file_unique_id": "b", "width": 1, "height": 1}]
    telegram = FakeTelegram(
        update(1, text="One?"),
        update(2, text="Two?"),
        update(3, **START),
        update(4, photo=photo),
        update(5, STRANGER, text="Hello?"),
    )
    telegram.send_failures = send_failures

    assert run(monkeypatch, telegram, FakeClaude(), brain=brain) == 0

    first, second = journalled()
    assert (first["source"], second["source"]) == ("Telegram", "Telegram")
    assert (first["failed_stage"], first["cause"]) == ("brain", "limit")
    assert len(first["usage"]) == 1
    assert "failed_stage" not in second
    assert len(second["usage"]) == 2


@pytest.mark.parametrize("send_failures", [0, 100], ids=["sent", "not sent"])
# JRN-AC20, AC 3
def test_a_pending_reply_adds_no_entry(monkeypatch: pytest.MonkeyPatch, send_failures: int) -> None:
    brain = FakeBrain(Reply("Later.", pending=True))
    telegram = FakeTelegram(update(1, text="One?"))
    telegram.send_failures = send_failures

    assert run(monkeypatch, telegram, FakeClaude(), brain=brain) == 0

    assert telegram.attempts == [(OWNER, "Later.")]
    assert journalled() == []


# JRN-AC21, AC 3
def test_a_run_cut_short_by_a_stop_is_journalled_with_its_calls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stopped = failed("Sorry.", "brain", "CancelledError").failure
    brain = FakeBrain(Reply("Sorry.", failure=stopped, model_calls=(CALL,)))
    telegram = FakeTelegram(update(1, text="One?"))

    assert run(monkeypatch, telegram, FakeClaude(), brain=brain) == 0

    [entry] = journalled()
    assert (entry["failed_stage"], entry["cause"]) == ("brain", "CancelledError")
    assert len(entry["usage"]) == 1


# TGB-AC19, AC 10
@pytest.mark.parametrize("arguments", [(), ("--list-accounts",)], ids=["run", "list"])
def test_a_rejected_token_ends_the_program_without_showing_it(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
    arguments: tuple[str, ...],
) -> None:
    telegram = FakeTelegram(token_works=False)
    assert run(monkeypatch, telegram, FakeClaude(), *arguments) == 1
    shown = "".join(capsys.readouterr())
    assert bot.REJECTED in shown
    assert TOKEN not in shown + caplog.text


# TGB-B7, TGB-B10, AC 8; DEV-AC11 (DEV-B11), AC 3
def test_a_running_bot_tells_the_owner_of_a_passed_amount_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked = FakeTelegram(update(1, text="What time is it?"))
    costly = ModelCall("claude-sonnet-5-6", 10_000, 5_000, 1, 2)
    brain = FakeBrain(Reply("Noon.", model_calls=(costly,)))
    assert run(monkeypatch, asked, FakeClaude(), brain=brain) == 0
    monkeypatch.setenv("SPEAKER_SPEND_ALERTS", "0.000001")  # that question cost more
    # The watch counts the month up to its own date, so it takes the date of that question.
    [entry] = journalled()
    asked_at = datetime.fromisoformat(entry["at"]).astimezone(ZoneInfo(Settings().timezone))
    monkeypatch.setattr(bot, "utc_now", lambda: asked_at.replace(hour=8))

    told, restarted = FakeTelegram(), FakeTelegram()
    assert run(monkeypatch, told, FakeClaude()) == 0
    assert run(monkeypatch, restarted, FakeClaude()) == 0

    # The owner is the first account of `TELEGRAM_ACCOUNTS`.
    assert [chat for chat, _ in told.sent] == [OWNER]
    assert restarted.sent == []


# TGB-AC14, TGB-AC33, AC 12
def test_the_accounts_that_wrote_are_listed(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("TELEGRAM_ACCOUNTS")
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    telegram = FakeTelegram(update(1, text="Hi"), update(2, text="Hi"))
    assert run(monkeypatch, telegram, FakeClaude(), "--list-accounts") == 0
    assert capsys.readouterr().out == f"{OWNER}  {NAME}\n"
    # Nothing is shown in any chat: no message and no typing sign.
    assert {name for name, _ in telegram.calls} <= {"getMe", "getUpdates"}


# TGB-AC32, AC 14
def test_each_account_that_wrote_is_listed_once(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    telegram = FakeTelegram(
        update(1, STRANGER, text="Hi"),
        update(2, STRANGER, text="Hi"),
        update(3, text="Hi"),
        press(4, "mark:good:x", 3003),  # a press is not a message: 3003 wrote nothing
    )
    assert run(monkeypatch, telegram, FakeClaude(), "--list-accounts") == 0
    assert capsys.readouterr().out == f"{OWNER}  {NAME}\n{STRANGER}  {NAME}\n"


# TGB-AC38, AC 7
def test_only_the_accounts_of_the_100_oldest_messages_are_listed(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    telegram = FakeTelegram(
        *(update(number, text="Hi") for number in range(1, 100)),
        update(100, STRANGER, text="Hi"),
        update(101, 3003, text="Hi"),
    )
    assert run(monkeypatch, telegram, FakeClaude(), "--list-accounts") == 0
    shown = capsys.readouterr().out
    assert f"{STRANGER}  {NAME}\n" in shown
    assert "3003" not in shown


# TGB-AC39, AC 5, AC 7, AC 14
def test_listing_says_when_accounts_may_be_missing(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    shown = []
    for messages, presses in ((100, 0), (99, 1), (99, 0)):
        waiting = [update(number, text="Hi") for number in range(1, messages + 1)]
        waiting += [press(messages + 1, "mark:good:x")] * presses
        assert run(monkeypatch, FakeTelegram(*waiting), FakeClaude(), "--list-accounts") == 0
        shown.append(capsys.readouterr().out)
    full, with_a_press, short = shown
    assert all(f"{OWNER}  {NAME}\n" in each for each in shown)
    assert "may miss accounts" in full
    assert "messages and presses of buttons" in full  # both count towards the 100
    assert "may miss accounts" in with_a_press
    assert "may miss accounts" not in short


# TGB-AC51, AC 14
def test_a_waiting_press_alone_lists_no_account(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    telegram = FakeTelegram(press(1, "mark:good:x"))
    assert run(monkeypatch, telegram, FakeClaude(), "--list-accounts") == 0
    out = capsys.readouterr().out
    assert str(OWNER) not in out
    assert "Nobody wrote to the bot in the last day" in out


# TGB-AC40, AC 14
def test_listing_takes_no_message_away(monkeypatch: pytest.MonkeyPatch) -> None:
    waiting = [update(number, text="Hi") for number in range(1, 102)]
    waiting.append(press(102, "mark:good:x"))
    telegram = FakeTelegram(*waiting)
    assert run(monkeypatch, telegram, FakeClaude(), "--list-accounts") == 0
    assert telegram.updates == waiting


# TGB-AC52, AC 14
def test_listing_keeps_presses_coming(monkeypatch: pytest.MonkeyPatch) -> None:
    before, after = press(1, "mark:good:x"), press(2, "mark:bad:x")
    telegram = FakeTelegram(before)
    assert run(monkeypatch, telegram, FakeClaude(), "--list-accounts") == 0
    telegram.updates.append(after)

    # Telegram queues a later press only if the last request asked for presses.
    asked = [data for name, data in telegram.calls if name == "getUpdates"]
    assert json.loads(asked[-1]["allowed_updates"]) == ["message", "callback_query"]
    assert telegram.updates == [before, after]


# TGB-AC40, AC 7
def test_a_listed_text_is_still_answered(monkeypatch: pytest.MonkeyPatch) -> None:
    telegram = FakeTelegram(update(1, text="Hello?"))
    assert run(monkeypatch, telegram, FakeClaude(), "--list-accounts") == 0

    assert run(monkeypatch, telegram, FakeClaude(), brain=FakeBrain("Hi.")) == 0

    assert telegram.sent == [(OWNER, "Hi.")]


# TGB-AC34
def test_listing_says_when_nobody_wrote(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(monkeypatch, FakeTelegram(), FakeClaude(), "--list-accounts") == 0
    assert "Nobody wrote to the bot in the last day" in capsys.readouterr().out


# TGB-AC35
def test_listing_fails_when_telegram_cannot_be_asked(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    telegram = FakeTelegram()
    telegram.network_failures = 100
    assert run(monkeypatch, telegram, FakeClaude(), "--list-accounts") == 1
    assert "Telegram cannot be asked: NetworkError\n" in capsys.readouterr().err


# TGB-AC37
def test_listing_needs_the_token(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN")
    telegram = FakeTelegram()
    assert run(monkeypatch, telegram, FakeClaude(), "--list-accounts") == cli.EXIT_BAD_SETTINGS
    assert "TELEGRAM_BOT_TOKEN" in capsys.readouterr().err
    assert telegram.calls == []


# TGB-AC16, OUT-AC8, OUT-AC9, AC 4
def test_messages_of_the_outbox_arrive_once_in_order(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    outbox.send(Settings(), "Your research is ready.")
    outbox.send(Settings(), "Not for you.", conversation=f"telegram-{STRANGER}")
    outbox.send(Settings(), "Dinner is ready.", conversation="telegram-1002")
    telegram = FakeTelegram()

    assert run(monkeypatch, telegram, FakeClaude()) == 0

    assert telegram.sent == [(OWNER, "Your research is ready."), (1002, "Dinner is ready.")]
    assert list(outbox.waiting(Settings())) == []
    assert str(STRANGER) not in caplog.text
    warnings = [record for record in caplog.records if record.levelno == logging.WARNING]
    assert len(warnings) == 1  # the message for a chat that is not approved


# TGB-AC17, AC 4
def test_a_message_that_was_not_sent_is_sent_later(monkeypatch: pytest.MonkeyPatch) -> None:
    quick_tries(monkeypatch)
    outbox.send(Settings(), "Hello.")
    cut_off = FakeTelegram()
    cut_off.send_failures = 100
    assert run(monkeypatch, cut_off, FakeClaude()) == 0
    assert cut_off.sent == []
    assert [message.text for _, message in outbox.waiting(Settings())] == ["Hello."]

    telegram = FakeTelegram()
    telegram.send_failures = 2
    assert run(monkeypatch, telegram, FakeClaude()) == 0
    assert telegram.sent == [(OWNER, "Hello.")]
    assert list(outbox.waiting(Settings())) == []


# OUT-AC6
def test_a_message_that_cannot_be_sent_holds_back_the_later_ones(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    quick_tries(monkeypatch)
    # One chat: a message that names no conversation is the owner's.
    outbox.send(Settings(), "First.")
    outbox.send(Settings(), "Second.", conversation=f"telegram-{OWNER}")

    cut_off = FakeTelegram()
    cut_off.answer_for = lambda chat, text: 500 if text == "First." else None
    assert run(monkeypatch, cut_off, FakeClaude()) == 0
    assert cut_off.sent == []
    assert {text for _, text in cut_off.attempts} == {"First."}

    telegram = FakeTelegram()
    telegram.failing_sends = {1}  # only the first: a bot that went on would send the second
    assert run(monkeypatch, telegram, FakeClaude()) == 0
    assert telegram.sent == [(OWNER, "First."), (OWNER, "Second.")]


# OUT-AC10, OUT-AC11, OUT-AC13, AC 1, AC 3
@pytest.mark.parametrize(("code", "kind"), [(400, "BadRequest"), (403, "Forbidden")])
def test_a_refused_message_is_dropped_and_the_later_ones_are_sent(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, code: int, kind: str
) -> None:
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "INFO")
    caplog.set_level(logging.INFO)
    outbox.send(Settings(), "Narwhal")
    outbox.send(Settings(), "Okapi", conversation="telegram-1002")
    outbox.send(Settings(), "Quokka")
    telegram = FakeTelegram()
    telegram.answer_for = lambda chat, text: code if text == "Narwhal" else None

    assert run(monkeypatch, telegram, FakeClaude()) == 0

    assert telegram.attempts == [(OWNER, "Narwhal"), (1002, "Okapi"), (OWNER, "Quokka")]
    assert telegram.sent == [(1002, "Okapi"), (OWNER, "Quokka")]
    assert list(outbox.waiting(Settings())) == []
    (warning,) = [record for record in caplog.records if record.levelno == logging.WARNING]
    assert kind in warning.getMessage()
    logged = logged_at_info(caplog)
    for private in ("Narwhal", "Okapi", "Quokka", str(OWNER), "1002"):
        assert private not in logged


# OUT-AC12, AC 1
def test_a_refused_part_ends_its_message(monkeypatch: pytest.MonkeyPatch) -> None:
    first, second, third = "a" * 4096, "b" * 4096, "c"
    outbox.send(Settings(), first + second + third)
    outbox.send(Settings(), "After.")
    telegram = FakeTelegram()
    telegram.answer_for = lambda chat, text: 400 if text == second else None

    assert run(monkeypatch, telegram, FakeClaude()) == 0

    # The third part is never tried.
    assert telegram.attempts == [(OWNER, first), (OWNER, second), (OWNER, "After.")]
    assert telegram.sent == [(OWNER, first), (OWNER, "After.")]
    assert list(outbox.waiting(Settings())) == []


# OUT-AC14, OUT-AC15, AC 2
@pytest.mark.parametrize(
    "code",
    [0, 429, 500, 401],
    ids=["no-connection", "rate-limit", "server-error", "revoked-token"],
)
def test_a_message_that_cannot_be_sent_for_the_moment_stays(
    monkeypatch: pytest.MonkeyPatch, code: int
) -> None:
    outbox.send(Settings(), "Narwhal")
    outbox.send(Settings(), "Okapi", conversation="telegram-1002")
    telegram = FakeTelegram()
    telegram.answer_for = lambda chat, text: code if chat == OWNER else None

    assert run(monkeypatch, telegram, FakeClaude()) == 0

    assert telegram.sent == [(1002, "Okapi")]
    assert [message.text for _, message in outbox.waiting(Settings())] == ["Narwhal"]


# OUT-AC15, AC 2
def test_a_message_left_while_another_chat_waits_is_sent(monkeypatch: pytest.MonkeyPatch) -> None:
    # The bot looks into the outbox often, but the next try of a failed send stays far off.
    monkeypatch.setattr(bot, "_OUTBOX_SECONDS", 0.01)
    outbox.send(Settings(), "Narwhal")

    def answer_for(chat: int, text: str) -> int | None:
        if chat != OWNER:
            return None
        outbox.send(Settings(), "Okapi", conversation="telegram-1002")
        return 500

    telegram = FakeTelegram()
    telegram.answer_for = answer_for

    assert run(monkeypatch, telegram, FakeClaude()) == 0

    assert telegram.sent == [(1002, "Okapi")]
    assert telegram.attempts.count((OWNER, "Narwhal")) == 1
    assert [message.text for _, message in outbox.waiting(Settings())] == ["Narwhal"]


# TGB-AC22, TGB-B23
def test_a_long_message_sends_no_blank_piece(monkeypatch: pytest.MonkeyPatch) -> None:
    long = "a" * 4096
    outbox.send(Settings(), long + "\n")
    outbox.send(Settings(), "After.")
    telegram = FakeTelegram()
    assert run(monkeypatch, telegram, FakeClaude()) == 0
    assert telegram.sent == [(OWNER, long), (OWNER, "After.")]
    assert list(outbox.waiting(Settings())) == []


# TGB-AC22
def test_a_long_outbox_message_arrives_whole(monkeypatch: pytest.MonkeyPatch) -> None:
    long = "a" * 4096 + "b"
    outbox.send(Settings(), long)
    telegram = FakeTelegram()
    assert run(monkeypatch, telegram, FakeClaude()) == 0
    assert len(telegram.sent) == 2
    assert "".join(part for _, part in telegram.sent) == long


# BTN-AC16, AC 3
def test_the_thumbs_of_a_last_part_that_timed_out_mark_the_whole_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    long = "a" * 4096 + "b"
    asked = FakeTelegram(update(1, text="One?"))
    asked.timing_out = {2}  # the last part, which carries the thumbs
    assert run(monkeypatch, asked, FakeClaude(), brain=FakeBrain(long)) == 0
    _, (_, [[(_, thumb_up), _]]) = asked.sent_buttons

    assert run(monkeypatch, FakeTelegram(press(2, thumb_up)), FakeClaude()) == 0

    [answer] = AnswerStore(Settings()).marked()
    assert (answer.answer, answer.verdict) == (long, Verdict.GOOD)


# OUT-AC7
def test_a_partly_sent_message_is_sent_whole_again(monkeypatch: pytest.MonkeyPatch) -> None:
    quick_tries(monkeypatch)
    first, second = "a" * 4096, "b"
    outbox.send(Settings(), first + second)
    telegram = FakeTelegram()
    telegram.failing_sends = {2}
    assert run(monkeypatch, telegram, FakeClaude()) == 0
    assert telegram.sent == [(OWNER, first), (OWNER, first), (OWNER, second)]


# ALR-AC17
def test_a_partly_sent_alert_is_sent_whole_again(monkeypatch: pytest.MonkeyPatch) -> None:
    first, second = "a" * 4096, "b"
    alerting(monkeypatch, first + second, again=True)
    telegram = FakeTelegram()
    telegram.failing_sends = {2}
    telegram.done = lambda: len(telegram.sent) == 3

    assert run(monkeypatch, telegram, FakeClaude()) == 0

    assert telegram.sent == [(OWNER, first), (OWNER, first), (OWNER, second)]


# FREQ-AC19 (FREQ-B19), AC 4
@pytest.mark.parametrize("outcome", ["taken", "refused", "unreadable"])
def test_sending_an_alert_puts_no_word_of_it_into_the_log(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, outcome: str
) -> None:
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "DEBUG")
    caplog.set_level(logging.DEBUG)
    alerting(monkeypatch, "Water the Quagga and feed the Narwhal")
    telegram = FakeTelegram()
    telegram.send_failures = 1 if outcome == "refused" else 0
    telegram.unreadable_sends = outcome == "unreadable"
    telegram.done = lambda: telegram.send_attempts == 1

    assert run(monkeypatch, telegram, FakeClaude()) == 0

    assert telegram.send_attempts == 1
    lines = logging.Formatter()
    logged = "\n".join(lines.format(record) for record in caplog.records)
    assert "getUpdates" in logged  # the library did write its DEBUG lines
    assert "Quagga" not in logged
    assert "Narwhal" not in logged


# A message of the bot as an update holds it, when a later message quotes or pins it.
SENT_ALERT: dict[str, Any] = {
    "message_id": 1,
    "date": 1_797_000_000,
    "chat": {"id": OWNER, "type": "private"},
    "text": "Water the Quagga and feed the Narwhal",
}


# CFG-AC8 (CFG-B8), FREQ-B19, AC 4
@pytest.mark.parametrize(
    "content",
    [
        {"text": "thanks", "reply_to_message": SENT_ALERT},
        {"pinned_message": SENT_ALERT},
        {"text": "thanks", "quote": {"text": "the Quagga and feed the Narwhal", "position": 6}},
    ],
    ids=["reply", "pin", "quote"],
)
def test_an_update_that_quotes_an_alert_puts_no_word_of_it_into_the_log(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, content: dict[str, Any]
) -> None:
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "DEBUG")
    caplog.set_level(logging.DEBUG)
    telegram = FakeTelegram(update(2, **content), update(3, text="where is the Okapi"))

    assert run(monkeypatch, telegram, FakeClaude(), brain=FakeBrain("ok", "ok")) == 0

    lines = logging.Formatter()
    logged = "\n".join(lines.format(record) for record in caplog.records)
    assert "Quagga" not in logged
    assert "Narwhal" not in logged
    # The library's lines about a message that quotes nothing are still written.
    assert any(
        "Okapi" in record.getMessage()
        for record in caplog.records
        if record.name.startswith("telegram")
    )


# CFG-AC8 (CFG-B8), FREQ-B19, AC 4
def test_listing_accounts_puts_no_word_of_a_quoted_alert_into_the_log(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "DEBUG")
    caplog.set_level(logging.DEBUG)
    telegram = FakeTelegram(update(2, text="thanks", reply_to_message=SENT_ALERT))

    assert run(monkeypatch, telegram, FakeClaude(), "--list-accounts") == 0

    lines = logging.Formatter()
    logged = "\n".join(lines.format(record) for record in caplog.records)
    assert "getUpdates" in logged
    assert "Quagga" not in logged
    assert "Narwhal" not in logged


# TGB-AC18, AC 6
def test_a_long_answer_holds_up_only_its_own_chat(monkeypatch: pytest.MonkeyPatch) -> None:
    other_answered = threading.Event()
    waited: list[bool] = []

    async def brain(request: Request) -> Reply:
        assert request.incoming is not None
        if request.incoming.text == "one":
            # Ends only once the other chat has its answer.
            waited.append(await asyncio.to_thread(other_answered.wait, 5))
        return Reply(request.incoming.text)

    def on_send(chat: int) -> None:
        if chat == 1002:
            other_answered.set()

    telegram = FakeTelegram(update(1, text="one"), update(2, text="two"), update(3, 1002, text="x"))
    telegram.on_send = on_send
    assert run(monkeypatch, telegram, FakeClaude(), brain=brain) == 0
    assert waited == [True]
    assert telegram.sent == [(1002, "x"), (OWNER, "one"), (OWNER, "two")]


# TGB-AC18, TGB-AC48, AC 6
def test_a_chats_next_question_is_asked_while_a_late_result_is_out(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    quick_tries(monkeypatch)
    brain = FakeBrain(Reply("Later.", pending=True), "Two.")
    telegram = FakeTelegram(update(1, text="One?"), update(2, text="Two?"))

    assert run(monkeypatch, telegram, FakeClaude(), brain=brain) == 0

    assert telegram.sent == [(OWNER, "Later."), (OWNER, "Two.")]


# TGB-AC23, AC 1
def test_the_brain_is_given_the_text_and_its_conversation(monkeypatch: pytest.MonkeyPatch) -> None:
    brain = FakeBrain("Yes.", "Yes.", "Yes.")
    telegram = FakeTelegram(
        update(1, text="one"), update(2, text="two"), update(3, 1002, text="three")
    )
    assert run(monkeypatch, telegram, FakeClaude(), brain=brain) == 0

    given = [
        (incoming.text, incoming.source, incoming.conversation)
        for request in brain.requests
        if (incoming := request.incoming)
    ]
    assert sorted(given) == [
        ("one", Source.TELEGRAM, "telegram-1001"),
        ("three", Source.TELEGRAM, "telegram-1002"),
        ("two", Source.TELEGRAM, "telegram-1001"),
    ]
    assert [request.wait_seconds for request in brain.requests] == [60, 60, 60]


# TGB-AC24, AC 1
def test_only_the_words_of_a_reply_reach_the_chat(monkeypatch: pytest.MonkeyPatch) -> None:
    reply = Reply("Only this.", failure=failure().failure, model_calls=(CALL,))
    telegram = FakeTelegram(update(1, text="Hello?"))
    assert run(monkeypatch, telegram, FakeClaude(), brain=FakeBrain(reply)) == 0
    assert telegram.sent == [(OWNER, "Only this.")]


# TGB-AC25, AC 1
def test_the_brain_is_given_no_earlier_message(monkeypatch: pytest.MonkeyPatch) -> None:
    brain = FakeBrain("The stop is near.", "In five minutes.")
    telegram = FakeTelegram(
        update(1, text="When is the tram at Quagga?"), update(2, text="And the next one?")
    )
    assert run(monkeypatch, telegram, FakeClaude(), brain=brain) == 0

    second = brain.requests[1].incoming
    assert second is not None
    assert (second.text, second.earlier) == ("And the next one?", ())


@pytest.mark.parametrize("sign_works", [True, False], ids=["sign shown", "sign refused"])
# TGB-AC26, AC 1
def test_the_typing_sign_is_shown_while_an_answer_is_made(
    monkeypatch: pytest.MonkeyPatch, sign_works: bool
) -> None:
    async def brain(_: Request) -> Reply:
        await asyncio.sleep(0.2)
        return Reply("Done.")

    monkeypatch.setattr(bot, "_TYPING_SECONDS", 0.01)
    photo = [{"file_id": "a", "file_unique_id": "b", "width": 1, "height": 1}]
    telegram = FakeTelegram(
        update(1, text="Hello?"), update(2, 1002, **START), update(3, 1002, photo=photo)
    )
    telegram.typing_works = sign_works

    assert run(monkeypatch, telegram, FakeClaude(), brain=brain) == 0

    assert (OWNER, "Done.") in telegram.sent
    signs = [int(data["chat_id"]) for name, data in telegram.calls if name == "sendChatAction"]
    assert set(signs) == {OWNER}
    assert len(signs) >= 3
    names = [(name, data.get("text")) for name, data in telegram.calls]
    answered = names.index(("sendMessage", "Done."))
    assert "sendChatAction" not in [name for name, _ in names[answered:]]


# How long a test's chat stays quiet before its conversation ends. The answers of a
# test follow each other within a small part of it.
SHORT_QUIET = 1.0


def short_quiet_time(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bot, "CONVERSATION_QUIET_SECONDS", SHORT_QUIET)
    monkeypatch.setattr(held, "TICK_SECONDS", 0.01)


def is_reading(request: dict[str, Any]) -> bool:
    return str(request["messages"][0]["content"]).startswith('{"exchanges"')


class ClaudeOfTheBot(FakeClaude):
    """Answers each check and each reading, in whatever order they come."""

    def __init__(self, *findings: dict[str, Any]) -> None:
        super().__init__()
        self.findings = findings

    def _handle(self, request: httpx2.Request) -> httpx2.Response:
        reading = is_reading(json.loads(request.content))
        self.replies.insert(0, reading_reply(*self.findings) if reading else verdict())
        return super()._handle(request)

    @property
    def readings(self) -> list[list[tuple[str, str, bool, bool]]]:
        """Of each reading, its exchanges: question, answer, spoken and interrupted."""
        return [
            [
                (one["question"], one["answer"], one["spoken"], one["interrupted"])
                for one in json.loads(request["messages"][0]["content"])["exchanges"]
            ]
            for request in self.requests
            if is_reading(request)
        ]


def after_the_quiet_time(telegram: FakeTelegram, sends: int) -> Callable[[], bool]:
    """Done once this many messages were sent and a conversation would have ended since."""
    since: list[float] = []

    def done() -> bool:
        if len(telegram.sent) < sends:
            return False
        since.append(time.monotonic())
        return since[-1] - since[0] > SHORT_QUIET + 0.5

    return done


@pytest.mark.usefixtures("noting")
@pytest.mark.parametrize(
    ("days", "checks", "readings"), [("30", 2, 1), ("0", 0, 0)], ids=["cases", "no cases"]
)
# TGB-AC45, AC 5
def test_the_bot_asks_claude_for_checks_and_readings_only(
    monkeypatch: pytest.MonkeyPatch, days: str, checks: int, readings: int
) -> None:
    monkeypatch.setenv("SPEAKER_CASE_DAYS", days)
    short_quiet_time(monkeypatch)
    claude = ClaudeOfTheBot()
    telegram = FakeTelegram(update(1, text="What time is it?"), update(2, text="And trams?"))
    # The stop drops what has not ended, so wait until everything was asked.
    telegram.done = (
        (lambda: len(claude.requests) >= checks + readings)
        if readings
        else after_the_quiet_time(telegram, 2)
    )

    assert run(monkeypatch, telegram, claude, brain=FakeBrain("Noon.", "Soon.")) == 0

    assert telegram.sent == [(OWNER, "Noon."), (OWNER, "Soon.")]
    assert len(claude.requests) == checks + readings
    assert len(claude.readings) == readings
    assert all("output_config" in request for request in claude.requests)


# READ-AC1, AC 1
def test_a_chats_conversation_ends_after_30_quiet_minutes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(held, "TICK_SECONDS", 0.01)
    clock = [0.0]  # the time that the readings see, moved by the test
    monkeypatch.setattr(bot, "Readings", functools.partial(held.Readings, clock=lambda: clock[0]))
    claude = ClaudeOfTheBot()
    telegram = FakeTelegram(update(1, text="One?"), update(2, text="Two?"))
    short = 30 * 60 - 1  # one second short of the quiet time

    def done() -> bool:
        # The entry of a question is written once its answer has joined.
        if clock[0] == 0 and len(journalled()) == 2:
            clock[0] = short
            # Its arrival ends what is due, so this shows whether the conversation was.
            telegram.updates.append(update(3, text="Three?"))
        elif clock[0] == short and len(journalled()) == 3:
            clock[0] = short + 30 * 60
        return len(claude.readings) == 1

    telegram.done = done
    brain = FakeBrain("Noon.", "Soon.", "Then.")

    assert run(monkeypatch, telegram, claude, brain=brain) == 0

    [read] = claude.readings
    assert [question for question, *_ in read] == ["One?", "Two?", "Three?"]


# READ-AC4, AC 2
def test_one_question_is_not_read(monkeypatch: pytest.MonkeyPatch) -> None:
    short_quiet_time(monkeypatch)
    claude = ClaudeOfTheBot()
    telegram = FakeTelegram(update(1, text="What time is it?"))
    telegram.done = after_the_quiet_time(telegram, 1)

    assert run(monkeypatch, telegram, claude, brain=FakeBrain("Noon.")) == 0

    assert claude.requests == []


# READ-AC2, READ-AC14, AC 1, AC 10
def test_answers_and_a_late_answer_are_read_and_their_findings_kept(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    short_quiet_time(monkeypatch)
    quick_tries(monkeypatch)
    ticks = itertools.count()

    def now() -> datetime:
        """A time that goes on, so that the questions have the order they were asked in."""
        return BEFORE_NINE + timedelta(seconds=next(ticks))

    monkeypatch.setattr(bot, "utc_now", now)
    claude = ClaudeOfTheBot(found(1, 2), found(2, 3, kind="thanked", verdict="good"))
    telegram = FakeTelegram(
        update(1, text="One?"), update(2, text="Two?"), update(3, text="Three?")
    )

    def leave_the_late_answer(_: int) -> None:
        """As the brain does when the run of a pending question has ended."""
        if telegram.sent[-1] != (OWNER, "Wait."):
            return
        details = details_of(
            asked_at=now(),
            way_in=WayIn.TELEGRAM,
            question="Two?",
            earlier=[],
            tool_calls=[],
            model_calls=[],
        )
        outbox.send(Settings(), "Late.", conversation=f"telegram-{OWNER}", details=details)

    telegram.on_send = leave_the_late_answer
    telegram.done = lambda: len(AnswerStore(Settings()).with_findings()) == 2
    brain = FakeBrain("Noon.", Reply("Wait.", pending=True), "Soon.")

    assert run(monkeypatch, telegram, claude, brain=brain) == 0

    assert claude.readings == [
        [
            ("One?", "Noon.", False, False),
            ("Two?", "Late.", False, False),
            ("Three?", "Soon.", False, False),
        ]
    ]
    kept = {
        answer.answer: (answer.finding.verdict, answer.finding.kind)
        for answer in AnswerStore(Settings()).with_findings()
        if answer.finding
    }
    assert kept == {"Noon.": ("bad", "corrected"), "Late.": ("good", "thanked")}
    # The chat got the answers only, and the day's run of the next morning, which tells
    # of what is kept and opens issues for it, says and opens nothing of the reading.
    assert sorted(text for _, text in telegram.sent) == ["Late.", "Noon.", "Soon.", "Wait."]
    monkeypatch.setenv("GITHUB_ISSUES_TOKEN", "github-fake-token-for-tests")  # gitleaks:allow
    github = FakeGitHub()
    monkeypatch.setattr(urllib.request, "urlopen", github)
    told: list[str] = []

    async def send(text: str) -> None:
        told.append(text)

    morning = BEFORE_NINE + timedelta(days=1, hours=3)
    watch = Watch(Settings(), Journal(Settings()), send, now=lambda: morning)
    asyncio.run(watch.check())
    assert github.requests  # the run did look at the issues
    assert github.issues == []
    logged = "\n".join(r.getMessage() for r in caplog.records if r.levelno > logging.DEBUG)
    for word in ("One?", "Two?", "Three?", "Noon.", "Late.", "Soon.", SENTENCE, str(OWNER)):
        assert word not in logged
        assert not any(word in text for text in told)


@pytest.mark.parametrize(
    ("sent", "asked_at", "read"),
    [
        ({"text": "Three?"}, 59 * 60 - 1, ["One?", "Two?", "Four?"]),
        ({"text": "Three?"}, 59 * 60, ["One?", "Two?"]),
        (START, 59 * 60 - 1, ["One?", "Two?", "Four?"]),
        (
            {"photo": [{"file_id": "a", "file_unique_id": "b", "width": 1, "height": 1}]},
            59 * 60 - 1,
            ["One?", "Two?", "Four?"],
        ),
        # What Telegram writes about something the account did, such as a pin.
        ({"new_chat_title": "Home"}, 59 * 60 - 1, ["One?", "Two?", "Four?"]),
    ],
    ids=[
        "a failed text",
        "a failed text, at the end",
        "a command",
        "a photo",
        "a service message",
    ],
)
# READ-AC1, AC 1
def test_a_message_that_adds_nothing_starts_the_quiet_time_anew(
    monkeypatch: pytest.MonkeyPatch, sent: dict[str, Any], asked_at: int, read: list[str]
) -> None:
    monkeypatch.setattr(held, "TICK_SECONDS", 0.01)
    clock = [0.0]  # the time that the readings see, moved by the test
    monkeypatch.setattr(bot, "Readings", functools.partial(held.Readings, clock=lambda: clock[0]))
    claude = ClaudeOfTheBot()
    telegram = FakeTelegram(update(1, text="One?"), update(2, text="Two?"))
    # Only a text is asked of the brain, and only a question has a journal entry.
    failed: list[Reply] = [failure()] if sent == {"text": "Three?"} else []
    entries = 2 + len(failed)

    def done() -> bool:
        if clock[0] == 0 and len(journalled()) == 2:
            clock[0] = 29 * 60
            telegram.updates.append(update(3, **sent))
        elif clock[0] == 29 * 60 and len(telegram.sent) == 3 and len(journalled()) == entries:
            clock[0] = asked_at
            # Its arrival ends what is due, so the reading shows whether this was.
            telegram.updates.append(update(4, text="Four?"))
        elif clock[0] == asked_at and len(journalled()) == entries + 1:
            clock[0] = asked_at + 30 * 60
        return len(claude.readings) == 1

    telegram.done = done
    brain = FakeBrain("Noon.", "Soon.", *failed, "Then.")

    assert run(monkeypatch, telegram, claude, brain=brain) == 0

    [exchanges] = claude.readings
    assert [question for question, *_ in exchanges] == read


# READ-AC1, READ-AC3, AC 1
def test_a_late_answer_within_the_quiet_time_of_its_text_joins(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(held, "TICK_SECONDS", 0.01)
    quick_tries(monkeypatch)
    clock = [0.0]  # the time that the readings see, moved by the test
    monkeypatch.setattr(bot, "Readings", functools.partial(held.Readings, clock=lambda: clock[0]))
    claude = ClaudeOfTheBot()
    telegram = FakeTelegram(update(1, text="One?"), update(2, text="Two?"))
    reminder = "Reminder: water the Quagga"

    def leave_the_messages(_: int) -> None:
        if telegram.sent[-1] == (OWNER, "Wait."):
            outbox.send(Settings(), reminder, conversation=f"telegram-{OWNER}")
        elif telegram.sent[-1] == (OWNER, reminder):
            clock[0] = 31 * 60  # past the quiet time of the last exchange
            details = details_of(
                asked_at=BEFORE_NINE,
                way_in=WayIn.TELEGRAM,
                question="Three?",
                earlier=[],
                tool_calls=[],
                model_calls=[],
            )
            outbox.send(Settings(), "Late.", conversation=f"telegram-{OWNER}", details=details)

    def done() -> bool:
        if clock[0] == 0 and len(journalled()) == 2:
            clock[0] = 29 * 60
            telegram.updates.append(update(3, text="Three?"))
        elif clock[0] == 31 * 60 and not list(outbox.waiting(Settings())):
            clock[0] = 62 * 60
        return len(claude.readings) == 1

    telegram.on_send = leave_the_messages
    telegram.done = done
    brain = FakeBrain("Noon.", "Soon.", Reply("Wait.", pending=True))

    assert run(monkeypatch, telegram, claude, brain=brain) == 0

    [read] = claude.readings
    assert [question for question, *_ in read] == ["One?", "Two?", "Three?"]


def session_names(brain: FakeBrain) -> dict[str, str | None]:
    """The session name with which each text reached the brain."""
    return {
        request.incoming.text: request.incoming.session_name
        for request in brain.requests
        if request.incoming
    }


@pytest.mark.parametrize("days", ["30", "0"], ids=["cases", "no cases"])
# AC 13, TRACE-AC21, TRACE-AC11, TRACE-AC12
def test_the_messages_of_a_chat_conversation_share_one_session_name(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, days: str
) -> None:
    caplog.set_level(logging.DEBUG)
    monkeypatch.setenv("SPEAKER_CASE_DAYS", days)
    quick_tries(monkeypatch)
    clock = [0.0]  # the time that the sessions see, moved by the test
    monkeypatch.setattr(
        bot, "ChatSessions", functools.partial(sessions.ChatSessions, clock=lambda: clock[0])
    )
    photo = [{"file_id": "a", "file_unique_id": "b", "width": 1, "height": 1}]

    def late_answer() -> None:
        """As the brain does when the run of a pending question has ended."""
        details = details_of(
            asked_at=BEFORE_NINE,
            way_in=WayIn.TELEGRAM,
            question="Slow",
            earlier=[],
            tool_calls=[],
            model_calls=[],
        )
        outbox.send(Settings(), "Late.", conversation=f"telegram-{OWNER}", details=details)

    # Each step: the minutes that pass, then what happens. A step begins once
    # everything before it is answered, journalled and sent.
    steps: list[tuple[int, dict[str, Any] | Callable[[], None]]] = [
        # What is no text restarts a running quiet time.
        (29, START),
        (29, {"photo": photo}),
        (29, {"new_chat_title": "Home"}),
        (29, {"text": "Three"}),
        (30, {"text": "Four"}),
        # What is no text begins no conversation: the ended one does not come back.
        (31, START),
        (1, {"text": "Five"}),
        # A late answer joins its conversation and restarts the quiet time.
        (0, {"text": "Slow"}),
        (29, late_answer),
        (29, {"text": "Six"}),
    ]
    telegram = FakeTelegram(
        update(1, text="One"), update(2, text="Two"), update(3, 1002, text="Other")
    )
    replies: list[str | Reply] = ["Yes."] * 6
    brain = FakeBrain(*replies, Reply("Wait.", pending=True), "Yes.")
    # How many sends and journal entries show that all so far is handled.
    due = [3, 3]
    number = itertools.count(4)

    def done() -> bool:
        if len(telegram.sent) != due[0] or len(journalled()) != due[1]:
            return False
        if list(outbox.waiting(Settings())):
            return False
        if not steps:
            return True
        minutes, step = steps.pop(0)
        clock[0] += minutes * 60
        due[0] += 1
        if callable(step):
            step()
        else:
            # A pending question is journalled by the brain.
            due[1] += step.get("text", "").startswith(("T", "F", "Si"))
            telegram.updates.append(update(next(number), **step))
        return False

    telegram.done = done

    assert run(monkeypatch, telegram, FakeClaude(), brain=brain) == 0

    assert steps == []
    names = session_names(brain)
    first = names["One"]
    assert first is not None
    assert re.fullmatch(r"[0-9a-f]{32}", first)
    assert [names["Two"], names["Three"]] == [first] * 2
    assert len({first, names["Other"], names["Four"], names["Five"]}) == 4
    assert [names["Slow"], names["Six"]] == [names["Five"]] * 2

    # A restarted bot begins another.
    again = FakeBrain("Yes.")
    assert run(monkeypatch, FakeTelegram(update(20, text="Again")), FakeClaude(), brain=again) == 0
    assert session_names(again)["Again"] not in {None, *names.values()}

    above_debug = "\n".join(r.getMessage() for r in caplog.records if r.levelno > logging.DEBUG)
    for name in {*names.values(), *session_names(again).values()}:
        assert str(name) not in above_debug


# MARK-AC29, MARK-AC30
def test_a_kept_answer_holds_the_trace_and_cut_of_its_reply(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reply = Reply("Noon.", trace_id="ab" * 16, earlier_cut=True)
    telegram = FakeTelegram(update(1, text="What time is it?"))

    assert run(monkeypatch, telegram, FakeClaude(), brain=FakeBrain(reply)) == 0

    [file] = (Settings().data_dir / "marked").glob("*.json")
    kept = json.loads(file.read_text(encoding="utf-8"))
    assert (kept["trace_id"], kept["earlier_cut"]) == ("ab" * 16, True)


@pytest.mark.parametrize(
    ("asked_at", "read"),
    [
        (59 * 60 - 1, ["One?", "Two?", "Four?"]),
        (59 * 60, ["One?", "Two?"]),
    ],
    ids=["one second before the end", "at the end"],
)
# READ-AC17, AC 1
def test_a_late_answer_without_details_joins_no_conversation(
    monkeypatch: pytest.MonkeyPatch, asked_at: int, read: list[str]
) -> None:
    monkeypatch.setattr(held, "TICK_SECONDS", 0.01)
    quick_tries(monkeypatch)
    clock = [0.0]  # the time that the readings see, moved by the test
    monkeypatch.setattr(bot, "Readings", functools.partial(held.Readings, clock=lambda: clock[0]))
    claude = ClaudeOfTheBot()
    telegram = FakeTelegram(update(1, text="One?"), update(2, text="Two?"))

    def leave_the_answer(_: int) -> None:
        if telegram.sent[-1] == (OWNER, "Wait."):
            outbox.send(Settings(), "Late.", conversation=f"telegram-{OWNER}")

    def done() -> bool:
        if clock[0] == 0 and len(journalled()) == 2:
            clock[0] = 29 * 60  # when the text with the late answer arrives
            telegram.updates.append(update(3, text="Three?"))
        elif (
            clock[0] == 29 * 60
            and (OWNER, "Late.") in telegram.sent
            and not list(outbox.waiting(Settings()))  # the delivery is done
        ):
            clock[0] = asked_at
            # Its arrival ends what is due, so the reading shows whether this was.
            telegram.updates.append(update(4, text="Four?"))
        elif clock[0] == asked_at and len(journalled()) == 3:  # a pending one has no entry
            clock[0] = asked_at + 30 * 60
        return len(claude.readings) == 1

    telegram.on_send = leave_the_answer
    telegram.done = done
    brain = FakeBrain("Noon.", "Soon.", Reply("Wait.", pending=True), "Then.")

    assert run(monkeypatch, telegram, claude, brain=brain) == 0

    [exchanges] = claude.readings
    assert [question for question, *_ in exchanges] == read


# READ-AC2, READ-AC3, AC 2
def test_only_answered_texts_join_the_conversation(monkeypatch: pytest.MonkeyPatch) -> None:
    short_quiet_time(monkeypatch)
    quick_tries(monkeypatch)
    for text, way_in in (
        ("Your request: boats\n\nRed boats.", WayIn.TELEGRAM),  # a background task's answer
        ("A late spoken answer.", WayIn.SPEAKER),
    ):
        details = details_of(
            asked_at=BEFORE_NINE,
            way_in=way_in,
            question="Boats?",
            earlier=[],
            tool_calls=[],
            model_calls=[],
        )
        outbox.send(Settings(), text, details=details)
    outbox.send(Settings(), "Reminder: water the Quagga")
    alerting(monkeypatch, "An alert.")
    claude = ClaudeOfTheBot()
    telegram = FakeTelegram(
        *(update(number, text=f"{number}?") for number in range(1, 6)),
    )
    telegram.answer_for = lambda chat, text: 500 if text == "Unsent." else None
    telegram.done = lambda: bool(claude.readings)
    brain = FakeBrain("First.", failure(), "Unsent.", Reply("Wait.", pending=True), "Last.")

    assert run(monkeypatch, telegram, claude, brain=brain) == 0

    assert list(outbox.waiting(Settings())) == []
    assert claude.readings == [[("1?", "First.", False, False), ("5?", "Last.", False, False)]]


# READ-AC11, AC 2
def test_a_reading_holds_up_no_answer_and_no_stop(monkeypatch: pytest.MonkeyPatch) -> None:
    short_quiet_time(monkeypatch)
    release = threading.Event()
    returned: list[bool] = []
    claude = ClaudeOfTheBot(found(1, 2))
    claude.on_call = lambda: returned.append(release.wait(10))
    telegram = FakeTelegram(update(1, text="One?"), update(2, text="Two?"))

    def done() -> bool:
        if claude.requests and telegram.send_attempts == 2:
            telegram.updates.append(update(3, text="Three?"))
        return len(telegram.sent) == 3

    telegram.done = done
    try:
        assert run(monkeypatch, telegram, claude, brain=FakeBrain("A.", "B.", "C.")) == 0
        assert returned == []  # the call of the reading has still not returned
    finally:
        release.set()
    assert telegram.sent[-1] == (OWNER, "C.")
    assert AnswerStore(Settings()).with_findings() == []


# AC 9
def test_the_bots_text_agent_is_gone() -> None:
    module = REPO_ROOT / "src/homespeaker/telegram/brain.py"
    assert not module.exists() or not module.read_text(encoding="utf-8").strip()


# TGB-AC21
def test_a_text_that_waited_for_the_bot_is_answered(monkeypatch: pytest.MonkeyPatch) -> None:
    waiting = {
        "update_id": 1,
        "message": {
            "message_id": 1,
            "date": int(time.time()) - 3600,
            "chat": {"id": OWNER, "type": "private"},
            "from": {"id": OWNER, "is_bot": False, "first_name": NAME},
            "text": "Are you there?",
        },
    }
    telegram = FakeTelegram(waiting)
    assert run(monkeypatch, telegram, FakeClaude(), brain=FakeBrain("Yes.")) == 0
    assert telegram.sent == [(OWNER, "Yes.")]
    assert all(data.get("drop_pending_updates") != "true" for _, data in telegram.calls)


@pytest.mark.parametrize("pending", [False, True], ids=["answer", "pending"])
# TGB-AC29, AC 6
def test_a_lost_reply_is_not_sent_later(monkeypatch: pytest.MonkeyPatch, pending: bool) -> None:
    brain = FakeBrain(Reply("First.", pending=pending), "Second.")
    telegram = FakeTelegram(update(1, text="One?"), update(2, text="Two?"))
    telegram.send_failures = 1
    assert run(monkeypatch, telegram, FakeClaude(), brain=brain) == 0
    assert telegram.sent == [(OWNER, "Second.")]


@pytest.mark.parametrize("restarted", [False, True], ids=["same run", "after a restart"])
@pytest.mark.parametrize("taken", [True, False], ids=["pending sent", "pending not taken"])
# TGB-AC48, AC 6
def test_the_result_of_a_pending_reply_arrives_through_the_outbox(
    monkeypatch: pytest.MonkeyPatch, restarted: bool, taken: bool
) -> None:
    quick_tries(monkeypatch)
    brain = FakeBrain(Reply("Later.", pending=True))
    telegram = FakeTelegram(update(1, text="One?"))

    def leave_result() -> None:
        """As the brain does when the run has ended."""
        incoming = brain.requests[0].incoming
        assert incoming is not None
        outbox.send(Settings(), "The result.", conversation=incoming.conversation)

    def answer_for(chat: int, text: str) -> int | None:
        if text != "Later.":
            return None
        if not restarted:
            leave_result()
        return None if taken else 500

    telegram.answer_for = answer_for
    if not restarted:
        telegram.done = lambda: (OWNER, "The result.") in telegram.sent

    assert run(monkeypatch, telegram, FakeClaude(), brain=brain) == 0
    sent = telegram.sent
    if restarted:
        leave_result()
        later = FakeTelegram()
        assert run(monkeypatch, later, FakeClaude()) == 0
        sent = sent + later.sent

    pending = [(OWNER, "Later.")] if taken else []
    assert sent == [*pending, (OWNER, "The result.")]


# TGB-AC30
def test_an_edited_message_is_not_answered(monkeypatch: pytest.MonkeyPatch) -> None:
    edited = {
        "update_id": 1,
        "edited_message": {
            "message_id": 1,
            "date": 1_797_000_000,
            "edit_date": 1_797_000_060,
            "chat": {"id": OWNER, "type": "private"},
            "from": {"id": OWNER, "is_bot": False, "first_name": NAME},
            "text": "Hello again?",
        },
    }
    claude, brain = FakeClaude(), FakeBrain()
    telegram = FakeTelegram(edited)
    assert run(monkeypatch, telegram, claude, brain=brain) == 0
    assert telegram.sent == []
    assert claude.requests == []
    assert brain.requests == []
    asked = next(data for name, data in telegram.calls if name == "getUpdates" and data)
    assert json.loads(asked["allowed_updates"]) == ["message", "callback_query"]


# TGB-B4, AC 3
def test_the_bot_only_makes_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    telegram = FakeTelegram(update(1, text="Hello?"))
    assert run(monkeypatch, telegram, FakeClaude(), brain=FakeBrain("Hi.")) == 0
    names = [name for name, _ in telegram.calls]
    assert "setWebhook" not in names
    assert "getUpdates" in names
    assert telegram.sent == [(OWNER, "Hi.")]


# TGB-AC20
def test_a_start_waits_for_telegram(monkeypatch: pytest.MonkeyPatch) -> None:
    telegram = FakeTelegram(update(1, text="Hello?"))
    telegram.network_failures = 2
    assert run(monkeypatch, telegram, FakeClaude(), brain=FakeBrain("Hi.")) == 0
    assert telegram.network_failures == 0
    assert telegram.sent == [(OWNER, "Hi.")]


# JRN-AC7, TGB-AC18, AC 9
def test_a_slow_journal_write_holds_up_no_other_chat(monkeypatch: pytest.MonkeyPatch) -> None:
    writing, release = threading.Event(), threading.Event()
    released: list[bool] = []

    def held_record(*args: object, **kwargs: object) -> None:
        writing.set()
        released.append(release.wait(10))

    async def brain(request: Request) -> Reply:
        assert request.incoming is not None
        if request.incoming.conversation == "telegram-1002":
            # Asked for only once the first chat's write is held.
            await asyncio.to_thread(writing.wait, 5)
        return Reply(request.incoming.text)

    def on_send(chat: int) -> None:
        if chat == 1002:
            release.set()

    monkeypatch.setattr(Journal, "record", held_record)
    telegram = FakeTelegram(update(1, text="one"), update(2, 1002, text="x"))
    telegram.on_send = on_send

    assert run(monkeypatch, telegram, FakeClaude(), brain=brain) == 0

    assert telegram.sent == [(OWNER, "one"), (1002, "x")]
    assert released == [True, True]


@pytest.mark.parametrize(
    ("reply", "entries"),
    [
        # Each entry: the failed stage, the cause and the number of model calls.
        (Reply("Done.", model_calls=(CALL,)), [(None, None, 1)]),
        (Reply("Later.", pending=True), []),
        (failure("Sorry, the run failed."), [("brain", "SomeError", 0)]),
    ],
    ids=["answer", "pending", "failure"],
)
# TGB-AC41, TGB-AC42, AC 3, AC 6
def test_a_reply_under_way_is_sent_and_journalled_before_the_bot_stops(
    monkeypatch: pytest.MonkeyPatch,
    reply: Reply,
    entries: list[tuple[str | None, str | None, int]],
) -> None:
    async def brain(_: Request) -> Reply:
        os.kill(os.getpid(), signal.SIGTERM)  # as `docker compose stop` does
        await asyncio.sleep(0.3)
        return reply

    telegram = FakeTelegram(update(1, text="Hello?"))

    assert run(monkeypatch, telegram, FakeClaude(), brain=brain) == 0

    assert telegram.sent == [(OWNER, reply.text)]
    assert [
        (entry.get("failed_stage"), entry.get("cause"), len(entry.get("usage", ())))
        for entry in journalled()
    ] == entries


# TGB-AC50, AC 1
def test_every_message_asks_for_no_link_preview(monkeypatch: pytest.MonkeyPatch) -> None:
    short = "See https://example.org/tram"
    long = "a" * 4096 + "b"
    first, link = "c" * 4096, "https://example.org/outbox"
    alert = "Look at https://example.org/alert"
    outbox.send(Settings(), first + link)
    alerting(monkeypatch, alert)
    photo = [{"file_id": "a", "file_unique_id": "b", "width": 1, "height": 1}]
    telegram = FakeTelegram(
        update(1, text="Tram?"),
        update(2, text="A story?"),
        update(3, **START),
        update(4, photo=photo),
        update(5, new_chat_title="Home"),
    )
    telegram.done = lambda: len(telegram.sent) == 9

    assert run(monkeypatch, telegram, FakeClaude(), brain=FakeBrain(short, long)) == 0

    assert sorted(text for _, text in telegram.sent) == sorted(
        [short, "a" * 4096, "b", bot.GREETING, bot.TEXT_ONLY, bot.TEXT_ONLY, first, link, alert]
    )
    assert (OWNER, alert) in telegram.sent
    asked = [
        json.loads(data.get("link_preview_options", "null"))
        for name, data in telegram.calls
        if name == "sendMessage"
    ]
    assert asked == [{"is_disabled": True}] * 9


# TGB-AC49, AC 2
def test_a_message_is_sent_as_it_is_written(monkeypatch: pytest.MonkeyPatch) -> None:
    answer = "Answer *now* <b> https://example.org/a?q=1&r=2"
    left = "Left *now* <b> https://example.org/o?q=1&r=2"
    alert = "Alert *now* <b> https://example.org/w?q=1&r=2"
    outbox.send(Settings(), left)
    alerting(monkeypatch, alert)
    telegram = FakeTelegram(update(1, text="Link?"))
    telegram.done = lambda: len(telegram.sent) == 3

    assert run(monkeypatch, telegram, FakeClaude(), brain=FakeBrain(answer)) == 0

    assert sorted(text for _, text in telegram.sent) == sorted([answer, left, alert])
    assert all(
        "parse_mode" not in data and "entities" not in data
        for name, data in telegram.calls
        if name == "sendMessage"
    )


# AC 3
def test_the_spec_says_why_no_link_preview_is_asked_for() -> None:
    spec = (REPO_ROOT / "docs/specs/telegram-bot.spec.md").read_text(encoding="utf-8")
    behaviours = spec.split("## Behaviours")[1].split("## Acceptance criteria")[0]

    [behaviour] = [each for each in behaviours.split("\n### ")[1:] if "no link preview" in each]

    assert behaviour.startswith("TGB-B47 ")
    assert "words of a chat" in behaviour


def logged_at_info(caplog: pytest.LogCaptureFixture) -> str:
    """Every line at INFO or higher as a handler writes it, a traceback included."""
    lines = logging.Formatter()
    return "\n".join(
        lines.format(record) for record in caplog.records if record.levelno >= logging.INFO
    )


# TGB-AC11, TGB-B12, AC 2, AC 10
def test_a_question_leaves_no_words_in_the_log(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "INFO")
    caplog.set_level(logging.INFO)
    brain = FakeBrain("Zanzibar.", failure("Sorry, no Narwhal."))
    telegram = FakeTelegram(update(1, text="Quagga?"), update(2, text="Quagga again?"))

    assert run(monkeypatch, telegram, FakeClaude(), brain=brain) == 0

    assert telegram.sent == [(OWNER, "Zanzibar."), (OWNER, "Sorry, no Narwhal.")]
    logged = logged_at_info(caplog)
    assert logged  # the libraries did write lines
    for private in ("Quagga", "Zanzibar", "Narwhal", str(OWNER), TOKEN):
        assert private not in logged


# TGB-AC31
def test_dropped_and_unsent_messages_are_not_logged(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("SPEAKER_LOG_LEVEL", "INFO")
    caplog.set_level(logging.INFO)
    quick_tries(monkeypatch)
    outbox.send(Settings(), "Narwhal", conversation=f"telegram-{STRANGER}")
    outbox.send(Settings(), "Okapi")
    telegram = FakeTelegram(update(1, STRANGER, text="Quagga?"))
    telegram.send_failures = 2

    assert run(monkeypatch, telegram, FakeClaude()) == 0

    assert telegram.send_failures == 0
    assert telegram.sent == [(OWNER, "Okapi")]
    logged = logged_at_info(caplog)
    assert logged
    for private in ("Quagga", "Narwhal", "Okapi", str(OWNER), str(STRANGER)):
        assert private not in logged


# BTN-AC19, AC 2
def test_a_change_of_buttons_waits_for_the_time_that_telegram_names(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    telegram = FakeTelegram(press(1, "mark:good:20260101-000000-deadbeef"))  # not kept
    telegram.edit_errors = [429]
    telegram.retry_after = 7

    def changes() -> int:
        return sum(name == "editMessageReplyMarkup" for name, _ in telegram.calls)

    # Each wait that began: its seconds, and the changes asked for before it.
    waits: list[tuple[float, int]] = []

    async def sleep(seconds: float) -> None:
        waits.append((seconds, changes()))

    monkeypatch.setattr(buttons, "_sleep", sleep)
    telegram.done = lambda: changes() == 2

    assert run(monkeypatch, telegram, FakeClaude()) == 0

    assert waits == [(7.0, 1)]
    assert changes() == 2
    assert telegram.shown[9] == []
