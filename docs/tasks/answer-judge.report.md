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

The verification commands of the plan:

- `uv run pytest tests/test_judge.py`
- `uv run pytest tests/test_judge_report.py`
- `uv run pytest tests/test_judge_check.py`
- `uv run pytest tests/test_settings.py tests/test_prompts.py tests/test_prompts_sent.py tests/test_prompts_guide.py tests/test_costs.py tests/test_eval_report.py tests/test_eval_sample.py tests/test_brain_limits.py`
- `make check`

The last visit fixed the blocking finding 1 of the review: a 200 reply that is no message ended a command with a traceback. Such a reply now gives an `error` score of kind `invalid` (JUDGE-B10), and the other calls are made. The new cases in `tests/test_judge.py` (a proxy's page, broken JSON, another JSON object, no token counts) and in `test_failed_calls_are_counted_and_fail_the_command` failed before the fix, 5 tests in all. After it, `tests/test_judge.py`, `tests/test_judge_report.py`, `tests/test_judge_check.py` and `tests/test_prompts_sent.py` passed (87 tests), and `uv run mypy`, `uv run ruff check src tests` and `uv run ruff format --check src tests` were clean.

The check preview could not run (`tempergraph: the engine is not installed`), so `make check` and the plan's fourth command (the tests of settings, prompts, costs, reports and brain limits) were not run on this visit. The gate runs the five commands itself.

No real model call was made. Neither the judge's agreement with the owner nor the real cost of a call is measured.

## Specs read outside the plan

The spec folder was searched for what the changed source files give to someone outside (commands, files under `evals/`, the setting, the price, prompt names). The matching behaviours of these specs were read, and none was found to be made false:

- `agent-evaluation.spec.md` (AEV-B28, AEV-B39), `evaluation.spec.md` (EVAL-B37, EVAL-B42) and `evaluation-scores.spec.md` (SCORE-B23, SCORE-B24): `evals/judge-cases.yaml` names no suite, so the suite loader leaves it out, and the new section of `evals/README.md` removes nothing they ask for
- `brain-limits.spec.md` (BLIM-B12, BLIM-AC9, BLIM-AC15, BLIM-AC21): `claude-opus-5-6` now has a held price, so it also becomes a researcher model that the limits are tested with
- `agent-traces.spec.md` (TRACE-B4) and `owner-alerts.spec.md` (the warning about a model with no price): they hold for any held price

## Deviations

- Row 5.10: the command function in `judge_command.py` is `check_judge`, not `judge_check`, which would shadow the imported module `judge_check`.
- Row 5.12: the README test loads the example, checks the path, commands, options and links, and looks for a few words from each explanation of JCHK-B33. Rewording one of those explanations on the page means changing the test too.
- Phase 4: the tests import `judge_check` inside each test, so that the merge-check test of row 3.11 does not depend on it.
- Phase 5: the `home` fixture of `tests/test_judge_check.py` restores `prompts.ROOT`, because the imported `repository` fixture applies to the whole file and replaces it.
- Row 3.4: PRM-AC19 is carried by the scoring test of row 3.1 in the same file, which checks that `homespeaker prompts` lists the prompt versions that the scores record.
- Join: in `tests/test_judge_report.py` the test of a call's contents also carries `AC 4`, and the test of failed calls now asserts the label `error` and the verdicts of the other calls, so that both criteria are shown through the command.
- Rows 2.2, 3.2, 3.4 and 4.4: the labels `AC 6`, `AC 8` and `AC 10` were removed from the tests that assert nothing about those criteria. Each criterion is still carried, in the file its row names, by a test that asserts it.
- Rows 2.3, 3.4, 4.5, 5.1, 5.2, 5.5 and 5.7: more criterion ids were removed from test comments whose tests do not assert them: `JUDGE-AC17` and `JUDGE-AC25` (bad input of `judge`), `JUDGE-AC17` (bad input of `judge-check`), `AC 6` (a failed request is sent once), `AC 15` (a valid ratings file, an answer without a rating), `AC 10` (which calls a part makes), `JCHK-AC15` (the note on the part kept aside), `JCHK-AC10` (the stored result shown again), `AC 11` (a failed or stopped run), `JCHK-AC8` (a result that cannot be stored) and `JCHK-AC9` (a stored result that cannot be read). The behaviour ids stay, and each criterion is still carried by a test that asserts it in the file its row names. Only comments changed: no source code, assertion or spec.

- Review finding 1, rows 2.3, 2.5, 2.6 and 3.4: the plan says that every reply gives its tokens and that only `anthropic.AnthropicError` is caught. A reply that is no message states no token counts, so it is `invalid` without tokens and adds nothing to the printed cost. `ask` also catches `json.JSONDecodeError` and `UnicodeDecodeError`, and a helper, `_tokens`, checks what the SDK returned.

## Notes

- The review's findings 2 to 6 do not block and were not changed.
- A judged report is written through a temporary file and so gets file mode 0600.
- The ratings file is read with `yaml.safe_load`, which keeps the last of two repeated keys, so an entry with `tone:` twice is accepted.
