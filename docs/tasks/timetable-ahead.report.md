# Code report: timetable-ahead

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_gateway_timetable_ahead.py::test_the_gateway_downloads_with_the_speaker_off` |
| AC 2 | done | `tests/test_gateway_timetable_ahead.py::test_a_copy_of_today_is_not_requested` |
| AC 3 | done | `tests/test_gateway_timetable_ahead.py::test_the_new_date_is_requested_at_five_past_midnight` |
| AC 4 | done | `tests/test_gateway_timetable_ahead.py::test_the_first_failure_is_followed_after_the_pause` |
| AC 5 | done | `tests/test_gateway_timetable_ahead.py::test_no_download_starts_during_a_turn` |
| AC 6 | done | `tests/test_gateway_timetable_ahead.py::test_the_gateway_connects_and_answers_while_a_download_is_under_way` |
| AC 7 | done | `tests/test_gateway_timetable_ahead.py::test_the_gateway_runs_on_after_a_failed_download` |
| AC 8 | done | `tests/test_gateway_timetable_ahead.py::test_a_stop_does_not_wait_for_a_download` |
| AC 9 | done | `tests/test_gateway_timetable_ahead.py::test_departures_after_a_background_download_request_no_timetable` |

The tests of AC 2, AC 3 and AC 4 start at `keep_timetable_ahead`, the function that `homespeaker gateway` runs, with its clock and sleep handed in, since the command takes no clock.

## Verification

The plan's commands are `uv run pytest` and `make check`. The phases ran neither; each ran only its own test files:

- Phase 1: `tests/test_trams_timetable.py`, 91 passed (before the code change it failed at the import of `held_back`); `ruff check`, `ruff format --check` and `mypy` clean.
- Phase 2: `tests/test_gateway_timetable_ahead.py`, 24 passed (before the module it failed at import), and 240 passed with the file repeated 10 times; `ruff check`, `ruff format --check` and `mypy` clean.
- Phase 3: `tests/test_gateway_timetable_ahead.py` and `tests/test_gateway_command.py`, 47 passed; the new file repeated 10 times, 380 passed, with no added load; `ruff check`, `ruff format --check` and `mypy` clean.
- Phase 4: `tests/test_gateway_command.py`, 16 passed, and its 8 stop tests 10 times in a row, 80 passed; `ruff check`, `ruff format --check` and `mypy` clean. The guard tests passed as written.

## Deviations

- AHEAD-AC14 (row 3.6): the test asserts that the held part of the download has not ended, not that the release event is unset, because a gateway that waited for the download would also leave the event unset.
- Rows 3.6 and 3.7: the whole-gateway runs that stop during a download add a SIGTERM 5 seconds after the connection, so that a failing test cannot hang.
- Phase 4: a helper `stop_once_connected` is shared by the SIGTERM and SIGINT tests, and `phoenix` and `hold` are imported from `tests/test_gateway_tracing.py`.
- `make fix` (plan section 0) was not run, as it is not among the commands this step may run; `ruff check` and `ruff format --check` were clean on the changed files.

## Specs outside the plan that were checked

No behaviour was found to be made false.

- Read: `follow-up-turn.spec.md` (whole), CASE-B16 of `question-cases.spec.md`, BSVC-B9 of `brain-service.spec.md`, AEV-B5 of `agent-evaluation.spec.md`.
- Read as search matches only: `tram-departures.spec.md` (held-back and failed downloads), `second-hearing.spec.md` (HEAR-B5), `speaker-voice.spec.md` (the gateway and `listen`), `tram-departures-tool.spec.md`, `overview.spec.md`.
