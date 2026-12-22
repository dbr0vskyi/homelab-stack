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
| AC 8 | done | `tests/test_telegram_bot.py::test_a_running_bot_tells_the_owner_of_a_passed_amount_once` |
| AC 9 | done | `tests/test_journal.py::test_a_spoken_turn_adds_one_entry_without_its_words` |
| AC 10 | done | `tests/test_telegram_bot.py::test_a_question_leaves_no_words_in_the_log` |
| AC 11 | done | `tests/test_gateway_compose.py::test_the_telegram_service_is_optional_bounded_and_closed` |
| AC 12 | open | `tests/test_telegram_bot.py::test_the_accounts_that_wrote_are_listed` |
| AC 13 | done | `tests/test_trams_timetable.py::test_two_refreshes_at_once_never_show_a_half_written_file` |

## Verification

Every row of the plan is marked. The gate runs the commands of the plan after the session, and its result is the evidence. The visit after the review changed this report only. In the visit before it, the preview (`tempergraph self-check`) could not run (`the engine is not installed`). Seen in the sessions, which also ran `ruff check` and `ruff format --check` on the two test files changed last and `uv run mypy`, all clean:

| Command of the plan | Seen in the runs of the steps |
|---|---|
| `uv run pytest tests/test_telegram_bot.py` | passed in the last visit, 58 passed together with `test_gateway_compose.py` |
| `uv run pytest tests/test_telegram_watch.py` | passed in phase 2 |
| `uv run pytest tests/test_journal.py` | passed in phase 1 |
| `uv run pytest tests/test_gateway_compose.py` | passed in the last visit, with the bot's file |
| `uv run pytest tests/test_trams_timetable.py` | 84 passed in phase 5 |
| `uv run pytest tests/test_outbox.py tests/test_settings.py tests/test_cli.py` | `test_outbox.py` passed in phase 4; the other two passed in an earlier visit |
| The other commands of the plan, `make check` among them | not run by a session |

The earlier visit that built the changes saw these:

- The tests of rows 1.1, 1.2, 2.1 and 4.1 failed before their code changes. The other test rows guard existing behaviour.
- Phase 5's five test files (`test_telegram_bot.py`, `test_gateway_compose.py`, `test_settings.py`, `test_cli.py` and `test_trams_timetable.py`): 189 passed.

## Specs read for changes outside the plan

The specs outside the plan's front matter (`agent-evaluation`, `dev-checks`, `evaluation`, `speaker-setup`, `speaker-voice` and `text-agent`) were searched for what the four changed source files give to someone outside: the journal, the alerts, the warning about prices, the outbox and a failed turn. The behaviours found (AEV-B18, EVAL-B32 and AGT-B26) stay true. In the plan's own specs, TURN-B15 and TURN-B20 were read against the change of `gateway/turn.py` and stay true.

## Deviations

- Review finding 1 (criterion 12, TGB-B15) is not resolved, and AC 12 is `open`. `--list-accounts` reads one batch of at most 100 waiting updates, the oldest first, so an account whose messages all come later is not printed. No code change makes TGB-B15 true: Telegram confirms every update below the `offset` of a later request, so reading further would leave those texts unanswered (TGB-B22). The plan's line "`--list-accounts` beyond the first batch: no row" rests on a behaviour that promises each account. What is needed: discovery limits TGB-B15 to the accounts among the 100 oldest waiting messages and states that the command says when its list may be cut short (it read 100); then the plan adds the test, the change to `list_accounts` and, if wanted, a line in the setup guide.
- Phases 1 to 5, after the plan came back from the plan step: most rows were marked again because their change was already in its file from an earlier visit. No source or test file changed, so no test was seen failing in that pass.
- Phase 4: the rows were marked again instead of being returned as `UPSTREAM expand`, since their marks appear to have been cleared only because the test files changed after marking.
- `src/homespeaker/gateway/turn.py`: the cut of the failure's cause before the first colon moved into a small helper, `_kind`, used by the agent stage and `Turn.settle`, so the rule is written once.
- `tests/test_telegram_watch.py`: the test helper `Home._send` was renamed to `send`, to use it again.
- `src/homespeaker/telegram/watch.py`: a comment in `_save` that said "every minute" was reworded too.
- Rows 5.9 to 5.11: the fake `docker` of the existing test of the gateway's setup script moved into a shared helper, `run_setup`.
- Row 5.7 searches the text of the setup guide, as the plan states.
- After a later review: one test beyond the plan's rows, in `tests/test_telegram_bot.py`, runs `homespeaker telegram` and reads that a passed spending amount reaches the owner once, also across a restart, since no test failed when the bot stopped starting its alerts or sent them to another account. The rejected-token test now asks for the name `TELEGRAM_BOT_TOKEN` (row 3.16), and the setup-start test also tries the value `yes` (row 5.10). No source file changed and the new test was not seen failing.
- After a review of the tests: the test of OUT-AC6 refuses only the first send, so a bot that goes on past a failed message fails it. `TGB-AC11` left the comment of the spoken-turn test (row 3.20 proves it) and `TGB-AC16` left the outbox order test (row 4.4 proves it). The test of TGB-AC10 expects the alert at the very next check.
- After the phases, the comments of the tests that carry the task's criteria gained their ids (`AC 1` to `AC 13`), in the test files the plan's rows name. No test's code changed.
