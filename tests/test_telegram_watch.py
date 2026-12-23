"""The alerts of owner-alerts.spec.md, with a clock that the test moves."""

from __future__ import annotations

import asyncio
import contextlib
import urllib.request
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path

import pytest

from homespeaker.costs import entries_cost
from homespeaker.gateway import control
from homespeaker.journal import Journal
from homespeaker.records import ModelCall
from homespeaker.settings import Settings
from homespeaker.telegram import watch
from homespeaker.telegram.watch import Watch, speaker_connected
from homespeaker.unanswered import WayIn
from homespeaker.unanswered.cases import Ability, Cause
from homespeaker.unanswered.store import CaseStore
from tests.test_gateway_command import gateway_env
from tests.test_unanswered_issues import FakeGitHub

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
            self.send,
            now=lambda: self.now,
            connected=self._is_connected,
        )

    async def _is_connected(self) -> bool:
        return self.connected

    async def send(self, text: str) -> None:
        if not self.telegram_works:
            raise ConnectionError
        self.sent.append(text)

    def pass_time(self, minutes: int) -> None:
        for _ in range(minutes):
            asyncio.run(self.watch.check())
            self.now += timedelta(minutes=1)

    def spend(self, dollars: float) -> None:
        # Sonnet's price for a million tokens that are read is 2 dollars, for any prompt.
        tokens = round(dollars * 500_000)
        self.journal.record("speaker", [ModelCall("claude-sonnet-5-6", tokens, 0, 0, 1)])


@pytest.fixture
def home(clean_env: Path, monkeypatch: pytest.MonkeyPatch) -> Home:
    monkeypatch.setenv("SPEAKER_HOST", "speaker.invalid")
    monkeypatch.setenv("SPEAKER_SPEND_ALERTS", "5, 10")
    return Home()


# TGB-AC7, AC 6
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


# TGB-AC8, AC 7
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

    # A bot that starts after 9:00 and has not told yesterday's failures does so at once.
    home.journal.record("speaker", failed_stage="agent", cause="TimeoutError")
    home.now += timedelta(days=1)
    home.start()
    home.pass_time(1)
    assert home.sent[1:] == [
        "Yesterday 1 of 1 questions failed:\n• speaker, agent: TimeoutError (1x)"
    ]
    home.pass_time(5)
    assert len(home.sent) == 2


# TGB-AC8, ALR-AC7, AC 12, AC 4
def test_the_entries_of_checks_count_towards_the_cost_and_not_the_summary(home: Home) -> None:
    check = ModelCall("claude-sonnet-5-6", 50_000, 0, 0, 1)  # 0.10 dollars
    home.now -= timedelta(days=1)
    for _ in range(3):
        home.journal.record("speaker", failed_stage="agent", cause="TimeoutError")
    for _ in range(17):
        home.journal.record("speaker")
        home.journal.record("speaker", [check], check=True)
    home.now += timedelta(days=1, hours=2)  # 9:00

    home.pass_time(1)
    assert home.sent == ["Yesterday 3 of 20 questions failed:\n• speaker, agent: TimeoutError (3x)"]

    # The next day's journal holds checks alone, and they cost past the first amount.
    for _ in range(40):
        home.journal.record("speaker", [check], check=True)
    home.now += timedelta(days=1)
    home.pass_time(1)
    assert home.sent[1:] == ["Claude has cost about $5.70 this month. That is past your $5 mark."]


# TGB-AC9, AC 8, AC 4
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
    home.start()
    home.pass_time(2)
    assert len(home.sent) == 2  # the $5 passed at the same time stays untold

    home.now += timedelta(days=31)  # February
    home.spend(5)
    home.pass_time(1)
    assert home.sent[2:] == ["Claude has cost about $5.00 this month. That is past your $5 mark."]


# TGB-AC10
def test_an_alert_that_was_not_sent_is_sent_later_and_once(home: Home) -> None:
    home.spend(6)
    home.telegram_works = False
    home.connected = False
    home.pass_time(10)
    home.connected = True  # the outage ends before anything could be told
    home.pass_time(2)
    home.telegram_works = True
    home.pass_time(1)  # the very next check
    assert home.sent == ["Claude has cost about $6.00 this month. That is past your $5 mark."]
    home.pass_time(5)
    assert len(home.sent) == 1


