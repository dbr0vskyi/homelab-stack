# Code report: researcher-model

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_settings.py::test_described_model_is_the_default_or_the_one_set` |
| AC 2 | done | `tests/test_brain_agent.py::test_a_long_conversation_is_summarized_and_each_request_names_its_model` |
| AC 3 | done | `tests/test_brain_agent.py::test_the_researcher_is_asked_the_way_the_answering_model_is` |
| AC 4 | done | `tests/test_brain_records.py::test_every_record_names_the_model_that_the_request_asked_for` |
| AC 5 | done | `tests/test_agent_evaluation.py::test_the_report_counts_a_long_call_alone_at_the_long_prices` |
| AC 6 | open | `tests/test_brain_limits.py::test_billed_at_the_most_a_run_stays_within_its_spending_and_still_answers` |
| AC 7 | done | `tests/test_brain_service.py::test_a_model_without_a_price_is_not_asked_and_reminders_are_still_sent` |
| AC 8 | done | `tests/test_brain_agent.py::test_research_stands_alone_and_only_its_report_is_kept` |
| AC 9 | done | `tests/test_brain_agent.py::test_research_stands_alone_and_only_its_report_is_kept` |

## Verification

The phases ran only the test files their rows name. Neither command of the plan was run by a phase; both are run once after this report is written, and the gate's run is the evidence.

After the `AC <n>` marks were added, `tests/test_settings.py`, `tests/test_brain_agent.py`, `tests/test_brain_records.py`, `tests/test_costs.py`, `tests/test_agent_evaluation.py`, `tests/test_brain_limits.py` and `tests/test_brain_service.py` were run: 229 passed, with `ruff check`, `ruff format --check` and `mypy` clean.

After criterion 3's test was extended, `tests/test_brain_agent.py` and `tests/test_brain_limits.py` were run: 86 passed.

- `uv run pytest`: not run by the phases as a whole suite. Their runs showed:
  - Phase 1: `tests/test_costs.py`, `tests/test_eval_report.py`, `tests/test_agent_evaluation.py` and `tests/test_telegram_watch.py`, 89 passed
  - Phase 2: `tests/test_settings.py`, `tests/test_brain_compose.py`, `tests/test_costs.py`, `tests/test_brain_agent.py`, `tests/test_brain_records.py` and `tests/test_brain_service.py`, 143 passed
  - Phase 3: `tests/test_brain_limits.py`, 66 passed
  - Phase 4: `tests/test_brain_agent.py`, 20 passed
- `make check`: not run by the phases. Phases 1 to 3 ran `ruff check`, `ruff format --check` and `mypy`, all clean.

## Deviations

- Row 2.7: a plain HTTP 400 on a researcher's request fails the whole run. The run still answers only when the 400 says "prompt is too long", after which the built-in summarizer shortens the request and retries. That is reachable only with a smaller model window, so the test sets `SPEAKER_BRAIN_MODEL=claude-haiku-4-5`, puts a price for it into `PRICES` for the test, and leaves the researcher on its default.
- Rows 2.1 to 2.17, 3.2 to 3.6 and 4.1: the phases marked their tests with spec ids only. The join added the task's `AC <n>` to the comment above the tests that carry each criterion.
- Row 2.1: the described-model test now reads what `homespeaker config` prints instead of calling `describe`, so that it starts at a public entry point.
- Row 2.6: the test also asserts which model each of the two requests names. With both settings on one model it asserts every field of the researcher's request but its system text and messages, the two web tools included, so that it proves criterion 3.

## Plan at fault: the spending bounds with the brain on Haiku

- Rows 3.7 and 3.8 are built as written, and the design under them does not keep the bounds with `SPEAKER_BRAIN_MODEL=claude-haiku-5-5`. A web request estimated at 100,000 input tokens or fewer is priced at the shorter prices (BLIM-B37), but the count the API reports for it adds up its passes and can be above 100,000, so `homespeaker.costs` counts it at the long prices (JRN-B16). The send check of BLIM-B12 and BLIM-B13 then lets through a request that takes the run past its bound.
- Voice: reproduced with a temporary test, since removed. The brain was on `claude-haiku-5-5`, the question carried earlier exchanges of 9,000 words, its first reply reported 548,000 to 552,000 input tokens to set what had been spent, and the next request was billed at the most by the test fake. That request was sent, not closed, and the run cost 0.342 to 0.344 dollars, above the 0.34 of BLIM-B13, BLIM-AC9 and the plan's R10. The plan does not name this case.
- Text and background tasks: with both settings on `claude-haiku-5-5` the plan itself says the sum can pass 1.06 dollars by less than half a cent (BLIM-B30's third scenario, criterion 6). Not reproduced by a run.
- The plan decides "no margin is added", so the code step did not add one. Choices for the plan: reserve the long-price difference in the send check of a web request on a model with long prices, leaving `most_cost`'s tier as BLIM-B37 states it, or have the owner accept a stated exception for text and voice and word BLIM-B13, BLIM-B30 and BLIM-AC9 to match.
- BLIM-AC9 and BLIM-AC21 vary only the researcher's model. They are left so: a passing run of their script with the brain on Haiku would not show that the bound holds.

## Limits to name in the pull request

- The researcher's model object keeps the answering model's profile, its context window included. Both priced models have the same window today.

## Follow-up work

- The month's spending alert (`src/homespeaker/telegram/watch.py`) still adds up its own sum: the lower Haiku 5.5 prices, every input token at the input price and no web searches. It should use `homespeaker.costs`. `telegram/` is left untouched in this change because other work is changing it.

## Specs checked outside the plan's front matter

None of these is made false by the change: `overview.spec.md` (Purpose, SYS-B1), `brain-tasks.spec.md`, `brain-client.spec.md`, `voice-hand-over.spec.md` (HAND-B22, HAND-B23; a voice question has no researcher), `text-agent.spec.md` (AGT-B4, AGT-B16), `trace-store.spec.md`, `question-cases.spec.md`, `case-check-evaluation.spec.md`, `telegram-bot.spec.md`, `voice-gateway.spec.md` and `weather-forecast.spec.md`.
