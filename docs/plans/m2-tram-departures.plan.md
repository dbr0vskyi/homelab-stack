---
task: m2-tram-departures
complexity: complex
status: in-progress
specs: [docs/specs/tram-departures.spec.md, docs/specs/settings.spec.md, docs/specs/dev-checks.spec.md]
---

# Plan: next trams from a Kraków stop

## 0. Hand-off

- Triage note: `docs/tasks/m2-tram-departures.triage.md`; discovery hand-off: `docs/tasks/m2-tram-departures.handoff.md`
- Specs read: `docs/specs/tram-departures.spec.md`, `docs/specs/settings.spec.md`, `docs/specs/overview.spec.md`, `docs/specs/dev-checks.spec.md`; the research note and the decision record the reading list names
- Why this design: the timetable holds 454,000 stop times, too many to parse on each query, so a download is turned once into one SQLite file (standard library) that later queries read through indexes. The network is one small function over `urllib` (standard library; GTFS-Realtime is read with the official `gtfs-realtime-bindings`), and the command only prints what the typed function returns, so both give the same departures.
- Complexity: `complex`. More than 10 files and 12 task rows, more than 6 test rows, and two heavy phases.
- Files opened beyond the reading list: `tempergraph.commands.json` and `Makefile` (the commands), `.github/workflows/ci.yml` (CI runs `uv sync --locked`), `CHANGELOG.md` (it lists what is added), `tests/test_stack.py` and `tests/test_dev_checks.py` (they read `.env.example` and `pyproject.toml`), `uv.lock` (neither new library is locked yet)
- Specs are not edited by this plan.

**Setting, dependency, test ground (R8, R11)**

- `data_dir: Path`, alias `SPEAKER_DATA_DIR`, default `Path("~/.local/share/homespeaker")`, with `validate_default=True` and `AfterValidator(Path.expanduser)`; `describe` then shows the expanded path. A relative value stays relative to the working directory.
- `.env.example` gets a commented, empty `SPEAKER_DATA_DIR=`: `scripts/lib/environment.sh` copies the file to `.env`, so a value there would become the user's setting.
- `pyproject.toml`: add `gtfs-realtime-bindings>=2.0.0` (it must know the `DELETED` trip mark) and a `[[tool.mypy.overrides]]` for `google.*` with `ignore_missing_imports = true`. `uv run` rewrites `uv.lock`; commit it. Values from protobuf are `Any`: convert with `int()`, `str()`.
- `tests/conftest.py`: an autouse fixture replaces `urllib.request.urlopen` with one that raises `AssertionError`, and `clean_env` also points `HOME` at a folder under `tmp_path`. A test of R11 carries `AC 11`: a fetch with no fake feed fails. Tests give feeds by patching `urlopen` (URL to bytes, error or delay) and set the clock by patching `homespeaker.trams.board.utc_now`; commands run in process with `main`.

**`trams/web.py`**

- `fetch(url: str, seconds: float) -> bytes`, raising `FetchError`. `urlopen(url, timeout=seconds)` and `read()` run in a daemon `threading.Thread` joined for `seconds`, so the limit is for the whole fetch (a socket timeout limits one read only; an executor would be waited for at exit). The thread hands any exception to the caller: `OSError` and `http.client.HTTPException` become `FetchError`; anything else is raised again, so a blocked socket or the autouse fake still fails a test. HTTP errors and cut-short bodies are among these; redirects are followed by `urllib`. `# noqa: S310` with the reason (constant URLs).

**`trams/timetable.py` (R5, R8, R14)**

