---
task: researcher-model
complexity: complex
status: planned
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

### Phase 2: The researcher's own model

Goal: the setting reaches the brain and its service, the researcher's requests name it, every record names the model asked, an unpriced model in either setting sends nothing, and the documents name both settings (R1, R2, R3, R4, R11).
Weight: light

### Phase 3: Limits with two models

Goal: each estimate uses the price of its own model and size, the spending bounds hold with the researcher on any priced model, and a refused page read counts without ending the run (R8, R9, R10, R13).
Weight: heavy (large-context)

### Phase 4: The researcher's page reading

Goal: the researcher's instructions say which addresses to open, how to write them and when to read a page (R12, R14).
Weight: light

## 3. Verification

- `make check`

## 4. Docs to update

- `docs/setup-guide.md`: the smart agent's table names one model for all its work; it needs a row for `SPEAKER_RESEARCHER_MODEL` and what each of the two does, a model without a price in either being not asked
- `.env.example`: the comment says the brain's setting is the model the smart agent uses; it needs the researcher's line `SPEAKER_RESEARCHER_MODEL=claude-haiku-5-5` and a comment for each
- `CHANGELOG.md`: the Unreleased list names `SPEAKER_BRAIN_MODEL` as the smart agent's model setting; it needs the new setting, its default for existing installs too, and the long prices
