# Code report: eval-any-of

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_eval_cases.py::test_a_list_of_alternatives_holds_when_one_of_them_does` |
| AC 2 | done | `tests/test_eval_cases.py::test_a_list_of_alternatives_holds_when_one_of_them_does` |
| AC 3 | done | `tests/test_eval_report.py::test_a_failed_list_of_alternatives_says_what_each_lacked` |
| AC 4 | done | `tests/test_eval_cases.py::test_a_case_without_the_new_kinds_loads_and_scores_as_before` |
| AC 5 | done | `tests/test_agent_cases.py::test_an_umbrella_answer_may_ask_back_without_a_call_but_not_name_weather` |
| AC 6 | done | `tests/test_agent_cases.py::test_exactly_three_cases_of_the_text_agent_must_pass` |
| AC 7 | done | `tests/test_eval_sample.py::test_page_explains_alternatives` |

## Verification

- `uv run pytest` and `make check`: not run by this step. The preview `tempergraph self-check` exited 127 with "the engine is not installed", so their results come from the gate.
- `tests/test_eval_cases.py`, `tests/test_eval_report.py`, `tests/test_eval_sample.py`: passed at their last runs.
- `tests/test_agent_cases.py` and `tests/test_evaluation_in_phoenix.py`: passed, 125 tests. `tests/test_evaluation_in_phoenix.py` passed again after reformatting, 105 tests.
- `uv run ruff check tests` and `uv run ruff format --check tests`: passed. `uv run mypy`: passed, run before that reformatting.

## Specs read beyond the plan

The behaviours that a search for the changed files' outside names found in these specs still hold:

- `docs/specs/agent-evaluation.spec.md`
- `docs/specs/brain-evaluation.spec.md`
- `docs/specs/evaluation-in-phoenix.spec.md`
- `docs/specs/evaluation-scores.spec.md`
- `docs/specs/evaluation-state.spec.md`

## Deviations

- `tests/test_evaluation_in_phoenix.py` is named by no row. The review asked for it: the test of PHX-B3 now also sends an `every_call` item and an `any_of` item with a nested `part` and `reminder`. The code already did this, so the added items were not seen to fail first.