- `TIMETABLE_URL` (spec, Depends on), `DOWNLOAD_SECONDS = 30`, `WARSAW = ZoneInfo("Europe/Warsaw")`, file `trams.sqlite3` in `data_dir`, a `SCHEMA` number.
- `load(data_dir: Path, today: date) -> Timetable` (`path`, `may_be_out_of_date`). A copy is usable when its `meta` table opens with the current `SCHEMA`; a missing, damaged or other-version file counts as no copy. Usable with `downloaded_on == today`: return it, no request. Else make the folder (parents), fetch the zip and build the database inside a `tempfile.TemporaryDirectory(dir=data_dir)`, then `Path.replace` it over `trams.sqlite3`: nothing half-written is ever read, two queries at once cannot mix files, and no older download is kept. On `FetchError`, `OSError`, `zipfile.BadZipFile`, `zlib.error`, `EOFError`, `KeyError`, `TypeError`, `ValueError`, `csv.Error` or `sqlite3.Error`: return the usable copy with `may_be_out_of_date=True`, else raise `TimetableUnavailableError`.
- Build: stream each CSV from the zip (`utf-8-sig`) into `executemany`, never whole in memory. Read `stops`, `routes`, `trips`, `stop_times`, `calendar` and `calendar_dates` (one of the two calendar files may be absent). No stop, trip or stop time at all is unreadable. Times `H:MM:SS` become seconds, an empty one `NULL`. Store per trip its service, `route_short_name`, `trip_headsign` and highest `stop_sequence`; weekdays as a 7-character string. Index `stop_times(stop_id)` and `stop_times(trip_id, stop_sequence)` after inserting.
- Queries: `stops()` (all `stop_id`, name pairs of `stops.txt`), `active_services(day)` (weekday and date range of `calendar`, plus exception 1, minus exception 2), `calls_at(stop_ids, service_ids)`, `trip_calls(trip_ids)`. Pass lists as one JSON parameter (`IN (SELECT value FROM json_each(?))`), so no SQL is built from strings. Close connections with `contextlib.closing`.
- `instant(day, seconds) -> datetime` in UTC: noon of `day` in `WARSAW`, converted to UTC, minus 12 hours, plus the seconds. All time arithmetic is in UTC (Python subtracts and adds wall-clock time within one zone); convert to `WARSAW` only for the record.
- A call's departure is `departure_time`, else `arrival_time`; a call with neither gives no departure. `pickup_type` is not read: no behaviour excludes such a call that is not the trip's last.

**`trams/stops.py` (R3, R4)**

- `fold(name)`: `casefold`, NFKD, drop combining marks, `ł` to `l`, collapse whitespace (`" ".join(text.split())`). Punctuation stays.
- `find_stop(asked, stops) -> list[str]` (platform ids). Platforms are grouped by folded name, so names differing only in case or diacritics are one stop. Equal folded name wins; else the only one containing the text; else raise `UnknownStopError(asked, stop_names)`: the first 5 containing names in folded order, or, when none contains it, `difflib.get_close_matches(..., n=5, cutoff=0.0)`. An empty name follows the same rule (it is contained in every name). Every stop of the timetable is matched and suggested, served or not.

**`trams/live.py` (R6, R7)**

- `LIVE_URL`, `LIVE_SECONDS = 3`, `MAX_AGE = timedelta(minutes=5)`. `fetch_live(now) -> LiveFeed | None`, fetched on every query. `None` (unavailable) on `FetchError`, `DecodeError`, `ValueError`, `OverflowError`, `OSError`, no header timestamp, or `now - timestamp > MAX_AGE`; a timestamp in the future is accepted, and a wrong system clock is not detected.
- `LiveFeed` holds plain frozen dataclasses grouped by `trip_id`: start date if given, cancelled (`CANCELED` or `DELETED`), and per stop update `stop_id`, `stop_sequence` if given, skipped, no data, and arrival and departure events (time, delay).
- Run date: `start_date` when given; else, among the dates (yesterday, today, tomorrow) the trip is active, the one whose first-to-last-call span is nearest to the update's first absolute time, or to the feed's timestamp when it has none, however far off that is; the earlier date on a tie.
- Stop updates match calls in order: by `stop_sequence` when given, else by `stop_id` after the last matched call, taking the visit nearest in time when there are several and the update has a time.
- Walk the calls with a current delay (none at first). `NO_DATA` clears it. `SKIPPED` marks that call skipped and keeps it. Otherwise the departure event, else the arrival event, sets it: event time minus the timetable time of the same kind, else the event's delay (time wins). A call with no update takes the current delay. A call with a delay is live; without, scheduled.

