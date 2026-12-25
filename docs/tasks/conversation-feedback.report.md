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

The plan's commands are `uv run pytest` and `make check`. A preview runs both after this report, and the gate runs them itself. The real model was not called.

The phases' own runs:

- Phase 1: `tests/test_marked_answers.py`, `tests/test_answer_findings.py`, `tests/test_answer_buttons.py`: 160 passed; ruff check and format check clean on `tests/test_marked_answers.py`
- Phase 2: `tests/test_answer_findings.py`: 34 passed
- Phase 3: `tests/test_journal.py`, `tests/test_telegram_watch.py`: 61 passed
- Phase 4: `tests/test_conversation_reading.py`, `tests/test_prompts.py`, `tests/test_prompts_sent.py`, `tests/test_brain_suites.py`: 109 passed
- Phase 5: `tests/test_conversation_reading.py`: 40 passed; ruff check clean on the phase's files
- Phase 6: `tests/test_gateway_reading.py`, `tests/test_gateway_memory.py`, `tests/test_gateway_turn.py`: 46 passed
- Phase 7: `tests/test_telegram_bot.py`: 98 passed
- Phase 8: `tests/test_conversation_reading_evaluation.py`: 14 passed
- Phase 9: `tests/test_conversation_reading.py`, `tests/test_marked_answers.py`, `tests/test_prompts_guide.py`, `tests/test_conversation_reading_evaluation.py`: 118 passed

The join changed the plan's status and this report only.

## Deviations

- Tests not seen to fail first in the phases that marked their rows, because their code was already in the tree: rows 1.6 and 1.7, 2.1, 6.1, 8.1, 9.1, 9.2 and 9.4. Row 1.6's test was fixed in Phase 1: its new unfinished write is now stamped from the real clock, on which the command runs.
- Review finding 1 on `src/homespeaker/reading/held.py` (a turn or text that adds nothing restarted no quiet time, against criterion 1): resolved in the tree. Every turn at the speaker and every message of an approved account, Telegram's service messages included, calls `Readings.heard` when it arrives. The tests are `tests/test_gateway_reading.py::test_a_turn_that_adds_nothing_starts_the_quiet_time_anew` and `tests/test_telegram_bot.py::test_a_message_that_adds_nothing_starts_the_quiet_time_anew`.
- The hand-off's U6 (default a, which no person answered) says that only an exchange that joins restarts the quiet time. Criterion 1 ranks above it, and the plan, READ-B5, READ-B6 and the code follow the criterion. The rewording of READ-B5, READ-B6 and READ-B31 is not named by the plan.
- A late answer whose details could not be kept or read (OUT-B16, OUT-B17) cannot be told from a reminder. It joins no conversation and restarts no quiet time (READ-B30, READ-B31).
- Spec edits that the plan does not name, asked for by a person:
  - `marked-answers.spec.md`: MARK-B44 and MARK-AC28 are new. `spoken` of an answer that a wake word cut short holds only the sentences sent whole. FIND-B2 in `answer-findings.spec.md` links the new behaviour.
  - `conversation-reading.spec.md`: READ-B30, READ-B31 and READ-AC17 are new; READ-B2 and READ-AC2 say that a late answer joins with its details; READ-B24 lost the word "because".
- One behaviour sentence on main holds a reason and was left as it is, since this task does not change it: the one on link previews in `telegram-bot.spec.md`.
- `tests/test_gateway_sessions.py` and `tests/test_gateway_hand_over.py`, named by no row: one test in each moves the clock past the quiet time, so each sets `SPEAKER_CASE_DAYS=0`, as section 0 of the plan says for such tests. What they assert is unchanged.
- `src/homespeaker/marked/store.py`: the warning for a failed write reads "A change to an answer cannot be kept", since it covers findings too.
- Left as section 0 of the plan says (FIND-B9, MARK-B39): in a home without the bot, nothing deletes by age what an interrupted write of a spoken finding leaves.
- The tick interval is the public `held.TICK_SECONDS`. One test of `Readings` and the bot tests shorten it (the bot tests also the chat's quiet time) and wait for a real tick, although the plan says that only the tests of the ticking task do.
- The test of TGB-AC45 is renamed to `test_the_bot_asks_claude_for_checks_and_readings_only`.
- A blank answer, of which Telegram takes nothing, joins no conversation.
- A case's `sort` also accepts `corrected`, `asked again`, `interrupted` and `praised or complained`, so that missed `bad` verdicts are measured on more than thanks cases. A case needs at least 2 exchanges (READ-B8) and at most one expected verdict for each answer.
- FIND-AC6 for the bot: `tests/test_answer_buttons.py::test_with_zero_days_a_start_of_the_bot_deletes_the_unmarked_findings` runs the bot itself.
- Test ids beyond the rows: `tests/test_gateway_reading.py` also carries AC 4, AC 5, AC 8, AC 9 and AC 10, so that the rows above name tests that start at a public entry point. ALR-AC7 is on the test of a reading's journal entry and on the test of the setup guide, and RDEV-AC4 is on the tests of the report's lines and of `evals/README.md`.

## Specs outside the plan that were read

No behaviour found false. Searched `docs/specs/` for the commands, files, fields and messages of the changed source files, and read the matching lines of these specs:

- `weather-forecast.spec.md` (FCST-B10): it is about the forecast's own cache. A kept answer holding a tool's result is not that cache.
- `conversation-memory.spec.md` (CONV-B6): the agent's memory still writes no file; the reading holds its own exchanges.
- `follow-up-turn.spec.md`: speech not meant for the speaker joins no conversation.
- `voice-hand-over.spec.md`, `brain-client.spec.md`, `brain-tasks.spec.md`, `brain-records.spec.md`, `outbox.spec.md`, `case-store.spec.md`, `question-cases.spec.md`, `feature-requests.spec.md`, `text-agent.spec.md`: unaffected.
- `overview.spec.md`: already names the three new specs.
