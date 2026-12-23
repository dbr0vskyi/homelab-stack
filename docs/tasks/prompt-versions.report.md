# Code report: prompt-versions

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_prompts.py::test_each_prompt_of_the_home_says_what_it_is` |
| AC 2 | done | `tests/test_prompts_sent.py::test_each_request_carries_its_prompts_text_as_the_file_has_it_now` |
| AC 3 | done | `tests/test_prompts.py::test_the_version_is_made_from_the_text_alone` |
| AC 4 | done | `tests/test_prompt_traces.py::test_a_runs_calls_name_the_prompts_that_their_agent_carries` |
| AC 5 | done | `tests/test_prompt_traces.py::test_the_own_entry_of_a_run_lists_what_its_requests_carried` |
| AC 6 | done | `tests/test_prompt_traces.py::test_a_runs_trace_names_the_version_that_was_sent` |
| AC 7 | done | `tests/test_agent_evaluation.py::test_the_report_names_the_model_and_fingerprints_the_instructions` |
| AC 8 | done | `tests/test_prompts.py::test_the_prompts_command_lists_each_prompt_without_a_key` |
| AC 9 | done | `tests/test_prompts.py::test_missing_facts_fail_no_answer` |
| AC 10 | done | `tests/test_prompts_guide.py::test_the_guide_says_what_a_trace_shows_and_how_to_compare_and_change` |
| AC 11 | done | `tests/test_prompts.py::test_the_prompts_of_the_repository_have_no_problem` |

## The texts sent are unchanged (AC 2)

`git diff bbafde4 HEAD` on the seven prompt files, `bbafde4` being the merge of `main` that the run began from, shows that each differs only by the six lines of front matter added at its top. `main` holds no commit that this branch lacks.

## Verification

The plan's commands are `uv run pytest` and `make check`. The preview, `tempergraph self-check`, exited 127 with "the engine is not installed" on every visit. At the gate after the second visit, `make check` stopped at its format check on `src/homespeaker/cli.py`.

On the last visit, after the judge's findings, a person asked for the whole of `make check`, and it was run directly: it passed (`ruff check`, `ruff format --check`, `mypy`, the shell syntax check, and `pytest` with 2074 passed, 1 deselected and 83 warnings). Its `pytest` step is `uv run pytest`, which was not run a second time.

What the step's earlier runs showed:

- Phase 1: `tests/test_prompts.py`, `tests/test_prompts_sent.py`, `tests/test_agent.py`, `tests/test_stages.py`, `tests/test_agent_evaluation.py`, `tests/test_gateway_hand_over.py`, `tests/test_gateway_follow_up.py` and `tests/test_brain_agent.py`: 245 passed. `ruff check` and `ruff format --check`: clean.
- Phase 2: `tests/test_prompt_traces.py` and `tests/test_tracing.py`: 60 passed. `ruff check`, `ruff format --check` and `mypy`: passed.
- Phase 3: `tests/test_prompts.py`: 47 passed.
- Phase 4: `tests/test_prompts_guide.py`: 2 passed.
- After the gate did not find the test of AC 9: its two cases were renamed to `not-yaml` and `field-missing` and moved out of the decorator, so that the `# AC 9` comment stands on a one-line decorator above the test. What it asserts is unchanged. `tests/test_prompts.py`: 47 passed; `ruff check` and `ruff format --check` on that file and `mypy`: passed. That this is what the gate missed is an inference, not seen, as the preview could not run.
- After the failed format check: `src/homespeaker/cli.py` was formatted as `ruff format` asks (a missing space after a comma, and the parentheses of an `except` clause with two types). `uv run ruff format --check` on the repository: 457 files already formatted. `uv run ruff check` and `uv run mypy`: passed. `tests/test_prompts.py`: 47 passed.
- After the judge's findings on the tests (no source file changed):
  - PRM-AC17: the taken name left the table of wrong files for a test of its own, `test_a_name_that_two_prompts_have_is_found_at_both_files`, which asks that both files are told what only the check of a name held twice says. With the loop over `holders` in `problems()` taken out it failed; the loop was then put back.
  - `test_a_kept_call_of_a_task_is_stored_without_what_it_carried` lost its tags TRACE-AC13 and AC 4, as it reads no trace entry. Other tests still carry both.
  - `test_a_closing_request_behind_an_open_search_names_no_closing_line` is now tagged TRACE-B14, with a comment that the test above it proves the naming of a closing line.
  - `tests/test_prompts.py`, `tests/test_prompt_traces.py` and `tests/test_tracing.py`: 107 passed. `ruff check` and `ruff format --check`: clean.

## Specs outside the plan's front matter

No behaviour outside the plan's list was found false. Searched `docs/specs/` for what the changed files give to someone outside, and read what the search found on: `brain.spec.md` (BRAIN-B6), `brain-records.spec.md` (BREC-B1, BREC-B32), `question-journal.spec.md` (JRN-B2, and what `ask`, `eval` and `voice-check` add to the journal), `question-cases.spec.md` (the commands that note no question), `evaluation.spec.md` (EVAL-B31), `settings.spec.md` (what `homespeaker config` prints) and `overview.spec.md` (the commands of the README).

## Deviations

- The design: none.
- On no visit of the code step did the preview run the verification commands: each time it exited 127 because the `tempergraph` engine is not installed. The installer was not run.
- On the last visit `make check` was run as a plain command, outside the preview, because a person asked for it and the preview could not run.
- The plan's status was set to `in-progress` at the end of the first visit of phase 1, not at its start.
- Phase 2 also ran `ruff check`, `ruff format --check` and `mypy`, which its rows do not name.
- Row 2.1: no new test reads what a request that got no end carried; the row asks for answered and failed calls only.
- Row 4.1: its two tests search the text of the guide, as the row asks, although the code step's instructions say to write no such test.
- The guide's Phoenix filter was not tried on a running Phoenix.

## After the run

- `make check` passed after the last merge with `main`: 2659 tests.
- Merged with `main`, which brought the joined traces, the fair check of answers, the clearer hearing and the check of web addresses. The run's trace ids clashed with those of the joined traces and were renumbered: TRACE-B14 to TRACE-B19 and TRACE-AC13 to TRACE-AC20.
- The text of each of the seven prompts equals its file on `main`, byte for byte. Only the front matter was added.
- The line on speech recognition that `main` adds to a spoken question is an added line like the others. A trace names it `speech-recognition`.
- With `homespeaker eval --spoken` the fingerprint of the report covers the prompt and the lines of a spoken question, as on `main`. It then does not begin with the version of `voice-agent` that a trace names.
- The review's findings: 1 is fixed, as the lasting test looks for every line of front matter; 2 is met by a test that each line of a spoken question has a name, while a line that another caller adds without a name is still sent and not shown; 3 is fixed in the guide; 4 holds, as the link opens.
- The run paused once, when its retries were used up. The judge's findings on three tests were right, and the agent that operated the run sent it back to fix them. This was an agent's decision, not the owner's.
- The guide's two filters were then tried on Phoenix 23.2.0 with made-up traces. `==` found the runs with one version of the prompt, and `in` also found the run that held two. The model calls and the top entries showed the names and versions as the guide says.
