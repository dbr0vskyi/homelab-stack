---
task: m2-tram-departures
complexity: complex
status: planned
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

### Phase 2: Timetable and stop names

Goal: the timetable is fetched once a Warsaw date, kept as one SQLite file with a fallback to the earlier copy, and answers stop names and service days (`src/homespeaker/trams/web.py`, `timetable.py`, `stops.py`, with fake feeds in `tests/fake_feeds.py`).
Weight: heavy (many-tests)

### Phase 3: Live feed, departure board and function

Goal: `next_departures` returns the departure board with live times and notices, as section 0 describes (`src/homespeaker/trams/live.py`, `board.py`, `__init__.py`).
Weight: heavy (many-tests)

### Phase 4: Command, speed and documents

Goal: `homespeaker trams next` prints the board and exits with its codes (`src/homespeaker/cli.py`), ends within 500 milliseconds on a cached timetable, and `README.md` and `CHANGELOG.md` describe it.
Weight: light

## 3. Verification

- `make check`

## 4. Docs to update

- `README.md`: names ZTP Kraków as the source of the tram data (TRAM-B32), shows the command, and its sentence calling Milestone 1 the current state becomes false
- `CHANGELOG.md`: its Unreleased list of what is added lacks the tram departures command, function and setting
