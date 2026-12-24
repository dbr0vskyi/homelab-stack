# Code report: timetable-ahead

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_gateway_timetable_ahead.py::test_the_gateway_downloads_with_the_speaker_off` |
| AC 2 | done | `tests/test_gateway_timetable_ahead.py::test_the_gateway_requests_no_timetable_with_a_copy_of_today` |
| AC 3 | done | `tests/test_gateway_timetable_ahead.py::test_the_new_date_is_requested_at_five_past_midnight` |
| AC 4 | done | `tests/test_gateway_timetable_ahead.py::test_the_first_failure_is_followed_after_the_pause` |
| AC 5 | done | `tests/test_gateway_timetable_ahead.py::test_the_gateway_downloads_nothing_while_it_serves_somebody` |
| AC 6 | done | `tests/test_gateway_timetable_ahead.py::test_the_gateway_connects_and_answers_while_a_download_is_under_way` |
| AC 7 | done | `tests/test_gateway_timetable_ahead.py::test_the_gateway_runs_on_after_a_failed_download` |
| AC 8 | done | `tests/test_gateway_timetable_ahead.py::test_a_stop_does_not_wait_for_a_download` |
| AC 9 | done | `tests/test_gateway_timetable_ahead.py::test_departures_after_a_background_download_request_no_timetable` |

The tests of AC 3 and AC 4 start at `keep_timetable_ahead`, the function that `homespeaker gateway` runs, with its clock and sleep handed in, since the command takes no clock.

## Verification

The plan's commands are `uv run pytest` and `make check`. Both ran in the gate preview on the final code and tests, and the preview's verification check passed; only this report changed afterwards.

Test files run on their own:

- Phases 1 to 4: `tests/test_trams_timetable.py` 91 passed; `tests/test_gateway_timetable_ahead.py` and `tests/test_gateway_command.py` 47 passed; the guard tests of phase 4 passed as written.
- After the tests were tightened: `tests/test_gateway_timetable_ahead.py` and `tests/test_trams_timetable.py`, 131 passed; both repeated 10 times in each of two runs side by side, 1310 passed in each; `uv run ruff check`, `uv run ruff format --check` and `uv run mypy` clean.
- With the download thread made a non-daemon and `service.run` handing `busy=lambda: False`, the AC 5 test and both cases of the AHEAD-AC14 test failed; both source lines were then restored.

## Deviations

- AHEAD-AC14 (row 3.6): the test asserts that the held part of the download has not ended, not that the release event is unset, because a gateway that waited for the download would also leave the event unset. It also asserts that the held thread is a daemon, because `cli.main` returns without joining any thread.
- Rows 3.6 and 3.7: the whole-gateway runs that stop during a download add a SIGTERM 5 seconds after the connection, so that a failing test cannot hang.
- Rows 1.1 and 1.2: the tests also run the background loop and assert its WARNING lines and requests, so that they prove what AHEAD-AC12 and AHEAD-AC7 state and not only what `load`, `held_back` and `is_cached` answer.
- Row 2.8: the test that hands the loop its own `busy` carries no criterion id; AHEAD-AC8 is carried by the tests with a gateway's turns in the same file.
- AC 2 and AC 5: each has one more test, through the running gateway, that no row names.
- Phase 4: a helper `stop_once_connected` is shared by the SIGTERM and SIGINT tests, and `phoenix` and `hold` are imported from `tests/test_gateway_tracing.py`.
- `make fix` (plan section 0) was not run, as it is not among the commands this step may run.

## Specs outside the plan that were checked

No behaviour was found to be made false.

- Read: `follow-up-turn.spec.md` (whole), CASE-B16 of `question-cases.spec.md`, BSVC-B9 of `brain-service.spec.md`, AEV-B5 of `agent-evaluation.spec.md`.
- Read as search matches only: `tram-departures.spec.md` (held-back and failed downloads), `second-hearing.spec.md` (HEAR-B5), `speaker-voice.spec.md` (the gateway and `listen`), `tram-departures-tool.spec.md`, `overview.spec.md`.
- Searched for the timetable, the data folder and log lines, since the preview names them as specs whose tests read `service.py`: `agent-traces.spec.md`, `brain-client.spec.md`, `brain-service.spec.md`, `question-journal.spec.md`, `second-hearing.spec.md`, `settings.spec.md`, `text-agent-instructions.spec.md`, `follow-up-turn.spec.md`.
