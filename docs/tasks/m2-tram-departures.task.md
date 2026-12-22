# Next tram departures

The voice assistant must answer "when does the next tram 1 leave Salwator?" from facts. This task adds the first tool: a typed Python function that returns the next departures of a stop, and a `homespeaker trams` command that prints them. The agent that calls the tool is another task.

The source is the open data of ZTP Kraków at `https://gtfs.ztp.krakow.pl/` (CC BY 4.0): the timetable `GTFS_KRK_T.zip` (GTFS) and the live feed `TripUpdates_T.pb` (GTFS-Realtime). Facts read from the feeds on 2026-12-22:

- `calendar.txt` has 0 for every weekday; only `calendar_dates.txt` says which service runs on a date.
- Times in `stop_times.txt` pass 24:00:00 (up to 28:56:00) and belong to the service day before.
- One stop name covers several platforms. A trip that starts at Salwator calls at two of them, and a trip that ends there also calls at two, the last one with `pickup_type` 1.
- The live feed gives absolute times, no delays, by `trip_id` and `stop_id`. It gives no start date. All 398 of its trips were in the timetable.
- The timetable is 5 MB zipped and has 454,000 stop times, on a Raspberry Pi 5 that also runs other services.

Tests use small feeds made for the test and never the network.

Acceptance criteria:

1. Given a stop name, a line and a moment, the tool returns the next departures of that line from that stop at or after that moment, soonest first, each with line, headsign, scheduled time, expected time and whether the time is live.
2. Without a line, the tool returns the next departures of every line at the stop.
3. The number of departures returned is at most the number asked for, 3 when none is given.
4. A trip that calls at several platforms with the same stop name appears once, with its last departure from that stop.
5. A trip that ends at the stop asked for does not appear.
6. A departure after midnight that belongs to the service day before is returned with its correct date and time in Europe/Warsaw.
7. Only trips whose service runs on the date, as `calendar.txt` and `calendar_dates.txt` say together, are returned.
8. When the live feed holds a time for the departure, the expected time is that time and the departure is marked live; a trip the live feed marks as cancelled is not returned.
9. When the live feed cannot be read or is older than 5 minutes, the scheduled departures are returned, marked as not live.
10. A stop name matches without regard to letter case or Polish diacritics; a name that matches no stop gives an error that names up to 3 similar stop names.
11. The timetable is downloaded at most once a day and kept on disk; when a download fails, the last good timetable is used, and when there is none the tool gives an error that says the timetable is not available.
12. `homespeaker trams <stop> [--line <line>] [--limit <n>]` prints one line per departure with the line, the headsign, the time and the minutes until it leaves, and exits 0; for an unknown stop it exits 2.
13. The command's output and the README name ZTP Kraków as the source of the data.
