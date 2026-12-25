# Code report: line-not-in-timetable~r1

This visit closes the two gaps of a second review: the spelling of a line in the new lookup had no test, and `ABSENT-B1` did not state what happens with a calendar that has no date to give. No code under `src/` changed. The rows of the plan were built by the earlier run.

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_trams_tool.py::test_an_absent_line_is_said_not_to_be_in_the_timetable` |
| AC 2 | done | `tests/test_trams_tool.py::test_a_line_that_is_in_the_timetable_is_not_said_to_be_absent` |
| AC 3 | done | `tests/test_trams_tool.py::test_only_the_message_tells_an_absent_line_apart` |
| AC 4 | done | `tests/test_golden_cases.py::test_a_line_that_the_fixed_data_do_not_name_is_absent_from_the_timetable` |

## Changes of this visit

- `tests/test_trams_board.py`: `test_a_line_that_runs_nowhere_is_absent` gains a case for line `L5`, which runs only at another stop, asked for as ` l5 `.
- `tests/test_golden_cases.py`: the test of `AEV-AC23` asks for line ` 50 ` where it asked for `50`.
- `docs/specs/absent-tram-line.spec.md`: `ABSENT-B1` and `ABSENT-AC1` state the case of a calendar with no start date, end date or added date. The first two scenarios of `ABSENT-B1` are merged, as a behaviour has at most three.

## Verification

Both new cases passed on the code as it is (`uv run pytest tests/test_trams_board.py tests/test_golden_cases.py`: 102 passed). Each wrong version was then put in the code, one at a time, run with the same command, and restored:

| Wrong version | Result |
|---|---|
| `_line_absent` compares `number == line` without `line_key` | 1 failed: the ` l5 ` case of the board test |
| `next_departures` passes the raw `line` to `_line_absent` | 1 failed: the ` l5 ` case of the board test |
| `fixed_departures` tests the raw `line` against `_LINES` | 1 failed: the test of `AEV-AC23` |

The plan's commands are run through the gate's preview. Its first complete run failed: a line of the edited golden test was too long for the linter, which also fails the test of `tests/test_dev_checks.py` that runs `make check`. The line is wrapped, with the same text. After that, `uv run pytest tests/test_dev_checks.py tests/test_golden_cases.py` passed (51 tests), and `uv run ruff check`, `uv run ruff format --check` and `uv run mypy` passed.

## Deviations

- The spec and the two test cases are changed on the request of this visit, with no plan row of their own. Section 4 of the plan says that no document needs an update.
