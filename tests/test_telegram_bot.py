"""The chat of telegram-bot.spec.md.

Telegram is replaced below python-telegram-bot's network layer, so the library's
own fetching, filters and message objects are part of what is tested.
"""

from __future__ import annotations

import asyncio
import json
import os
import signal
from pathlib import Path
from typing import Any

import pytest
from telegram.ext import ApplicationBuilder
from telegram.request import BaseRequest, RequestData

from homespeaker import agent, cli, outbox
from homespeaker.journal import FOLDER
from homespeaker.settings import Settings
from homespeaker.telegram import bot
from homespeaker.telegram.brain import APOLOGY, Brain, Incoming, Reply
from tests.test_agent import API_KEY, FakeClaude, words
from tests.test_tracing import refused

TOKEN = "123456:fake-token-for-tests"  # gitleaks:allow (fake value for tests)
OWNER, STRANGER = 1001, 2002
NAME = "Testname"
SETTINGS = ["TELEGRAM_BOT_TOKEN", "TELEGRAM_ACCOUNTS", "ANTHROPIC_API_KEY"]
START: dict[str, Any] = {
    "text": "/start",
    "entities": [{"type": "bot_command", "offset": 0, "length": 6}],
}


def update(number: int, account: int = OWNER, chat: str = "private", **content: object) -> object:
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


class FakeTelegram(BaseRequest):
    """Hands out the updates once, keeps what is sent, then stops the bot with SIGTERM."""

    def __init__(self, *updates: object, token_works: bool = True) -> None:
        self.updates = list(updates)
        self.token_works = token_works
        self.send_failures = 0
        self.idle = 0  # requests for updates when there was none left
        self.calls: list[tuple[str, dict[str, Any]]] = []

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
        self.calls.append((name, dict(data)))
        if not self.token_works:
            return 401, b'{"ok": false, "error_code": 401, "description": "Unauthorized"}'
        result: object = True
        if name == "getMe":
            result = {"id": 1, "is_bot": True, "first_name": "Bot", "username": "test_bot"}
        elif name == "getUpdates":
            result, self.updates = self.updates, []
            if not result:
                await asyncio.sleep(0.05)
                # Every message is handled before the library stops.
                self.idle += 1
                if self.idle == 5:
                    os.kill(os.getpid(), signal.SIGTERM)
        elif name == "sendMessage":
            if self.send_failures:
                self.send_failures -= 1
                self.calls.pop()
                return 500, b'{"ok": false, "error_code": 500, "description": "no"}'
            result = {"message_id": 9, "date": 0, "chat": {"id": 1, "type": "private"}, "text": "x"}
        return 200, json.dumps({"ok": True, "result": result}).encode()


@pytest.fixture(autouse=True)
def environment(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", TOKEN)
    monkeypatch.setenv("TELEGRAM_ACCOUNTS", f"{OWNER}, 1002")
    monkeypatch.setenv("ANTHROPIC_API_KEY", API_KEY)


def run(
    monkeypatch: pytest.MonkeyPatch, telegram: FakeTelegram, claude: FakeClaude, *arguments: str
) -> int:
    """`homespeaker telegram` with a fake Telegram and a fake Claude."""

    def builder(settings: Settings) -> ApplicationBuilder[Any, Any, Any, Any, Any, Any]:
        return ApplicationBuilder().token(TOKEN).request(telegram).get_updates_request(telegram)

    monkeypatch.setattr(bot, "_builder", builder)
    monkeypatch.setattr(agent, "make_client", lambda settings: claude.client)
    return cli.main(["telegram", *arguments])


# TGB-AC1
@pytest.mark.parametrize(
    "missing", ["TELEGRAM_BOT_TOKEN", "TELEGRAM_ACCOUNTS", "ANTHROPIC_API_KEY"]
)
def test_a_missing_setting_is_named(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], missing: str
) -> None:
    monkeypatch.delenv(missing)
    telegram = FakeTelegram()
    assert run(monkeypatch, telegram, FakeClaude()) == cli.EXIT_BAD_SETTINGS
    assert capsys.readouterr().err == f"Missing setting: {missing}\n"
    assert telegram.calls == []


# ALR-AC3
@pytest.mark.parametrize(
    ("model", "warnings"), [("claude-test-model", 1), (None, 0)], ids=["unpriced", "default"]
)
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
        record
        for record in caplog.records
        if record.levelname == "WARNING" and Settings().llm_model in record.getMessage()
    ]
    assert len(named) == warnings


# TGB-AC2
def test_an_approved_account_gets_the_whole_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    long = "tram " * 1000 + "end"
    claude = FakeClaude(words("It is noon."), words(long))
    telegram = FakeTelegram(update(1, text="What time is it?"), update(2, text="And trams?"))

    assert run(monkeypatch, telegram, claude) == 0

    assert [request["messages"][0]["content"] for request in claude.requests] == [
        "What time is it?",
        "And trams?",
    ]
    assert telegram.sent[0] == (OWNER, "It is noon.")
    assert {chat for chat, _ in telegram.sent[1:]} == {OWNER}
    assert "".join(part for _, part in telegram.sent[1:]) == long
    asked = next(data for name, data in telegram.calls if name == "getUpdates" and data)
    assert json.loads(asked["allowed_updates"]) == ["message"]


