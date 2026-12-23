---
task: researcher-model
complexity: complex
status: in-progress
specs: [docs/specs/brain.spec.md, docs/specs/settings.spec.md, docs/specs/brain-service.spec.md, docs/specs/brain-limits.spec.md, docs/specs/brain-records.spec.md, docs/specs/question-journal.spec.md, docs/specs/owner-alerts.spec.md, docs/specs/evaluation.spec.md, docs/specs/agent-evaluation.spec.md]
---

# Plan: a model of its own for the brain's researcher

## 0. Hand-off

- Triage note: `docs/tasks/researcher-model.triage.md`; hand-off: `docs/tasks/researcher-model.handoff.md`
- Specs read: the nine in the front matter, at the behaviours and criteria the hand-off names
- Opened beyond the hand-off's reading list: `docs/tasks/researcher-model.task.md` (the criteria as written), `tempergraph.commands.json` and `Makefile` (the verification command), `tests/test_eval_report.py` around line 170 (a written report is read back and compared), `tests/test_brain_records.py` line 97 (calls the recorder directly), `tests/test_stack.py` (reads `.env.example`)
- Why this design: the answering model's object is copied with another name for the researcher, so equal settings give equal requests. The tier of a price is chosen inside `Price`, which the limits, `costs.py` and the report already share; `report.py` cannot import `costs.py` without a cycle.

### Readings of the task that hold

- Criterion 8, "written in full as they stand there", is corrected by the ruling: the researcher writes an address in full with `https://` or `http://`, never makes one up or changes its path, and searches first when none was given. The planning model's instructions do not change.
- Criterion 5 holds for `homespeaker.costs`, the limits and the evaluation report (ruling on U1). Nothing in `src/homespeaker/telegram/` changes; the month's alert keeps its own sum at the lower prices (ALR-B8, ALR-B9). The code report lists as follow-up work that this sum should use `homespeaker.costs`.
- Criterion 4 and a failed call: the journal holds calls that got a reply (BREC-B1); the asked model of a failed call is in the trace. This is the hand-off's open question, on its default a. `_trace`, `_finish` and `_settle` of `brain/service.py` and `src/homespeaker/tracing.py` are not changed.

### Design, file by file

- `evaluation/report.py`: a constant `LONG_PROMPT_TOKENS = 100_000`; `Price` gets a last field `long_prompt: Price | None = None` and a method `for_prompt(input_tokens: int) -> Price` that returns `long_prompt` when there is one and `input_tokens > LONG_PROMPT_TOKENS`, else the price itself.
- `agent_evaluation.py`: `PRICES["claude-haiku-5-5"]` gets `long_prompt=Price(0.50, 2.50, 0.05, 0.625, 1.00)`; the comment above says so. `.input`, `.output` and membership stay as `telegram/` reads them. `answer_function` also gives the tokens of each call of the turn.
- `costs.py`: each call is counted at `price.for_prompt(call.input_tokens)`, which holds the cached tokens too.
- `evaluation/interface.py`: a frozen dataclass `CallTokens(input_tokens: int, output_tokens: int)`; `AgentResult` gets a last field `calls: Sequence[CallTokens] | None = None`.
- `evaluation/report.py`, cost: `RunResult` gets a last field `calls: list[CallTokens] | None = None`, written to the JSON file so that a written report is read back equal; a file without it still loads. The cost is added up call by call with `for_prompt`; a run that states totals and no calls counts as one call of its totals. Token sums stay as they are. `evaluation/runner.py` copies the calls. `cli.py` needs no change: the `Price` it passes carries the long prices.
- `settings.py`: `researcher_model: str = Field(default="claude-haiku-5-5", alias="SPEAKER_RESEARCHER_MODEL")` beside `brain_model`. `homespeaker config` lists it by itself; an empty value already counts as not set.
- `brain/assistant.py`: the researcher's dictionary gets `"model": self.model.model_copy(update={"model": self.settings.researcher_model})`; `_limits` passes `researcher_model=self.settings.researcher_model`. The copy differs in the model's name alone, so thinking, effort and the client stay. Answering, voice and the chat's summary keep `self.model`.
- `brain/recorder.py`: `_asking` holds `(started_ns, model)`; `on_chat_model_start` takes the model from `ls_model_name` in the `metadata` keyword argument that LangChain passes; answered, failed and unanswered calls use it, never the reply's model. Nothing else in the file changes. `tests/test_brain_records.py` line 97 calls it without metadata and has to pass it.
- `brain/service.py`, the check before a run: `NoPrice` when `brain_model` or `researcher_model` is not in `PRICES`. Messages, voice questions and background tasks all pass it.
- `brain/limits.py`: `RunLimits` takes `researcher_model` and keeps `research_price` beside `price`, with the same zero fallback. The research role's three estimates (this request, the closing after it, its own closing) use `research_price`; `answering_closing_cost` and `summary_fits` keep `price`. `most_cost` calls `price.for_prompt(tokens)` on its largest estimate (counted input + 10,000 per search + the page limit per page). Every estimate goes through it, so each takes the tier of its own size (U5). No number of the limits changes.
- `brain/researcher_instructions.md`: the line "Read a page in full only when the search result is not enough." becomes:
  - `- Read a page in full only when the search results do not show what the task asks for. When a figure, a date or a quotation matters and the search excerpt does not show it, read the page.`
  - `- Read a page only at an address that a search result or the task has given. Never make an address up and never change its path; when neither has given one, search first.`
  - `- Write that address in full, beginning with https:// or http://, also when the task gives it without one.`
