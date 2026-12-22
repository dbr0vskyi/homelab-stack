# Code report: m2-tram-departures

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_trams_cli.py::test_one_line_per_departure` |
| AC 2 | done | `tests/test_trams_cli.py::test_a_line_can_be_picked` |
| AC 3 | done | `tests/test_trams_cli.py::test_a_name_without_diacritics_selects_the_stop` |
| AC 4 | done | `tests/test_trams_cli.py::test_a_misspelled_name_gets_up_to_5_names` |
| AC 5 | done | `tests/test_trams_board.py::test_only_services_active_on_the_date_are_listed` |
| AC 6 | done | `tests/test_trams_board.py::test_a_live_update_sets_the_time` |
| AC 7 | done | `tests/test_trams_board.py::test_without_live_data_departures_are_scheduled` |
| AC 8 | done | `tests/test_trams_board.py::test_a_second_query_of_the_day_uses_the_cached_timetable` |
| AC 9 | done | `tests/test_trams_board.py::test_a_record_holds_the_departure` |
| AC 10 | done | `tests/test_trams_speed.py::test_a_query_on_a_cached_timetable_is_fast` |
| AC 11 | done | `tests/test_dev_checks.py::test_urlopen_without_a_fake_feed_fails` |
| AC 12 | done | `tests/test_trams_board.py::test_a_trip_is_listed_once` |
| AC 13 | done | `tests/test_trams_board.py::test_a_trip_that_ends_at_the_stop_is_not_listed` |
| AC 14 | done | `tests/test_trams_board.py::test_cancelled_trips` |
| AC 15 | done | `tests/test_trams_cli.py::test_without_any_timetable_the_command_fails` |
| AC 16 | done | `tests/test_trams_cli.py::test_the_notices_that_apply_are_printed` |
| AC 17 | done | `tests/test_readme.py::test_the_readme_names_the_source_of_the_tram_data` |

## Verification

What the test runs of the phases and of this session showed. Both commands of the plan are run once, after this report is written.

- `make check`: not run by any phase. The phases ran their own test files (below), with ruff, the format check and mypy reported clean on what they checked.
- `uv run pytest tests/test_cli.py tests/test_settings.py tests/test_stack.py tests/test_dev_checks.py`: not run as one command. `tests/test_settings.py` and `tests/test_dev_checks.py` passed in phase 1 (21 tests); no phase ran `tests/test_cli.py` or `tests/test_stack.py`.
- Phase 2: `tests/test_trams_web.py`, `tests/test_trams_timetable.py` and `tests/test_trams_stops.py` passed, 51 tests.
- Phase 3: `tests/test_trams_live.py` and `tests/test_trams_board.py` passed, 69 tests.
- Phase 4: `tests/test_trams_cli.py`, `tests/test_trams_speed.py` and `tests/test_readme.py` passed, 17 tests.
- The code step: `tests/test_trams_cli.py` passed with the test added for AC 3, and `tests/test_trams_cli.py` and `tests/test_trams_board.py` were run again after the criterion comments moved. After the retagging, `tests/test_settings.py`, `tests/test_trams_live.py` and `tests/test_trams_web.py` passed, 53 tests.

## Specs outside the plan's front matter

- `docs/specs/overview.spec.md` (SYS-B1 to SYS-B4) was read for the change to `.env.example` and the new setting; none of its behaviours is made false.

## Deviations

- In `tests/test_trams_cli.py` and `tests/test_trams_board.py`, the criterion comments of seven parametrized tests (AC 2, 6, 7, 12, 13, 14, 16) moved from above the decorator into the test body: the gate did not find them above a decorator of several lines. No test changed what it asserts.
- Row 1.1 marks each new test `# CFG-AC2, AC 8`. The tests of `~` expansion and of a relative path now carry `# CFG-B2, AC 8`: CFG-AC2 is about defaults and they set a value. The test of the default keeps `CFG-AC2`.
- Rows 2.2 and 3.2: unit tests that assert less than a criterion states now carry its behaviour id (TRAM-B29, TRAM-B18, TRAM-B17). So that each row's file still carries TRAM-AC35, TRAM-AC23 and TRAM-AC22, `tests/test_trams_web.py` gained a `load` test of the fallback and a `next_departures` test of a slow live body, and `tests/test_trams_live.py` gained a `next_departures` test of cancelled and deleted trips.
- `tests/test_trams_cli.py` (row 4.1, already marked) gained `test_a_name_without_diacritics_selects_the_stop` in this session: AC 3 was tested only at `find_stop`, not through the command or the function.
- `board.py` calls `trip_calls` only for trips with a live update; the others need only their calls at the stop, and the result is the same (phase 3).
- `live.py` exposes `run_date` and `apply_update` as the public matching functions (phase 3).
- Event times and delays of the live feed are converted to `datetime` and `timedelta` while parsing, so an out-of-range value makes the feed unavailable (phase 3).
- A clarification of the plan: a timetable zip with neither `calendar.txt` nor `calendar_dates.txt` counts as unreadable (phase 2).
