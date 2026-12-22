# Hand-off: m2-tram-departures

## Problem

Nothing yet answers when the next trams leave a Kraków stop. The specs now describe it: a departure board read from ZTP Kraków's timetable and live feed, asked by `homespeaker trams next` and by a typed Python function, and one new setting. The run made no pause, so every owner decision of the triage note stands on its default.

## Gaps closed

- G1: `docs/specs/tram-departures.spec.md` (TRAM-B1, TRAM-B5, TRAM-B6, TRAM-B7, TRAM-B8, TRAM-B9, TRAM-B10, TRAM-B11, TRAM-B20)
- G2: `docs/specs/tram-departures.spec.md` (TRAM-B2, TRAM-B3, TRAM-B4)
- G3: `docs/specs/tram-departures.spec.md` (TRAM-B12, TRAM-B13, TRAM-B14, TRAM-B15, TRAM-B16, TRAM-B17, TRAM-B18), resting on `docs/research/gtfs-service-days-and-live-updates.rsrch.md`
- G4: `docs/specs/tram-departures.spec.md` (TRAM-B27, TRAM-B28, TRAM-B29, TRAM-B30)
- G5: `docs/specs/tram-departures.spec.md` (TRAM-B19, TRAM-B21, TRAM-B22, TRAM-B23, TRAM-B24, TRAM-B25, TRAM-B26, TRAM-B31)
- G6: `docs/specs/tram-departures.spec.md` (TRAM-B32)
- G7: `docs/specs/settings.spec.md` (CFG-B2; CFG-AC2 already checks every default CFG-B2 lists)
- G8: no new document. `docs/specs/dev-checks.spec.md` (DEV-B7, DEV-AC7) already fails a test that opens a network connection

## Uncertainties closed

- U1: Assumed: the default a. The stop whose whole name matches, else the only stop containing the text, else unknown, with up to 5 of the containing names, or the closest names when none contains it (TRAM-B3, TRAM-B4). If wrong: people type full names more often than needed, or get a refusal where they wanted a merged list; the lookup behaviours are rewritten
- U2: Assumed: the default a. One successful download per Europe/Warsaw calendar date; a failed one is tried again on the next query (TRAM-B27, TRAM-B28). If wrong: the server is asked more often while it is down, or an old timetable is kept longer than wanted
- U3: Assumed: the default a. The whole command once an earlier run has used today's timetable, the wait for the live feed left out (TRAM-B31). If wrong: the limit is checked against the wrong thing and the way the timetable is stored may change
- U4: Assumed: the default a. The line saying there is no departure, and each notice on a line of its own (TRAM-B20, TRAM-B21). If wrong: the empty-result output and its tests change
- U5: Assumed: the default a. The function returns the records with the two notices, and raises one error for an unknown stop, holding the close names, and another for no timetable (TRAM-B23, TRAM-B24, TRAM-B25, TRAM-B26). If wrong: the function's signature changes, and the agent's use of it
- U6: Assumed: the previous and the next date's trips both count when they leave within the 60 minutes (TRAM-B5, TRAM-B9). The previous date's half is stated: a time past 24:00 belongs to the service day before (`docs/tasks/m2-tram-departures.task.md`, line 8) and criterion 5 includes such trips. No source says the next date's half; it follows from criterion 1. If wrong: trams of the next date's service are listed shortly before midnight against the owner's wish, and TRAM-B5 is narrowed
- U7: Answered: by the GTFS-Realtime documents, read in `docs/research/gtfs-service-days-and-live-updates.rsrch.md` (F2, F3, F4). A skipped stop gives no departure; a delay at an earlier stop holds for later ones, also when the feed gives only times, until another update or a "no data" mark (TRAM-B14, TRAM-B15, TRAM-B16). No source says whether a carried time is shown as live; criterion 6 ties the live mark to a time taken from the feed, so it is. If wrong: TRAM-B14 changes and such departures are marked scheduled

## Changed documents

- `docs/specs/tram-departures.spec.md`: new
- `docs/specs/settings.spec.md`: CFG-B2 gives `SPEAKER_DATA_DIR` its default, with one scenario
- `docs/specs/overview.spec.md`: the Purpose names the new spec
- `docs/research/gtfs-service-days-and-live-updates.rsrch.md`: new

## Decisions

- U1: default taken a
- U2: default taken a
- U3: default taken a
- U4: default taken a
- U5: default taken a

## Inferred behaviours

- TRAM-B9: counting from noon minus 12 hours is research note F1; Europe/Warsaw whatever `SPEAKER_TIMEZONE` holds is triage A1 (`docs/tasks/m2-tram-departures.triage.md`, line 33). TRAM-B23 gives the record's time in that zone for the same reason
- TRAM-B12: triage A6 (line 38)
- TRAM-B13: an update may give a delay instead of a time, research note F7
- TRAM-B14: research note F3 and F9
- TRAM-B15: research note F4 and F5
- TRAM-B16: research note F2
- TRAM-B17: the "deleted" mark is research note F6; the criteria name only cancelled trips
- TRAM-B18, TRAM-B29, TRAM-B30: a feed or a download that cannot be read counts as not fetched, triage A5 (line 37)
- TRAM-B22: exit code 0 for every answered stop, generalised from criteria 15 and 16
- TRAM-B7, second scenario: a line with no departure at the stop is the empty result, triage A4 (line 36)
- TRAM-B11, second scenario: a loop trip that starts and ends at the stop is not listed, triage A3 (line 35)

