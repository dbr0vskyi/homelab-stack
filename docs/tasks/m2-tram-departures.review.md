# Review: m2-tram-departures

## Findings

1. `tests/test_trams_speed.py:108` not blocking: the 500 ms wall-clock bound runs in `make check`, which CI runs on shared `ubuntu-latest` runners, while criterion 10 speaks of the development machine, so the test may fail there for speed alone (not run here). A run that crosses Warsaw midnight between the caching call and the subprocesses would also request the timetable and fail.
2. `docs/specs/tram-departures.spec.md:227` not blocking: TRAM-B31 leaves the wait for the live feed out of the 500 ms, but criterion 10 has no such exclusion. A real query may wait up to 3 seconds for that feed, and the test's feed answers at once, so the time of a whole real query is not shown.
3. `src/homespeaker/trams/stops.py:47` not blocking: when more than 5 stop names contain the asked text, the 5 printed are the first in folded alphabetical order, not the closest ones criterion 4 speaks of, so the intended stop can be left out.
4. `src/homespeaker/trams/timetable.py:164` not blocking: after a download that fails or brings an unreadable file, each later query that day requests the timetable again and can wait up to 30 seconds before the cached copy answers. TRAM-B27 asks for the retry, but the repeated wait and repeated download of a bad file are easy to miss next to criterion 8's "at most once per day".
5. `src/homespeaker/cli.py:45` not blocking: `trams next` exits 2 on an invalid setting, the same code as an unknown stop, and no spec states this for the command (CFG-B4 names only `homespeaker config`, the tram spec says nothing of settings errors).
6. `src/homespeaker/trams/board.py:95` not blocking: a call with neither arrival nor departure time, which GTFS allows at stops that are not timepoints, is dropped with no departure and no notice. Whether ZTP's feed has such calls was not checked.
7. `tests/test_trams_speed.py:37` not blocking: the subprocess runs outside `pytest-socket` and replaces only `urlopen`, so a connection opened any other way there would not fail the test, as DEV-B7 expects of every test.
8. `docs/specs/tram-departures.spec.md:42` not blocking: the TRAM-B4 sentence states two results (the exit code and the printed names), as does TRAM-B30, while the spec rule asks for one result per behaviour.

## Examined


1. `src/homespeaker/cli.py:61` one line per departure with line, headsign, minutes and live or scheduled, in the board's soonest-first order; `tests/test_trams_cli.py:82` asserts the exact lines and their order.
2. `src/homespeaker/trams/board.py:134` calls of other lines are dropped, compared without case and outer spaces; `tests/test_trams_cli.py:94` runs `--line` through the command.
3. `src/homespeaker/trams/stops.py:21` names are case-folded, combining marks removed and `ł` mapped to `l`; `tests/test_trams_stops.py:48` covers names typed without capitals or Polish letters, including a part of `Święty`.
4. `src/homespeaker/cli.py:49` an unknown stop prints the error's names (at most 5) and returns 2; `tests/test_trams_cli.py:131` asserts 5 names with the misspelled stop among them. See finding 3 for text held by many names.
5. `src/homespeaker/trams/board.py:84` services of yesterday, today and tomorrow in Warsaw are read, with `calendar` and `calendar_dates` combined in `timetable.py`; `tests/test_trams_board.py:181` covers added, removed and past-24:00 trips.
6. `src/homespeaker/trams/board.py:101` the delay from the update is added to the timetable instant and the record is marked live when a delay applies; `tests/test_trams_board.py:289` checks the updated minutes and the mark.
7. `src/homespeaker/trams/web.py:35` the whole fetch is waited for no longer than the limit (3 s for the live feed), and `cli.py` prints the notice; `tests/test_trams_board.py:376` covers a feed delayed 3.5 s.
8. `src/homespeaker/trams/timetable.py:164` a copy downloaded today is used with no request, in the folder of `SPEAKER_DATA_DIR` (default in `settings.py`); `tests/test_trams_timetable.py:173` counts one timetable request over two queries. See finding 4 for failed downloads.
9. `src/homespeaker/trams/board.py:50` `next_departures` is typed and returns records holding the six values; `tests/test_trams_board.py:408` compares a whole record.
10. `tests/test_trams_speed.py:108` asserts that the fastest of three subprocess runs on a 450,000-row cached timetable is under 0.5 s, with a fake live feed (not run here). See findings 1 and 2.
11. `tests/conftest.py:17` an autouse fixture makes `urlopen` fail unless a test gives a fake feed; the tram tests read build their feeds with `tests/fake_feeds.py`.
12. `src/homespeaker/trams/board.py:100` one departure per trip and date, the call with the highest sequence among the stop's platforms that is not skipped; `tests/test_trams_board.py:246` covers it.
13. `src/homespeaker/trams/board.py:128` a trip with any call at the stop that is its last one is left out; `tests/test_trams_board.py:264` covers an ending trip, two platforms at the end and a loop.
14. `src/homespeaker/trams/live.py:82` a feed older than 5 minutes is refused, and cancelled or deleted runs are left out in `board.py`; `tests/test_trams_board.py:350` covers both, including a stale feed that cancels nothing.
15. `src/homespeaker/trams/timetable.py:164` `load` falls back to the cached copy marked possibly out of date, and raises with no copy; `tests/test_trams_cli.py:183` checks exit 1 with its message, then exit 0 with the notice.
16. `src/homespeaker/cli.py:66` one no-departure line is printed and the command returns 0; `tests/test_trams_cli.py:154` covers it with and without notices.
17. `README.md:34` names ZTP Kraków as the source of the timetable and the live feed; `tests/test_readme.py:9` checks it.