- `docker-compose.yml`, `brain` service: `- SPEAKER_RESEARCHER_MODEL=${SPEAKER_RESEARCHER_MODEL:-}` beside the brain model's line.

### Why the 1.06 dollars still hold (criterion 6)

A web request's reported input adds up its passes, so one estimated at 100,000 tokens or fewer can be reported above it and be summed at the long prices. The read-again allowance does not cover that alone: with 800,000 tokens read again, a `claude-haiku-5-5` research request can sum up to 0.026 dollars above its estimate (a request estimated above 100,000 stays within it). What covers it:

1. Every later request, a closing one included, is sent only after a check against what the run has spent as reported, so an excess is seen at once and does not add up over requests.
2. A research request is sent only with the cost of the answering model's closing request reserved. On `claude-sonnet-5-6` that is at least 0.065 dollars (4,000 output tokens and at least 10,000 input tokens), more than 0.026.

So with the answering model at its default and the researcher on any priced model, no text message or background task passes 1.06 (BLIM-AC9, BLIM-AC21). With both settings on `claude-haiku-5-5` the reserve is smaller: in the worst case (research estimate near 92,000 tokens, the full 800,000 read again, the run at its edge) the sum can pass 1.06 by less than half a cent. That sum is never below the bill; whether the provider bills such a request at the long prices is open (`docs/research/claude-haiku-5-5-prices.rsrch.md`, F6). BLIM-B37 and the ruling on U5 fix the tier by the estimate, so no margin is added.

### Left to the plan, and reach

- U5 and the price per role: R8, R9. More input reported than estimated: R10 and the section above. The recorder's model: R4. The price check: R11.
- The researcher's built-in summarizer is on the researcher's model (R2) and passes no limit middleware, as today; research requests are closed above 50,000 counted tokens, far from where it starts.
- Equal models: R3. `PRICES` keeps its shape: R5, R7. Calls per run in a report: R6. The files that carry the setting: R1. Follow-up for the alert: see the readings above.
- Last look: an empty setting is already "not set"; kept calls of a task keep their stored model; an existing install gets Haiku for research by the default (R1, said in the changelog); a brain model set to Haiku is priced by the same `most_cost` (R9); were the API to refuse the request settings for a researcher's model (A1), the run fails as for any API error, so no requirement.
- Reach: `brain/service.py` `_reply` and `brain/tasks.py` carry the recorded model and need no change; `telegram/watch.py` and `telegram/bot.py` stay.

### For the rows and tests

