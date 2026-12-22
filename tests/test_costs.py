"""The cost of model calls, as telegram-bot.spec.md states it (TGB-B20, B22, B23)."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import pytest

from homespeaker.agent_evaluation import PRICES
from homespeaker.costs import calls_cost, entries_cost
from homespeaker.evaluation.report import Price
from homespeaker.journal import Entry, Journal, Usage
from homespeaker.records import ModelCall
from homespeaker.settings import Settings
from homespeaker.telegram.watch import Watch

TEST_PRICES = {"priced": Price(2.00, 10.00, 0.10, 2.50, 4.00)}
MILLION = 1_000_000


def call(
    model: str = "priced",
    input_tokens: int = 0,
    output_tokens: int = 0,
    *,
    read: int = 0,
    write_5m: int = 0,
    write_1h: int = 0,
    searches: int = 0,
) -> ModelCall:
    return ModelCall(model, input_tokens, output_tokens, 0, 1, read, write_5m, write_1h, searches)


def entry(*calls: ModelCall) -> Entry:
    usage = tuple(
        Usage(
            model=made.model,
            input_tokens=made.input_tokens,
            output_tokens=made.output_tokens,
            cache_read_tokens=made.cache_read_tokens,
            cache_write_5m_tokens=made.cache_write_5m_tokens,
            cache_write_1h_tokens=made.cache_write_1h_tokens,
            web_searches=made.web_searches,
        )
        for made in calls
    )
    return Entry(at=datetime(2026, 12, 22, 12, 0, tzinfo=UTC), source="speaker", usage=usage)


# TGB-AC19, AC 15
@pytest.mark.parametrize(
    ("made", "dollars"),
    [
        (call(input_tokens=MILLION, read=600_000), 0.86),
        (call(input_tokens=MILLION, write_5m=MILLION), 2.50),
        (call(input_tokens=MILLION, write_1h=MILLION), 4.00),
        (call(output_tokens=MILLION), 10.00),
        (call(searches=2), 0.02),
        # 100,000 input, 500,000 read, 300,000 and 100,000 written: each once.
        (
            call(
                input_tokens=MILLION,
                output_tokens=MILLION,
                read=500_000,
                write_5m=300_000,
                write_1h=100_000,
                searches=1,
            ),
            0.20 + 0.05 + 0.75 + 0.40 + 10.00 + 0.01,
        ),
    ],
    ids=["cache read", "5-minute write", "1-hour write", "output", "searches", "all at once"],
)
def test_each_billed_number_is_counted_once_at_its_own_price(
    made: ModelCall, dollars: float
) -> None:
    assert calls_cost([made], TEST_PRICES) == pytest.approx(dollars)
    assert entries_cost([entry(made)], TEST_PRICES) == pytest.approx(dollars)


# TGB-AC19
def test_the_calls_and_the_entries_are_added_up() -> None:
    made = call(input_tokens=MILLION)
    assert calls_cost([made, made], TEST_PRICES) == pytest.approx(4.00)
    assert entries_cost([entry(made, made), entry(made)], TEST_PRICES) == pytest.approx(6.00)


# TGB-AC22
def test_a_model_without_a_price_counts_only_its_searches() -> None:
    made = call("claude-test-model", MILLION, MILLION, read=1000, write_5m=1000, searches=3)
    assert calls_cost([made], TEST_PRICES) == pytest.approx(0.03)
    assert entries_cost([entry(made)], TEST_PRICES) == pytest.approx(0.03)


# TGB-AC21, AC 10
@pytest.mark.usefixtures("clean_env")
def test_both_default_models_have_every_price(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SPEAKER_SPEND_ALERTS", "1")
    settings = Settings()
    assert settings.brain_model == "claude-sonnet-5-6"
    for model in (settings.llm_model, settings.brain_model):
        price = PRICES[model]
        assert min(price.input, price.output, price.cache_read) > 0
        assert min(price.cache_write_5m, price.cache_write_1h) > 0
        assert calls_cost([call(model, 1000, 1000)]) > 0

    # The bot's spending alert counts what is recorded of the brain's model.
    def now() -> datetime:
        return datetime(2026, 12, 22, 6, 0, tzinfo=UTC)

    journal = Journal(settings, now=now)
    journal.record("Telegram", [call(settings.brain_model, MILLION)])
    told: list[str] = []

    async def send(text: str) -> None:
        told.append(text)

    asyncio.run(Watch(settings, journal, send, now=now).check())

    [alert] = told
    assert "$2.00" in alert
