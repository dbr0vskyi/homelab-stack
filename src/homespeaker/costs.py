"""What model calls cost, in US dollars (question-journal.spec.md, JRN-B9).

The one place where billed counts meet prices: for the calls of a run that is
still going, and for the entries of the journal.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from homespeaker.agent_evaluation import PRICES
from homespeaker.evaluation.report import Price
from homespeaker.journal import Entry, Usage
from homespeaker.records import ModelCall

# 10 dollars per 1,000 web searches, whatever the model. From
# https://platform.claude.com/docs/en/about-claude/pricing, read on 2026-12-22.
DOLLARS_PER_SEARCH = 0.01


def calls_cost(calls: Iterable[ModelCall | Usage], prices: Mapping[str, Price] = PRICES) -> float:
    """What the calls cost. Of a model with no known price only the searches count."""
    tokens = 0.0  # in millionths of a dollar, as the prices are per million tokens
    searches = 0
    for call in calls:
        searches += call.web_searches
        if (price := prices.get(call.model)) is None:
            continue
        # A long prompt raises the price of every token of its call, cached ones too.
        price = price.for_prompt(call.input_tokens)
        # `input_tokens` counts the cached ones too, which have prices of their own.
        uncached = (
            call.input_tokens
            - call.cache_read_tokens
            - call.cache_write_5m_tokens
            - call.cache_write_1h_tokens
        )
        tokens += (
            uncached * price.input
            + call.output_tokens * price.output
            + call.cache_read_tokens * price.cache_read
            + call.cache_write_5m_tokens * price.cache_write_5m
            + call.cache_write_1h_tokens * price.cache_write_1h
        )
    return tokens / 1_000_000 + searches * DOLLARS_PER_SEARCH


def entries_cost(entries: Iterable[Entry], prices: Mapping[str, Price] = PRICES) -> float:
    """What the questions of the journal cost."""
    return calls_cost((used for entry in entries for used in entry.usage), prices)