## Open questions

- None

## Left to the plan

- How the minutes from now are rounded, and whether a departure at exactly 60 minutes and one due now are listed (U8)
- What makes a name "closest", folding `Ł`, which Unicode decomposition does not split, and which names are printed, in what order, when more than 5 contain the text (U9)
- Names of the function, the record type and its fields; wording of the lines and notices, and which of standard output and standard error carries them (U10)
- A half-written or damaged cache, older downloads, and how long a download may take (U11)
- Which libraries fetch the feeds and read GTFS-Realtime on Python 3.14 (U12)
- Which date's run of a trip a live update belongs to, as the feed gives no start date (U13)
- What `trams next` does with an invalid setting, which CFG-B4 states for `config` only; exit code 2 would then mean bad settings, an unknown stop (TRAM-B4) and a usage error of the argument parser (U14)
- Stop name input with extra spaces or punctuation, an empty name, and two stop names that differ only in case or diacritics
- Whether a stop that no tram trip serves is matched or suggested
- How a `--line` value is compared (case, spaces, leading zeros), and the order of departures that leave at the same time
- Which time of a call is a departure (`departure_time`, not `arrival_time`), a call with none, and a live update that gives only an arrival
- A call where nobody can board (`pickup_type` 1) that is not the trip's last
- A trip that passes one stop twice, far apart: TRAM-B10 lists only the later departure, so it is absent while only the earlier one is within the hour
- A trip that skips one platform of a stop but not another, and a trip that calls twice at one platform while its update names no stop sequence
- A live feed with no header timestamp or one stamped in the future, and a wrong system clock
- An HTTP error, a redirect or a download cut short
- Two queries at once, both downloading into one folder
- Whether the live feed is fetched for every query or may be reused for a short time
- A data folder that is missing, not writable or changed by the user, and a cache written by an older version of the program
- A timetable that holds no service for today gives an empty result, with a notice only if it is also old
- Whether an unknown stop also reports that the timetable may be out of date
- `~` or a relative path in a given `SPEAKER_DATA_DIR`, what `homespeaker config` shows for it, and its line in `.env.example` (an empty value counts as not set, `src/homespeaker/settings.py`, lines 58-59)
- Tests must point HOME or `SPEAKER_DATA_DIR` at a temporary folder, or they reach the developer's real one; the socket block may not reach a child process, so test the command in process
- README: the new command, the sentence on line 6 that calls Milestone 1 the current state, and whether to name the licence CC BY 4.0 beside ZTP Kraków, which no criterion asks
- The function needs typed arguments and a description that a model can be given, as the text agent task registers typed functions (`docs/tasks/m2-text-agent.task.md`, line 13); it builds no tram tool

## Reach

- `src/homespeaker/cli.py` (lines 13-44): the parser, the exit codes and how invalid settings are reported
- `src/homespeaker/__main__.py` (lines 5-7): runs `main`
- `src/homespeaker/settings.py` (lines 49-91): `Settings` and `describe`, which gain the new setting
- `pyproject.toml` (lines 7-12): the dependencies and the `homespeaker` entry point
- `tests/conftest.py` (lines 14-25): clears every setting's variable and does not set HOME
- `tests/test_settings.py` (lines 38-47, 90-99): lists each default and counts the described lines
- `tests/test_cli.py` (lines 9-49): calls `main` and uses its exit constants
- `.env.example` (lines 40-52): the settings template
- `scripts/lib/environment.sh` (lines 21-29): copies `.env.example` to `.env`, so a value written there becomes the user's setting

## Reading list

- `docs/specs/tram-departures.spec.md` (TRAM-B1 to TRAM-B32, TRAM-AC1 to TRAM-AC38): the behaviours to implement; tests carry these ids
- `docs/specs/settings.spec.md` (CFG-B2, CFG-B4, CFG-B6): the new setting, and how settings are shown and refused
- `docs/research/gtfs-service-days-and-live-updates.rsrch.md` (F1-F9): the format rules behind TRAM-B9 and TRAM-B13 to TRAM-B17
- `docs/tasks/m2-tram-departures.task.md` (lines 3-11): feed addresses and the facts read from the feeds
- `docs/tasks/m2-tram-departures.triage.md` (lines 30-39, 52-65): scope, assumptions and the detail rows
- `docs/specs/dev-checks.spec.md` (DEV-B7): tests may not open a connection
- `docs/adr/python-project-at-the-repository-root.adr.md` (lines 35-45): the code belongs to the one package in `src/homespeaker/`
- `src/homespeaker/cli.py` (lines 13-44): where the command and its exit codes go
- `src/homespeaker/settings.py` (lines 49-91): where the setting goes
- `pyproject.toml` (lines 7-27, 61-67): dependencies to add, and the test options
- `tests/conftest.py` (lines 14-25): the fixture that has to keep tests out of the real home folder
- `tests/test_cli.py` (lines 9-49): how commands are tested in process
- `tests/test_settings.py` (lines 38-47, 90-99): the tests the new setting touches
- `.env.example` (lines 40-52): where the setting's line goes
- `README.md` (lines 1-45): what it says about the project today
