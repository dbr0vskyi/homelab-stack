# Code report: telegram-bot-delivery

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_telegram_bot.py::test_a_refused_message_is_dropped_and_the_later_ones_are_sent` |
| AC 2 | done | `tests/test_telegram_bot.py::test_a_message_left_while_another_chat_waits_is_sent` |
| AC 3 | done | `tests/test_telegram_bot.py::test_a_refused_message_is_dropped_and_the_later_ones_are_sent` |
| AC 4 | done | `tests/test_gateway_compose.py::test_a_stop_of_the_telegram_service_leaves_time_for_an_answer` |
| AC 5 | done | `tests/test_outbox.py::test_the_tests_name_the_specs_that_own_their_behaviours` |
| AC 6 | done | `tests/test_journal.py::test_a_slow_journal_write_holds_up_no_next_spoken_turn` |
| AC 7 | done | `tests/test_telegram_bot.py::test_a_listed_text_is_still_answered` |

## Verification

What the phases' own test runs showed:

- `uv run pytest tests/test_telegram_bot.py`: with the phase 1 tests and the old delivery, 8 failed and 46 passed; after the change, 54 passed.
- `uv run pytest tests/test_telegram_bot.py tests/test_gateway_compose.py`: before the grace period was added, 1 failed (the grace period test) and 72 passed; after it, 73 passed. The guard tests of the stop and of the listing passed before any change to the service.
- `uv run pytest tests/test_journal.py tests/test_outbox.py`: before the first line of `tests/test_telegram_watch.py` was changed, 1 failed (the test of AC 5) and 23 passed.
- `uv run pytest tests/test_journal.py tests/test_outbox.py tests/test_telegram_watch.py`: 40 passed.
- `uv run pytest tests/test_telegram_bot.py`, after the case ids of the AC 2 test were written with hyphens in place of spaces: 57 passed.
- `uv run pytest tests/test_telegram_bot.py`, after the OUT-AC12 test got a third part: 57 passed.
- `uv run ruff check`, `uv run ruff format --check` and `uv run mypy` each passed after the last code change.
- `tests/test_stack.py` and `make check` were not run. The preview (`tempergraph self-check`) exits 127 here with `tempergraph: the engine is not installed`.

## Deviations

- Row 1.1, case (b): the refused long message has three parts, not two, and its second part is refused, so the test can show that no later part is sent (OUT-AC12).

## Specs checked outside the plan

`docs/specs/overview.spec.md`, `docs/specs/settings.spec.md`, `docs/specs/voice-gateway.spec.md` and `docs/specs/conversation-memory.spec.md` were searched for what `src/homespeaker/telegram/bot.py` and the `telegram` service of `docker-compose.yml` give to someone outside. No behaviour found there is made false by this change.

## Notes

- No test sends the bot an answer that names a new chat number (`ChatMigrated`); the code drops such a message with the other refusals, as row 1.2 states.
