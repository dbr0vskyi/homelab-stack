Tram departures from Kraków's open data

The voice assistant's first tool answers "when is the next tram 1 from Wawel?". It reads ZTP Kraków's public tram feeds: the static GTFS timetable (https://gtfs.ztp.krakow.pl/GTFS_KRK_T.zip, CC BY 4.0) and the GTFS-Realtime trip updates (https://gtfs.ztp.krakow.pl/TripUpdates_T.pb). It is used by the agent of the next milestone as a typed Python function, and by a person from the `homespeaker` command line. It runs on a Raspberry Pi 5 and must stay fast and light. Tests must run offline with small fake feeds built in the tests; no real stop, trip or personal data is committed beyond what the public feed defines. Follow the repository's specs (`docs/specs/`), decision records and `CLAUDE.md`.

Acceptance criteria:

1. `homespeaker trams next <stop>` prints the departures from that stop in the next 60 minutes, soonest first, one line each with the line number, the headsign, the minutes from now and whether the time is live or scheduled.
2. `homespeaker trams next <stop> --line <n>` prints only departures of that line.
3. A stop name matches regardless of case and of Polish diacritics, so `Wawel` finds `Wawel` and `swietych` finds a stop whose name contains `Świętych`.
4. An unknown stop name exits with code 2 and prints up to 5 stop names closest to it.
5. Scheduled times come from the services active today in Europe/Warsaw time, including trips whose times in the feed are past 24:00.
6. When the realtime feed has an update for a departure, the departure uses the updated time and is marked live.
7. When the realtime feed cannot be fetched within 3 seconds, scheduled times are printed and the output says that live data is unavailable.
8. The static feed is downloaded at most once per day and kept in a cache folder set by `SPEAKER_DATA_DIR` (default `~/.local/share/homespeaker`); a second query on the same day makes no request for the static feed.
9. A typed function returns the same departures as structured records (line, headsign, stop name, departure time, minutes from now, live or scheduled), for the agent to call as a tool.
10. With the static feed cached, one query takes under 500 milliseconds on the development machine.
11. No test makes a network request; the tests use fake feeds built in the tests.
