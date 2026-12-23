# Code report: unanswered-questions

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_unanswered_gateway.py::test_a_failed_spoken_turn_is_one_case` |
| AC 2 | done | `tests/test_unanswered_gateway.py::test_a_held_check_delays_no_question_and_no_stop` |
| AC 3 | done | `tests/test_unanswered_telegram.py::test_a_text_found_not_answered_is_a_case_and_its_words_stay_out_of_journal_and_log` |
| AC 4 | done | `tests/test_unanswered_notes.py::test_a_late_result_is_noted_once_and_writes_no_line` |
| AC 5 | done | `tests/test_unanswered_gateway.py::test_the_running_gateway_deletes_old_cases` |
| AC 6 | done | `tests/test_unanswered_telegram.py::test_a_text_found_not_answered_is_a_case_and_its_words_stay_out_of_journal_and_log` |
| AC 7 | done | `tests/test_unanswered_store.py::test_the_command_lists_the_cases_by_group` |
| AC 8 | done | `tests/test_unanswered_issues.py::test_the_bot_makes_one_run_a_day_from_nine` |
| AC 9 | done | `tests/test_unanswered_issues.py::test_an_issue_holds_fixed_words_and_closed_lists_only` |
| AC 10 | done | `tests/test_unanswered_issues.py::test_without_the_token_nothing_goes_to_github` |
| AC 11 | done | `tests/test_telegram_watch.py::test_the_new_cases_are_told_once_a_day_from_nine` |
| AC 12 | done | `tests/test_telegram_watch.py::test_the_entries_of_checks_count_towards_the_cost_and_not_the_summary` |
| AC 13 | done | `tests/test_unanswered_eval.py::test_case_eval_checks_each_case_as_the_home_does_and_leaves_nothing` |
| AC 14 | done | `tests/test_unanswered_store.py::test_the_setup_guide_says_what_is_kept` |

## Verification

The plan's commands are run once, through the preview, after this report is written; the gate runs them again. What the phases' own test runs showed:

- Phase 1: `tests/test_settings.py`, `tests/test_gateway_compose.py`, `tests/test_journal.py`, `tests/test_telegram_watch.py`: 81 passed
- Phase 2: `tests/test_unanswered_store.py`: 20 passed
- Phase 3: `tests/test_unanswered_notes.py`: 33 passed, and 330 passed with the file repeated 10 times
- Phase 4: `tests/test_unanswered_gateway.py`, `tests/test_unanswered_telegram.py`: 21 passed, and 42 passed with each file twice
- Phase 5: `tests/test_unanswered_issues.py`, `tests/test_telegram_watch.py`, `tests/test_unanswered_telegram.py`: 62 passed
- Phase 6: `tests/test_unanswered_eval.py`, `tests/test_unanswered_store.py`, `tests/test_unanswered_issues.py`: 59 passed
- Join: `tests/test_unanswered_telegram.py`, `tests/test_unanswered_issues.py`: 42 passed; `ruff check tests`, `ruff format --check tests` and `mypy` clean
- After the review of the tests: the six `tests/test_unanswered_*.py` files: 116 passed; the gateway and bot files run 10 times each: 240 passed, with the noting file run 10 times alongside: 330 passed; `ruff check tests`, `ruff format --check tests` and `mypy` clean

Not run: `homespeaker case-eval` against the real model. How well the check does on the made-up cases of `evals/case-checks.yaml` is unmeasured; the task leaves that run to the operator.

## Deviations

- Phase 3: `Notes.close()` cancels only checks without a verdict. A check whose verdict is in finishes its case and line, and `close` awaits it.
- Phase 3: the `say` case of CASE-AC18 uses the `gateway_env` fixture for a short Unix-socket path, and the CASE-AC14 test also asserts that only one new thread starts while the first call is held.
- Phase 5: `tests/test_telegram_watch.py` imports `FakeGitHub` from `tests/test_unanswered_issues.py`. The row 5.9 test was never seen failing by itself, because before the code the run stopped at import errors.
- Phase 6: the tests of rows 6.6 and 6.7 read the setup guide's text, as the plan and STORE-AC10 and ISS-AC11 require.
- Join: one test was added that no row describes, `test_a_text_found_not_answered_is_a_case_and_its_words_stay_out_of_journal_and_log` in `tests/test_unanswered_telegram.py`, because no test through a running program asserted what a case found by the check holds (AC 3) or that its words stay out of the journal and the log (AC 6). It was written after the code, so it was not seen failing.
- Join: the ISS-AC7 test of row 5.3 now keeps its cases with the store and runs the bot's daily check, in place of handing cases to the issue function; its assertions are the same.
- Review: one test was added that row 4.7 does not describe, `test_the_running_bot_deletes_old_cases`, because STORE-AC4 asks for deletion while the bot runs and only deletion at its start was proved. It passed on the code as it was, and failed in one run with the periodic deletion switched off, after which the source was restored.
- Review: ids were removed from tests that asserted nothing of them (STORE-AC2 on the unwritable folder, CEV-AC3 on the two exit-2 tests), the pull request test now carries ISS-AC1, and id comments moved from above decorators to above the functions.
- Review: the CASE-AC7 gateway test asks three questions, so that the latest of two earlier exchanges is asserted, and the noting tests use only stage and kind pairs that the gateway or the bot writes.

## Specs read beyond the plan

None is made false.

- `conversation-memory.spec.md` (CONV-B6): the conversation memory writes no file and logs no words, as before. A question found unanswered is now kept on disk with its answer, by the case store and not by the memory; the second scenario of CONV-B6 ("no file holds the exchange") holds for the memory's own files only.
- `voice-gateway.spec.md` (GATE-B1 to GATE-B22): the gateway's keys, ports, `say` and `say` turns are unchanged.
- `voice-turn.spec.md` (TURN-B20 to TURN-B22): words stay at DEBUG and a check is not traced.
- `agent-evaluation.spec.md`, `evaluation.spec.md`: `homespeaker eval` still reads `evals/golden.yaml` only; `evals/case-checks.yaml` is not a case file of the harness.
- `dev-checks.spec.md`, `outbox.spec.md`, `speaker-setup.spec.md`, `speaker-voice.spec.md`, `tram-departures.spec.md`, `tram-departures-tool.spec.md`: searched, nothing about what the change touches.
