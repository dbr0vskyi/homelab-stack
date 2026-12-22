# Code report: m2-eval-harness

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_eval_cases.py::test_two_cases_load_as_two` |
| AC 2 | done | `tests/test_eval_cases.py::test_one_item_of_each_kind_gives_six_expectations` |
| AC 3 | done | `tests/test_eval_cases.py::test_one_item_of_each_kind_gives_six_expectations` |
| AC 4 | done | `tests/test_eval_cases.py::test_broken_file_is_refused_before_any_run` |
| AC 5 | done | `tests/test_eval_run.py::test_one_failing_expectation_fails_the_run` |
| AC 6 | done | `tests/test_eval_run.py::test_error_fails_its_run_and_the_other_runs_are_made` |
| AC 7 | done | `tests/test_eval_run.py::test_one_failed_run_of_three_fails_the_case` |
| AC 8 | done | `tests/test_eval_report.py::test_text_and_json_file_hold_the_same` |
| AC 9 | done | `tests/test_eval_report.py::test_newly_failing_holds_only_what_passed_and_now_fails` |
| AC 10 | done | `tests/test_eval_report.py::test_verdict` |
| AC 11 | done | `tests/test_eval_sample.py::test_sample_file_loads_and_uses_every_kind` |

## Verification

The plan's commands are `uv run pytest` and `make check`. Their one run is the preview made after this report, and the gate runs them again.

The plain runs before it showed:

- Phase 1: `tests/test_eval_cases.py`, 23 passed (its first run failed on the missing module).
- Phase 2: `tests/test_eval_checks.py` and `tests/test_eval_run.py`, 60 passed.
- Phase 3: `tests/test_eval_report.py`, 24 passed (failed first on the missing import).
- Phase 4: `tests/test_eval_sample.py`, 2 passed (failed first on the missing files).
- Code step, after its test edits: `tests/test_eval_cases.py` and `tests/test_eval_report.py`, 47 passed; `tests/test_eval_run.py`, 6 passed; `tests/test_eval_sample.py`, 2 passed after its import order was fixed.
- Code step, after the fix for a doubled `cases` key: `tests/test_eval_cases.py`, 25 passed (its two new inputs failed first, one with `IndexError` and one by naming the wrong case).
- Code step: `uv run ruff check`, `uv run ruff format --check` and `uv run mypy` reported no issue.
- Code step, after moving the criterion comments and extending the EVAL-AC14 test: `tests/test_eval_report.py`, `tests/test_eval_checks.py`, `tests/test_eval_run.py` and `tests/test_eval_cases.py`, 109 passed.
- Code step, after relabelling two tests: `tests/test_eval_report.py`, 24 passed.
- Code step, after refusing every YAML construction error: `tests/test_eval_cases.py`, 33 passed (the new inputs failed first); `uv run ruff check`, `uv run ruff format --check` and `uv run mypy` reported no issue.
- Code step, after the fix for Polish letters written as escapes in a pattern (review finding 1): `tests/test_eval_checks.py` and `tests/test_eval_cases.py`, 96 passed (six new inputs failed first); `uv run ruff check`, `uv run ruff format --check` and `uv run mypy` reported no issue.
- Code step, after relabelling three more tests: `tests/test_eval_report.py`, 24 passed.
- Code step, after giving the EVAL-AC6 test two expected arguments: `tests/test_eval_checks.py`, 65 passed; `uv run ruff check`, `uv run ruff format --check` and `uv run mypy` reported no issue.

The Python example and the load one-liner in `evals/README.md` were not executed. The names the example imports were compared with the code by reading it.

Specs read outside the plan's edits: `docs/specs/overview.spec.md` (it already names `evaluation.spec.md`) and `docs/specs/settings.spec.md` (no new setting). The change makes no behaviour of either false.

## Deviations

- Row 1.3: `uv.lock` was updated by `uv run`, not by `uv lock`. The result is the same.
- Row 1.1: Phase 1 proved "no call of the function" with a load-then-ask loop, because `run_cases` did not exist yet. The code step replaced the loop with `run_cases`.
- Rows 1.1 and 4.1: the imports were not in ruff's order. The code step sorted them.
- Rows 1.1, 2.2 and 3.1 to 3.3: the code step extended existing tests so that each criterion has a test that starts where a caller does. No test was added or removed.
  - The test of the six kinds now also runs the loaded case (AC 2, AC 3).
  - The 3-run test now asserts the share of runs passed (AC 7).
  - The text and JSON test builds its report with `run_cases` and asserts the share and times (AC 8).
  - The comparison and verdict tests get their reports from `run_cases` and their comparisons from `compare`. One comparison test reads them from JSON files (AC 9, AC 10).
  - A hand-built failed run now always holds a failure or an error, as a real one does.
- Rows 1.1 and 1.6: the plan does not cover a file with the `cases` key written twice. Such a file could raise `IndexError`, or name the wrong case. It is now refused with a `CaseFileError` that names a repeated key inside a case by the case's position, and the refusal test has two more inputs for it.
- Rows 1.1, 2.1, 3.1, 3.2 and 3.3: the criterion comment of each parametrized test stands between its decorator and its `def`, so that the id is credited to that test and not to the one before it. This covers `test_eval_cases.py`, `test_eval_checks.py` and `test_eval_report.py`.
- Row 1.1: the comments inside the input list of `test_broken_file_is_refused_before_any_run` no longer name ids. The comment above its `def` names them all.
- Row 2.2: `test_run_is_checked_against_what_the_function_returns` (EVAL-AC14) also runs an answer that breaks its expectation, and asserts that the run fails and that the failure's `seen` shows that answer.
- Rows 3.1 and 3.3: `test_file_that_is_not_a_report_is_refused` and `test_threshold_outside_0_to_1_is_refused` carry the behaviour id (EVAL-B23, EVAL-B27) and not the criterion id, because neither asserts what its criterion states. Other tests carry EVAL-AC23 and EVAL-AC27.
- Rows 3.1 and 3.2: for the same reason, `test_text_says_when_there_is_no_time`, `test_written_report_is_read_back` and `test_reports_with_no_shared_case_list_nothing` carry the behaviour ids (EVAL-B22, EVAL-B23, EVAL-B24 and EVAL-B25). Other tests carry EVAL-AC22 to EVAL-AC25.
- Row 1.6: the plan reads the file with `safe_load` first and then `compose`. The order is now `compose` first, because PyYAML also raises plain Python errors (`KeyError` for `!!bool foo`, an impossible date, a too large `\U` escape). Every such error is now a `CaseFileError`, and a value that cannot be read inside a case names the case, found from the node tree.
- Row 1.6: a `matches` pattern with a too large repeat count, such as `a{4294967296}`, raised Python's `OverflowError`. It is now refused like any other bad pattern.
- Row 1.1: the refusal test has more inputs for the two points above, and its impossible-date input now expects the case to be named.
- Rows 1.5, 1.6 and 2.5: the plan strips Polish marks from the pattern as text, so a letter written as a regex escape (`\u0142`, `\xf3`, `\363`, `\N{...}`) never matched, against EVAL-B11. The new `strip_polish_marks_in_pattern` in `folding.py` reads those escapes, and a backslash before a Polish letter (`\ś` had turned into the whitespace class `\s`). The load check and the run check both use it.
- Rows 1.1 and 2.1: the pattern test has more inputs and now also carries AC 3, and the refusal test has one more, a range such as `[z-\u0105]` that is out of order once its mark is stripped.
- Row 2.1: the EVAL-AC6 test now expects two arguments, not one, with inputs where a call lacks one, has one wrong value while the other matches, or splits them over two calls. A check that accepted any one of the arguments would have passed the earlier test.
