"""What model calls cost, in US dollars (question-journal.spec.md, JRN-B9).

The one place where billed counts meet prices: for the calls of a run that is
still going, and for the entries of the journal.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from homespeaker.agent_evaluation import PRICES
from homespeaker.evaluation.report import DOLLARS_PER_SEARCH, Price, token_millionths
from homespeaker.journal import Entry, Usage
from homespeaker.records import ModelCall


def calls_cost(calls: Iterable[ModelCall | Usage], prices: Mapping[str, Price] = PRICES) -> float:
    """What the calls cost. Of a model with no known price only the searches count."""
    tokens = 0.0  # in millionths of a dollar, as the prices are per million tokens
    searches = 0
    for call in calls:
        searches += call.web_searches
        if (price := prices.get(call.model)) is not None:
            tokens += token_millionths(call, price)
    return tokens / 1_000_000 + searches * DOLLARS_PER_SEARCH


def entries_cost(entries: Iterable[Entry], prices: Mapping[str, Price] = PRICES) -> float:
    """What the questions of the journal cost."""
    return calls_cost((used for entry in entries for used in entry.usage), prices)