**`trams/board.py` and `__init__.py` (R1, R2, R9, R12, R13)**

- `Departure(line: str, headsign: str, stop_name: str, departure_time: datetime, minutes_from_now: int, live: bool)` and `DepartureBoard(departures: tuple[Departure, ...], live_data_unavailable: bool, timetable_may_be_out_of_date: bool)`, frozen dataclasses. `next_departures(stop: str, line: str | None = None) -> DepartureBoard`, its docstring saying what the arguments, result and errors mean, as a model will read it. `utc_now()` is the clock. The package exports these, `UnknownStopError` and `TimetableUnavailableError`.
- Order of work: `Settings().data_dir`, one `now`, `load`, `find_stop` (an unknown stop fetches no live feed and carries no notice), `fetch_live`, then the calls of the three service dates.
- Drop a trip whose last call is at any platform of the stop. Filter `line` against `route_short_name` after `strip` and `casefold` (leading zeros count). Per run (trip and date): drop it if cancelled; drop skipped calls; of the rest take the highest `stop_sequence` (a skipped platform is no departure, so the earlier platform is then the last one); keep it if `now <= departs <= now + 60 min`, on the updated time. A trip passing a stop twice is judged on its last visit, as TRAM-B10 says.
- `minutes_from_now` is whole minutes rounded down. Sort by time, then line, then headsign. A day with no service is an empty board.

**Command (`cli.py`; R1, R2, R4, R14, R15)**

- `trams next <stop> [--line LINE]` as nested subparsers; `stop` is one argument (help says to quote a name with spaces). Settings are loaded first through a helper shared with `config`, which prints the invalid variables, with no traceback and no input value, and exits 2 (`EXIT_BAD_SETTINGS`).
- stdout, one line per departure: `f"{line:>3}  {headsign}  {minutes_from_now} min  {live or scheduled}"`; with none, `No departure in the next 60 minutes.`; then as they apply `Live data is unavailable.` and `The timetable may be out of date.` Exit 0.
- stderr: `Unknown stop: <asked>. Stop names that match or are closest:` and one indented name per line, exit 2 (`EXIT_UNKNOWN_STOP`; argparse also uses 2 for usage errors); `The timetable is not available.`, exit 1 (`EXIT_NO_TIMETABLE`).

**Tests with a trap (R10, R16)**

- TRAM-AC37: build a fake timetable of at least 450,000 stop times with a busy stop (1,000 trips or more each service date, departures spread over the whole day) and a live feed of about 400 trips; answer once in process; then time `subprocess.run` of `sys.executable -c` code that patches `urlopen` to return the live bytes (and raise for anything else) and calls `main`. The fastest of three runs is under 0.5 s, with exit 0 and a departure line. The clock is the real one.
- `README.md` names ZTP Kraków as the source of the timetable and the live feed, with their licence CC BY 4.0 (task file).

**Left-to-plan lines of the hand-off and `Detail` rows**

