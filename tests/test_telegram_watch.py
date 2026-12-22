"""The alerts of telegram-bot.spec.md, with a clock that the test moves."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from homespeaker.gateway import control
from homespeaker.journal import Journal
from homespeaker.records import ModelCall
from homespeaker.settings import Settings
from homespeaker.telegram.watch import Watch, speaker_connected
from tests.test_gateway_command import gateway_env

__all__ = ["gateway_env"]  # fixture


class Home:
    """A bot's watch with a speaker that can be away and a Telegram that can fail."""

    def __init__(self) -> None:
        self.now = datetime(2026, 12, 22, 6, 0, tzinfo=UTC)  # 7:00 in Warsaw
        self.connected = True
        self.telegram_works = True
        self.sent: list[str] = []
        self.start()

    def start(self) -> None:
        """Start the bot, or start it again."""
        self.journal = Journal(Settings(), now=lambda: self.now)
        self.watch = Watch(
            Settings(),
            self.journal,
            self._send,
            now=lambda: self.now,
            connected=self._is_connected,
        )

    async def _is_connected(self) -> bool:
        return self.connected

    async def _send(self, text: str) -> None:
        if not self.telegram_works:
            raise ConnectionError
        self.sent.append(text)

    def pass_time(self, minutes: int) -> None:
        for _ in range(minutes):
            asyncio.run(self.watch.check())
            self.now += timedelta(minutes=1)

    def spend(self, dollars: float) -> None:
        # Haiku's price for a million tokens that are read is 0.10 dollars.
        tokens = round(dollars * 10_000_000)
        self.journal.record("speaker", [ModelCall("claude-haiku-5-5", tokens, 0, 0, 1)])


@pytest.fixture
def home(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Home:
    monkeypatch.setenv("SPEAKER_HOST", "speaker.invalid")
    monkeypatch.setenv("SPEAKER_SPEND_ALERTS", "5, 10")
    return Home()


# TGB-AC7
def test_an_outage_is_told_once_and_so_is_its_end(home: Home) -> None:
    home.connected = False
    home.pass_time(3)
    assert home.sent == []
    home.pass_time(10)
    assert home.sent == ["The speaker is down: it has not been connected for 3 minutes."]
    home.start()
    home.pass_time(10)
    assert len(home.sent) == 1
    home.connected = True
    home.pass_time(5)
    assert home.sent[1:] == ["The speaker is back."]


# TGB-AC7
def test_a_short_outage_is_not_told(home: Home) -> None:
    for _ in range(3):
        home.connected = False
        home.pass_time(2)
        home.connected = True
        home.pass_time(1)
    assert home.sent == []


def test_without_a_speaker_nothing_is_watched(home: Home, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SPEAKER_HOST")
    home.start()
    home.connected = False
    home.pass_time(10)
    assert home.sent == []


# TGB-AC8
def test_yesterdays_errors_are_told_once_after_nine(home: Home) -> None:
    home.now -= timedelta(days=1)
    for _ in range(3):
        home.journal.record("speaker", failed_stage="agent", cause="TimeoutError")
    home.journal.record("Telegram", failed_stage="agent", cause="TypeError")
    home.journal.record("speaker")
    home.now += timedelta(days=1)

    home.pass_time(120)  # until 9:00
    assert home.sent == []
    home.pass_time(1)
    assert home.sent == [
        "Yesterday 4 of 5 questions failed:\n"
        "• speaker, agent: TimeoutError (3x)\n"
        "• Telegram, agent: TypeError (1x)"
    ]
    home.start()
    home.pass_time(60)
    assert len(home.sent) == 1
    home.now += timedelta(days=1)  # a day without errors
    home.pass_time(1)
    assert len(home.sent) == 1


# TGB-AC9
def test_each_amount_is_told_once_a_month_and_only_the_highest_passed(home: Home) -> None:
    home.spend(4)
    home.pass_time(1)
    assert home.sent == []
    home.spend(1.5)
    home.pass_time(2)
    home.start()
    home.spend(0.5)
    home.pass_time(2)
    assert home.sent == ["Claude has cost about $5.50 this month. That is past your $5 mark."]

    home.now += timedelta(days=20)  # January
    home.spend(11)
    home.pass_time(2)
    assert home.sent[1:] == ["Claude has cost about $11.00 this month. That is past your $10 mark."]


# TGB-AC10
def test_an_alert_that_was_not_sent_is_sent_later_and_once(home: Home) -> None:
    home.spend(6)
    home.telegram_works = False
    home.pass_time(10)
    home.telegram_works = True
    home.pass_time(5)
    assert len(home.sent) == 1


@pytest.mark.usefixtures("gateway_env")
@pytest.mark.parametrize(("answer", "expected"), [("connected", True), ("not connected", False)])
def test_the_gateway_is_asked_about_the_speaker(answer: str, expected: bool) -> None:
    async def reply(message: dict[str, object]) -> str:
        assert message == {"command": "status"}
        return answer

    async def run() -> tuple[bool, bool]:
        without_gateway = await speaker_connected()
        server = await control.serve(reply)
        try:
            return without_gateway, await speaker_connected()
        finally:
            await server.close()

    assert asyncio.run(run()) == (False, expected)
