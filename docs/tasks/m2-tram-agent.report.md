# Code report: m2-tram-agent

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_trams_tool.py::test_ask_offers_the_tool_and_gives_a_lines_departures` |
| AC 2 | done | `tests/test_trams_tool.py::test_each_departure_has_its_facts_soonest_first` |
| AC 3 | done | `tests/test_trams_tool.py::test_a_name_that_selects_no_stop_gives_the_names_of_trams_next` |
| AC 4 | done | `tests/test_trams_tool.py::test_no_timetable_is_said_in_words` |
| AC 5 | done | `tests/test_trams_timetable.py::test_the_command_is_held_back_by_a_failure_in_the_function` |
| AC 6 | done | `tests/test_agent_evaluation.py::test_the_report_is_printed_and_written_and_gives_the_exit_code` |
| AC 7 | done | `tests/test_agent_evaluation.py::test_compare_prints_what_changed_and_fails_on_a_newly_failing_case` |
| AC 8 | done | `tests/test_agent_evaluation.py::test_eval_without_the_api_key_exits_2_and_runs_no_case` |
| AC 9 | done | `tests/test_golden_cases.py::test_every_situation_has_its_case` |
| AC 10 | done | `tests/test_golden_cases.py::test_every_case_about_departures_expects_the_tram_call` |
| AC 11 | done | `tests/test_agent_evaluation.py::test_the_report_names_the_model_and_fingerprints_the_instructions` |
| AC 12 | done | `tests/test_agent_evaluation.py::test_every_run_sends_one_trace_marked_as_an_evaluation` |
| AC 13 | done | `tests/test_readme.py::test_one_section_of_the_readme_shows_tram_questions_and_evaluations` |

## Verification

The plan's commands are `uv run pytest` and `make check`. The phases ran only their own test files:

- Phase 1: `tests/test_trams_web.py`, `tests/test_trams_timetable.py`, `tests/test_trams_cli.py`: 121 passed; ruff and mypy clean
- Phase 2: `tests/test_trams_tool.py`, `tests/test_agent.py`, `tests/test_tools.py`: 60 passed; ruff check, ruff format --check and mypy clean
- Phase 3: `tests/test_tracing.py`, `tests/test_eval_report.py`: 43 passed
- Phase 4: `tests/test_agent_evaluation.py`, `tests/test_cli.py`: 43 passed; ruff check, ruff format --check and mypy clean
- Phase 5: `tests/test_golden_cases.py`, `tests/test_readme.py`: 11 passed; ruff check, ruff format --check and mypy run
- After the review: `tests/test_agent_evaluation.py`, `tests/test_trams_web.py`, `tests/test_trams_timetable.py`, `tests/test_golden_cases.py`: 134 passed. The new no-key test and the new pause assertions were also run with the log redaction of `eval` and the 10-minute pause switched off, and failed; both source files were then restored

Not checked: `homespeaker eval` was not run against the real model, and the trace mark `langfuse.environment` was not checked against a Langfuse server.

## Deviations

- Row 1.10: `fetch` waits `min(silent_seconds, seconds)` for the name lookup, so that a shortened limit in all still holds
- Row 1.5: both loads that follow the failed download pass the clock 10 minutes on
- Row 1.6: the test of a data folder that takes no new file uses `chmod`, so it assumes that tests do not run as root
- `tests/test_agent_evaluation.py` has a test no row describes: `eval` puts no key in its output, logs or report (CFG-B5)
- Row 1.5: the updated test also asserts that no request is made within the 10 minutes, with a cached copy and without one
- Rows 1.6, 4.3, 4.6 and 5.1: some tests carry a behaviour id (TRAM-B36, AEV-B1, AEV-B9, AGT-B35) instead of the criterion comment of the row, because they do not by themselves prove that criterion; other tests in the same files carry it

## Specs checked outside the plan

- None: the plan's front matter names all seven files of `docs/specs/`