## Earlier review

1. `src/homespeaker/trams/board.py:74` blocking: wrong result. `now` is read before `load`, which may download for up to 30 seconds (`DOWNLOAD_SECONDS`) and then builds the database. The same old `now` then sets the 60-minute window, the minutes from now and the 5-minute age check of the live feed, which is fetched after the download. On the first query of a day, or on a query whose download fails slowly and falls back to the cached copy, the minutes are too high by that delay, a tram that has already left can be listed, and a feed just over 5 minutes old can be used. Read the clock again after `load` (keep the earlier reading only for the download date); a test whose fake download moves the clock would show it. Visit: built
2. `src/homespeaker/trams/timetable.py:164` not blocking: after a failed download every later query of the day tries again before it answers from the cached copy. While the server accepts connections but is slow or silent, each query waits up to 30 seconds. TRAM-B27 asks for the retry, but not for so long a wait when a usable copy exists.
3. `src/homespeaker/trams/timetable.py:286` not blocking: the calendar check only asks that a calendar file is present, and the row counts in `_build` leave the calendars out. A download whose calendar files hold only their header replaces the good copy, and every query that day says there is no departure.
4. `src/homespeaker/trams/stops.py:54` not blocking: when more than 5 stop names contain the text, the 5 printed are the first in alphabetical order, not the closest ones that criterion 4 speaks of. A wanted stop late in the alphabet is never shown.
5. `docs/specs/tram-departures.spec.md:227` not blocking: TRAM-B31 leaves the wait for the live feed out of the 500 milliseconds, while criterion 10 says one query takes under 500 milliseconds. The speed test uses a fake feed that answers at once, so the time of a real query with the live fetch is not shown.
6. `tests/test_trams_speed.py:108` not blocking: a wall-clock limit of 0.5 seconds for a new Python process runs as part of `make check`, so also in CI. The criterion is about the development machine; a slower or busy runner can fail the build with no change in the code.
7. `src/homespeaker/cli.py:45` not blocking: that `trams next` exits 2 and names an invalid setting is in no spec. CFG-B4 speaks only of `homespeaker config`, and `tram-departures.spec.md` does not mention it, although code 2 also means an unknown stop there.
8. `docs/specs/tram-departures.spec.md:42` not blocking: TRAM-B4 (exit code and printed names), like TRAM-B30 (message and exit code), puts two results in one sentence, which the spec rule says should be two behaviours.
