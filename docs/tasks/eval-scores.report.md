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

The plan's commands are `uv run pytest` and `make check`. Neither was run in the last visit: the preview, `tempergraph self-check`, exited 127 with `tempergraph: the engine is not installed` and ran nothing. Installing it is not among the listed commands of the session. The gate's run is the evidence.

The last visit answered findings 1, 2 and 4 of the third review:

- Finding 1: the permutation test of a suite now sums how far each case's own share fell and swaps a case's two shares, as the corrected SCORE-B14 says; the 10 points stay on the pooled share. The new test (`tests/test_eval_drops.py::test_a_case_whose_share_is_the_same_counts_for_nothing`) was run first and failed, both cases, with a chance of 1/32. `evals/README.md` and `docs/adr/only-clear-drops-block-a-merge.adr.md` say the same.
- Finding 2: `evals/README.md` gives the reason for judging the result and not the path. `tests/test_eval_sample.py::test_page_explains_suites_results_and_several_runs` asks for it and failed before the sentence was written.
- Finding 4: the tests of finding suites by name carry AEV-B26 and EVAL-B37.
- `uv run pytest tests/test_eval_drops.py tests/test_eval_sample.py tests/test_eval_suites.py tests/test_eval_check.py tests/test_eval_scores.py`: 85 passed
- `uv run ruff check src tests`, `uv run ruff format --check src tests` and `uv run mypy`: no findings

A visit before that changed two test comments and no assertion, as the review asked. `test_page_names_every_field_of_a_case` no longer claims EVAL-AC44 or AC 22, and `test_a_limit_that_cannot_be_used_exits_2_with_no_run` no longer claims AEV-AC40 or AC 9: neither asserts what those ids state, and other tests carry all four. `uv run pytest tests/test_eval_sample.py tests/test_agent_evaluation.py`: 66 passed. `uv run ruff check src tests` and `uv run ruff format --check src tests`: no findings.

The visit before it answered two partial findings of an earlier review and its notes:

- `eval` with a missing or unclosed voice prompt ended in a traceback after it had removed the suite's earlier report. It now exits 2 with the message of `eval-check`, and keeps that report. The test (`tests/test_agent_evaluation.py::test_an_unreadable_voice_prompt_exits_2_with_no_run`) was run first and failed, both cases.
- The test of AEV-AC1 now has a case without `runs` and sees three turns of it, and the test of AEV-AC29 also runs `eval` with no suite. The test of a gone suite whose score exists only here now asserts that its cases are listed. These three passed as written, as the code already did what they assert.
- `uv run pytest tests/test_agent_evaluation.py tests/test_eval_check.py tests/test_unanswered_notes.py`: 132 passed. `uv run pytest tests/test_agent_evaluation.py` after a change of formatting: 59 passed
- `uv run ruff check src tests`, `uv run ruff format --check src tests` and `uv run mypy`: no findings

A visit before that did the six points it was sent back with, among them SCORE-B25, SCORE-B26 and AEV-B39, which the operator added to the specs. The new tests of SCORE-B26 (`tests/test_eval_check.py::test_a_check_that_finds_no_suite_is_no_pass`) and AEV-B39 (`tests/test_eval_check.py::test_a_suite_with_a_prompt_that_is_not_measured_is_refused`, `tests/test_agent_evaluation.py::test_a_suite_with_a_prompt_that_is_not_measured_makes_no_model_call`) were run first and failed, 4 cases in all. After the fix:

- `uv run pytest tests/test_eval_check.py tests/test_agent_evaluation.py`: 84 passed
- `uv run pytest tests/test_eval_sample.py tests/test_prompts_guide.py tests/test_eval_scores.py`: 32 passed
- `uv run ruff check src tests`, `uv run ruff format --check src tests` and `uv run mypy`: no findings

What the phases' own test runs showed, as their notes give it:

- Phase 1: `tests/test_eval_cases.py`, `tests/test_eval_suites.py`: 65 passed
- Phase 2: `tests/test_eval_report.py`, `tests/test_eval_cases.py`, `tests/test_golden_cases.py`: 118 passed; ruff and mypy clean
- Phase 3: `tests/test_eval_run.py`, `tests/test_eval_report.py`: 72 passed; ruff and mypy clean on the files of the phase
- Phase 4: `tests/test_agent_evaluation.py`, `tests/test_unanswered_notes.py`: 102 passed; ruff, format check and mypy clean
- Phase 5: `tests/test_eval_drops.py`, `tests/test_eval_scores.py`: 33 passed; ruff, format check and mypy clean
- Phase 6: `tests/test_eval_check.py`, `tests/test_dev_checks.py`: 34 passed; ruff, format check and mypy clean
- Phase 7: `tests/test_eval_sample.py`: 7 passed