- U8: R1. U9, `Ł`, and which names when more than 5: R4, `stops.py`. U10: R1, R9, the names and wording above. U11, damaged cache, older downloads, download time, two queries at once, unwritable or changed folder, older program's cache: R8, R14, `timetable.py`. U12: R6, R8 (dependency, `web.py`). U13: R6, run date. U14: the Command paragraph above; no requirement, as no TRAM behaviour states it.
- Spaces, punctuation, empty name, names differing in case, unserved stops: R3, R4. `--line` comparison and ties: R2, R1. Departure time of a call and `pickup_type`: R5. Arrival-only update, skipped platform, repeated platform: R6. Stop passed twice: R12. Missing or future feed timestamp, wrong clock, live reuse: R7. HTTP error, redirect, cut short: R14. Day without service: R15. Unknown stop and staleness: R4. `~`, relative path, `config` output, `.env.example`: R8. Test isolation and in-process commands: R11. README sentence and licence: R16. Typed, described function: R9.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | `homespeaker trams next <stop>` prints one line per departure of the next 60 minutes, soonest first, from every platform of the stop, with line, headsign, minutes from now and live or scheduled | TRAM-B1, TRAM-B5, TRAM-B6, TRAM-B19, TRAM-AC1, TRAM-AC7, TRAM-AC8, TRAM-AC9, TRAM-AC25 |
| R2 | AC 2 | With `--line`, only that line's departures are listed | TRAM-B7, TRAM-AC10 |
| R3 | AC 3 | A stop name matches without regard to case or Polish diacritics; a whole name wins, else the only name holding the text | TRAM-B2, TRAM-B3, TRAM-AC2, TRAM-AC3, TRAM-AC4 |
| R4 | AC 4 | A name that selects no stop exits 2 and prints up to 5 stop names | TRAM-B4, TRAM-AC5, TRAM-AC6 |
| R5 | AC 5 | Departures come from the services `calendar.txt` and `calendar_dates.txt` make active, counted in Europe/Warsaw time from noon minus 12 hours of the service date, past 24:00 and across midnight included | TRAM-B8, TRAM-B9, TRAM-AC11, TRAM-AC12, TRAM-AC13, TRAM-AC14 |
| R6 | AC 6 | A live update sets a departure's time and marks it live, a delay carries to later stops, a skipped platform gives no departure, a departure with no live data is scheduled, and a trip only in the live feed is not listed | TRAM-B12, TRAM-B13, TRAM-B14, TRAM-B15, TRAM-B16, TRAM-AC17, TRAM-AC18, TRAM-AC19, TRAM-AC20, TRAM-AC21 |
| R7 | AC 7, AC 14 | A live feed not fetched within 3 seconds, unreadable or older than 5 minutes counts as unavailable, and the output says so; a cancelled or deleted trip is not listed | TRAM-B17, TRAM-B18, TRAM-B21, TRAM-AC22, TRAM-AC23, TRAM-AC24, TRAM-AC27 |
| R8 | AC 8 | The timetable is downloaded into the `SPEAKER_DATA_DIR` folder (default `~/.local/share/homespeaker`) by a query that finds no download of the current Warsaw date cached, and is not requested again on a date once a download of that date is cached | TRAM-B27, TRAM-B28, TRAM-AC33, TRAM-AC34, CFG-B2, CFG-AC2 |
| R9 | AC 9 | A typed function returns the departures as records with the two notices, and raises distinct errors for an unknown stop and for no timetable | TRAM-B23, TRAM-B24, TRAM-B25, TRAM-B26, TRAM-AC29, TRAM-AC30, TRAM-AC31, TRAM-AC32 |
| R10 | AC 10 | A run on a timetable already used today ends within 500 milliseconds, the wait for the live feed left out | TRAM-B31, TRAM-AC37 |
| R11 | AC 11 | No test makes a network request; the feeds the tests use are built in the tests | DEV-B7, DEV-AC7 |
| R12 | AC 12 | A trip is listed once at a stop, at its last departure from it | TRAM-B10, TRAM-AC15 |
| R13 | AC 13 | A trip whose last call is at the stop is not listed | TRAM-B11, TRAM-AC16 |
| R14 | AC 15 | When the download fails or is unreadable, the cached timetable answers with a notice and exit code 0; with none, the command says the timetable is not available and exits 1 | TRAM-B21, TRAM-B22, TRAM-B29, TRAM-B30, TRAM-AC28, TRAM-AC35, TRAM-AC36 |
| R15 | AC 16 | With no departure in the next 60 minutes the command prints one line that says so, each notice on its own line, and exits 0 | TRAM-B20, TRAM-B21, TRAM-B22, TRAM-AC26, TRAM-AC27, TRAM-AC28 |
| R16 | AC 17 | The README names ZTP Kraków as the source of the data | TRAM-B32, TRAM-AC38 |

## 2. Phases

### Phase 1: Setting, dependency and test ground

