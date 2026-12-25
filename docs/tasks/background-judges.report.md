# Code report: background-judges

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_answer_judging.py::test_the_brain_answers_and_stops_while_a_judge_call_is_under_way` |
| AC 2 | done | `tests/test_answer_judging.py::test_a_case_of_a_sent_answer_leaves_it_as_bad_sign_unless_picked` |
| AC 3 | done | `tests/test_answer_judging.py::test_ten_answers_are_judged_a_day_and_the_left_out_ones_are_counted` |
| AC 4 | done | `tests/test_answer_judging.py::test_a_judge_call_holds_what_a_kept_answer_holds_and_no_reaction` |
| AC 5 | done | `tests/test_feedback_recording.py::test_each_result_of_the_judge_reaches_the_trace_and_the_history` |
| AC 6 | done | `tests/test_feedback_recording.py::test_a_thumb_follows_its_mark` |
| AC 7 | done | `tests/test_feedback_recording.py::test_a_finding_the_owner_deletes_takes_its_annotation` |
| AC 8 | done | `tests/test_feedback_recording.py::test_an_outage_stops_the_round_and_is_warned_about_once` |
| AC 9 | done | `tests/test_feedback_recording.py::test_the_line_of_a_thumb_names_why_the_brain_judged_the_answer` |
| AC 10 | done | `tests/test_feedback_recording.py::test_a_finding_is_recorded_as_a_reaction` |
| AC 11 | done | `tests/test_feedback_recording.py::test_the_history_command_prints_the_share_of_passes_of_random_answers` |
| AC 12 | done | `tests/test_answer_judging.py::test_rejudge_says_how_many_and_what_at_most_before_it_asks` |
| AC 13 | done | `tests/test_telegram_bot.py::test_the_messages_of_a_chat_conversation_share_one_session_name` |
| AC 14 | done | `tests/test_feedback_recording.py::test_each_result_of_the_judge_reaches_the_trace_and_the_history` |
| AC 15 | done | `tests/test_answer_judging.py::test_no_word_of_a_judged_answer_is_logged_above_debug` |
| AC 16 | done | `tests/test_answer_judging.py::test_a_start_with_keeping_off_empties_the_folder_and_judges_nothing` |
| AC 17 | done | The criterion is about the text of the setup guide, which no command or call produces, so no test through a public entry point exists. |

## Verification

The plan's commands are `make check` and `uv run pytest`. Their one run comes after this report, through the preview, and the gate runs them again.

What the test runs before it showed:

- Phase 1: the seven test files of its rows passed (361 tests); `ruff check`, `ruff format --check` and `mypy` were clean.
- Phase 2: `tests/test_answer_judging.py` passed (27 tests); ruff and mypy were clean before a last one-line change to a test's timing.
- Phase 3: `tests/test_feedback_recording.py` passed (33 tests), the thread test also with 10 `--clock` values; ruff and mypy were clean.
- Phase 4: the test files of its rows passed (155 tests); ruff and mypy were clean.
- Phase 5: `tests/test_answer_judging.py` and `tests/test_feedback_recording.py` passed (103 tests); ruff and mypy were clean.
- Phase 6: the four test files of its rows passed (185 tests); ruff was clean on them.
- Join: `uv run pytest tests/test_feedback_recording.py tests/test_answer_judging.py` passed (105 tests).
- Join: the first preview that finished had one failing test in each command (1 failed, 4396 passed), in `tests/test_brain_records.py`. After the fix listed below, `uv run pytest tests/test_brain_records.py` passed (53 tests), and `mypy` and the format check of the tests were clean. An earlier preview was stopped by the session's own time limit for a command and reported nothing. The next preview passed both commands.
- After the gate asked for them: the tests named in the Rows table carried spec ids only, so comments with the task's `AC <n>` ids were added to them and to the other tests that prove the same criteria. No test logic changed.

## Deviations

- Rows 1.6 and 1.15: `ChatSessions` takes the quiet time as a required first argument, `ChatSessions(quiet_seconds, clock=time.monotonic)`, since `telegram/sessions.py` cannot import it from `bot.py` without a cycle.
- Row 1.4: BTASK-AC22 is proved by two existing tests of `tests/test_brain_tasks.py`, extended, and one new test for an old tasks file.
- Phase 2: one helper builds the gateway's details for both the reading and the waiting file, so the waiting file holds `trace_id`; the way in of the answer key is `WayIn`'s value; `ChosenFor` also has `REJUDGED`, for phase 5.
- Phase 3: `tests/test_feedback_recording.py` has no `from __future__ import annotations` and `feedback/recorder.py` imports the module as `trace_annotations`, because the future import takes the name `annotations`.
- Rows 3.10 and 4.14: the `chosen_for` lookup takes the time of asking and the way in.
- Row 3.7: a history line of a finding holds its reasons as well as its kind (FREC-B19).
- Row 3.1: `tests/fake_phoenix.py` has no tests of its own.
- Row 4.12: a call with no reply still adds a journal entry with nothing billed, as JRN-B21 requires.
- Row 4.13: `pass_once` writes `baseline.json` when it is missing, so the thread's first pass records it. An answer that already has results is deleted from the waiting folder, not judged again, and marked done, as the design says though the row leaves it out. An unfinished answer of an earlier day is still subject to today's limit of 10, and is then left out and marked done.
- Phase 4: the first test run stopped at collection, so the tests of the journal, the watch and the Compose file were not seen failing on their own.
- Phase 5: `judging/answer.py`, which no row of the phase names, gained an optional `given: ToJudge` on `judge_one`, so that the rejudging command can give the earlier exchanges and the spoken mark as not known (AJUD-B35, AJUD-B40).
- Phase 5: `judging/rejudge.py` calls the private `judge._data`, so that the most-cost estimate counts what is sent without a change to `judge.py`.
- Rows 6.1 to 6.4: these tests search the documents for key words, because their criteria are about the documents. They would not catch a sentence that says the opposite. The OUT-AC21 test names the brain and the bot, as its row says, while the guide also names the gateway.
- Join, rows 1.13 and 1.14: `tests/test_brain_records.py`, which no row names, has a stand-in for `TaskStore.begin` that did not take the new `trace_id` argument, so `test_a_start_adds_the_entry_that_a_stop_could_not_write[could not begin]` failed. The stand-in's signature now takes it; what the test asserts is unchanged. The plan missed this test.
- Join, row 6.5: the sentence of the setup guide on the 48 hours of a waiting file was reworded, because it read as contradicting itself.
- Join, rows 4.8 and 3.4: no test failed without the journal entry of a real judge call, so `test_each_result_of_the_judge_reaches_the_trace_and_the_history` now asserts the entries (JRN-AC24). `test_the_line_of_a_thumb_names_why_the_brain_judged_the_answer` now also asserts that without the Phoenix key nothing waits or is sent (FREC-AC7).

## Specs outside the plan

I searched the other specs for what the changed files give to someone outside (the reply, the trace, Phoenix, the outbox, the settings and the data folder) and read the matching behaviours.

- `brain-records.spec.md`, BREC-B22 and BREC-AC16: with a Phoenix that cannot take a trace, the answer and the journal entry are still those of a run without a key, but the reply now holds a `trace_id` (BASK-B26, row 1.14) where a run without a key holds null. The behaviour's intent holds, since a failed delivery changes nothing. Read word for word, "the reply ... that they get with no key" no longer holds for this one field, and the plan is at fault for not naming the spec. The spec is not edited.
- `weather-forecast.spec.md`, FCST-B10: its gateway scenario was read as being about the forecast's cache in memory, not about the waiting folder.
- No other behaviour read this way was made false.
