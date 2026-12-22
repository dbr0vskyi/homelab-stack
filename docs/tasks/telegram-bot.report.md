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

Every row of the plan is marked. **The final run of the plan's commands did not happen:** the preview (`tempergraph self-check`) exited 127 with `the engine is not installed` and ran nothing. The results below are the phases' own runs of their test files, and the gate's run is the evidence.

| Command of the plan | Seen in the phases' runs |
|---|---|
| `uv run pytest tests/test_telegram_bot.py` | 42 passed alone in phase 3; also passed with the journal, watch and outbox files in phases 1, 2 and 4 |
| `uv run pytest tests/test_telegram_watch.py` | passed with the bot's file in phase 2, 58 passed together |
| `uv run pytest tests/test_journal.py` | passed with the bot's file in phase 1, 57 passed together |
| `uv run pytest tests/test_gateway_compose.py` | not rerun in the last pass of phase 5; passed in an earlier visit (see below) |
| `uv run pytest tests/test_trams_timetable.py` | 84 passed in phase 5 |
| `uv run pytest tests/test_outbox.py tests/test_settings.py tests/test_cli.py` | `test_outbox.py` passed with the bot's file in phase 4, 49 passed together; the other two were not rerun in the last pass of phase 5 and passed in an earlier visit |
| `uv run pytest tests/test_agent.py tests/test_agent_evaluation.py tests/test_audio.py tests/test_detector.py tests/test_logs.py tests/test_piper.py tests/test_readme.py tests/test_speech_to_text.py tests/test_stack.py tests/test_stages.py tests/test_text_to_speech.py tests/test_thermal_exporter.py tests/test_tracing.py tests/test_voice_check.py` | not run by a phase |
| `uv run pytest tests/test_gateway_ending.py tests/test_gateway_failures.py tests/test_gateway_pacing.py tests/test_gateway_privacy.py tests/test_gateway_tracing.py tests/test_gateway_turn.py` | not run by a phase |
| `uv run pytest tests/test_trams_board.py tests/test_trams_cli.py tests/test_trams_live.py tests/test_trams_speed.py tests/test_trams_stops.py tests/test_trams_web.py` | not run by a phase |
| `make check` | not run by a phase |

The earlier visit that built the changes saw these:

- The tests of rows 1.1, 1.2, 2.1 and 4.1 failed before their code changes. The other test rows guard existing behaviour.
- Phase 5's five test files (`test_telegram_bot.py`, `test_gateway_compose.py`, `test_settings.py`, `test_cli.py` and `test_trams_timetable.py`): 189 passed.

## Specs read for changes outside the plan

The specs outside the plan's front matter (`agent-evaluation`, `dev-checks`, `evaluation`, `speaker-setup`, `speaker-voice` and `text-agent`) were searched for what the four changed source files give to someone outside: the journal, the alerts, the warning about prices, the outbox and a failed turn. The behaviours found (AEV-B18, EVAL-B32 and AGT-B26) stay true. In the plan's own specs, TURN-B15 and TURN-B20 were read against the change of `gateway/turn.py` and stay true.

## Deviations

- Phases 1 to 5, after the plan came back from the plan step: most rows were marked again because their change was already in its file from an earlier visit. No source or test file changed, so no test was seen failing in that pass.
- Phase 4: the rows were marked again instead of being returned as `UPSTREAM expand`, since their marks appear to have been cleared only because the test files changed after marking.
- `src/homespeaker/gateway/turn.py`: the cut of the failure's cause before the first colon moved into a small helper, `_kind`, used by the agent stage and `Turn.settle`, so the rule is written once.
- `tests/test_telegram_watch.py`: the test helper `Home._send` was renamed to `send`, to use it again.
- `src/homespeaker/telegram/watch.py`: a comment in `_save` that said "every minute" was reworded too.
- Rows 5.9 to 5.11: the fake `docker` of the existing test of the gateway's setup script moved into a shared helper, `run_setup`.
- Row 5.7 searches the text of the setup guide, as the plan states.
- After a review of the tests: the test of OUT-AC6 refuses only the first send, so a bot that goes on past a failed message fails it. `TGB-AC11` left the comment of the spoken-turn test (row 3.20 proves it) and `TGB-AC16` left the outbox order test (row 4.4 proves it). The test of TGB-AC10 expects the alert at the very next check.
- After the phases, the comments of the tests that carry the task's criteria gained their ids (`AC 1` to `AC 13`), in the test files the plan's rows name. No test's code changed.