Goal: `Settings.data_dir` reads `SPEAKER_DATA_DIR` with its default (`src/homespeaker/settings.py`, `tests/test_settings.py`, `.env.example`), `gtfs-realtime-bindings` is a locked dependency that mypy accepts (`pyproject.toml`, `uv.lock`), and no test can reach the web or the real home folder (`tests/conftest.py`).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R8 | `tests/test_settings.py` | CFG-AC2, AC 8 | Add tests, each marked `# CFG-AC2, AC 8`, using `clean_env`: with nothing set, `data_dir` is `.local/share/homespeaker` under the test's `HOME`, with `~` expanded; `SPEAKER_DATA_DIR=~/x` is expanded; a relative value stays relative; an empty value gives the default; `describe` prints the line `SPEAKER_DATA_DIR=<expanded path>`. The existing line-count test of `describe` still holds with the new field | ✓ 2026-12-22 |
| 1.2 | code | R8 | `src/homespeaker/settings.py` | | Add `data_dir: Path` with alias `SPEAKER_DATA_DIR`, default `Path("~/.local/share/homespeaker")`, `validate_default=True` and `AfterValidator(Path.expanduser)` | ✓ 2026-12-22 |
| 1.3 | chore | R8 | `.env.example` | | In the homespeaker section add a comment naming the folder's purpose and its default, then an empty `SPEAKER_DATA_DIR=` line | ✓ 2026-12-22 |
| 1.4 | test | R11 | `tests/test_dev_checks.py` | AC 11, DEV-AC7 | Add a test marked `# AC 11`: calling `urllib.request.urlopen` with no fake feed raises `AssertionError` | ✓ 2026-12-22 |
| 1.5 | chore | R11 | `tests/conftest.py` | | Add an autouse fixture that replaces `urllib.request.urlopen` with a function raising `AssertionError`; make `clean_env` also point `HOME` at a folder under `tmp_path` | ✓ 2026-12-22 |
| 1.6 | chore | R6, R7 | `pyproject.toml` | | Add the dependency `gtfs-realtime-bindings>=2.0.0` and a `[[tool.mypy.overrides]]` for `google.*` with `ignore_missing_imports = true` | ✓ 2026-12-22 |
| 1.7 | chore | R6, R7 | `uv.lock` | | Lock the new dependency: `uv run` rewrites the file; commit the result | ✓ 2026-12-22 |

### Phase 2: Timetable and stop names

