# Code report: tram-line-not-served

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_trams_tool.py::test_a_line_that_never_stops_there_gets_the_other_lines_departures` |
| AC 2 | done | `tests/test_trams_tool.py::test_no_departure_is_said_in_words` |
| AC 3 | done | `tests/test_trams_tool.py::test_a_line_that_stops_there_gets_only_its_own_departures` |
| AC 4 | done | `tests/test_trams_tool.py::test_with_no_tram_to_name_none_is_announced` |
| AC 5 | done | `tests/test_trams_tool.py::test_a_closest_stop_that_the_line_never_stops_at_is_named` |
| AC 6 | done | `tests/test_trams_tool.py::test_a_line_that_never_stops_there_gets_the_other_lines_departures` |
| AC 7 | done | `tests/test_trams_board.py::test_a_line_with_no_departure_may_still_stop_there` |
| AC 8 | done | `tests/test_trams_cli.py::test_a_line_can_be_picked` |
| AC 9 | done | `tests/test_trams_tool.py::test_a_line_that_never_stops_there_gets_the_other_lines_departures` |
| AC 10 | done | `tests/test_golden_cases.py::test_a_line_with_no_fixed_departure_at_a_stop_never_stops_there` |

## Verification

The phases' own test runs:

- Phase 1, `uv run pytest tests/test_trams_board.py tests/test_trams_cli.py -q`: before the change, collection stopped because `LineNeverStops` could not be imported; after it, 78 passed. The command tests of row 1.2, a guard, were first run after the change.
- Phase 2, `uv run pytest tests/test_trams_tool.py -q`: before the change, 5 failed (the new message and description) and 35 passed, the guard cases of row 2.2 among them; after it, 40 passed.
- Phase 3, `uv run pytest tests/test_golden_cases.py -q`: before the change, 1 failed (the new test) and 17 passed; after it, 18 passed.

The plan's commands, `uv run pytest` and `make check`, were run through the preview. On the first run `make check` failed at lint on one comment line of 101 characters in `tests/test_trams_tool.py`; the line was shortened, and `uv run ruff check`, `uv run ruff format --check`, `uv run mypy` and that test file (40 passed) then passed. The preview was run a second time after this edit; this report does not hold its result.

After the review of the test comments, `uv run pytest tests/test_trams_board.py -q` showed 55 passed.

`evals/golden.yaml` is not changed.

Specs outside the plan's front matter, searched for what the changed source files give to someone outside, with no behaviour found false: `docs/specs/overview.spec.md` (SYS-B6), `docs/specs/text-agent.spec.md` (AGT-B42), `docs/specs/voice-turn.spec.md` (TURN-B34), `docs/specs/tram-timetable.spec.md`.

## Deviations

- Row 1.1 asked for one comment on all the new board tests. `test_a_line_with_no_departure_may_still_stop_there` does not carry TRAM-AC58, because its lines all stop there and it asserts nothing about other lines' departures.
- `test_a_line_can_be_picked` in `tests/test_trams_board.py` also carries TRAM-AC56 and AC 7, which no row asked for: it is the test that asserts the line's departures are listed for another case or outer spaces.
