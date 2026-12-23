# What does a call of Claude Haiku 5.5 cost?

## Problem statement

The brain's researcher asks `claude-haiku-5-5` by default, a model whose price depends on how long a request's prompt is. Unknown: which prices apply to which call and what counts towards the length. The held prices, the cost sums and the largest cost of a request rest on it.

## Sources consulted

| Source | Type | Where |
|---|---|---|
| Anthropic pricing | docs | https://platform.claude.com/docs/en/about-claude/pricing |
| Phoenix's packaged price list, as the note on Phoenix reports it | other | `docs/research/phoenix-limits-keys-and-cost.rsrch.md` |
| Price list of the repository | code | `src/homespeaker/agent_evaluation.py` |
| A reported usage of one research request | other | `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md` |

## Key findings

### F1 Input and output cost five times as much above 100,000 prompt tokens `confirmed`

US dollars per million tokens: input 0.10 and output 0.50 for a prompt of up to 100,000 tokens, input 0.50 and output 2.50 for one over 100,000 (pricing page, "Model pricing"). Phoenix's list agrees (F12 of the note on Phoenix).

### F2 The prompt cache has a price for each of the two lengths `supported`

US dollars per million tokens, up to 100,000 and over: 0.125 and 0.625 to write to a cache kept for 5 minutes, 0.20 and 1.00 for one kept for 1 hour, 0.01 and 0.05 to read from it (pricing page, "Model pricing").

### F3 A request pays one set of prices, chosen by its own length `supported`

The pricing page, "Long context pricing": "a request whose prompt is over 100,000 tokens pays higher prices. A request's prompt length counts all of its input tokens, including cache reads and cache writes. Each request is priced on its own: a request over the threshold pays the higher prices even when part of its prompt is a cache hit, and earlier requests keep the prices they were billed at." So a prompt of exactly 100,000 tokens pays the lower prices.

### F4 Claude Sonnet 5.6 has one price for every length `supported`

The same section: Claude 4.6 and later models, except Claude Haiku 5.5, "include the full 1M token context window" at standard pricing.

### F5 A web search costs the same with either model `supported`

10 dollars per 1,000 searches, whatever the model, and "Search results count as input tokens, both while Claude keeps searching within a turn and in later conversation turns" (pricing page, "Web search tool").

### F6 How the passes of one request count towards 100,000 is not said `uncertain`

A request that searches or reads pages makes several passes over its prompt. The pricing page says neither that the passes' counts are added before the length is compared nor that they are not. The usage that the API reports for one request does add them: a research request with 2 searches and 3 page reads reported 61,549 input tokens, 27,673 of them read from the cache (A1 of the record on the harness).

### F7 The repository holds the lower prices only `supported`

`PRICES` in `src/homespeaker/agent_evaluation.py` (lines 29-36) holds 0.10, 0.50, 0.01, 0.125 and 0.20 for `claude-haiku-5-5`, one set, under a comment that the prices are for prompts of up to 100,000 tokens.

## Conclusions

1. A call of `claude-haiku-5-5` with at most 100,000 input tokens, the cached ones counted, is billed at the lower prices; one with more is billed wholly at the higher ones, its output included (F1 to F3).
2. The length is compared for each request by itself, never for a total over several requests (F3).
3. A call of `claude-sonnet-5-6` has one set of prices (F4), and a search costs the same for both models (F5).

## Open questions

- Whether the provider compares the sum of a request's passes with 100,000, or each pass by itself (F6). A sum that takes the reported count of a request is never below the bill.
