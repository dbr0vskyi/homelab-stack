# What does a judge call on Claude Opus 5.6 cost, and what can its reply be?

## Problem statement

The judge asks `claude-opus-5-6` by default, so the repository has to hold that model's prices, and each call has to be built for how the model thinks and how its replies end. This note answers both, for a request of one system text, one user message and a reply in a fixed shape of JSON.

## Sources consulted

| Source | Type | Where |
|---|---|---|
| Claude API, pricing | docs | https://platform.claude.com/docs/en/about-claude/pricing |
| Claude API, models overview | docs | https://platform.claude.com/docs/en/models/overview |
| Claude Opus 5.6, migration guide (read up to character 100,000) | docs | https://platform.claude.com/docs/en/models/opus-5-6/migration-guide |
| Claude API, thinking | docs | https://platform.claude.com/docs/en/build-with-claude/thinking |
| Claude API, structured outputs | docs | https://platform.claude.com/docs/en/build-with-claude/structured-outputs |
| Claude API, structured outputs: troubleshooting and schema rules | docs | https://platform.claude.com/docs/en/build-with-claude/structured-outputs/troubleshooting, https://platform.claude.com/docs/en/build-with-claude/structured-outputs/schema-rules |
| The held prices and the existing model call of this kind | code | `src/homespeaker/agent_evaluation.py`, `src/homespeaker/unanswered/check.py` |

## Key findings

### F1 The prices `confirmed`

Per million tokens, `claude-opus-5-6` costs $4 for input, $20 for output, $0.20 for a cache read, $5 for a 5-minute cache write and $8 for a 1-hour cache write (pricing page; the models overview gives the same $4 and $20). Batch requests cost half.

### F2 A long prompt costs no more `supported`

The pricing page says that Claude 4.6 and later models, except Claude Haiku 5.5, include the full 1M context window at standard prices.

### F3 Thinking is always on `confirmed`

The model accepts no `thinking: {"type": "disabled"}` (400 error). How much it thinks is set by `output_config.effort`, whose default is `medium` (models overview, migration guide).

### F4 No sampling parameters `supported`

The migration guide says to omit `temperature`, `top_p` and `top_k`: sending one can return a 400 error. A caller therefore cannot ask for the same reply twice.

### F5 Thinking counts against `max_tokens` `confirmed`

Thinking tokens count toward `max_tokens` and are billed as output tokens, also when their text is not returned. The structured outputs troubleshooting page says to leave room for about twice the expected output, thinking included.

### F6 A reply can end without its answer `supported`

`stop_reason` is `end_turn` for a reply that can be parsed. With `max_tokens` the JSON can be cut off. With `refusal` the response has HTTP status 200, is billed and might not match the schema. With `schema_enforcement_failed`, which models later than Claude 5.5 can return, it has status 200, is billed, and its content can be empty, cut short or absent. The pages say to parse the output only when the stop reason is `end_turn`.

### F7 A reply in a fixed shape keeps the order of its required fields `supported`

`output_config.format` with `type: "json_schema"` works with `claude-opus-5-6`. Required properties keep the order of the schema's `properties`, so a property that holds an explanation can be written before the one that holds the verdict. The API does not enforce string lengths or numeric limits.

### F8 Asking for reasoning in a field may be refused `supported`

A schema property that asks for the model's thinking or step-by-step reasoning might lead to a `reasoning_extraction` refusal; the page says to ask for a short explanation instead.

### F9 What the repository has `confirmed`

`PRICES` in `src/homespeaker/agent_evaluation.py` holds `claude-haiku-5-5` and `claude-sonnet-5-6` and no Opus model. `src/homespeaker/unanswered/check.py` asks once with a JSON schema, without a retry, and rejects a reply whose stop reason is not `end_turn`.

## Conclusions

1. The held price of `claude-opus-5-6` is 4, 20, 0.20, 5 and 8 dollars per million tokens (input, output, cache read, 5-minute write, 1-hour write), with no prices for a long prompt (F1, F2).
2. A judge call sends no sampling parameter, and two calls on one answer may differ (F3, F4).
3. `max_tokens` has to hold the thinking as well as the JSON (F3, F5).
4. A reply counts as a verdict only with `end_turn`; every other stop reason is a failed call, which was still billed (F6).
5. The reply's schema lists the explanation before the verdict and asks for a short explanation, not for reasoning (F7, F8).

## Open questions

- How many tokens a judge call really uses, and so what it costs, is measured with the real model; no source says it.
