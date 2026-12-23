# Code report: asking-back

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_unanswered_notes.py::test_the_model_is_told_of_asking_back_and_of_misheard_words` |
| AC 2 | done | `tests/test_unanswered_notes.py::test_a_check_is_told_whether_the_question_was_spoken` |
| AC 3 | done | `tests/test_unanswered_eval.py::test_the_repository_holds_check_cases_of_asking_back_and_of_spoken_questions` |
| AC 4 | done | `tests/test_unanswered_eval.py::test_case_eval_checks_each_case_as_the_home_does_and_leaves_nothing` |
| AC 5 | open | No test can prove it, because it is the operator's measurement with the real model, 3 runs of `uv run homespeaker case-eval`, and tests never touch the network. |
| AC 6 | done | `tests/test_unanswered_notes.py::test_a_check_is_told_whether_the_question_was_spoken` |

## Verification

The plan's commands, `uv run pytest` and `make check`, were not run by this step. The preview, `tempergraph self-check`, exited 127 with `the engine is not installed`, so both are left to the gate. After the review, `uv run pytest tests/test_unanswered_notes.py tests/test_unanswered_eval.py` showed 58 passed, `ruff check` and `ruff format --check` on those two files passed, and `mypy` found no issues. The phases' own test runs showed:

- Phase 1, `uv run pytest tests/test_unanswered_notes.py tests/test_unanswered_eval.py`: 3 tests failed before the code change (no `spoken` in the call, and the case file refused `spoken`), then 55 passed
- Phase 2, `uv run pytest tests/test_unanswered_notes.py`: the new test of asking back and misheard words failed before the instructions changed, then 46 passed. The test of what tool results show is a guard and passed from the start
- Phase 3, `uv run pytest tests/test_unanswered_eval.py`: the new test of the case file failed before the cases changed, then 12 passed

Parts of `make check` run on their own after the last phase: `uv run ruff check` on `src/homespeaker/unanswered` and the two test files found one PT018 in the new case-file test, which was fixed, then passed (`uv run pytest tests/test_unanswered_eval.py`: 12 passed); `uv run ruff format --check` on the same paths passed, also after that fix; `uv run mypy` found no issues. The shell syntax check was not run, and no shell script changed.

## Specs read outside the plan's front matter

Searched `docs/specs/` for the check, its cases, the case file, the command and the causes and abilities it names. None of the behaviours found is made false by this change:

- `ability-issues.spec.md` (ISS-B2): a kept misheard weather question names `weather`, so an issue of that ability is opened although the home has the weather, as the plan's hand-off says
- `owner-alerts.spec.md` (ALR-B5, TGB-B10), `case-store.spec.md` (STORE-B6), `question-journal.spec.md`, `telegram-bot.spec.md`, `brain-tasks.spec.md` (BTASK-B6), `tram-departures-tool.spec.md` (AGT-B31)

## Deviations

- Row 2.1: the test asserts longer phrases than the plan lists for CHK-AC9 and CHK-AC10, so that an instruction saying the opposite fails it
- Row 3.1: instead of counting at least 2 spoken `misheard` cases not answered, the test names the 2 new ones, because the older cases already satisfy the count

## Left for the operator

- AC 5: run `uv run homespeaker case-eval` 3 times. It holds when `Wrongly found` is `none` and `Misses` names no refusal
