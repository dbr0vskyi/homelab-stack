# Code report: telegram-smart-agent-2

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_telegram_bot.py::test_an_approved_account_gets_the_whole_answer` |
| AC 2 | done | `tests/test_telegram_bot.py::test_a_question_the_brain_cannot_answer_gets_its_sentence` |
| AC 3 | done | `tests/test_telegram_bot.py::test_each_reply_that_is_not_pending_adds_one_entry` |
| AC 4 | done | `tests/test_telegram_watch.py::test_the_alert_counts_cached_tokens_long_prompts_and_searches` |
| AC 5 | done | `tests/test_telegram_bot.py::test_the_bot_asks_claude_for_the_check_only` |
| AC 6 | done | `tests/test_telegram_bot.py::test_the_result_of_a_pending_reply_arrives_through_the_outbox` |
| AC 7 | done | `tests/test_gateway_compose.py::test_the_setup_guide_says_the_bot_needs_the_smart_agent_and_what_the_alerts_count` |
| AC 8 | done | `tests/test_unanswered_telegram.py::test_a_reply_that_names_a_failure_is_a_case_without_a_check` |
| AC 9 | done | `tests/test_telegram_bot.py::test_the_bots_text_agent_is_gone` |

## Verification

The phases ran only the test files of their rows:

- Phase 1: `tests/test_telegram_bot.py`, `tests/test_unanswered_telegram.py`, `tests/test_brain_service.py`, `tests/test_stages.py` and `tests/test_tracing.py` passed, as did `ruff check`, `ruff format --check` and `mypy`.
- Phase 2: `tests/test_telegram_watch.py` and `tests/test_telegram_bot.py` showed 2 expected failures before the code change and 92 passes after it.
- Phase 3: `tests/test_gateway_compose.py` and `tests/test_trace_store.py` passed, 36 tests, as did `ruff check` and `ruff format --check` on both.

After the phases, the comments that carry the criterion ids of the AC 2 and AC 8 tests were moved to directly above the `def` lines, as a gate finding named both rows; `uv run pytest tests/test_telegram_bot.py tests/test_unanswered_telegram.py` then passed, 85 tests.

The gate's `make check` then failed on one line of 102 characters in `src/homespeaker/telegram/watch.py`, which is now wrapped. After that, `uv run ruff check`, `uv run ruff format --check` and `uv run mypy` passed, and `tests/test_telegram_watch.py` passed, 23 tests.

A later visit corrected `tests/test_telegram_bot.py` on a person's feedback: the ids `JRN-AC20` and `JRN-AC21` now sit on the tests that prove them, and the test of `TGB-AC5` asserts each reply's exact sentence. After that, `uv run pytest tests/test_telegram_bot.py` passed, 69 tests, and `uv run ruff check`, `uv run ruff format --check` and `uv run mypy` passed.

The next visit fixed the rejected finding and the two earlier review notes in `tests/test_telegram_bot.py`: `TGB-AC42` now sits only on the stop test, which sends SIGTERM during an answer; that test now also asserts each entry's failed stage, cause and number of model calls; and criterion comments that stood above a decorator now stand directly above their `def`. After that, `uv run pytest tests/test_telegram_bot.py` passed, 69 tests, and `uv run ruff check`, `uv run ruff format --check` and `uv run mypy` passed.

The code step did not run the plan's two commands, `make check` and the `uv run pytest` run over the listed test files, as plain commands. Their evidence is the gate's own run, not this report. The wording fix in `README.md` was made after the phases' runs.

## Deviations

- Row 1.3 and the other bot tests: `FakeTelegram` got a `done` condition with a 10 second deadline, which `Until` now uses, so that a failing test cannot hang.
- Row 1.2: the case of TGB-AC5 with no brain starts the fake brain during the run, after the first reply, to show that the same bot answers the next question.
- Row 1.13: the phase left `src/homespeaker/telegram/brain.py` empty for the workflow to delete.
- Row 3.7: the `telegram` service's comment "Only makes requests to Telegram and Claude" was also corrected, to name GitHub and the smart agent's socket (a note of an earlier review).
- The repeated commands of the plan's proof table, noted by an earlier review, are unchanged, as no row covers them.
- Row 3.10: `README.md` says "the smart agent" where it said "that larger agent" (a note of the last review).

## Specs outside the plan

Searched for what the changed files give to someone outside (the bot, its service, the alert and the settings they name), and read the lines found in `ability-issues.spec.md`, `agent-evaluation.spec.md`, `brain.spec.md`, `brain-limits.spec.md`, `case-store.spec.md`, `outbox.spec.md` and `settings.spec.md`. The change makes none of them false.