Goal: the timetable is fetched once a Warsaw date, kept as one SQLite file with a fallback to the earlier copy, and answers stop names and service days (`src/homespeaker/trams/web.py`, `timetable.py`, `stops.py`, with fake feeds in `tests/fake_feeds.py`).
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 2.1 | chore | R8, R11, R14 | `tests/fake_feeds.py` | | New typed helper: build a timetable zip as bytes from fake stops, routes, trips, stop times, calendar and calendar dates (either calendar file can be left out); a fake `urlopen` that maps a URL to bytes, an error or a delay and records the requests, installed with `monkeypatch` | ✓ 2026-12-22 |
| 2.2 | test | R7, R14 | `tests/test_trams_web.py` | TRAM-AC35, TRAM-AC23, AC 15, AC 7 | New tests of `fetch`: returns the body; a URL error, an HTTP error and a cut-short body (`http.client.IncompleteRead`) raise `FetchError`; a response slower than the limit, in `urlopen` or in `read`, raises `FetchError` within about the limit (use a short limit); any other exception, such as the autouse fake's `AssertionError`, is raised unchanged | ✓ 2026-12-22 |
| 2.3 | code | R8, R11, R14 | `src/homespeaker/trams/__init__.py` | | New package file with a docstring saying what the tram departures package does | ✓ 2026-12-22 |
| 2.4 | code | R7, R8, R14 | `src/homespeaker/trams/web.py` | | New `FetchError` and `fetch(url: str, seconds: float) -> bytes`: `urlopen(url, timeout=seconds)` and `read()` in a daemon `threading.Thread` joined for `seconds`; `OSError`, `http.client.HTTPException` and an unfinished thread become `FetchError`, any other exception from the thread is raised again; `# noqa: S310` with the reason (constant URLs) | ✓ 2026-12-22 |
| 2.5 | test | R5, R8, R14 | `tests/test_trams_timetable.py` | TRAM-AC33, TRAM-AC34, TRAM-AC35, TRAM-AC36, TRAM-AC11, TRAM-AC12, TRAM-AC13, AC 8, AC 15, AC 5 | New tests of `load`: an empty or missing folder gives one request and `trams.sqlite3` in it; a copy of yesterday, or a failed download earlier today, is requested again; a second load on the same date makes no request; with a failing, cut-short, non-zip or empty-table download the earlier copy answers, is kept and may be out of date; with no copy, or a damaged or other-`SCHEMA` file, or a folder that cannot be made, `TimetableUnavailableError`; no other file is left in the folder. Tests of the queries: `stops`, `active_services` (weekdays, date range, added and removed dates, one calendar file absent), `calls_at`, `trip_calls`, empty times. Tests of `instant`: 25:10:00 is 01:10 of the next date; 05:00:00 is 05:00 in Warsaw on both clock-change dates | ✓ 2026-12-22 |
| 2.6 | code | R5, R8, R14 | `src/homespeaker/trams/timetable.py` | | New module as section 0 describes: `TIMETABLE_URL`, `DOWNLOAD_SECONDS = 30`, `WARSAW`, `SCHEMA`, `TimetableUnavailableError`, `load(data_dir, today) -> Timetable` with `path` and `may_be_out_of_date`, usable-copy check on `meta`, build in a `TemporaryDirectory` inside `data_dir` then `Path.replace`, the fallback on each listed exception, streaming CSV build (`utf-8-sig`, `executemany`, indexes after insert, no stop, trip or stop time is unreadable), queries `stops`, `active_services`, `calls_at`, `trip_calls` returning typed records with JSON list parameters and `contextlib.closing`, and `instant(day, seconds) -> datetime` in UTC from noon minus 12 hours | ✓ 2026-12-22 |
| 2.7 | test | R3, R4 | `tests/test_trams_stops.py` | TRAM-AC2, TRAM-AC3, TRAM-AC4, TRAM-AC6, AC 3, AC 4 | New tests of `find_stop` and `fold`: lower case without diacritics (`Ł` included) and extra spaces match; names differing only in case or diacritics are one stop with all their platforms; a whole name wins over a longer one; the only containing name is chosen; several containing names raise `UnknownStopError` with the first 5 in folded order; a misspelled name gets at most 5 close names including the intended one; an empty name follows the same rule | ✓ 2026-12-22 |
| 2.8 | code | R3, R4 | `src/homespeaker/trams/stops.py` | | New `fold`, `UnknownStopError(asked, stop_names)` and `find_stop(asked, stops) -> list[str]` as section 0 describes: platforms grouped by folded name, equal name wins, else the only containing one, else the first 5 containing names or `difflib.get_close_matches` with `n=5, cutoff=0.0` | ✓ 2026-12-22 |

### Phase 3: Live feed, departure board and function

