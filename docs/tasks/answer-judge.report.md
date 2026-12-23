# Code report: answer-judge

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_judge_report.py::test_every_answered_run_is_scored_and_nothing_else_changes` |
| AC 2 | done | `tests/test_judge_report.py::test_every_answered_run_is_scored_and_nothing_else_changes` |
| AC 3 | done | `tests/test_judge_report.py::test_every_answered_run_is_scored_and_nothing_else_changes` |
| AC 4 | done | `tests/test_judge_report.py::test_a_call_holds_the_run_and_no_verdict_on_it` |
| AC 5 | done | The verdict comes from the real model following the `judge-grounded` rubric, which no test may call, so the tests cover only the rubric's instruction and the made-up cases that expect `unknown`. |
| AC 6 | done | `tests/test_judge_report.py::test_failed_calls_are_counted_and_fail_the_command` |
| AC 7 | done | `tests/test_judge_report.py::test_a_write_that_fails_leaves_the_report_as_it_was` |
| AC 8 | done | `tests/test_judge_report.py::test_a_call_holds_the_run_and_no_verdict_on_it` |
| AC 9 | done | `tests/test_eval_report.py::test_scores_that_others_add_change_no_verdict` |
| AC 10 | done | `tests/test_judge_check.py::test_the_shares_count_unknown_error_and_unsure_apart` |
| AC 11 | done | `tests/test_judge_check.py::test_each_disagreement_on_the_tuning_part_is_listed` |
| AC 12 | done | `tests/test_judge_check.py::test_the_cases_that_the_judge_got_wrong_are_listed` |
| AC 13 | done | `tests/test_judge_check.py::test_three_bad_answers_are_cases_that_must_fail` |
| AC 14 | done | `tests/test_judge_check.py::test_asking_twice_counts_the_changed_verdicts_and_takes_the_first` |
| AC 15 | done | `tests/test_judge_check.py::test_bad_input_ends_the_check_before_any_call` |
| AC 16 | done | `tests/test_judge_check.py::test_the_page_explains_the_judge_and_its_example_of_ratings_is_accepted` |

## Verification

The final run of the join, each command once. `tempergraph self-check` could not run (`the engine is not installed`), so they were run as plain commands. The gate runs them itself.

- `uv run pytest tests/test_judge.py`: passed, 26 tests
- `uv run pytest tests/test_judge_report.py`: passed, 16 tests
- `uv run pytest tests/test_judge_check.py`: passed, 40 tests
- `uv run pytest tests/test_settings.py tests/test_prompts.py tests/test_prompts_sent.py tests/test_prompts_guide.py tests/test_costs.py tests/test_eval_report.py tests/test_eval_sample.py tests/test_brain_limits.py`: passed, 268 tests
- `make check`: passed; ruff, format check, mypy (193 source files), shell syntax and 2950 tests, 1 deselected

After that run, the gate found no test for AC 12 and AC 15. In `tests/test_judge_check.py` the comment with the criterion ids of the two named tests moved from above a multi-line decorator to directly above `def`; no code changed. That this is what the gate could not read is an inference: `tempergraph self-check` still says `the engine is not installed`. After the move, `uv run pytest tests/test_judge_check.py` passed (40 tests), as did `uv run ruff check` and `uv run ruff format --check`. The other commands were not run again.

No real model call was made. Neither the judge's agreement with the owner nor the real cost of a call is measured.

## Specs read outside the plan

The spec folder was searched for what the changed source files give to someone outside (commands, files under `evals/`, the setting, the price, prompt names). The matching behaviours of these specs were read, and none was found to be made false:

- `agent-evaluation.spec.md` (AEV-B28, AEV-B39), `evaluation.spec.md` (EVAL-B37, EVAL-B42) and `evaluation-scores.spec.md` (SCORE-B23, SCORE-B24): `evals/judge-cases.yaml` names no suite, so the suite loader leaves it out, and the new section of `evals/README.md` removes nothing they ask for
- `brain-limits.spec.md` (BLIM-B12, BLIM-AC9, BLIM-AC15, BLIM-AC21): `claude-opus-5-6` now has a held price, so it also becomes a researcher model that the limits are tested with
- `agent-traces.spec.md` (TRACE-B4) and `owner-alerts.spec.md` (the warning about a model with no price): they hold for any held price

## Deviations

- Row 5.10: the command function in `judge_command.py` is `check_judge`, not `judge_check`, which would shadow the imported module `judge_check`.
- Row 5.12: the README test loads the example and checks the path, commands, options and links, but looks for only one short term for each point of JCHK-B33 and does not test its wording.
- Phase 4: the tests import `judge_check` inside each test, so that the merge-check test of row 3.11 does not depend on it.
- Phase 5: the `home` fixture of `tests/test_judge_check.py` restores `prompts.ROOT`, because the imported `repository` fixture applies to the whole file and replaces it.
- Row 3.4: PRM-AC19 is carried by the scoring test of row 3.1 in the same file, which checks that `homespeaker prompts` lists the prompt versions that the scores record.
- Join: in `tests/test_judge_report.py` the test of a call's contents also carries `AC 4`, and the test of failed calls now asserts the label `error` and the verdicts of the other calls, so that both criteria are shown through the command.

## Notes

- A judged report is written through a temporary file and so gets file mode 0600.
