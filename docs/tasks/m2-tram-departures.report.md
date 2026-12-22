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
| AC 8 | done | `tests/test_trams_timetable.py::test_a_query_keeps_the_timetable_in_the_data_folder` |
| AC 9 | done | `tests/test_trams_board.py::test_a_record_holds_the_departure` |
| AC 10 | done | `tests/test_trams_speed.py::test_a_query_on_a_cached_timetable_is_fast` |
| AC 11 | done | `tests/test_dev_checks.py::test_urlopen_without_a_fake_feed_fails` |
| AC 12 | done | `tests/test_trams_board.py::test_a_trip_is_listed_once` |
| AC 13 | done | `tests/test_trams_board.py::test_a_trip_that_ends_at_the_stop_is_not_listed` |
| AC 14 | done | `tests/test_trams_board.py::test_cancelled_trips` |
| AC 15 | done | `tests/test_trams_cli.py::test_a_failed_download_without_and_with_a_cached_timetable` |
| AC 16 | done | `tests/test_trams_cli.py::test_the_notices_that_apply_are_printed` |
| AC 17 | done | `tests/test_readme.py::test_the_readme_names_the_source_of_the_tram_data` |

## Verification

What the test runs of the phases and of this session showed. Both commands of the plan are run once, after this report is written.

- `make check`: not run by any phase. The phases ran their own test files (below), with ruff, the format check and mypy reported clean on what they checked.
- `uv run pytest tests/test_cli.py tests/test_settings.py tests/test_stack.py tests/test_dev_checks.py`: not run as one command. `tests/test_settings.py` and `tests/test_dev_checks.py` passed in phase 1 (21 tests); no phase ran `tests/test_cli.py` or `tests/test_stack.py`.
- Phase 2: `tests/test_trams_web.py`, `tests/test_trams_timetable.py` and `tests/test_trams_stops.py` passed, 51 tests.
- Phase 3: `tests/test_trams_live.py` and `tests/test_trams_board.py` passed, 69 tests.
- Phase 4: `tests/test_trams_cli.py`, `tests/test_trams_speed.py` and `tests/test_readme.py` passed, 17 tests.
- The code step: before the two fixes, the new cases of `tests/test_trams_timetable.py` (number too large, encrypted, unsupported method, damaged LZMA and Zstandard) and of `tests/test_settings.py` (unknown user in `SPEAKER_DATA_DIR`) failed with the escaping errors, 17 failures. After the fixes and the retagging, the timetable, stops, web, live, board, command, settings, dev-checks and speed test files passed together (208 tests), with `ruff check`, `ruff format --check` and `mypy` clean; `tests/test_settings.py` and `tests/test_trams_cli.py` were run again after their last edit.
- After the review: the slow case of `test_without_live_data_departures_are_scheduled` now serves a fresh, valid feed with a delay for the trip. It failed with `LIVE_SECONDS` temporarily raised to 10, and the limit was then restored. The new `absurd-time` cases of `tests/test_trams_timetable.py` failed before their fix (3 failures). `tests/test_trams_board.py`, `tests/test_trams_timetable.py` and `tests/test_trams_cli.py` then passed together, 130 tests.
- Review finding 1 (the clock was read before the timetable download): the new `test_time_spent_downloading_the_timetable_has_passed` of `tests/test_trams_board.py` failed before the fix, listing a tram that had left; `tests/test_trams_board.py` then passed, 43 tests.

## Specs outside the plan's front matter

- `docs/specs/overview.spec.md` (SYS-B1 to SYS-B4) was read for the change to `.env.example` and the new setting; none of its behaviours is made false.

## Deviations

- Section 0 takes one `now` before `load`. A first query of a day downloads in `load`, so that reading was old by then (TRAM-B5, TRAM-B18). `next_departures` now takes only the download date from it and reads the clock again after `load`, for the window, the minutes from now, the service dates and the age of the live feed.
- Section 0 and row 2.6 list the errors that make a download fail, and the list was incomplete (TRAM-B29, TRAM-B30). `load` now also handles `RuntimeError` (an encrypted file in the zip; `NotImplementedError`, an unsupported compression method), `OverflowError` (a number too large for SQLite), `lzma.LZMAError` and `compression.zstd.ZstdError`. Of the other compression methods of `zipfile`, deflate (`zlib.error`) and bzip2 (`OSError`) were already handled. `Exception` is not caught, so the test guard's `AssertionError` still surfaces.
- Beyond section 0: a timetable time of 1000 hours or more now makes the download unreadable (TRAM-B29, TRAM-B30). Before, `9999999999:00:00` was stored over the good copy and would have raised `OverflowError` when its stop was queried. The bound is this step's choice; no spec or plan names one.
- Section 0 and row 1.2 give the validator as `AfterValidator(Path.expanduser)`. `~name` of an unknown user raised `RuntimeError`, which ended a command in a traceback (CFG-B4); the validator now turns it into a `ValueError`.
- Criterion ids stand only on tests that assert the criterion's whole result; narrower tests carry a behaviour id. So that each row's file still carries the criteria the row names, tests through `next_departures` or the command were added or extended in the files of rows 1.1, 2.2, 2.5, 2.7, 3.2, 3.4 and 4.1. No assertion was removed or weakened. For row 1.4, DEV-AC7 is carried by the socket test only.
- Id comments that stood above a decorator now stand between the decorator and the `def` or in the test body, in the test files of this change.
- The case with no active dates was dropped from `test_the_nearest_active_run_is_taken` (`tests/test_trams_live.py`): no caller passes an empty list.
- `tests/test_trams_cli.py` gained `test_a_name_without_diacritics_selects_the_stop`: AC 3 was tested only at `find_stop`, not through the command or the function.
- `board.py` calls `trip_calls` only for trips with a live update; the others need only their calls at the stop, and the result is the same (phase 3).
- `live.py` exposes `run_date` and `apply_update` as the public matching functions (phase 3).
- Event times and delays of the live feed are converted to `datetime` and `timedelta` while parsing, so an out-of-range value makes the feed unavailable (phase 3).
- A clarification of the plan: a timetable zip with neither `calendar.txt` nor `calendar_dates.txt` counts as unreadable (phase 2).
