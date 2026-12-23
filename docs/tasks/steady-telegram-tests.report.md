# Code report: steady-telegram-tests

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_unanswered_telegram.py::test_the_hour_changes_no_message_of_a_test_of_the_bot` |
| AC 2 | done | `tests/test_unanswered_telegram.py::test_the_hour_changes_no_message_of_a_test_of_the_bot` |
| AC 3 | done | `tests/test_telegram_bot.py::test_a_running_bot_tells_the_owner_of_a_passed_amount_once` |

## Verification

The phases' own test runs:

- `uv run pytest tests/test_unanswered_telegram.py -k the_hour_changes_no_message`, before row 1.3: the 08:00 case passed and the 10:00 case failed, because the bot also sent the message about cases
- `uv run pytest tests/test_unanswered_telegram.py tests/test_telegram_bot.py`: passed, 89 tests
- `uv run pytest tests/test_telegram_watch.py tests/test_unanswered_issues.py`: passed, 71 tests. The tests of rows 2.1 and 2.2 pin what the bot already does, so they were not seen failing
- `uv run pytest tests/test_unanswered_telegram.py tests/test_telegram_bot.py tests/test_telegram_watch.py tests/test_unanswered_issues.py --clock 08:00 --clock 10:00`: 319 passed, 1 failed (see Deviations)
- `uv run pytest tests/test_unanswered_telegram.py --clock 08:00 --clock 10:00`, after the fix: passed, 38 tests
- `uv run ruff check`, `uv run ruff format --check` and `uv run mypy`, after the fix: passed
- `uv run pytest tests/test_telegram_bot.py --clock 08:00 --clock 10:00`, after `DEV-AC11` was named on the test of row 1.2: passed, 140 tests
- The tests `test_the_hour_changes_no_message_of_a_test_of_the_bot` and `test_a_running_bot_tells_the_owner_of_a_passed_amount_once`, each run at least 10 times with `--clock` repeated, while the run above was also under way: passed, 30 runs

The plan's commands were not run by this step, because the preview could not start (`tempergraph: the engine is not installed`). They are left to the gate:

- `uv run pytest tests/test_telegram_bot.py tests/test_telegram_watch.py tests/test_unanswered_eval.py tests/test_unanswered_gateway.py tests/test_unanswered_hand_over.py tests/test_unanswered_issues.py tests/test_unanswered_notes.py tests/test_unanswered_store.py tests/test_unanswered_telegram.py --clock 08:00 --clock 10:00`
- `uv run pytest tests/conftest.py tests/fake_feeds.py tests/test_dev_checks.py tests/test_brain_records.py tests/test_costs.py tests/test_gateway_compose.py`
- `make check`

## Specs checked outside the plan

No file under `src/` changed. A search of `docs/specs/` for `pytest`, `conftest` and `--clock`, the names that the test setup gives, found nothing, so no spec outside the plan was read.

## Deviations

- Row 1.3 says that no other test changes, and `test_a_reply_that_names_a_failure_is_a_case_without_a_check` in `tests/test_unanswered_telegram.py` changed too. It built its fake brain in the parameter list, and the brain gives its reply once, so with two `--clock` hours (row 1.4) the second run got no reply and failed. The test now takes the reply as its parameter and builds the brain itself; its assertions are unchanged
- Step 9's preview did not run, so the plan's commands were not run once by this step