# TGB-AC10, TGB-B11
def test_a_slow_failing_send_is_tried_again_in_time(
    home: Home, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(watch, "CHECK_SECONDS", 0.4)
    monkeypatch.delenv("SPEAKER_HOST")  # only the spending alert is sent
    home.spend(6)
    attempts: list[float] = []

    async def send(_: str) -> None:
        attempts.append(asyncio.get_running_loop().time())
        await asyncio.sleep(0.3)
        raise ConnectionError

    async def run() -> None:
        alerts = Watch(Settings(), home.journal, send, now=lambda: home.now)
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(alerts.run(), 1.5)

    asyncio.run(run())

    assert len(attempts) >= 3
    assert all(later - earlier < 0.55 for earlier, later in pairwise(attempts))


# TGB-AC7
@pytest.mark.usefixtures("gateway_env")
def test_without_a_running_gateway_the_speaker_counts_as_down(home: Home) -> None:
    home.watch = Watch(Settings(), home.journal, home.send, now=lambda: home.now)
    home.pass_time(3)
    assert home.sent == []
    home.pass_time(1)
    assert home.sent == ["The speaker is down: it has not been connected for 3 minutes."]


# ALR-AC6
def test_a_restart_starts_the_three_minutes_over(home: Home) -> None:
    home.connected = False
    home.pass_time(2)
    home.start()
    home.pass_time(3)
    assert home.sent == []
    home.pass_time(1)
    assert home.sent == ["The speaker is down: it has not been connected for 3 minutes."]


def record_yesterdays_failure(home: Home) -> None:
    home.now -= timedelta(days=1)
    home.journal.record("speaker", failed_stage="agent", cause="TimeoutError")
    home.now += timedelta(days=1)


# ALR-AC5
def test_a_summary_that_is_not_sent_holds_up_no_other_alert(home: Home) -> None:
    record_yesterdays_failure(home)
    home.now += timedelta(hours=2)  # 9:00
    home.spend(6)
    summary_works = False

    async def send(text: str) -> None:
        if text.startswith("Yesterday") and not summary_works:
            raise ConnectionError
        await home.send(text)

    alerts = Watch(Settings(), home.journal, send, now=lambda: home.now)
    asyncio.run(alerts.check())
    assert home.sent == ["Claude has cost about $6.00 this month. That is past your $5 mark."]
    summary_works = True
    asyncio.run(alerts.check())
    assert [text.split()[0] for text in home.sent] == ["Claude", "Yesterday"]


# ALR-AC5
def test_a_journal_that_cannot_be_read_holds_up_no_outage_alert(
    home: Home, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unreadable(*_: object) -> None:
        raise OSError

    monkeypatch.setattr(home.journal, "read", unreadable)
    home.now += timedelta(hours=2)  # 9:00: the summary and the cost need the journal
    home.connected = False
    home.pass_time(4)
    assert home.sent == ["The speaker is down: it has not been connected for 3 minutes."]


# ALR-AC4
def test_a_restart_tells_nothing_twice(home: Home) -> None:
    record_yesterdays_failure(home)
    home.now += timedelta(hours=2)  # 9:00
    home.spend(6)
    home.connected = False
    home.pass_time(5)
    assert len(home.sent) == 3
    home.start()
    home.pass_time(10)
    assert len(home.sent) == 3


# ALR-AC1
def test_the_month_of_the_cost_is_the_homes(home: Home) -> None:
    home.now = datetime(2027, 1, 15, 12, 0, tzinfo=UTC)
    home.spend(6)
    home.pass_time(1)
    home.now = datetime(2027, 1, 31, 23, 30, tzinfo=UTC)  # 0:30 on 1 February in Warsaw
    home.spend(7)
    home.pass_time(1)
    assert home.sent == [
        "Claude has cost about $6.00 this month. That is past your $5 mark.",
        "Claude has cost about $7.00 this month. That is past your $5 mark.",
    ]


# ALR-AC2, AC 4
def test_a_model_without_a_price_costs_nothing(home: Home) -> None:
    priced = ModelCall("claude-sonnet-5-6", 50_000, 0, 0, 1)  # 0.10 dollars
    unpriced = ModelCall("claude-test-model", 1_000_000, 1_000_000, 0, 1)
    home.journal.record("speaker", [priced, unpriced])
    home.journal.record("speaker", [unpriced])
    today = home.now.date()

    assert entries_cost(home.journal.read(today, today)) == pytest.approx(0.10)


# ALR-AC12, AC 4
def test_the_alert_counts_cached_tokens_long_prompts_and_searches(home: Home) -> None:
    # 150,000 input tokens, the cached ones included (90,000 read, 20,000 written for
    # five minutes and 10,000 for an hour), 10,000 output tokens and 1,000 searches:
    # 0.067 dollars for the tokens at the long prompt's prices and 10 for the searches.
    long = ModelCall("claude-haiku-5-5", 150_000, 10_000, 0, 1, 90_000, 20_000, 10_000, 1_000)
    home.journal.record("speaker", [long])

    home.pass_time(1)

    assert home.sent == ["Claude has cost about $10.07 this month. That is past your $10 mark."]


def keep(
    home: Home, ability: Ability | None = None, cause: Cause | None = None, **fields: str
) -> None:
    """Keep a case now: of a missing ability or, without one, of a failed stage.

    A `cause` that is given is the case's instead of the one that follows from that.
    """
    if cause is None:
        cause = Cause.FAILED if ability is None else Cause.LACKED
    CaseStore(Settings(), now=lambda: home.now).add(
        way_in=WayIn.SPEAKER,
        cause=cause,
        ability=ability,
        **fields,
    )


def cases_told(count: int, *lines: str) -> str:
    first = f"Questions without a useful answer since the last message: {count}"
    return "\n".join([first, *lines])


# ALR-AC8, ALR-AC14, AC 11
def test_the_new_cases_are_told_once_a_day_from_nine(home: Home) -> None:
    keep(home, Ability.WEATHER)
    keep(home, Ability.WEATHER)
    keep(home, stage="agent", kind="TimeoutError", question="Quagga?", answer="Quagga.")

    home.pass_time(120)  # until 9:00
    assert home.sent == []
    home.pass_time(1)
    assert home.sent == [cases_told(3, "• weather: 2", "• agent, TimeoutError: 1")]

    home.pass_time(60)
    keep(home, Ability.MUSIC)
    home.pass_time(60)
    assert len(home.sent) == 1
    home.now += timedelta(days=1)
    home.pass_time(1)
    assert home.sent[1:] == [cases_told(1, "• music: 1")]
    home.now += timedelta(days=1)  # no new case
    home.pass_time(1)
    assert len(home.sent) == 2


# ALR-AC8, AC 3
def test_misunderstood_and_contradicted_cases_are_counted_apart_from_missing_abilities(
    home: Home,
) -> None:
    keep(home, Ability.WEATHER)
    keep(home, Ability.WEATHER)
    keep(home, stage="agent", kind="TimeoutError")
    keep(home, Ability.WEATHER, Cause.CONTRADICTED)
    keep(home, Ability.WEATHER, Cause.MISUNDERSTOOD)
    home.now += timedelta(hours=2)  # 9:00

    home.pass_time(1)

    assert home.sent == [
        cases_told(
            5,
            "• weather: 2",
            "• agent, TimeoutError: 1",
            "Misunderstood questions: 1",
            "Answers contradicted by a tool: 1",
        )
    ]

    keep(home, Ability.WEATHER, Cause.MISUNDERSTOOD)
    keep(home, Ability.WEATHER, Cause.CONTRADICTED)
    home.now += timedelta(days=1)
    home.pass_time(1)

    assert home.sent[1:] == [
        cases_told(2, "Misunderstood questions: 1", "Answers contradicted by a tool: 1")
    ]


# ALR-AC14
def test_a_case_kept_after_a_nine_with_nothing_to_tell_waits_for_the_next_day(
    home: Home,
) -> None:
    home.now += timedelta(hours=2)  # 9:00
    home.pass_time(1)  # no case yet

    keep(home, Ability.WEATHER)
    home.pass_time(60)
    home.start()
    home.pass_time(60)
    assert home.sent == []

    home.now += timedelta(days=1)
    home.pass_time(1)
    assert home.sent == [cases_told(1, "• weather: 1")]


# ALR-AC9, AC 11
def test_the_message_links_the_issues_and_a_link_alone_sends_none(
    home: Home, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GITHUB_ISSUES_TOKEN", "github-fake-token-for-tests")  # gitleaks:allow
    github = FakeGitHub()
    github.fail = lambda method, path: 0
    monkeypatch.setattr(urllib.request, "urlopen", github)
    home.start()
    home.now += timedelta(hours=2)  # 9:00
    keep(home, Ability.WEATHER)
    home.pass_time(1)
    assert home.sent == [cases_told(1, "• weather: 1")]

    github.fail = lambda method, path: None
    home.now += timedelta(days=1)  # the issue opens, with no new case
    home.pass_time(1)
    assert len(home.sent) == 1
    [weather] = [issue["html_url"] for issue in github.issues]

    home.start()
    keep(home, Ability.MUSIC)
    home.now += timedelta(days=1)
    home.pass_time(1)
    music = github.issues[1]["html_url"]
    assert home.sent[1:] == [cases_told(1, "• music: 1", "Issues:", weather, music)]

    keep(home, Ability.MUSIC)
    home.now += timedelta(days=1)  # its issue is open: no link is told a second time
    home.pass_time(1)
    assert home.sent[2:] == [cases_told(1, "• music: 1")]


# ALR-AC10, AC 11
def test_the_message_explains_what_is_missing_for_other(home: Home) -> None:
    keep(home, Ability.OTHER, explanation="A recipe was asked for.")
    keep(home, Ability.OTHER, explanation="A joke was asked for.")
    home.now += timedelta(hours=2)  # 9:00

    home.pass_time(1)

    [message] = home.sent
    head, explanations = message.split("\nMissing, as other:\n")
    assert head == cases_told(2, "• other: 2")
    assert sorted(explanations.splitlines()) == [
        "• A joke was asked for.",
        "• A recipe was asked for.",
    ]


# ALR-AC10, AC 3
def test_no_misunderstood_or_contradicted_case_is_explained_as_other(home: Home) -> None:
    def keep_both() -> None:
        keep(home, Ability.OTHER, Cause.MISUNDERSTOOD, explanation="Another word was heard.")
        keep(home, Ability.OTHER, Cause.CONTRADICTED, explanation="The tool said otherwise.")

    counted = ("Misunderstood questions: 1", "Answers contradicted by a tool: 1")
    keep_both()
    home.now += timedelta(hours=2)  # 9:00

    home.pass_time(1)

    assert home.sent == [cases_told(2, *counted)]

    keep_both()
    keep(home, Ability.OTHER, explanation="A recipe was asked for.")
    home.now += timedelta(days=1)
    home.pass_time(1)

    assert home.sent[1:] == [
        cases_told(3, "• other: 1", *counted, "Missing, as other:", "• A recipe was asked for.")
    ]


# ALR-AC4, ALR-AC5, AC 11
def test_an_unsent_message_about_cases_is_tried_again_and_told_once(home: Home) -> None:
    keep(home, Ability.WEATHER)
    home.now += timedelta(hours=2)  # 9:00
    home.spend(6)
    cases_work = False

    async def send(text: str) -> None:
        if text.startswith("Questions") and not cases_work:
            raise ConnectionError
        await home.send(text)

    alerts = Watch(Settings(), home.journal, send, now=lambda: home.now)
    asyncio.run(alerts.check())
    assert [text.split()[0] for text in home.sent] == ["Claude"]
    cases_work = True
    asyncio.run(alerts.check())
    assert home.sent[1:] == [cases_told(1, "• weather: 1")]

    home.start()
    home.pass_time(1)
    home.now += timedelta(days=1)
    home.pass_time(1)
    assert len(home.sent) == 2


# ALR-AC8, AC 11
def test_with_no_kept_days_no_case_is_told(home: Home, monkeypatch: pytest.MonkeyPatch) -> None:
    keep(home, Ability.WEATHER)
    monkeypatch.setenv("SPEAKER_CASE_DAYS", "0")
    home.start()
    home.now += timedelta(hours=2)  # 9:00

    home.pass_time(1)

    assert home.sent == []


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
