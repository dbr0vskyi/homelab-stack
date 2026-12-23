# Code report: smart-agent-suites

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_brain_evaluation.py::test_each_part_runs_as_in_service_up_to_its_limits` |
| AC 2 | done | `tests/test_brain_agent.py::test_the_requests_of_the_service_are_as_before_the_new_options` |
| AC 3 | done | `tests/test_brain_evaluation.py::test_an_evaluation_reaches_nothing_of_the_home` |
| AC 4 | done | `tests/test_brain_evaluation.py::test_a_run_gives_what_it_stored_and_leaves_nothing_behind` |
| AC 5 | done | `tests/test_eval_state.py::test_the_function_is_given_what_the_case_states` |
| AC 6 | done | `tests/test_brain_evaluation.py::test_a_run_gives_what_it_stored_and_leaves_nothing_behind` |
| AC 7 | done | `tests/test_brain_evaluation.py::test_the_stand_in_gives_the_cases_report_and_the_web_is_not_asked` |
| AC 8 | done | `tests/test_brain_evaluation.py::test_a_spoken_part_is_checked_for_length_links_and_symbols` |
| AC 9 | done | `tests/test_eval_run.py::test_every_answer_of_a_suite_is_checked` |
| AC 10 | open | `tests/test_brain_evaluation.py::test_the_report_counts_each_models_tokens_cache_and_searches` |
| AC 11 | done | `tests/test_brain_suites.py::test_every_prompt_is_measured_by_a_suite` |
| AC 12 | done | `tests/test_brain_suites.py::test_the_repository_holds_the_cases_of_each_suite` |
| AC 13 | done | `tests/test_eval_scores.py::test_a_report_of_a_run_that_could_not_ask_the_model_is_refused` |
| AC 14 | done | `tests/test_brain_suites.py::test_a_fake_model_goes_through_every_case_of_a_suite` |

AC 10 is open in one part. The cost in the report counts web searches and cached input. The README does not give the measured cost of a full run of `chat`, `background`, `researcher` or `voice-research`: it says for each that it is not measured, with no number. This run makes no real model call and no real web request, so the owner has to run each suite once and write the cost in.

## Verification

The plain runs below did not include `uv run pytest` or `make check` in full. The preview that was to run them, `tempergraph self-check`, exited 127 with "the engine is not installed", so it ran nothing. The gate runs both commands. After the last change, which moved three criterion comments in `tests/test_brain_evaluation.py` to sit directly above their tests, that file was run again (35 passed), and `ruff check tests` and `ruff format --check tests` were clean.

- `uv run pytest`: not run by the phases as a whole. After the criterion labels were corrected, `test_eval_state.py`, `test_eval_checks.py`, `test_eval_suites.py`, `test_eval_run.py`, `test_eval_report.py`, `test_agent_evaluation.py`, `test_brain_client.py`, `test_brain_suites.py`, `test_brain_agent.py` and `test_brain_evaluation.py` were run: 396 passed. `ruff check tests`, `ruff format --check tests` and `mypy` were clean. The phases' runs showed: phase 1, `test_eval_state.py`, `test_eval_checks.py`, `test_eval_cases.py` and `test_eval_sample.py`, 202 passed; phase 2, `test_eval_run.py`, `test_eval_report.py`, `test_eval_scores.py` and `test_agent_evaluation.py`, 186 passed; phase 3, `test_brain_agent.py` and `test_brain_evaluation.py`, 32 passed; phase 4, `test_brain_evaluation.py` and `test_brain_client.py`, 52 passed; phase 5, `test_brain_suites.py` and `test_eval_suites.py`, 34 passed. No phase ran `test_costs.py` or `test_brain_limits.py`, which cover the moved pricing code.
- `make check`: not run by the phases. They ran `ruff check`, `ruff format --check` and `mypy` on their changes, which were clean.

## Deviations

- Rows 3.13 and 4.12: a lone researcher that reaches its limit ends with "no report" and exit code 0, not with `LimitReached`.
- Rows 4.3 and 4.13: the fingerprint of a tool that the Claude API runs is its whole declaration without `cache_control`.
- Row 4.10: the test runs `eval-accept no-such-suite`, which exits with code 2.
- Row 4.8: the time-out test moves the event loop's clock once the request is under way.
- Row 4.15: `cli.py` renames `_unreadable_voice_prompt` to `_unreadable_prompt`.
- Row 5.12: step 3 of the prompts guide no longer names `voice-agent` as the only measured prompt.
- A test carries a criterion id only when it asserts that criterion, and otherwise a behaviour id or none. So the file of these rows has no test of this change with an id that the row's `Proves` names: 1.4 (EVST-AC7, AC 7), 1.5 (AC 8), 1.7 (AC 4), 2.2 (AC 8, AC 9), 2.5 (EREP-AC18, AC 13), 2.7 (EREP-AC17, EREP-AC18, AC 10, AC 13), 3.7 (AC 13), 4.1 (AC 11), 4.8 (AC 13), 4.9 (AC 14), 4.10 (AC 14), 5.4 (AC 10), 5.5 (BEV-AC17, AC 12). Each of these ids is on a test in another file or in the same file under another row, AC 10 only for the part named above. Each command of the proof table still finds its criterion in its file.
- AC 10 is on `tests/test_eval_report.py` and `tests/test_brain_evaluation.py` for the cost in the report alone: no test can show a measured cost that does not exist.
- The test of AC 2 compares each request with literal values, the current prompt files and the registered tools. It does not compare with requests recorded at the base commit, and it does not require the system text to hold nothing but the prompt.
- Where no single test asserted a criterion, one was extended or two were joined, in rows 1.1 to 1.4, 2.1, 2.2, 2.3, 3.1, 4.2 to 4.5, 4.7, 4.8, 5.2 and 5.3.
- Row 5.5: the test of the repository's suites does not count the cases; `tests/test_brain_suites.py` does.

## Known limit

- In an evaluation a task started in a run stays `waiting`, as no task is worked on. A later list of tasks in the same run shows it as waiting also where the service would have it running.
- The service refuses a research task when not even a closing request of the researcher fits the money left (BLIM). The stand-in researcher sends no request, so in an evaluation such a task reaches it and counts as given. This was read in `brain/limits.py` and not tested. The limit of 3 research tasks holds in both.
- The test of BEV-B30 in `tests/test_brain_suites.py` allows only a listed set of words that start with a capital. A case that the owner adds with a new such word fails the test until the word is added to the list. The list is there so that a new name is a deliberate addition.

## Specs outside the plan

Searched for the commands, files and fields that the changed source files give to someone outside, and read the matching behaviours in `brain-tasks.spec.md`, `brain-records.spec.md`, `brain-web-addresses.spec.md`, `question-journal.spec.md`, `prompts.spec.md`, `agent-traces.spec.md`, `question-cases.spec.md` and `overview.spec.md`. Found none that the change makes false. A run of a brain suite sends no trace (BEV-B19), so TRACE-B1 has nothing to say of it.