Goal: `next_departures` returns the departure board with live times and notices, as section 0 describes (`src/homespeaker/trams/live.py`, `board.py`, `__init__.py`).
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 3.1 | chore | R6, R7, R11 | `tests/fake_feeds.py` | | Add a builder of GTFS-Realtime feed bytes: header timestamp (or none), trip updates with optional start date, `CANCELED` or `DELETED`, and stop updates with `stop_id`, optional `stop_sequence`, `SKIPPED` or `NO_DATA`, and arrival and departure time or delay | ✓ 2026-12-22 |
| 3.2 | test | R6, R7 | `tests/test_trams_live.py` | TRAM-AC22, TRAM-AC23, TRAM-AC24, AC 7, AC 14, AC 6 | New tests of `fetch_live` and the matching: feed slower than the limit, fetch error, unreadable bytes, no header timestamp and a timestamp 6 minutes old give `None`; 4 minutes old and a future one are used; cancelled and deleted trips are marked; the run date follows `start_date`, else the nearest active run among yesterday, today and tomorrow (earlier on a tie, also without an absolute time); stop updates match by `stop_sequence`, else by `stop_id` in order, with a repeated platform; delay walk: carried forward, kept past `SKIPPED`, cleared by `NO_DATA`, time wins over delay, arrival used when there is no departure event | ✓ 2026-12-22 |
| 3.3 | code | R6, R7 | `src/homespeaker/trams/live.py` | | New module as section 0 describes: `LIVE_URL`, `LIVE_SECONDS = 3`, `MAX_AGE` of 5 minutes, frozen dataclasses of `LiveFeed` grouped by `trip_id`, `fetch_live(now) -> LiveFeed \| None` with the listed unavailable cases, run-date choice, matching of stop updates to calls and the walk that gives each call its delay, skipped mark and live or scheduled; values from protobuf converted with `int()` and `str()` | ✓ 2026-12-22 |
| 3.4 | test | R1, R2, R5, R6, R7, R8, R9, R10, R12, R13, R14 | `tests/test_trams_board.py` | TRAM-AC1, TRAM-AC7, TRAM-AC8, TRAM-AC9, TRAM-AC11, TRAM-AC12, TRAM-AC13, TRAM-AC14, TRAM-AC15, TRAM-AC16, TRAM-AC17, TRAM-AC18, TRAM-AC19, TRAM-AC20, TRAM-AC21, TRAM-AC22, TRAM-AC23, TRAM-AC24, TRAM-AC29, TRAM-AC30, TRAM-AC31, TRAM-AC32, TRAM-AC34, AC 5, AC 6, AC 7, AC 9, AC 12, AC 13, AC 14 | New tests of `next_departures` with `homespeaker.trams.board.utc_now` patched and fake feeds, one or more per criterion, each commented with its spec id and task criterion: all platforms; window edges 0, 59, 60 and 61 minutes; across midnight; order and ties; line filter with case, spaces and leading zeros; inactive services; 25:10:00; clock change; `SPEAKER_TIMEZONE=Asia/Tokyo`; trip listed once at its last platform, also when that one is skipped; trip ending at the stop, loop included; live-only trip; updated time in the window; delay, scheduled, skipped, cancelled and deleted, and a stale feed listing a cancelled trip; slow and unreadable feed flags; record fields; minutes rounded down; downloads at 00:05 then a query at 23:55 makes no timetable request; unknown stop raises with names and fetches no live feed; no timetable raises `TimetableUnavailableError`; no service gives an empty board | ✓ 2026-12-22 |
| 3.5 | code | R1, R2, R5, R6, R7, R9, R12, R13, R14 | `src/homespeaker/trams/board.py` | | New `Departure` and `DepartureBoard` frozen dataclasses, `utc_now()` and `next_departures(stop: str, line: str \| None = None) -> DepartureBoard` with a docstring on arguments, result and errors; order of work, three service dates, filters, per-run rules, 60 minute window in UTC, `WARSAW` times in records, whole minutes rounded down and sort by time, line, headsign as section 0 describes | ✓ 2026-12-22 |
| 3.6 | code | R9 | `src/homespeaker/trams/__init__.py` | | Export `next_departures`, `Departure`, `DepartureBoard`, `UnknownStopError` and `TimetableUnavailableError` with `__all__` | ✓ 2026-12-22 |

### Phase 4: Command, speed and documents

