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

The plan's commands are `uv run pytest` and `make check`. The code step runs them only through the preview, `tempergraph self-check`, which exited 127 with "the engine is not installed" on the two earlier visits. At the gate that followed them, `make check` stopped at its format check on `src/homespeaker/cli.py`. What the step's own runs showed:

- Phase 1: `tests/test_prompts.py`, `tests/test_prompts_sent.py`, `tests/test_agent.py`, `tests/test_stages.py`, `tests/test_agent_evaluation.py`, `tests/test_gateway_hand_over.py`, `tests/test_gateway_follow_up.py` and `tests/test_brain_agent.py`: 245 passed. `ruff check` and `ruff format --check`: clean.
- Phase 2: `tests/test_prompt_traces.py` and `tests/test_tracing.py`: 60 passed. `ruff check`, `ruff format --check` and `mypy`: passed.
- Phase 3: `tests/test_prompts.py`: 47 passed.
- Phase 4: `tests/test_prompts_guide.py`: 2 passed.
- After the gate did not find the test of AC 9: its two cases were renamed to `not-yaml` and `field-missing` and moved out of the decorator, so that the `# AC 9` comment stands on a one-line decorator above the test. What it asserts is unchanged. `tests/test_prompts.py`: 47 passed; `ruff check` and `ruff format --check` on that file and `mypy`: passed. That this is what the gate missed is an inference, not seen, as the preview could not run.
- After the failed format check: `src/homespeaker/cli.py` was formatted as `ruff format` asks (a missing space after a comma, and the parentheses of an `except` clause with two types). `uv run ruff format --check` on the repository: 457 files already formatted. `uv run ruff check` and `uv run mypy`: passed. `tests/test_prompts.py`: 47 passed.

## Specs outside the plan's front matter

No behaviour outside the plan's list was found false. Searched `docs/specs/` for what the changed files give to someone outside, and read what the search found on: `brain.spec.md` (BRAIN-B6), `brain-records.spec.md` (BREC-B1, BREC-B32), `question-journal.spec.md` (JRN-B2, and what `ask`, `eval` and `voice-check` add to the journal), `question-cases.spec.md` (the commands that note no question), `evaluation.spec.md` (EVAL-B31), `settings.spec.md` (what `homespeaker config` prints) and `overview.spec.md` (the commands of the README).

## Deviations

- The design: none.
- On no visit of the code step did the preview run the verification commands: each time it exited 127 because the `tempergraph` engine is not installed. The installer was not run.
- The plan's status was set to `in-progress` at the end of the first visit of phase 1, not at its start.
- Phase 2 also ran `ruff check`, `ruff format --check` and `mypy`, which its rows do not name.
- Row 2.1: no new test reads what a request that got no end carried; the row asks for answered and failed calls only.
- Row 4.1: its two tests search the text of the guide, as the row asks, although the code step's instructions say to write no such test.
- The guide's Phoenix filter was not tried on a running Phoenix.
