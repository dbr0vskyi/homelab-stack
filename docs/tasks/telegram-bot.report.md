# Code report: telegram-bot

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_telegram_bot.py::test_an_approved_account_gets_the_whole_answer` |
| AC 2 | done | `tests/test_telegram_bot.py::test_strangers_and_groups_get_nothing` |
| AC 3 | done | `tests/test_telegram_bot.py::test_the_bot_only_makes_requests` |
| AC 4 | done | `tests/test_telegram_bot.py::test_messages_of_the_outbox_arrive_once_in_order` |
| AC 5 | done | `tests/test_telegram_bot.py::test_a_long_answer_holds_up_only_its_own_chat` |
| AC 6 | done | `tests/test_telegram_watch.py::test_an_outage_is_told_once_and_so_is_its_end` |
| AC 7 | done | `tests/test_telegram_watch.py::test_yesterdays_errors_are_told_once_after_nine` |
| AC 8 | done | `tests/test_telegram_watch.py::test_each_amount_is_told_once_a_month_and_only_the_highest_passed` |
| AC 9 | done | `tests/test_journal.py::test_a_spoken_turn_adds_one_entry_without_its_words` |
| AC 10 | done | `tests/test_telegram_bot.py::test_a_question_leaves_no_words_in_the_log` |
| AC 11 | done | `tests/test_gateway_compose.py::test_the_telegram_service_is_optional_bounded_and_closed` |
| AC 12 | done | `tests/test_telegram_bot.py::test_the_accounts_that_wrote_are_listed` |
| AC 13 | done | `tests/test_trams_timetable.py::test_two_refreshes_at_once_never_show_a_half_written_file` |

## Verification

**The plan's verification commands, `make check` among them, were not run as listed.** The preview (`tempergraph self-check`) exited 127 with `the engine is not installed` and ran nothing, so their first run on this tree is the gate's.

After the review's findings on the tests were fixed, `uv run pytest tests/test_telegram_bot.py tests/test_telegram_watch.py tests/test_journal.py tests/test_outbox.py` gave 80 passed. `uv run ruff check src tests`, `uv run ruff format --check src tests` and `uv run mypy` passed.

The results below are the five phases' own runs of their test files.

- Phase 1: `tests/test_journal.py` and `tests/test_telegram_bot.py`, 29 passed; the tests of rows 1.1 and 1.2 failed before the code change. `mypy`, `ruff check` and `ruff format --check` clean.
- Phase 2: `tests/test_telegram_watch.py` and `tests/test_telegram_bot.py`, 32 passed; only the test of row 2.1 failed before the code change, the others guard existing behaviour.
- Phase 3: `tests/test_telegram_bot.py`, 34 passed, on the first run, as every row proves existing behaviour. `ruff check`, `ruff format --check` and `mypy` clean.
- Phase 4: `tests/test_telegram_bot.py` and `tests/test_outbox.py`, 45 passed; the test of row 4.1 failed before the change of `_parts`. `mypy`, `ruff check` and `ruff format --check` clean on the changed files.
- Phase 5: `tests/test_telegram_bot.py`, `tests/test_gateway_compose.py`, `tests/test_settings.py`, `tests/test_cli.py` and `tests/test_trams_timetable.py`, 189 passed; the guard tests passed on their first run. `ruff check`, `ruff format --check` and `mypy` clean.

## Specs read for changes outside the plan

The specs outside the plan's front matter (`agent-evaluation`, `dev-checks`, `evaluation`, `speaker-setup`, `speaker-voice` and `text-agent`) were searched for what the four changed source files give to someone outside: the journal, the alerts, the warning about prices, the outbox and a failed turn. The behaviours found (AEV-B18, EVAL-B32 and AGT-B26) stay true. In the plan's own specs, TURN-B15 and TURN-B20 were read against the change of `gateway/turn.py` and stay true.

## Deviations

- Row 3.15: the plan is at fault. It has a test in `tests/test_telegram_bot.py` prove TGB-AC4, which `telegram-bot.spec.md` states as the Compose service's ports, profile, memory limit and secrets. A test of the bot's requests to Telegram cannot assert that, so `test_the_bot_only_makes_requests` carries `TGB-B4` and `AC 3` only. TGB-AC4 is carried by the test of row 5.12 in `tests/test_gateway_compose.py`. The row should prove `AC 3`.
- After the review: the test of OUT-AC6 refuses only the first send, so a bot that goes on past a failed message now fails it. `TGB-AC11` left the comment of the spoken-turn test (row 3.20 proves it) and `TGB-AC16` left the outbox order test (row 4.4 proves it). The test of TGB-AC10 now expects the alert at the very next check.
- `src/homespeaker/gateway/turn.py`: the cut of the failure's cause before the first colon moved into a small helper, `_kind`, used by the agent stage and `Turn.settle`, so the rule is written once.
- `tests/test_telegram_watch.py`: the test helper `Home._send` was renamed to `send`, to use it again.
- `src/homespeaker/telegram/watch.py`: a comment in `_save` that said "every minute" was reworded too.
- Row 3.5 replaces `homespeaker.voice.stages.default_tools`, not `agent.default_tools`: `stages` imports the function by name, so replacing it in `agent` has no effect.
- Row 4.1: `FakeTelegram` now refuses a blank text in every test, as the row asks, and it gained `failing_sends` for row 4.7.
- Rows 5.9 to 5.11: the fake `docker` of the existing test of the gateway's setup script moved into a shared helper, `run_setup`.
- Row 5.7 searches the text of the setup guide, as the plan states.
- After the phases, the comments of the tests that carry the task's criteria gained their ids (`AC 1` to `AC 13`), in the test files the plan's rows name. No test's code changed.