- Each criterion's mark stands in the comment line directly above `def test_`. An asserted order or overlap is forced.
- The BRAIN-AC3 test (`tests/test_brain_agent.py` line 104) sets the brain's model to the researcher's default, so it cannot tell the two apart: give the two settings different models and assert by role, continuations and closing requests included. BRAIN-AC20 to AC24 go in the same file.
- `tests/fake_claude_brain.py` replies always name `claude-sonnet-5-6`, which serves BREC-B12's third scenario. It has no refused page read: add a `web_fetch_tool_result` error block with `url_not_in_prior_context`. A failed researcher request for BREC-AC11 is an HTTP 400 from the fake, which is not retried.
- Test files: BLIM-AC9, AC21, AC25 to AC27 in `tests/test_brain_limits.py` (AC9 and AC21 with the researcher on each priced model); BLIM-AC15 in `tests/test_brain_service.py`; BREC-AC11 in `tests/test_brain_records.py`; CFG-AC2 and CFG-AC15 in `tests/test_settings.py`; BSVC-AC8 in `tests/test_brain_compose.py`; JRN-AC17 and JRN-AC11 (with the researcher's default) in `tests/test_costs.py`; EVAL-AC37 in `tests/test_eval_report.py`; AEV-AC28 in `tests/test_agent_evaluation.py`; ALR-AC11 in `tests/test_telegram_watch.py`.
- ALR-AC11 and BLIM-AC25 prove behaviour that the base already has: their rows are guards.
- `make check` runs every test file, so no test that pins an edited spec or names an edited file is left out.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | `SPEAKER_RESEARCHER_MODEL` is a setting, `claude-haiku-5-5` by default; the `brain` service passes it from `.env`; `.env.example` and the setup guide say what each of the two models does, with its default | CFG-B2, CFG-B15, BSVC-B10, CFG-AC2, CFG-AC15, BSVC-AC8 |
| R2 | AC 2 | Every request of the researcher, continuations, closing requests and its summaries included, names the researcher's model; every other request names the model of `SPEAKER_BRAIN_MODEL` | BRAIN-B1, BRAIN-B27, BRAIN-AC3 |
| R3 | AC 3 | The researcher's requests have the thinking, effort and cache marker of the answering model's; with equal models the requests differ from those before in the text of the researcher's instructions alone | BRAIN-B28, BRAIN-AC20 |
| R4 | AC 4 | Each model request is recorded under the model it asked for: an answered one in the reply, the journal entry and the trace, a failed or unanswered one in the trace | BREC-B1, BREC-B12, BREC-AC11 |
| R5 | AC 5 | `claude-haiku-5-5` holds a second set of prices, and `homespeaker.costs` counts every token of a call with more than 100,000 input tokens, cached ones included, at it | JRN-B9, JRN-B10, JRN-B16, JRN-B17, JRN-AC11, JRN-AC17 |
| R6 | AC 5 | A report's cost counts each model call of a run at the prices that the call's own input gives, also for `homespeaker eval` | EVAL-B32, EVAL-B36, EVAL-AC37, AEV-B18, AEV-AC28 |
| R7 | AC 5 | The month's alert counts as its spec states: input and output at the prices for a shorter prompt, no web search | ALR-B8, ALR-B9, ALR-AC11 |
| R8 | AC 6 | The most a request and each closing request after it can cost is worked out at the prices of the model it goes to | BLIM-B36, BLIM-AC26 |
| R9 | AC 6 | A request whose largest estimate is above 100,000 input tokens is priced wholly at its model's long prices, any other at the shorter ones | BLIM-B37, BLIM-AC27 |
| R10 | AC 6 | With the researcher on any priced model a text message or background task stays at 1.06 dollars or less, a message with its two tasks at 3.18, a voice question at 0.34 | BLIM-B12, BLIM-B13, BLIM-B30, BLIM-B32, BLIM-AC9, BLIM-AC21 |
| R11 | AC 7 | With a model without a held price in either setting, a message gets the failed reply and no model request is sent | BLIM-B22, BLIM-AC15 |
| R12 | AC 8 | The researcher's instructions say to read a page only at an address that a search result or the task has given, path unchanged, written with `https://` or `http://`, and to search first where there is none | BRAIN-B29, BRAIN-B30, BRAIN-AC21, BRAIN-AC22 |
| R13 | AC 8 | A refused page read counts among the 3 of a research task; the brain keeps `max_uses` at 3, counts nothing of its own, and the task goes on to its report | BLIM-B6, BLIM-B35, BLIM-AC5, BLIM-AC25 |
| R14 | AC 9 | The researcher's instructions say to read a page only when the search results do not show what the task asks for, and to read it for a figure, date or quotation that the excerpt does not show | BRAIN-B31, BRAIN-B32, BRAIN-AC23, BRAIN-AC24 |

## 2. Phases

### Phase 1: Long-prompt prices in the sums

Goal: `homespeaker.costs` and the evaluation report count a Haiku 5.5 call above 100,000 input tokens at the long prices, call by call, while the month's alert counts as before (R5, R6, R7).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 1.1 | test | R5 | `tests/test_costs.py` | JRN-AC17 | With the held prices, a `claude-haiku-5-5` call of 100,001 input tokens (60,000 read from the cache, writes of both lifetimes, output) has every token counted at 0.50, 2.50, 0.05, 0.625 and 1.00, one of 100,000 and two of 60,000 added up together at the shorter prices, through `calls_cost` and `entries_cost`; each long price is above its shorter one (JRN-B17) | ✓ 2026-12-23 | |
| 1.2 | test | R6 | `tests/test_eval_report.py` | EVAL-AC37 | With a `Price` that has `long_prompt`, a run of one call of 100,001 input tokens costs it at the long prices and a run of two `CallTokens` of 60,000 each at the others, through `run_cases` with `AgentResult.calls`; the written report is read back equal, calls included, and a file without `calls` still loads | ✓ 2026-12-23 | |
| 1.3 | test | R6 | `tests/test_agent_evaluation.py` | AEV-AC28 | `homespeaker eval` with `SPEAKER_LLM_MODEL=claude-haiku-5-5` and one model call of 100,001 input tokens among short ones reports a cost that counts that call alone at the long prices | ✓ 2026-12-23 | |
| 1.4 | test | R7 | `tests/test_telegram_watch.py` | ALR-AC11 | A recorded `claude-haiku-5-5` call with cached input, more than 100,000 input tokens and web searches adds to `cost` its input tokens at 0.10 and its output tokens at 0.50 per million, and nothing for its searches | ✓ 2026-12-23 | The month's alert keeps one input and one output price per model, those for a shorter prompt, and counts no web search |
| 1.5 | code | R5, R6 | `src/homespeaker/evaluation/report.py` | | Add the constant `LONG_PROMPT_TOKENS = 100_000`, give `Price` a last field `long_prompt: Price \| None = None` and a method `for_prompt(input_tokens: int) -> Price` that returns `long_prompt` when there is one and `input_tokens > LONG_PROMPT_TOKENS`, else the price itself. The new field has a default and is last, so no test that builds a `Price` changes | ✓ 2026-12-23 | |
| 1.6 | code | R6 | `src/homespeaker/evaluation/interface.py` | | Add the frozen dataclass `CallTokens(input_tokens: int, output_tokens: int)` and give `AgentResult` a last field `calls: Sequence[CallTokens] \| None = None`; tests that build an `AgentResult` by position stay valid | ✓ 2026-12-23 | |
| 1.7 | code | R6 | `src/homespeaker/evaluation/report.py` | | Give `RunResult` a last field `calls: list[CallTokens] \| None = None`, written to the JSON file. `_usage` adds the cost up call by call with `price.for_prompt(call.input_tokens)`; a run that states its totals and no calls counts as one call of its totals. The token sums stay as they are | ✓ 2026-12-23 | |
| 1.8 | code | R6 | `src/homespeaker/evaluation/runner.py` | | `_run` copies `result.calls` into the `RunResult` as a list, or `None` when the result has none | ✓ 2026-12-23 | |
| 1.9 | code | R5, R7 | `src/homespeaker/agent_evaluation.py` | | Give `PRICES["claude-haiku-5-5"]` the field `long_prompt=Price(0.50, 2.50, 0.05, 0.625, 1.00)` and say so in the comment above; `.input`, `.output` and membership stay as `telegram/` reads them | ✓ 2026-12-23 | |
| 1.10 | code | R6 | `src/homespeaker/agent_evaluation.py` | | The function of `answer_function` also gives in `AgentResult.calls` one `CallTokens` for each model call of the turn | ✓ 2026-12-23 | |
| 1.11 | code | R5 | `src/homespeaker/costs.py` | | `calls_cost` counts every token of a call, cached ones included, at `price.for_prompt(call.input_tokens)`; the price of a search stays | ✓ 2026-12-23 | |

### Phase 2: The researcher's own model

Goal: the setting reaches the brain and its service, the researcher's requests name it, every record names the model asked, an unpriced model in either setting sends nothing, and the documents name both settings (R1, R2, R3, R4, R11).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 2.1 | test | R1 | `tests/test_settings.py` | CFG-AC2 | `test_defaults` asserts `researcher_model == "claude-haiku-5-5"`; the described settings show `SPEAKER_RESEARCHER_MODEL` with its default, then with a set value | ✓ 2026-12-23 | |
| 2.2 | test | R1 | `tests/test_settings.py` | CFG-AC15 | A new test reads `.env.example` and `docs/setup-guide.md` and finds in each, for `SPEAKER_BRAIN_MODEL` and for `SPEAKER_RESEARCHER_MODEL`, what that model is used for and its default | ✓ 2026-12-23 | |
| 2.3 | test | R1 | `tests/test_brain_compose.py` | BSVC-AC8 | The environment of the `brain` service passes `SPEAKER_BRAIN_MODEL` and `SPEAKER_RESEARCHER_MODEL` from `.env` | ✓ 2026-12-23 | |
| 2.4 | test | R5 | `tests/test_costs.py` | JRN-AC11 | `test_both_default_models_have_every_price` also asserts the researcher's default and checks its held price and a cost above zero | ✓ 2026-12-23 | |
| 2.5 | test | R2 | `tests/test_brain_agent.py` | BRAIN-AC3 | Rewrite the model assertion of the summarizing test: with `SPEAKER_BRAIN_MODEL` and `SPEAKER_RESEARCHER_MODEL` on two different priced models and a research task with a paused reply and a closing request, every request of role `research` names the researcher's model and every other one, summaries included, the brain's | ✓ 2026-12-23 | |
| 2.6 | test | R3 | `tests/test_brain_agent.py` | BRAIN-AC20 | With the two settings on one model and on two, the researcher's requests of a researched text message hold the same thinking, `output_config` effort and cache marker as the answering model's | ✓ 2026-12-23 | The researcher is asked with the thinking, effort and cache marker of the answering model |
| 2.7 | test | R4 | `tests/test_brain_records.py` | BREC-AC11 | With two different models and a researcher's request that the fake refuses with HTTP 400 after an earlier one of the run, in a message that still answers: the reply's `model_calls`, the journal entry of a run that the brain journals and the trace name the researcher's model for every researcher's request they hold and the brain's for every other one, although each fake reply names `claude-sonnet-5-6` | ✓ 2026-12-23 | |
| 2.8 | test | R4 | `tests/test_brain_records.py` | BREC-AC2 | The call of `on_chat_model_start` in `test_a_reply_is_recorded_with_every_billed_number` passes `metadata={"ls_model_name": ...}`, as LangChain does | ✓ 2026-12-23 | A reply's billed numbers are recorded as the API reported them |
| 2.9 | test | R11 | `tests/test_brain_service.py` | BLIM-AC15 | The unpriced-model test runs once with `claude-unpriced-1` in `SPEAKER_BRAIN_MODEL` and once in `SPEAKER_RESEARCHER_MODEL` alone: no request is sent, the reply fails as `NoPrice`, and the due reminder is sent | ✓ 2026-12-23 | |
| 2.10 | code | R1 | `src/homespeaker/settings.py` | | Add `researcher_model: str = Field(default="claude-haiku-5-5", alias="SPEAKER_RESEARCHER_MODEL")` beside `brain_model`, with a comment on what it is | ✓ 2026-12-23 | |
| 2.11 | code | R2, R3 | `src/homespeaker/brain/assistant.py` | | Give the researcher's `SubAgent` dictionary `"model": self.model.model_copy(update={"model": self.settings.researcher_model})`, so that the model's name alone differs; answering, voice and the chat's summary keep `self.model` | ✓ 2026-12-23 | |
| 2.12 | code | R4 | `src/homespeaker/brain/recorder.py` | | `_asking` holds `(started_ns, model)`; `on_chat_model_start` takes the model from `ls_model_name` in the `metadata` keyword argument; answered, failed and unanswered calls are recorded under it, never under the reply's model. Nothing else in the file changes | ✓ 2026-12-23 | |
| 2.13 | code | R11 | `src/homespeaker/brain/service.py` | | `_work` raises `NoPrice` when `brain_model` or `researcher_model` is not in `PRICES` | ✓ 2026-12-23 | |
| 2.14 | code | R1 | `docker-compose.yml` | | Add `- SPEAKER_RESEARCHER_MODEL=${SPEAKER_RESEARCHER_MODEL:-}` to the environment of the `brain` service, beside the brain model's line | ✓ 2026-12-23 | |
| 2.15 | docs | R1 | `.env.example` | | Comment the brain's line as the model that the smart agent plans, answers, summarizes and takes spoken questions with, and add `SPEAKER_RESEARCHER_MODEL=claude-haiku-5-5` with a comment that it is the model that researches on the web for it | ✓ 2026-12-23 | |
| 2.16 | docs | R1, R11 | `docs/setup-guide.md` | | In the smart agent's table, say what `SPEAKER_BRAIN_MODEL` is used for and add a row for `SPEAKER_RESEARCHER_MODEL` with its use and its default `claude-haiku-5-5`; a model without a price in the code in either setting is not asked | ✓ 2026-12-23 | |
| 2.17 | docs | R1, R5, R6 | `CHANGELOG.md` | | In the Unreleased list, name `SPEAKER_RESEARCHER_MODEL` with its default `claude-haiku-5-5`, which existing installs get too, and say that a Claude Haiku 5.5 call above 100,000 input tokens is counted at its higher prices in the journal's sum, the limits and the evaluation report | ✓ 2026-12-23 | |

### Phase 3: Limits with two models

Goal: each estimate uses the price of its own model and size, the spending bounds hold with the researcher on any priced model, and a refused page read counts without ending the run (R8, R9, R10, R13).
Weight: heavy (large-context)

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 3.1 | chore | R13 | `tests/fake_claude_brain.py` | | Add a helper that gives a `web_fetch` use with its `web_fetch_tool_result` error block, `error_code` `url_not_in_prior_context` | ✓ 2026-12-23 | |
| 3.2 | test | R13 | `tests/test_brain_limits.py` | BLIM-AC25 | After a researcher's paused reply with a page read refused for its address, its later requests still allow `max_uses` 3 for page reads, and the task gives its report and the message its answer | ✓ 2026-12-23 | A refused page read ends nothing and the brain keeps 3 page reads a turn |
| 3.3 | test | R8 | `tests/test_brain_limits.py` | BLIM-AC26 | With the spending billed as input tokens of the first answering reply: brain `claude-sonnet-5-6`, researcher `claude-haiku-5-5`, 0.70 dollars spent: the research request is sent, not closing; brain haiku, researcher sonnet, 0.70 spent: the researcher's first request is a closing one; brain sonnet, researcher haiku, 0.90 spent: it is a closing one, because the answering model's closing request is priced at sonnet | ✓ 2026-12-23 | |
| 3.4 | test | R9 | `tests/test_brain_limits.py` | BLIM-AC27 | `most_cost` with the held `claude-haiku-5-5` prices: a research request of 105,000 tokens (50,000 counted, 4 searches, 3 pages) is priced wholly, input and output, at the long prices and one of 95,000 at the others; 100,000 takes the shorter and 100,001 the long | ✓ 2026-12-23 | |
| 3.5 | test | R10 | `tests/test_brain_limits.py` | BLIM-AC9 | Run the billed-at-the-most test with `SPEAKER_RESEARCHER_MODEL` on each model of `PRICES`: a text message stays at 1.06 dollars or less, a voice question at 0.34, each answered by a closing request | ✓ 2026-12-23 | With the researcher on any priced model no message passes 1.06 dollars and no voice question 0.34 |
| 3.6 | test | R10 | `tests/test_brain_limits.py` | BLIM-AC21 | Run the message with its two tasks with `SPEAKER_RESEARCHER_MODEL` on each model of `PRICES`: each task stays at 1.06 dollars or less and the three at 3.18 | ✓ 2026-12-23 | With the researcher on any priced model no task passes 1.06 dollars and a message with its tasks not 3.18 |
| 3.7 | code | R9, R10 | `src/homespeaker/brain/limits.py` | | `most_cost` takes `price.for_prompt(tokens)` for its input and output, `tokens` being its largest estimate (counted input, 10,000 per search, the page limit per page); no signature and no number of the limits changes | ✓ 2026-12-23 | |
| 3.8 | code | R8, R10 | `src/homespeaker/brain/limits.py` | | `RunLimits.__init__` takes `researcher_model: str` and keeps `research_price` beside `price`, with the same zero fallback; in the research role the estimates of this request, of the closing after it and of its own closing use `research_price`; `answering_closing_cost` and `summary_fits` keep `price`. No test builds a `RunLimits` | ✓ 2026-12-23 | |
| 3.9 | code | R8 | `src/homespeaker/brain/assistant.py` | | `_limits` passes `researcher_model=self.settings.researcher_model` to `RunLimits` | ✓ 2026-12-23 | |

### Phase 4: The researcher's page reading

Goal: the researcher's instructions say which addresses to open, how to write them and when to read a page (R12, R14).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 4.1 | test | R12 | `tests/test_brain_agent.py` | BRAIN-AC21 | The system text of a researcher's request says to read a page only at an address that a search result or the task has given, never to make one up or change its path, and to search first where neither has given one | ✓ 2026-12-23 | |
| 4.2 | test | R12 | `tests/test_brain_agent.py` | BRAIN-AC22 | The system text of a researcher's request says to write the address in full, beginning with `https://` or `http://`, also when the task gives it without one | ✓ 2026-12-23 | |
| 4.3 | test | R14 | `tests/test_brain_agent.py` | BRAIN-AC23 | The system text of a researcher's request says to read a page only when the search results do not show what the task asks for | ✓ 2026-12-23 | |
| 4.4 | test | R14 | `tests/test_brain_agent.py` | BRAIN-AC24 | The system text of a researcher's request says to read the page when a figure, a date or a quotation matters and the search excerpt does not show it | ✓ 2026-12-23 | |
| 4.5 | code | R14 | `src/homespeaker/brain/researcher_instructions.md` | | Replace the line "Read a page in full only when the search result is not enough." with "- Read a page in full only when the search results do not show what the task asks for. When a figure, a date or a quotation matters and the search excerpt does not show it, read the page." | ✓ 2026-12-23 | |
| 4.6 | code | R12 | `src/homespeaker/brain/researcher_instructions.md` | | After that line add "- Read a page only at an address that a search result or the task has given. Never make an address up and never change its path; when neither has given one, search first." and "- Write that address in full, beginning with https:// or http://, also when the task gives it without one." | ✓ 2026-12-23 | |
| 4.7 | docs | R12 | `docs/tasks/researcher-model.task.md` | | As the person's ruling asks, correct the line of criterion 8 on addresses: the researcher opens only an address that a search result or the task has given, always written in full with `https://` or `http://`, never made up and its path unchanged, and searches first when none was given | ✓ 2026-12-23 | |

## 3. Verification

- `uv run pytest`
- `make check`

`uv run pytest` runs the whole test suite, so every test file that pins an edited spec or names an edited file is run. `make check` adds the lint, the format check, the types and the shell syntax.

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_settings.py` | `uv run pytest` |
| AC 2 | `tests/test_brain_agent.py` | `uv run pytest` |
| AC 3 | `tests/test_brain_agent.py` | `uv run pytest` |
| AC 4 | `tests/test_brain_records.py` | `uv run pytest` |
| AC 5 | `tests/test_costs.py` | `uv run pytest` |
| AC 6 | `tests/test_brain_limits.py` | `uv run pytest` |
| AC 7 | `tests/test_brain_service.py` | `uv run pytest` |
| AC 8 | `tests/test_brain_agent.py` | `uv run pytest` |
| AC 9 | `tests/test_brain_agent.py` | `uv run pytest` |

## 4. Docs to update

- `docs/setup-guide.md`: the smart agent's table names one model for all its work; it needs a row for `SPEAKER_RESEARCHER_MODEL` and what each of the two does, a model without a price in either being not asked
- `.env.example`: the comment says the brain's setting is the model the smart agent uses; it needs the researcher's line `SPEAKER_RESEARCHER_MODEL=claude-haiku-5-5` and a comment for each
- `CHANGELOG.md`: the Unreleased list names `SPEAKER_BRAIN_MODEL` as the smart agent's model setting; it needs the new setting, its default for existing installs too, and the long prices
