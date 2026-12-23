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

The phases ran their own test files. The final run of the plan's commands did not happen: the preview command ended with exit code 127, `the engine is not installed`. None of the plan's commands has run on the finished tree, so the gate's run is the first.

After the phases, `ruff check`, `ruff format --check` and `mypy` passed on the seven Python files of phases 3 and 4.

- `make check`: not run by any phase
- `uv run pytest tests/test_unanswered_notes.py`: phase 1, 40 passed
- `uv run pytest tests/test_brain_noting.py`: phase 2, 16 passed, also with four runs started together
- `uv run pytest tests/test_unanswered_telegram.py`: phase 3, run together with the issues file, 51 passed in all
- `uv run pytest tests/test_unanswered_issues.py`: phase 3, in the same run
- `uv run pytest tests/test_brain_compose.py`: phase 4, run together with `tests/test_gateway_compose.py` and the store file, 50 passed in all
- `uv run pytest tests/test_unanswered_store.py`: phase 4, in the same run

Phase 2 also ran `tests/test_brain_memory.py`, which passed.

## Specs outside the plan

For the commands, settings, files and messages that the changed source files give to someone outside, the spec folder was searched beyond the plan's front matter. Read where the search found something: `brain.spec.md`, `owner-alerts.spec.md`, `overview.spec.md`, `trace-store.spec.md`. No behaviour was found made false, and none of these specs was edited.

One wording a reader could take more widely: BRAIN-B1 says that a model request of the brain names the model of `SPEAKER_BRAIN_MODEL`. The check that the brain's service now makes (row 2.15) names the model of `SPEAKER_LLM_MODEL`, as CASE-B6 and the scenario in `brain-service.spec.md` say. BRAIN-B1 was read as covering the requests of a run, as its criterion BRAIN-AC3 does, and a check is not part of a run.

## Deviations

- Row 1.7: the late function also cancels its check task when its own caller is cancelled. This keeps what happened before, which waiting with `asyncio.wait` alone would not.
- Rows 2.1 to 2.17: the completed marks of phase 2 were written in two edits, not one.
