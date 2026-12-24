# Code report: eval-any-of

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_eval_cases.py::test_a_list_of_alternatives_holds_when_one_of_them_does` |
| AC 2 | done | `tests/test_eval_cases.py::test_a_list_of_alternatives_holds_when_one_of_them_does` |
| AC 3 | done | `tests/test_eval_report.py::test_a_failed_list_of_alternatives_says_what_each_lacked` |
| AC 4 | done | `tests/test_eval_cases.py::test_a_case_without_the_new_kinds_loads_and_scores_as_before` |
| AC 5 | done | `tests/test_agent_cases.py::test_an_umbrella_answer_may_ask_back_without_a_call` |
| AC 6 | done | `tests/test_agent_cases.py::test_exactly_three_cases_of_the_text_agent_must_pass` |
| AC 7 | done | `tests/test_eval_sample.py::test_page_explains_alternatives` |

## Verification

- `uv run pytest`: the full suite was not run. The phases' own runs covered only their test files. `tests/test_eval_cases.py` and `tests/test_eval_report.py` passed, 131 tests. `tests/test_agent_cases.py` and `tests/test_eval_sample.py` passed, 31 tests. `tests/test_eval_report.py` and `tests/test_eval_sample.py` passed again after their last edits, 73 tests. After the last edit of `tests/test_eval_cases.py`, it and `tests/test_agent_cases.py` passed, 87 tests, and `uv run ruff check tests`, `uv run ruff format --check tests` and `uv run mypy` passed.
- `make check`: not run. Of its parts, `uv run ruff check src tests`, `uv run ruff format --check src tests` and `uv run mypy` passed; the shell syntax check was not run.
- The preview `tempergraph self-check` did not run: it exited 127 with "the engine is not installed". So neither verification command has a result from this step; the gate's run is the first.

## Specs read beyond the plan

The behaviours that a search for the changed files' outside names found in these specs still hold:

- `docs/specs/agent-evaluation.spec.md`
- `docs/specs/brain-evaluation.spec.md`
- `docs/specs/evaluation-in-phoenix.spec.md`
- `docs/specs/evaluation-scores.spec.md`
- `docs/specs/evaluation-state.spec.md`

## Deviations

- None
