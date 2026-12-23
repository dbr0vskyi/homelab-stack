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

The results of `uv run pytest` and `make check` in full are not in this report: the gate and its preview run them.

- `uv run pytest`: the phases' runs showed: phase 1, `test_eval_state.py`, `test_eval_checks.py`, `test_eval_cases.py` and `test_eval_sample.py`, 202 passed; phase 2, `test_eval_run.py`, `test_eval_report.py`, `test_eval_scores.py` and `test_agent_evaluation.py`, 186 passed; phase 3, `test_brain_agent.py` and `test_brain_evaluation.py`, 32 passed; phase 4, `test_brain_evaluation.py` and `test_brain_client.py`, 52 passed; phase 5, `test_brain_suites.py` and `test_eval_suites.py`, 34 passed. No phase ran `test_costs.py` or `test_brain_limits.py`, which cover the moved pricing code.
- After the last change to the tests, `test_eval_state.py`, `test_eval_checks.py`, `test_eval_sample.py`, `test_eval_report.py`, `test_agent_evaluation.py`, `test_eval_suites.py`, `test_brain_evaluation.py`, `test_brain_client.py` and `test_brain_suites.py` were run: 349 passed and 1 failed, the moved test in `test_eval_state.py`, on a name clash in that file. With the clash fixed, `test_eval_state.py` gave 62 passed.
- `make check`: of its parts, `ruff check tests`, `ruff format --check tests` and `mypy` were clean after the last change.

## Deviations

- Rows 3.13 and 4.12: a lone researcher that reaches its limit ends with "no report" and exit code 0, not with `LimitReached`.
- Rows 4.3 and 4.13: the fingerprint of a tool that the Claude API runs is its whole declaration without `cache_control`.
- Row 4.10: the test runs `eval-accept no-such-suite`, which exits with code 2.
- Row 4.8: the time-out test moves the event loop's clock once the request is under way.
- Row 4.15: `cli.py` renames `_unreadable_voice_prompt` to `_unreadable_prompt`.
- Row 5.12: step 3 of the prompts guide no longer names `voice-agent` as the only measured prompt.
- Each id that a row names under `Proves` is on a test in the row's file. A test with a task criterion may assert only the part of it that its row describes:
  - `test_eval_checks.py` (AC 8): the spoken part and the answer are checked apart, not the length or the links of the spoken part.
  - `test_eval_report.py` (AC 8, AC 13): the report keeps and checks the spoken part, and marks a run whose model could not be asked. The refusal to accept such a report is asserted in `test_eval_scores.py`, `test_agent_evaluation.py` and `test_brain_evaluation.py`.
  - `test_agent_evaluation.py` (AC 10): a failed run's calls are in the cost. Searches and cached input are not in this test.
  - `test_brain_suites.py` (AC 10): the README says that the cost is not measured. No test can show a measured cost that does not exist.
  - `test_brain_evaluation.py` (AC 11): a wrong set of brain prompts is refused. That a new prompt has no suite is asserted in `test_brain_suites.py`.
  - `test_brain_evaluation.py` and `test_brain_client.py` (AC 14): the merge check measures made-up suites with no key, and other programs load no agent library. The run of every case of the four suites is in `test_brain_suites.py`.
  - `test_eval_suites.py` (AC 12): the number of cases and their prompts, not what each case holds.
- Row 1.4: the test of EVST-AC7 moved from `tests/test_brain_evaluation.py` to `tests/test_eval_state.py`, where it runs the brain, because only the brain decides that a refused task does not reach the researcher.
- Rows 5.2 and 5.5 both name BEV-AC17, so `test_brain_suites.py` and `test_eval_suites.py` both count the cases of the four suites.
- The test of AC 2 compares each request with literal values, the current prompt files and the registered tools. It does not compare with requests recorded at the base commit, and it does not require the system text to hold nothing but the prompt.
- Where no single test asserted a criterion, one was extended or two were joined, in rows 1.1 to 1.4, 2.1, 2.2, 2.3, 3.1, 4.2 to 4.5, 4.7, 4.8, 5.2 and 5.3.
## Known limit

- In an evaluation a task started in a run stays `waiting`, as no task is worked on. A later list of tasks in the same run shows it as waiting also where the service would have it running.
- The service refuses a research task when not even a closing request of the researcher fits the money left (BLIM). The stand-in researcher sends no request, so in an evaluation such a task reaches it and counts as given. This was read in `brain/limits.py` and not tested. The limit of 3 research tasks holds in both.
- The test of BEV-B30 in `tests/test_brain_suites.py` allows only a listed set of words that start with a capital. A case that the owner adds with a new such word fails the test until the word is added to the list. The list is there so that a new name is a deliberate addition.

## Specs outside the plan

Searched for the commands, files and fields that the changed source files give to someone outside, and read the matching behaviours in `brain-tasks.spec.md`, `brain-records.spec.md`, `brain-web-addresses.spec.md`, `question-journal.spec.md`, `prompts.spec.md`, `agent-traces.spec.md`, `question-cases.spec.md` and `overview.spec.md`. Found none that the change makes false. A run of a brain suite sends no trace (BEV-B19), so TRACE-B1 has nothing to say of it.
