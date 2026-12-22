# Triage: m2-tram-departures

## Task

`docs/tasks/m2-tram-departures.task.md`: the assistant's first tool, the next trams from a stop, read from ZTP Kraków's GTFS and GTFS-Realtime feeds, offered as a `homespeaker` command and as a typed Python function.

## Acceptance criteria

1. `homespeaker trams next <stop>` prints the departures from that stop in the next 60 minutes, soonest first, one line each with the line number, the headsign, the minutes from now and whether the time is live or scheduled.
2. `homespeaker trams next <stop> --line <n>` prints only departures of that line.
3. A stop name matches regardless of case and of Polish diacritics, so `salwator` finds `Salwator` and `swietych` finds a stop whose name contains `Świętych`.
4. An unknown stop name exits with code 2 and prints up to 5 stop names closest to it.
5. Scheduled times come from the services active today in Europe/Warsaw time, as `calendar.txt` and `calendar_dates.txt` say together, including trips whose times in the feed are past 24:00.
6. When the realtime feed has an update for a departure, the departure uses the updated time and is marked live.
7. When the realtime feed cannot be fetched within 3 seconds, scheduled times are printed and the output says that live data is unavailable.
8. The static feed is downloaded at most once per day and kept in a cache folder set by `SPEAKER_DATA_DIR` (default `~/.local/share/homespeaker`); a second query on the same day makes no request for the static feed.
9. A typed function returns the same departures as structured records (line, headsign, stop name, departure time, minutes from now, live or scheduled), for the agent to call as a tool.
10. With the static feed cached, one query takes under 500 milliseconds on the development machine.
11. No test makes a network request; the tests use fake feeds built in the tests.
12. A trip that calls at several platforms with the same stop name appears once, with its last departure from that stop.
13. A trip that ends at the stop asked for does not appear.
14. A realtime feed whose own timestamp is older than 5 minutes counts as unavailable, and a trip the realtime feed marks as cancelled does not appear.
15. When the static feed cannot be downloaded, the last cached one is used, the output says that the timetable may be out of date, and the exit code is 0; with no cached feed, the command says that the timetable is not available and exits 1.
16. When no departure leaves in the next 60 minutes, the command prints one line that says so and exits 0.
17. The README names ZTP Kraków as the source of the data.

## Intent

- Goal: a person, and later the text agent, learns when the next trams leave a Kraków stop, with live times where the city publishes them and an honest notice where it cannot, quickly and at little cost to the Pi.
- In scope: reading the two tram feeds; caching the timetable; finding a stop by name; the `trams next` command with `--line`; the typed function; the `SPEAKER_DATA_DIR` setting; naming the data source in the README.
- Out of scope: the agent and the wiring of the tool into it (`docs/tasks/m2-text-agent.task.md`); the evaluation harness (`docs/tasks/m2-eval-harness.task.md`); buses or other ZTP feeds; vehicle positions and service alerts; journey planning between two stops; filtering by direction or platform; speech; a background refresh service or a new Compose service.
- Assumptions:
  - A1: "Europe/Warsaw time" in criterion 5 holds for the timetable even when `SPEAKER_TIMEZONE` is set to another zone. If wrong: the service day and the shown times follow the setting, and the timetable behaviours are rewritten
  - A2: the 60 minute window, the order and the minutes from now use the updated time when a departure is live. If wrong: a delayed tram is listed or dropped at the edge of the window against the owner's wish
  - A3: criterion 13 applies to a trip's last call even when the same trip also starts at that stop name, so such a loop trip does not appear. If wrong: departures of loop lines are missing from their first stop
  - A4: a `--line` value with no departure at the stop, known or not, is the empty result of criterion 16. If wrong: an unknown line needs its own message and exit code
  - A5: a download or a live feed that arrives but cannot be read counts as not fetched (criteria 7 and 15). If wrong: a broken feed needs its own message, or the command fails
  - A6: a trip that is only in the live feed, not in the timetable, is not listed. If wrong: added trams are missing and another behaviour is needed
  - A7: "fast and light" sets no number beyond criteria 7 and 10; there is no memory limit for a query. If wrong: a memory bound has to be stated and measured, and the way the timetable is stored may change

## Existing documents

- `docs/specs/overview.spec.md`: names the `homespeaker` project and its component specs; says nothing about trams. Its Purpose has to name a new component spec
- `docs/specs/settings.spec.md`: the settings, their defaults and how `homespeaker config` shows them (CFG-B1, CFG-B2, CFG-B4, CFG-B6); has no `SPEAKER_DATA_DIR`
- `docs/specs/dev-checks.spec.md`: tests make no network call (DEV-B7)
- `docs/adr/python-project-at-the-repository-root.adr.md`: the code is modules of one package in `src/homespeaker/`
- `docs/adr/deliver-milestone-one-by-hand-with-temperspec-documents.adr.md`: expects a full temperspec run for this tool
- No research note or plan exists for trams

## Uncertainties