Goal: `homespeaker trams next` prints the board and exits with its codes (`src/homespeaker/cli.py`), ends within 500 milliseconds on a cached timetable, and `README.md` and `CHANGELOG.md` describe it.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 4.1 | test | R1, R2, R4, R7, R14, R15 | `tests/test_trams_cli.py` | TRAM-AC5, TRAM-AC6, TRAM-AC10, TRAM-AC25, TRAM-AC26, TRAM-AC27, TRAM-AC28, TRAM-AC35, TRAM-AC36, AC 1, AC 2, AC 4, AC 15, AC 16 | New tests running `main(["trams", "next", ...])` with fake feeds and a patched clock: one line per departure, soonest first, with line, headsign, minutes and live or scheduled; `--line`, also with no departure; unknown stop exits 2 with the names on stderr, at most 5; no-departure line; each notice on its own line, beside departures and beside the no-departure line, and none when both feeds are fine; exit 0 for an answered stop; cached copy with a failed download exits 0 with the notice; no timetable prints its message and exits 1; an invalid setting exits 2 and names the variable with no traceback or input value | ✓ 2026-12-22 |
| 4.2 | test | R10 | `tests/test_trams_speed.py` | TRAM-AC37, AC 10 | New test as section 0 describes: a fake timetable of at least 450,000 stop times with 1,000 or more trips each service date at a busy stop and a live feed of about 400 trips; one answer in process, then the fastest of three `subprocess.run` runs of `sys.executable -c` code that patches `urlopen` and calls `main` takes under 0.5 s, exits 0 and prints a departure line; real clock | ✓ 2026-12-22 |
| 4.3 | code | R1, R2, R4, R10, R14, R15 | `src/homespeaker/cli.py` | | Add nested subparsers `trams next <stop> [--line LINE]` (help says to quote a name with spaces); a settings-loading helper shared with `config` that exits `EXIT_BAD_SETTINGS`; print the departure lines, the no-departure line and the notices with the wording of section 0; add `EXIT_UNKNOWN_STOP = 2` and `EXIT_NO_TIMETABLE = 1` with their stderr messages | ✓ 2026-12-22 |
| 4.4 | test | R16 | `tests/test_readme.py` | TRAM-AC38, AC 17 | New test: `README.md` names ZTP Kraków as the source of the timetable and the live feed, with the licence CC BY 4.0 | ✓ 2026-12-22 |
| 4.5 | docs | R16, R1 | `README.md` | | Name ZTP Kraków as the source of the timetable and the live feed, licence CC BY 4.0; show `uv run homespeaker trams next <stop> --line <n>`; rewrite the sentence that calls Milestone 1 the current state so it includes tram departures | ✓ 2026-12-22 |
| 4.6 | docs | R1, R8, R9 | `CHANGELOG.md` | | Under Unreleased, Added: the `homespeaker trams next` command, the typed `next_departures` function and the `SPEAKER_DATA_DIR` setting | ✓ 2026-12-22 |

## 3. Verification

- `make check`
- `uv run pytest tests/test_cli.py tests/test_settings.py tests/test_stack.py tests/test_dev_checks.py`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_trams_cli.py` | `make check` |
| AC 2 | `tests/test_trams_cli.py` | `make check` |
| AC 3 | `tests/test_trams_stops.py` | `make check` |
| AC 4 | `tests/test_trams_cli.py` | `make check` |
| AC 5 | `tests/test_trams_board.py` | `make check` |
| AC 6 | `tests/test_trams_board.py` | `make check` |
| AC 7 | `tests/test_trams_board.py` | `make check` |
| AC 8 | `tests/test_trams_timetable.py` | `make check` |
| AC 9 | `tests/test_trams_board.py` | `make check` |
| AC 10 | `tests/test_trams_speed.py` | `make check` |
| AC 11 | `tests/test_dev_checks.py` | `make check` |
| AC 12 | `tests/test_trams_board.py` | `make check` |
| AC 13 | `tests/test_trams_board.py` | `make check` |
| AC 14 | `tests/test_trams_board.py` | `make check` |
| AC 15 | `tests/test_trams_cli.py` | `make check` |
| AC 16 | `tests/test_trams_cli.py` | `make check` |
| AC 17 | `tests/test_readme.py` | `make check` |

## 4. Docs to update

- `README.md`: names ZTP Kraków as the source of the tram data (TRAM-B32), shows the command, and its sentence calling Milestone 1 the current state becomes false
- `CHANGELOG.md`: its Unreleased list of what is added lacks the tram departures command, function and setting
