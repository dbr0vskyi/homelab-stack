# Code report: line-not-in-timetable

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_trams_tool.py::test_an_absent_line_is_said_not_to_be_in_the_timetable` |
| AC 2 | done | `tests/test_trams_tool.py::test_a_line_that_is_in_the_timetable_is_not_said_to_be_absent` |
| AC 3 | done | `tests/test_trams_tool.py::test_only_the_message_tells_an_absent_line_apart` |
| AC 4 | done | `tests/test_golden_cases.py::test_a_line_that_the_fixed_data_do_not_name_is_absent_from_the_timetable` |

## Verification

The phases ran their own test files only. These are their reports; the join ran no test of its own before the preview of the plan's commands. A later visit, which added the `line_absent` assertions to the board test of a line that stops there (row 1.1, `ABSENT-AC1`), ran `uv run pytest tests/test_trams_board.py`: passed, 79 tests. The assertions guard behaviour that was already built, so they passed on their first run.

- `uv run pytest tests/test_trams_board.py tests/test_trams_tool.py tests/test_golden_cases.py`: not run as one command by a phase. `tests/test_trams_board.py`: passed, 79 tests (phase 1). `tests/test_trams_tool.py`: passed, 77 tests (phase 2). `tests/test_golden_cases.py`: passed, 22 tests (phase 3).
- `uv run pytest`: not run by any phase.
- `make check`: not run by any phase.

Specs outside the plan's front matter: phase 1 searched them and found none made false. The join searched `docs/specs/` for the tool, the departure board, the fixed data and the messages about a line, and read the matching lines of `agent-cases.spec.md`, `case-check.spec.md`, `case-check-evaluation.spec.md`, `question-cases.spec.md`, `brain-evaluation.spec.md` and `evaluation-in-phoenix.spec.md`: it found no behaviour that the change makes false.

## Deviations

- The phase 3 session set the plan's status to `completed`, since every row was then marked; the plan leaves no row for the join to build.
- Not a deviation from the plan, but a point for the owner: with a calendar that holds only removed dates, a line is not said to be absent, because there is no first or last date to give (plan, point U1). `ABSENT-B1` states no such exception.