- U1 terms: criterion 3 lets `swietych` find a name that only contains it, so what does a query that is part of several stop names return, and does a whole-name match win over longer names that contain it? Shapes the stop lookup, the output and the function's records. Route: owner
- U2 data: is the "day" of criterion 8 a calendar date in Europe/Warsaw or 24 hours since the last download, and after a failed download does a later query the same day try again? Shapes the cache behaviours and what criterion 15 does on the next query. Route: owner
- U3 limits: what does the 500 milliseconds of criterion 10 measure: does it include the live fetch (criterion 7 allows it 3 seconds), the start of the program, and the first query after a download that prepares the cached data? Shapes the speed behaviour and how the cache is kept. Route: owner
- U4 failures: criterion 16 asks for one line, while criteria 7 and 15 ask the output to say that live data is unavailable or the timetable may be old. What is printed when both hold? Shapes the output of an empty result. Route: owner
- U5 actors: how does a caller of the typed function learn what the command says beside the departures (live data unavailable, timetable may be out of date, unknown stop with close names, no timetable)? Shapes the function's behaviours, which the agent will depend on. Route: owner
- U6 terms: is "active today" meant to include the previous date's trips past 24:00 that leave after midnight, and the next date's trips when the 60 minutes cross midnight? Shapes the service day behaviour; the task's facts say times past 24:00 belong to the service day before, and the GTFS reference defines the rest. Route: source
- U7 failures: what does a live update that skips the stop, or that gives a time for only some stops of a trip, do to the departure? Shapes the live behaviours (criteria 6 and 14). Route: source
- U8 limits: how are the minutes from now rounded, and are a departure at exactly 60 minutes and one due now included? Detail of the output. Route: plan
- U9 terms: what makes a stop name "closest" in criterion 4? Detail of the suggestions; the plan picks the measure, and folds `Ł`, which Unicode decomposition does not split. Route: plan
- U10 names: the names of the function, the record type and its fields, and the wording of the lines and notices. Detail of the interface. Route: plan
- U11 life cycle: how is a half-written or damaged cache avoided, what happens to older downloads, and how long may a download take? Detail of the cache. Route: plan
- U12 dependencies: which libraries fetch the feeds and read GTFS-Realtime on Python 3.14? Detail of the implementation. Route: plan
- U13 data: the live feed gives no start date, so which date's run of a `trip_id` does an update belong to? Detail of the matching; the feed gives absolute times. Route: plan
- U14 existing behaviour: what does `trams next` do with an invalid setting (CFG-B4 states it only for `homespeaker config`)? Detail of the command's errors. Route: plan

## Gaps

- G1 spec gap: departure board from a public timetable (window, order, line filter, service days, times past 24:00, platforms of one stop name, trips that end there, empty result). No spec owns it; a new tram departures spec would. Searched `docs/specs/` and `.tempergraph/capabilities.md` for "tram", "departure", "GTFS": nothing. Findable
- G2 spec gap: finding a stop by name (case and diacritics, unknown name with close names, exit code 2). Owned by the new tram departures spec. Searched `docs/specs/` for "tram", "stop name", "diacritic": nothing. Findable
- G3 spec gap: live updates (updated time, live mark, 3 second limit, feed older than 5 minutes, cancelled trips). Owned by the new tram departures spec. Searched `docs/specs/` for "realtime", "live": nothing about feeds. Findable
- G4 spec gap: downloading and caching the timetable (once per day, cache folder, stale copy, no copy, exit code 1). No spec owns it; the new tram departures spec would. Searched `docs/specs/` and `src/` for "cache", "download": nothing. Findable
- G5 spec gap: the `trams next` command and the typed function with its records. Owned by the new tram departures spec. Searched `docs/specs/` for "trams", "departure": nothing; `src/homespeaker/cli.py` has only `config`. Findable
- G6 spec gap: naming the data source (CC BY 4.0) in the README. Owned by the new tram departures spec. Searched `docs/specs/` and `README.md` for "ZTP", "CC BY": nothing. Findable
- G7 spec update: the `SPEAKER_DATA_DIR` setting and its default. `docs/specs/settings.spec.md` owns settings; CFG-B2 and CFG-AC2 do not list it. `.env.example` has no line for it. Findable
- G8 spec update: tests make no network request. `docs/specs/dev-checks.spec.md` states it; fake feeds are how this task's tests satisfy it. Covered by DEV-B7 and DEV-AC7

## Owner decisions

- U1: A typed name is part of several stop names (and may also be one stop's whole name). What should be listed?
  - Options: a) the stop whose whole name matches, else the only stop containing the text, else treat it as unknown and list up to 5 of the matching names with exit code 2; b) the stop whose whole name matches, else departures of every stop containing the text, each line naming its stop; c) only whole names match, except that a single containing stop is never chosen
  - Default: a
  - If wrong: people type full names more often than needed, or get a refusal where they wanted a merged list; the lookup behaviour is rewritten
- U2: What does "at most once per day" mean for the timetable download?
  - Options: a) at most one successful download per Europe/Warsaw calendar date, and a failed one is tried again on the next query; b) at most one attempt per Europe/Warsaw calendar date, failed or not; c) at most one successful download per 24 hours, and a failed one is tried again on the next query
  - Default: a
  - If wrong: either the server is asked more often while it is down, or the cache behaviour changes and an old timetable is kept longer than wanted
- U3: What does "one query takes under 500 milliseconds" measure, with the timetable cached?
  - Options: a) the whole command after the cache has been prepared, with the time spent waiting for the live feed left out; b) the whole command including the live fetch from the real server; c) only the function call, without program start and without the live fetch
  - Default: a
  - If wrong: the limit is checked against the wrong thing, and the way the timetable is prepared and stored may have to change
- U4: No tram leaves in the next 60 minutes and the live data is unavailable or the timetable may be old. What is printed?
  - Options: a) the one line saying there is no departure, plus each notice on its own line; b) a single line that says both; c) only the no-departure line
  - Default: a
  - If wrong: the empty-result output and its tests change
- U5: How should the typed function tell its caller about missing live data, an old timetable, an unknown stop or no timetable?
  - Options: a) it returns a result holding the departure records and the two notices, and raises a typed error for an unknown stop (with the close names) or no timetable; b) it returns one result type that also carries the unknown stop and no timetable cases, and raises nothing; c) it returns only the list of records and raises errors, so the notices reach only the command
  - Default: a
  - If wrong: the function's signature changes, and the agent's use of the tool with it

## Route

- Deliver: code
- Route: discovery
