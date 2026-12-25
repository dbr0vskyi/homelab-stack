# Code report: conversation-feedback

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_gateway_reading.py::test_answered_turns_are_read_after_the_quiet_time_and_a_turn_under_way_holds_it_off` |
| AC 2 | done | `tests/test_telegram_bot.py::test_only_answered_texts_join_the_conversation` |
| AC 3 | done | `tests/test_gateway_reading.py::test_an_answer_that_a_wake_word_cuts_short_is_read_as_interrupted` |
| AC 4 | done | `tests/test_gateway_reading.py::test_only_the_answer_with_a_finding_is_kept` |
| AC 5 | done | `tests/test_gateway_reading.py::test_only_the_answer_with_a_finding_is_kept` |
| AC 6 | done | `tests/test_gateway_reading.py::test_only_the_answer_with_a_finding_is_kept` |
| AC 7 | done | `tests/test_gateway_reading.py::test_the_gateway_deletes_old_findings_and_no_other_answer` |
| AC 8 | done | `tests/test_gateway_reading.py::test_a_question_is_answered_while_a_reading_waits_and_a_stop_does_not_wait` |
| AC 9 | done | `tests/test_gateway_reading.py::test_only_the_answer_with_a_finding_is_kept` |
| AC 10 | done | `tests/test_telegram_bot.py::test_answers_and_a_late_answer_are_read_and_their_findings_kept` |
| AC 11 | done | `tests/test_gateway_reading.py::test_with_no_answers_kept_no_conversation_is_read` |
| AC 12 | done | `tests/test_conversation_reading_evaluation.py::test_reading_eval_lists_wrong_and_missed_bad_verdicts_apart` |
| AC 13 | done | `tests/test_conversation_reading.py::test_the_setup_guide_says_what_a_reading_sends_keeps_and_costs` |

## Verification

The plan's commands are `uv run pytest` and `make check`. In the visit that built the rows, the first preview was stopped by the session's time limit and gave no result. The second failed both commands on the same two tests (2 failed, 3860 passed): `tests/test_gateway_sessions.py::test_the_turns_of_one_conversation_are_one_session` and `tests/test_gateway_hand_over.py::test_the_brain_is_told_the_conversations_session`. Both were fixed (see Deviations). The visit after the first review changed tests and this report only. The visit after the second review changed source and tests (see Deviations). A preview runs after this report, and the gate runs both commands itself.

Plain runs:

- Phase 1: `tests/test_answer_findings.py`, `tests/test_marked_answers.py`, `tests/test_answer_buttons.py`: 147 passed
- Phase 2: `tests/test_answer_findings.py`: 34 passed
- Phase 3: `tests/test_journal.py`, `tests/test_telegram_watch.py`: 61 passed
- Phase 4: `tests/test_conversation_reading.py`, `tests/test_prompts.py`, `tests/test_prompts_sent.py`, `tests/test_brain_suites.py`: 89 passed
- Phase 5: `tests/test_conversation_reading.py`: 40 passed
- Phase 6: `tests/test_gateway_reading.py`, `tests/test_gateway_memory.py`: 35 passed
- Phase 7: `tests/test_telegram_bot.py`, `tests/test_answer_buttons.py`, `tests/test_brain_tasks.py`, `tests/test_brain_service.py`: 258 passed
- Phase 8: `tests/test_conversation_reading_evaluation.py`: 13 passed; the real model was not called
- Phase 9: `tests/test_conversation_reading.py`, `tests/test_marked_answers.py`, `tests/test_prompts_guide.py`, `tests/test_conversation_reading_evaluation.py`: 117 passed
- Last visit: `tests/test_conversation_reading_evaluation.py`: 14 passed; `tests/test_gateway_reading.py`: 10 passed; `uv run mypy` clean; ruff check and format check clean on those two files
- After the second preview: `tests/test_gateway_sessions.py`, `tests/test_gateway_hand_over.py`: 59 passed; `uv run mypy` clean; ruff check and format check clean on those two files
- After the review: `tests/test_telegram_bot.py`, `tests/test_conversation_reading.py`, `tests/test_conversation_reading_evaluation.py`, `tests/test_marked_answers.py`, `tests/test_answer_findings.py`: 238 passed; the new test of a chat's 30 minutes passed 10 times alone and 10 times beside other test files; `uv run mypy` clean; ruff check and format check clean on `tests/`
- After the second review: the three cases of a late notice failed first (the conversation was never read); then `tests/test_telegram_bot.py`, `tests/test_conversation_reading.py`, `tests/test_brain_service.py`, `tests/test_brain_tasks.py`: 239 passed; the new and extended bot tests passed in three further runs; `uv run mypy` clean; ruff check and format check clean on `src/` and `tests/`
- After the first preview of that visit: it failed `test_no_other_program_loads_the_agents_libraries` in both commands, because the bot imported from `brain/web_addresses.py` (fixed, see Deviations), and in `make check` also `test_a_service_that_cannot_answer_ends_in_time[silent]` (`tests/test_weather_tool.py`), a timing test of code that this change does not touch; then `tests/test_brain_client.py`, `tests/test_brain_web_addresses.py`, `tests/test_brain_tasks.py`, `tests/test_telegram_bot.py`, `tests/test_weather_tool.py`: 671 passed; `uv run mypy` clean; ruff check and format check clean on `src/` and `tests/`
- Visit on a person's four points: the two cases of the cut-short test failed first (`spoken` held the whole answer). The tests of the bot's start with 0 days and of a late answer without details passed against the code as it was, so the code was broken on purpose and put back: a start that tidied without `at_start`, a detail-less message that joined the conversation and one that released its text each failed them. Then `tests/test_gateway_reading.py`, `tests/test_telegram_bot.py`, `tests/test_answer_buttons.py`, `tests/test_gateway_memory.py`, `tests/test_conversation_reading.py`: 239 passed; the new tests 10 times each beside another test run: 50 passed; `uv run mypy` clean; ruff check and format check clean on `src/` and `tests/`
- After the third review (the quiet time): the new tests of a failed turn, a `say` turn, a failed text, a command and a photo failed first (the earlier exchanges were read alone); then `tests/test_conversation_reading.py`, `tests/test_gateway_reading.py`, `tests/test_telegram_bot.py`, `tests/test_brain_service.py`, `tests/test_brain_tasks.py`, `tests/test_brain_web_addresses.py`: 703 passed; `uv run mypy` clean; ruff check and format check clean on `src/` and `tests/`. The test of a text whose answer will not come is removed with the mechanism that it proved; the new test of a failed text and the test of a late answer without details cover the case

## Deviations

- The plan and the discovery output it rests on are wrong about what restarts the quiet time (section 0, "The package"; the hand-off's U6, default a, which no person answered). Criterion 1 ends a conversation "without a further turn" or "message", and ranks above them. Every turn at the speaker, a failed one, words of ending and a `say` turn included, and every text, command, photo or other content of an approved account now starts the quiet time anew when it comes, whether or not it adds an exchange. What Telegram itself writes about a chat, such as that a message was pinned, does not count.
  - `Readings` has `heard(key)` and `join(key, exchange)` only. The tokens, `begin`, `release`, `await_late`, `give_up` and the bot's matching of notices changed nothing any more and are removed (rows 5.2, 6.4, 6.5 and 7.5 describe them). `brain/web_addresses.py`, which no row names, is as on main again, and `brain/service.py` differs from main by the task lead only.
  - READ-B5, READ-B6 and READ-B31 are reworded to say this; the plan does not name these edits. Every criterion is unchanged.
- A late answer whose details could not be kept or read (OUT-B16, OUT-B17) cannot be told from a reminder. It joins no conversation and restarts no quiet time, so the conversation ends 30 minutes after the text that it answers arrived (READ-B30, READ-B31).
- Spec edits that the plan does not name, asked for by a person:
  - `marked-answers.spec.md`: MARK-B44 and MARK-AC28 are new. `spoken` of an answer that a wake word cut short holds only the sentences sent whole; before, the code kept the whole answer. `gateway/turn.py` (row 6.4 file) counts them. FIND-B2 in `answer-findings.spec.md` links the new behaviour.
  - `conversation-reading.spec.md`: READ-B30, READ-B31 and READ-AC17 are new; READ-B2 and READ-AC2 now say that a late answer joins with its details; READ-B24 lost the word "because".
- One behaviour sentence on main still holds a reason and was left as it is, since this task does not change it: the one on link previews in `telegram-bot.spec.md`.
- FIND-AC6 for the bot: `tests/test_answer_buttons.py::test_with_zero_days_a_start_of_the_bot_deletes_the_unmarked_findings` (row 1.3 file) runs the bot itself.
- READ-AC14: the bot test of findings (row 7.1) now also asserts that the chat gets the answers only, that the day's run of the next morning opens no issue and says no word of the reading, and that no log line above DEBUG holds one.

- `tests/test_gateway_sessions.py` and `tests/test_gateway_hand_over.py`, named by no row: one test in each moves the clock past the quiet time, so a reading took one of the fake model's scripted replies. Each now sets `SPEAKER_CASE_DAYS=0`, as section 0 of the plan says for such tests; what they assert is unchanged.

- `src/homespeaker/marked/store.py`: the warning for a failed write now reads "A change to an answer cannot be kept", since it covers findings too.
- The second finding of the last review (not blocking) is left as it is: in a home without the bot, nothing deletes by age what an interrupted write of a spoken finding leaves, as section 0 of the plan says (FIND-B9, MARK-B39).
- The tick interval is the public `held.TICK_SECONDS`. The plan says no test waits for real time, but one test of `Readings` and the bot tests shorten the tick (the bot tests also the chat's quiet time) and wait for a real tick.
- The test of TGB-AC45 is renamed to `test_the_bot_asks_claude_for_checks_and_readings_only`.
- A blank answer, of which Telegram takes nothing, joins no conversation.
- A case's `sort` also accepts `corrected`, `asked again`, `interrupted` and `praised or complained`, so that missed `bad` verdicts are measured on more than thanks cases. A case needs at least 2 exchanges (READ-B8) and at most one expected verdict for each answer.
- Last visit, the test of row 9.4: it now also asks for `question`, `answer` and `verdict`, and reads only the "Conversation cases" section of `evals/README.md` (an open note of the previous review).
- Last visit, `tests/test_gateway_reading.py` (row 6.1): one test now also proves AC 4, AC 5, AC 9 and AC 10 through the speaker, and another carries AC 8, so that each row above names a test that starts at a public entry point.
- After the review, tests that asserted less than their criterion:
  - READ-AC8: the test now asks for the sentences that silence and a change of topic are no sign.
  - READ-AC1 in a chat (row 7.1): the test of the constant is replaced by one that runs the bot and shows that a conversation is still open one second short of 30 minutes and is read after them. It gives the bot's `Readings` a clock of the test, by replacing `bot.Readings` with the same class and that clock.
  - ALR-AC7 (row 9.1): the id moved from the test of the setup guide to the test of a reading's journal entry, which now also reads the spending alert.
  - RDEV-AC4 (row 9.4): the test of `evals/README.md` no longer carries the id; the test of the report's lines in the same file does.
  - MARK-AC14 (row 1.2): the test now also shows a young answer without a finding deleted with 0 days.
  - MARK-AC27 (row 2.1): the test now asserts that `marked delete` removed the mark and left the finding.

## Specs outside the plan that were read

No behaviour found false. Searched `docs/specs/` for the commands, files, fields and messages of the changed source files, and read the matching lines of these specs:

- `weather-forecast.spec.md` (FCST-B10): it is about the forecast's own cache. A kept answer holding a tool's result is not that cache.
- `conversation-memory.spec.md` (CONV-B6): the agent's memory still writes no file; the reading holds its own exchanges.
- `follow-up-turn.spec.md`: speech not meant for the speaker joins no conversation.
- `voice-hand-over.spec.md`, `brain-client.spec.md`, `brain-tasks.spec.md`, `brain-records.spec.md`, `outbox.spec.md`, `case-store.spec.md`, `question-cases.spec.md`, `feature-requests.spec.md`, `text-agent.spec.md`: unaffected.
- `overview.spec.md`: already names the three new specs.
