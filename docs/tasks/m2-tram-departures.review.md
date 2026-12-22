# Review: m2-tram-departures

## Findings

1. `src/homespeaker/trams/board.py:74` blocking: wrong result. `now` is read before `load`, which may download for up to 30 seconds (`DOWNLOAD_SECONDS`) and then builds the database. The same old `now` then sets the 60-minute window, the minutes from now and the 5-minute age check of the live feed, which is fetched after the download. On the first query of a day, or on a query whose download fails slowly and falls back to the cached copy, the minutes are too high by that delay, a tram that has already left can be listed, and a feed just over 5 minutes old can be used. Read the clock again after `load` (keep the earlier reading only for the download date); a test whose fake download moves the clock would show it.
2. `src/homespeaker/trams/timetable.py:164` not blocking: after a failed download every later query of the day tries again before it answers from the cached copy. While the server accepts connections but is slow or silent, each query waits up to 30 seconds. TRAM-B27 asks for the retry, but not for so long a wait when a usable copy exists.
3. `src/homespeaker/trams/timetable.py:286` not blocking: the calendar check only asks that a calendar file is present, and the row counts in `_build` leave the calendars out. A download whose calendar files hold only their header replaces the good copy, and every query that day says there is no departure.
4. `src/homespeaker/trams/stops.py:54` not blocking: when more than 5 stop names contain the text, the 5 printed are the first in alphabetical order, not the closest ones that criterion 4 speaks of. A wanted stop late in the alphabet is never shown.
5. `docs/specs/tram-departures.spec.md:227` not blocking: TRAM-B31 leaves the wait for the live feed out of the 500 milliseconds, while criterion 10 says one query takes under 500 milliseconds. The speed test uses a fake feed that answers at once, so the time of a real query with the live fetch is not shown.
6. `tests/test_trams_speed.py:108` not blocking: a wall-clock limit of 0.5 seconds for a new Python process runs as part of `make check`, so also in CI. The criterion is about the development machine; a slower or busy runner can fail the build with no change in the code.
7. `src/homespeaker/cli.py:45` not blocking: that `trams next` exits 2 and names an invalid setting is in no spec. CFG-B4 speaks only of `homespeaker config`, and `tram-departures.spec.md` does not mention it, although code 2 also means an unknown stop there.
8. `docs/specs/tram-departures.spec.md:42` not blocking: TRAM-B4 (exit code and printed names), like TRAM-B30 (message and exit code), puts two results in one sentence, which the spec rule says should be two behaviours.

## Examined


1. `src/homespeaker/cli.py:63` one line per departure with line, headsign, minutes and live or scheduled; the order comes from the sort in `board.py`; the minutes are affected by finding 1
2. `src/homespeaker/trams/board.py:132` calls of other lines are dropped when `--line` is given, compared without case and outer spaces
3. `src/homespeaker/trams/stops.py:21` `fold` removes case, combining marks and `ł` on both the asked text and the stop names
4. `src/homespeaker/trams/stops.py:54` at most 5 names are raised, and `cli.py` prints them and returns 2; see finding 4 for which 5
5. `src/homespeaker/trams/board.py:82` the service dates of yesterday, today and tomorrow are used, with `calendar` and `calendar_dates` combined in `timetable.py` and times past 24:00 counted by `instant`
6. `src/homespeaker/trams/live.py:128` an update's time or delay is applied to the call and carried to later ones, and `board.py` marks such a departure live
7. `src/homespeaker/trams/live.py:78` the whole fetch is limited to 3 seconds, a failure gives `None`, and `cli.py` then prints that live data is unavailable
8. `src/homespeaker/trams/timetable.py:164` a copy downloaded on the current Warsaw date is used without a request; the folder comes from `Settings.data_dir`
9. `src/homespeaker/trams/board.py:50` `next_departures` is annotated and returns a `DepartureBoard` of `Departure` records with the six values
10. `tests/test_trams_speed.py:108` the command is timed in a new process on 450,000 stop times with an instant fake feed; no command was run in this review; see findings 5 and 6
11. `tests/conftest.py:17` `urlopen` is replaced for every test, and the tests read build their feeds with `tests/fake_feeds.py`; the speed test's child process replaces `urlopen` itself
12. `src/homespeaker/trams/board.py:98` of the calls of one run at the stop's platforms that are not skipped, the one with the highest stop sequence is listed
13. `src/homespeaker/trams/board.py:126` a trip with any call at the stop that is its last call is dropped
14. `src/homespeaker/trams/live.py:82` a feed older than 5 minutes gives `None`, and `board.py` leaves out cancelled and deleted runs; the age is measured against the early `now` of finding 1
15. `src/homespeaker/trams/timetable.py:190` with no copy the error is raised and `cli.py` exits 1; with a copy the result is marked as possibly out of date and the command exits 0
16. `src/homespeaker/cli.py:67` an empty board prints one line that says so, and the command returns 0
17. `README.md:34` ZTP Kraków is named as the source of the timetable and the live feed