## Open points

- Finding 3 of the third review is open and no code was changed for it: a report in which every run raised (an outage or a refused key) is accepted like any other. With no score on the base branch and no must-pass case, `eval-accept` writes a score of 0 passed runs without a word; later evaluations then give no case further runs and no drop can be found against it. A refusal or a warning for runs that raised would prevent this.

## Deviations

- Rows 5.1 and 5.3: the plan's design (D10) counts the swaps of a case's passed and run counts by the drop of the pooled share. The operator corrected SCORE-B14 after the third review, and `src/homespeaker/evaluation/drops.py` follows the spec: the sum of the cases' own falls in share.
- Row 6.3, review finding 1: the plan's design (D11) says that a removed or renamed suite is no suite and that its score files are not judged. That sentence is at fault: a rename let a clear drop merge with no reason, and a removal dropped must-pass cases without a word, against criteria 13, 15, 17 and 19. `eval-check` now fails for a score, here or on the base branch, of a suite that no case file names, and lists its cases (`tests/test_eval_check.py::test_a_scored_suite_that_is_gone_fails_until_the_removal_is_merged`). `evals/README.md` says so.
  - For the person who merges: removing or renaming a scored suite on purpose now fails the check once, and is merged over that failure after its old score file is deleted.
  - The behaviour is SCORE-B25 of `docs/specs/evaluation-scores.spec.md`, added by the operator.
- SCORE-B26, which no row asks for: `eval-check` that finds no suite exits 2 and says so. When the gone suite was the only one, the check still lists it and its cases, and exits 2, not 1. The two tests of a gone suite in `tests/test_eval_check.py` therefore keep a second suite in their repository.
- AEV-B39, which no row asks for and which replaces the sentence of the plan's design (D3) that such a name needs no refusal: `eval` refuses when any suite of `evals/` holds a name that is not measured, not only the one asked for, as it reads them all. `eval-accept` is not changed, as the behaviour does not name it.
- `docs/adr/merge-check-runs-no-model.adr.md` is corrected beyond row 7.6: its list of what CI runs names the merge check, read as the state after this change because the same paragraph cites the files as they are now, and its consequences say that a suite with no score passes. `docs/adr/only-clear-drops-block-a-merge.adr.md`, which no row names, is corrected in its current state.
- Row 6.3, review finding 2: the check no longer names `eval <suite> && eval-accept <suite>`, which the row asks for. It names the two commands on lines of their own, because `eval` exits 1 when any case failed a run, and `&&` then never accepts the report.
- Rows 2.1 and 6.1: in `tests/test_eval_check.py` and `tests/test_eval_report.py`, four comments with criterion ids moved from above a multi-line `parametrize` decorator to directly above the test's `def`, because the gate found no test for AC 13. No test changed otherwise.
- Row 4.8: the plan's design (D8) loads the prompts after the suite's earlier report is removed. `eval` now measures the suite before that, so an unreadable voice prompt refuses the command as the other refusals do, with the earlier report left in place (PRM-B9, which no row asks to test).
- Row 5.5: `eval-accept` calls no `Settings.model_construct()`, as it needs no setting.
- Row 5.5: the message about an unknown suite moved into a helper in `src/homespeaker/cli.py` that `eval` shares; its text is the same.
- Row 5.4: `src/homespeaker/evaluation/scores.py` also has `read_base_score`, `counts`, `CannotReadError` and `NotAcceptedError`, which the merge check of phase 6 uses.
- Row 7.6: the line numbers of `agent_evaluation.py` and `ci.yml` are dropped from the decision record too, not only those of `cli.py`, as a person ruled.
- `docs/specs/voice-turn.spec.md` shows as changed because of the merge of `main` into the branch. No session of this run edited it.

## Specs outside the plan

Read, or searched for the commands, files and fields that the change touches: `overview.spec.md` (SYS-B6), `brain-records.spec.md` (BREC-B38), `brain-client.spec.md`, `agent-traces.spec.md` (TRACE-B1), `question-cases.spec.md`, `question-journal.spec.md`, `case-check-evaluation.spec.md`. None was found to be made false.

The new field `sent` of a tool call's record (row 4.4) is also written in the brain's reply line, beside the other fields of a call. BREC-B38 names the name, arguments and result and does not exclude other fields.

## For the person who merges

The plan's hand-off asks for a look at `git diff origin/main -- docs/adr/journal-as-files-in-the-shared-data-folder.adr.md`. That file and `docs/specs/brain-records.spec.md` are to be restored from `main` after the run.
