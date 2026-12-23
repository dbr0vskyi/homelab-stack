# Code report: researcher-model

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_settings.py::test_described_model_is_the_default_or_the_one_set` |
| AC 2 | done | `tests/test_brain_agent.py::test_a_long_conversation_is_summarized_and_each_request_names_its_model` |
| AC 3 | done | `tests/test_brain_agent.py::test_the_researcher_is_asked_the_way_the_answering_model_is` |
| AC 4 | done | `tests/test_brain_records.py::test_every_record_names_the_model_that_the_request_asked_for` |
| AC 5 | done | `tests/test_agent_evaluation.py::test_the_report_counts_a_long_call_alone_at_the_long_prices` |
| AC 6 | done | `tests/test_brain_limits.py::test_billed_at_the_most_a_run_stays_within_its_spending_and_still_answers` |
| AC 7 | done | `tests/test_brain_service.py::test_a_model_without_a_price_is_not_asked_and_reminders_are_still_sent` |
| AC 8 | done | `tests/test_brain_agent.py::test_research_stands_alone_and_only_its_report_is_kept` |
| AC 9 | done | `tests/test_brain_agent.py::test_research_stands_alone_and_only_its_report_is_kept` |

## Verification

The phases ran only the test files their rows name. Neither command of the plan was run by a phase. Both are run once after this report is written, and the gate's run is the evidence.

- `uv run pytest`: not run by the phases as a whole suite. Their last runs showed:
  - Phase 1: `tests/test_costs.py`, `tests/test_eval_report.py`, `tests/test_agent_evaluation.py` and `tests/test_telegram_watch.py`, 89 passed
  - Phase 2: `tests/test_settings.py`, `tests/test_brain_compose.py`, `tests/test_costs.py`, `tests/test_brain_agent.py`, `tests/test_brain_records.py` and `tests/test_brain_service.py`, 143 passed
  - Phase 3: `tests/test_brain_limits.py`, 68 passed; the 3 new or changed cases failed first
  - Phase 4: `tests/test_brain_agent.py`, 20 passed
- `make check`: not run by the phases. Phase 3 ran `ruff check` and the format check on the two files it changed, both clean.

## Deviations

- Rows 1.1 and 1.3: their tests and code were already in the files when phase 1 marked them, so phase 1 did not see the tests fail first.
- Rows 4.1 to 4.4: the tests were already in `tests/test_brain_agent.py` and phase 4 changed no source or test file, so they were not seen failing there. As the plan's rows ask, they check the wording of the researcher's instructions.
- Row 2.7: a plain HTTP 400 on a researcher's request fails the whole run. The run still answers only when the 400 says "prompt is too long", after which the built-in summarizer shortens the request and retries. That is reachable only with a smaller model window, so the test sets `SPEAKER_BRAIN_MODEL=claude-haiku-4-5`, puts a price for it into `PRICES` for the test, and leaves the researcher on its default.
- Rows 2.1 to 2.17, 3.2 to 3.6 and 4.1: the phases marked their tests with spec ids only. An earlier visit of the code step added the task's `AC <n>` to the comment above the tests that carry each criterion.
- Row 2.1: the described-model test reads what `homespeaker config` prints instead of calling `describe`, so that it starts at a public entry point.
- Row 2.6: the test also asserts which model each of the two requests names. With both settings on one model it asserts every field of the researcher's request but its system text and messages, the two web tools included, so that it proves criterion 3.

## Limits to name in the pull request

- Row 3.11: on a model with long prices (`claude-haiku-5-5`), the send check counts a request that can use the web, and the closing request after it, at the long prices, also when it is estimated at 100,000 input tokens or fewer. The most a request can cost (BLIM-B37) is unchanged; this is money kept free beside it, because the API's count of a web request adds up its passes and the sum can then take the long prices. A run near its bound on Haiku therefore closes somewhat earlier, by at most about 0.12 dollars by the plan's figure.
- The test of row 3.10 holds the edge of the bound with the brain on Haiku for a voice question and a text message. It does not run a background task or a message with its two tasks there; the same code holds a task as a text message. BLIM-AC9 and BLIM-AC21 billed at the most vary only the researcher's model.
- The researcher's model object keeps the answering model's profile, its context window included. Both priced models have the same window today.

## Follow-up work

- The month's spending alert (`src/homespeaker/telegram/watch.py`) still adds up its own sum: the lower Haiku 5.5 prices, every input token at the input price and no web searches. It should use `homespeaker.costs`. `telegram/` is left untouched in this change because other work is changing it.

## Specs checked outside the plan's front matter

None of these is made false by the change: `overview.spec.md` (Purpose, SYS-B1), `brain-tasks.spec.md`, `brain-client.spec.md`, `voice-hand-over.spec.md` (HAND-B22, HAND-B23; a voice question has no researcher), `text-agent.spec.md` (AGT-B4, AGT-B16), `trace-store.spec.md`, `question-cases.spec.md`, `case-check-evaluation.spec.md`, `telegram-bot.spec.md`, `voice-gateway.spec.md` and `weather-forecast.spec.md`.

For rows 3.10 and 3.11 the spec folder was searched again for the spending bounds, the closing request and the two model settings. Outside the front matter only `brain-tasks.spec.md` matched, and its matching lines still hold.
