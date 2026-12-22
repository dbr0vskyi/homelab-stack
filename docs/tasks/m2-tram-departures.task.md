# Tram departures from Kraków's open data

The voice assistant's first tool answers "when is the next tram 1 from Salwator?". It reads ZTP Kraków's public tram feeds (CC BY 4.0): the timetable `https://gtfs.ztp.krakow.pl/GTFS_KRK_T.zip` (GTFS) and the live feed `https://gtfs.ztp.krakow.pl/TripUpdates_T.pb` (GTFS-Realtime). A person uses it from the `homespeaker` command line; the text agent will call it as a typed Python function. The agent and its wiring are another task. It runs on a Raspberry Pi 5 that also runs other services, so it stays fast and light.

Facts read from the feeds on 2026-12-22:

- `calendar.txt` has 0 for every weekday; only `calendar_dates.txt` says which service runs on a date.
- Times in `stop_times.txt` pass 24:00:00 (up to 28:56:00) and belong to the service day before.
- One stop name covers several platforms. A trip that starts at Salwator calls at two of them, and a trip that ends there also calls at two, the last one with `pickup_type` 1.
- The live feed gives absolute times, no delays, by `trip_id` and `stop_id`, and no start date. All 398 of its trips were in the timetable.
- The timetable is 5 MB zipped and has 454,000 stop times.

An earlier run of this task stopped after triage. Two of its open questions are settled here as criteria 15 and 16, on the defaults it proposed.

Acceptance criteria:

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
