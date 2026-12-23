# Code report: eval-scores

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_eval_cases.py::test_a_file_names_its_suite_and_prompts_or_neither` |
| AC 2 | done | `tests/test_eval_cases.py::test_a_case_keeps_how_it_counts_and_the_notes_for_a_judge` |
| AC 3 | done | `tests/test_agent_evaluation.py::test_eval_runs_the_cases_of_the_named_suite_and_no_other` |
| AC 4 | done | `tests/test_agent_evaluation.py::test_eval_runs_the_cases_of_the_named_suite_and_no_other` |
| AC 5 | done | `tests/test_agent_evaluation.py::test_an_unknown_suite_exits_2_and_lists_every_suite` |
| AC 6 | done | `tests/test_eval_report.py::test_each_run_says_what_it_was_given_and_what_it_did` |
| AC 7 | done | `tests/test_eval_report.py::test_each_expectation_of_a_run_is_a_code_score` |
| AC 8 | done | `tests/test_eval_report.py::test_report_of_the_earlier_shape_is_read_and_compared` |
| AC 9 | done | `tests/test_agent_evaluation.py::test_no_run_starts_once_the_cost_limit_is_reached` |
| AC 10 | done | `tests/test_eval_scores.py::test_accepting_writes_the_score_without_words_of_a_run` |
| AC 11 | done | `tests/test_eval_scores.py::test_accepting_writes_the_score_without_words_of_a_run` |
| AC 12 | done | `tests/test_eval_check.py::test_an_agreeing_repository_passes_without_a_key_or_a_setting` |
| AC 13 | done | `tests/test_eval_check.py::test_a_stale_score_fails_naming_the_suite_and_the_command` |
| AC 14 | done | `tests/test_eval_check.py::test_a_failed_must_pass_case_fails` |
| AC 15 | done | `tests/test_eval_drops.py::test_an_unchanged_suite_is_seldom_stopped` |
| AC 16 | done | `tests/test_eval_check.py::test_a_drop_that_is_not_clear_is_printed_and_passes` |
| AC 17 | done | `tests/test_eval_check.py::test_cases_of_one_side_are_listed_and_are_no_drop` |
| AC 18 | done | `tests/test_agent_evaluation.py::test_a_case_that_did_worse_than_its_accepted_score_runs_3_more_times` |
| AC 19 | done | `tests/test_eval_scores.py::test_a_clear_drop_is_accepted_only_with_a_reason` |
| AC 20 | done | `tests/test_eval_scores.py::test_a_failed_must_pass_case_cannot_be_accepted` |
| AC 21 | done | `tests/test_eval_check.py::test_a_change_of_nothing_measured_passes_without_a_new_score` |
| AC 22 | done | `tests/test_eval_sample.py::test_page_explains_must_pass_cases_and_the_merge_check` |
| AC 23 | done | `tests/test_eval_sample.py::test_page_leads_from_an_edited_prompt_to_a_merged_pull_request` |
| AC 24 | done | `tests/test_agent_evaluation.py::test_the_misheard_suite_sends_the_instructions_of_a_spoken_question` |

## Verification

The plan's commands are `uv run pytest` and `make check`. Neither was run as a plain command in this visit: the preview, `tempergraph self-check`, exited 127 with `tempergraph: the engine is not installed` and ran nothing. Installing it is not among the listed commands of the session. The gate's run is the evidence.

This visit changed the ids that three tests carry, as the last check asked (`ts-code-tests`):

- `tests/test_eval_check.py`: the test of a scored suite that is gone no longer carries AC 13 and AC 15.
- `tests/test_eval_sample.py`: the table of case fields no longer carries AC 22, and the search of the misheard section no longer carries AC 24.
- `tests/test_eval_sample.py::test_the_command_of_the_page_asks_the_misheard_questions_as_spoken_ones` is new and carries AC 24: it runs the command the page gives on the shipped `evals/misheard.yaml` and asserts the questions and the system prompt the model is sent. With `spoken-lines` taken out of that file for one run it failed on the system prompt; the file was then put back.
- `uv run pytest tests/test_eval_sample.py tests/test_eval_check.py`: 35 passed; ruff check, format check and mypy clean on both.

The phases' own test runs, as their notes give them:

- Phase 1: `tests/test_eval_suites.py`, `tests/test_eval_cases.py`: 65 passed
- Phase 2: `tests/test_eval_report.py`: 52 passed
- Phase 3: `tests/test_eval_run.py`, `tests/test_eval_report.py`: 72 passed
- Phase 4: `tests/test_agent_evaluation.py`, `tests/test_unanswered_notes.py`, `tests/test_eval_report.py`: 160 passed; ruff check and format check clean on `tests/test_eval_report.py`
- Phase 5: `tests/test_eval_drops.py`, `tests/test_eval_scores.py`: 35 passed
- Phase 6: `tests/test_eval_check.py`, `tests/test_dev_checks.py`: 41 passed, with 1 pytest-socket warning from the test that blocks the network
- Phase 7: `tests/test_eval_sample.py`: 7 passed

The findings of the third review are answered in commit `35856f3`:

- Finding 1: `src/homespeaker/evaluation/drops.py` keeps the 10 points on the pooled share and sums, for the permutation test, how far each case's own share fell. `tests/test_eval_drops.py` holds the exact chances asked for (1/16, 1 and 1/64). `evals/README.md` and `docs/adr/only-clear-drops-block-a-merge.adr.md` say that the two shares of a case are swapped, not its counts.
- Finding 2: `evals/README.md` gives the reason for judging the result and not the path, and `tests/test_eval_sample.py` asks for that reason.
- Finding 4: the tests of finding suites by name carry AEV-B26 and EVAL-B37.
- An earlier visit ran `uv run pytest tests/test_eval_drops.py tests/test_eval_sample.py tests/test_eval_suites.py`: 35 passed. The visit that made these changes reported that the new tests for findings 1 and 2 failed first.

## Open points

- Finding 3 of the third review is open and no code was changed for it: a report in which every run raised (an outage or a refused key) is accepted like any other. With no score on the base branch and no must-pass case, `eval-accept` writes a score of 0 passed runs without a word; later evaluations then give no case further runs and no drop can be found against it. A refusal or a warning for runs that raised would prevent this.
## Deviations

- Most rows of the last pass through the plan had their changes in their files from earlier visits of this run. The phases checked them against the row and marked them without seeing a test fail first (row 3.2's test of EREP-AC13 among them). Row 4.10's test is a guard and passed at once.
- `docs/adr/only-clear-drops-block-a-merge.adr.md`, which no row names, is corrected in its current state and in how it describes the permutation test.
- `docs/adr/merge-check-runs-no-model.adr.md` is corrected beyond row 7.6: its list of what CI runs names the merge check, and its consequences say that a suite with no score passes.
- Row 5.5: `eval-accept` calls no `Settings.model_construct()`, as it needs no setting.
- The last check suggested only removing AC 24 from the search of the misheard section. Row 7.1 names `tests/test_eval_sample.py` as proving AC 24, and no other test there carried it, so a test that asserts the criterion was added to the file.

## Specs outside the plan

Read, or searched for the commands, files and fields that the change touches: `overview.spec.md` (SYS-B6), `brain-records.spec.md` (BREC-B38), `brain-client.spec.md`, `agent-traces.spec.md` (TRACE-B1), `question-cases.spec.md`, `question-journal.spec.md`, `case-check-evaluation.spec.md`. None was found to be made false.

The field `sent` of a tool call's record (row 4.4) is also written in the brain's reply line, beside the other fields of a call. BREC-B38 names the name, arguments and result and does not exclude other fields.

## For the person who merges

- Removing or renaming a scored suite on purpose fails the merge check once (SCORE-B25), and is merged over that failure after its old score file is deleted.
- The plan's hand-off asks for a look at `git diff origin/main -- docs/adr/journal-as-files-in-the-shared-data-folder.adr.md`. That file and `docs/specs/brain-records.spec.md` are to be restored from `main` after the run.
- `docs/specs/voice-turn.spec.md` shows as changed because of the merge of `main` into the branch. No session of this run edited it.