# TGB-AC3
def test_strangers_and_groups_get_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    claude = FakeClaude()
    telegram = FakeTelegram(
        update(1, STRANGER, text="Hello?"),
        update(2, STRANGER, **START),
        update(3, OWNER, chat="group", text="Hello?"),
        update(4, STRANGER, photo=[]),
    )
    assert run(monkeypatch, telegram, claude) == 0
    assert claude.requests == []
    assert {name for name, _ in telegram.calls} <= {"getMe", "getUpdates", "deleteWebhook"}


# TGB-AC6
def test_a_command_and_a_photo_get_their_sentence(monkeypatch: pytest.MonkeyPatch) -> None:
    claude = FakeClaude()
    photo = [{"file_id": "a", "file_unique_id": "b", "width": 1, "height": 1}]
    telegram = FakeTelegram(update(1, **START), update(2, photo=photo, caption="What is this?"))
    assert run(monkeypatch, telegram, claude) == 0
    assert telegram.sent == [(OWNER, bot.GREETING), (OWNER, bot.TEXT_ONLY)]
    assert claude.requests == []


# TGB-AC5, TGB-AC11, JRN-AC1
def test_a_failure_is_apologised_for_and_no_words_are_kept(
    clean_env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    claude = FakeClaude(refused("cannot read Quagga"), words("Zanzibar."))
    telegram = FakeTelegram(update(1, text="Quagga?"), update(2, text="Quagga again?"))

    assert run(monkeypatch, telegram, claude) == 0

    assert telegram.sent == [(OWNER, APOLOGY), (OWNER, "Zanzibar.")]
    (file,) = (Settings().data_dir / FOLDER).iterdir()
    failed, answered = (json.loads(line) for line in file.read_text().splitlines())
    assert (failed["source"], failed["failed_stage"]) == ("Telegram", "agent")
    assert failed["cause"] == "the Claude API answered 500"
    assert len(answered["usage"]) == 1
    kept = file.read_text() + "".join(capsys.readouterr())
    for private in ("Quagga", "Zanzibar", str(OWNER), NAME, TOKEN):
        assert private not in kept


# JRN-AC3
@pytest.mark.parametrize("send_failures", [0, 100], ids=["sent", "not sent"])
def test_each_question_of_the_bot_adds_one_entry(
    monkeypatch: pytest.MonkeyPatch, send_failures: int
) -> None:
    claude = FakeClaude(refused("no"), words("Zanzibar."))
    photo = [{"file_id": "a", "file_unique_id": "b", "width": 1, "height": 1}]
    telegram = FakeTelegram(
        update(1, text="One?"),
        update(2, text="Two?"),
        update(3, **START),
        update(4, photo=photo),
        update(5, STRANGER, text="Hello?"),
    )
    telegram.send_failures = send_failures

    assert run(monkeypatch, telegram, claude) == 0

    (file,) = (Settings().data_dir / FOLDER).iterdir()
    failed, answered = (json.loads(line) for line in file.read_text().splitlines())
    assert (failed["source"], answered["source"]) == ("Telegram", "Telegram")
    assert (failed["failed_stage"], failed["cause"]) == ("agent", "the Claude API answered 500")
    assert "failed_stage" not in answered
    assert len(answered["usage"]) == 1


def test_a_rejected_token_ends_the_program_without_showing_it(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    telegram = FakeTelegram(token_works=False)
    assert run(monkeypatch, telegram, FakeClaude()) == 1
    shown = "".join(capsys.readouterr())
    assert bot.REJECTED in shown
    assert TOKEN not in shown


# TGB-AC14
def test_the_accounts_that_wrote_are_listed(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("TELEGRAM_ACCOUNTS")
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    telegram = FakeTelegram(update(1, text="Hi"), update(2, text="Hi"))
    assert run(monkeypatch, telegram, FakeClaude(), "--list-accounts") == 0
    assert capsys.readouterr().out == f"{OWNER}  {NAME}\n"
    assert telegram.sent == []


# TGB-AC16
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


# TGB-AC17
def test_a_message_that_was_not_sent_is_sent_later(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bot, "_RETRY_SECONDS", 0.01)
    outbox.send(Settings(), "Hello.")
    telegram = FakeTelegram()
    telegram.send_failures = 2
    assert run(monkeypatch, telegram, FakeClaude()) == 0
    assert telegram.sent == [(OWNER, "Hello.")]


# TGB-AC18
def test_a_long_answer_holds_up_only_its_own_chat(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[Incoming] = []

    def slow_for_the_first(_: Settings) -> Brain:
        async def answer(message: Incoming) -> Reply:
            seen.append(message)
            await asyncio.sleep(0.1 if message.text == "one" else 0)
            return Reply(message.text)

        return answer

    monkeypatch.setattr(bot, "voice_agent", slow_for_the_first)
    telegram = FakeTelegram(update(1, text="one"), update(2, text="two"), update(3, 1002, text="x"))
    assert run(monkeypatch, telegram, FakeClaude()) == 0
    assert telegram.sent == [(1002, "x"), (OWNER, "one"), (OWNER, "two")]
    conversations = {message.text: message.conversation for message in seen}
    assert conversations["one"] == conversations["two"] != conversations["x"]
