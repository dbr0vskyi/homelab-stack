# Code report: unanswered-late-answers

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_brain_noting.py::test_a_pending_run_that_fails_is_a_case_without_a_check` |
| AC 2 | done | `tests/test_brain_noting.py::test_a_check_is_told_of_a_limit` |
| AC 3 | done | `tests/test_brain_noting.py::test_results_reach_the_outbox_before_their_checks_end` |
| AC 4 | done | `tests/test_brain_compose.py::test_the_brain_gets_the_settings_for_noting_and_no_github_token` |
| AC 5 | done | `tests/test_brain_noting.py::test_no_word_of_a_late_result_is_logged_or_journalled` |
| AC 6 | done | `tests/test_unanswered_telegram.py::test_a_service_message_gets_the_hint_and_is_no_case` |
| AC 7 | done | `tests/test_unanswered_issues.py::test_an_issue_is_found_by_its_marker_whatever_its_title` |
| AC 8 | done | `tests/test_unanswered_store.py::test_the_setup_guide_gives_the_commands_for_a_home_without_the_bot` |
| AC 9 | done | `tests/test_unanswered_notes.py::test_the_model_is_told_the_tram_rules_and_the_limit` |
| AC 10 | done | `tests/test_brain_noting.py::test_a_task_is_noted_with_the_request_line_of_its_message` |

## Verification

The counts are from the phases' own test runs and from the runs after the review's finding. The preview of the gate's check could not start after the review's fix (`tempergraph: the engine is not installed`, exit 127), so the step did not run the plan's commands as a set on the finished tree; the gate runs them.

- `make check`: not run as one command; its lint, format and type parts (`uv run ruff check`, `uv run ruff format --check`, `uv run mypy`) passed after the review's fix, and its shell syntax check and whole test suite were not run
- `uv run pytest tests/test_unanswered_notes.py`: phase 1, 40 passed
- `uv run pytest tests/test_brain_noting.py`: after the review's fix, run together with the issues file, 53 passed in all
- `uv run pytest tests/test_unanswered_telegram.py`: phase 3, run together with the issues file, 51 passed in all, with 14 deprecation warnings
- `uv run pytest tests/test_unanswered_issues.py`: after the review's fix, in the run with the noting file
- `uv run pytest tests/test_brain_compose.py`: phase 4, run together with `tests/test_gateway_compose.py` and the store file, 50 passed in all
- `uv run pytest tests/test_unanswered_store.py`: phase 4, in the same run
- The last command of the plan (the brain, gateway, readme, stack and trace files): of its files, phase 2 ran `tests/test_brain_memory.py` and phase 4 `tests/test_gateway_compose.py`

The review found that the test of row 2.8 did not force a pending result to be sent without waiting for its check. It now does. With the source changed for a moment to await the check, the test failed, once for a pending run and once for a task; the source was then restored. The test passed 10 times in a row.

## Specs outside the plan

For the commands, settings, files and messages that the changed source files give to someone outside, the spec folder was searched beyond the plan's front matter. Read where the search found something: `agent-evaluation.spec.md`, `overview.spec.md`, `owner-alerts.spec.md`, `text-agent.spec.md`, `trace-store.spec.md`. No behaviour of these was found made false.

## Deviations

- Rows 1.1 to 1.9: when the last visit of phase 1 started, the tests and the code were already in their files. That visit checked the tests against their rows, did not see them fail first and changed no source or test file.
- Rows 2.3 to 2.13: the last visit of phase 2 found the work in its files, so it did not see these tests fail first and changed no code or test.
- Rows 3.2 and 3.3: the last visit of phase 3 found the tests and the source change in place, did not see the tests fail first and edited only the plan's Completed cells.
- Row 1.7: the late function also cancels its check task when its own caller is cancelled. This keeps what happened before, which waiting with `asyncio.wait` alone would not.
- Rows 2.1 to 2.17: in an earlier visit, the completed marks of phase 2 were written in two edits, not one.
- Rows 1.4, 2.10, 2.13 and 3.2: some tests of these rows carry no criterion id, because each would pass without the criterion's result. These are the tests of the stores alone, of a late result with `SPEAKER_CASE_DAYS=0` and of a marker inside a longer line. The tests are kept, and another test in the same file carries each id.
- Row 2.4: the test also carries CASE-AC18, because its terminal runs are the ones that show that `think` leads to no case and no check.
- Rows 2.8, 2.10, 3.2 and 3.3: after the review, their test files were changed and their marks left as they were. Beside the fix above, the case that the row 2.10 test writes by hand now has a question, answer, ability and explanation, and the cases of the issues tests have ids in the store's form.
- Row 4.2: the test also asserts that `brain` gets `SPEAKER_LLM_MODEL`, so that it shows the whole of BSVC-AC9, whose id the row puts on it.
