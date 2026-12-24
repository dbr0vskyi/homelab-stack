# Code report: eval-any-of

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_eval_cases.py::test_a_list_of_alternatives_holds_when_one_of_them_does` |
| AC 2 | done | `tests/test_eval_cases.py::test_a_list_of_alternatives_holds_when_one_of_them_does` |
| AC 3 | done | `tests/test_eval_report.py::test_a_failed_list_of_alternatives_says_what_each_lacked` |
| AC 4 | done | `tests/test_eval_cases.py::test_a_case_without_the_new_kinds_loads_and_scores_as_before` |
| AC 5 | done | `tests/test_agent_cases.py::test_an_umbrella_answer_may_ask_back_when_it_names_no_weather` |
| AC 6 | done | `tests/test_agent_cases.py::test_exactly_three_cases_of_the_text_agent_must_pass` |
| AC 7 | done | `tests/test_eval_sample.py::test_page_explains_alternatives` |

## Verification

- `uv run pytest tests/test_eval_cases.py -q`: passed, 65 tests.
- `uv run pytest tests/test_agent_cases.py -q`: passed, 20 tests.
- `uv run pytest` and `make check`: not run by this step. The preview `tempergraph self-check` exited 127 with "the engine is not installed", so their results come from the gate.

## Specs read beyond the plan

The behaviours that a search for the changed files' outside names found in these specs still hold (read on an earlier visit; this visit changed no source file):

- `docs/specs/agent-evaluation.spec.md`
- `docs/specs/brain-evaluation.spec.md`
- `docs/specs/evaluation-in-phoenix.spec.md`
- `docs/specs/evaluation-scores.spec.md`
- `docs/specs/evaluation-state.spec.md`

## Deviations

- Rows 2.1 and 2.3: `misheard-umbrella` was corrected by hand after the run. The run's request had refused an answer that asks back after looking up another place, which the task calls right as long as no weather is named. The case now has two alternatives instead of three, and a run that looks up Berlin and another place no longer passes when it names weather.
- `tests/test_evaluation_in_phoenix.py` is named by no row. The review asked for it: the test of PHX-B3 also sends an `every_call` item and an `any_of` item with a nested `part` and `reminder`. The code already did this, so the added items were not seen to fail first.
- Rows 1.1, 1.2 and 2.1: their changes were already in their files, because those files were edited after the rows were first marked. This visit ran their test files and marked them again, and changed no test or source file.

## For the pull request

- The scores of `voice-agent` and `misheard` were taken and accepted again after the run, so `homespeaker eval-check` passes.
