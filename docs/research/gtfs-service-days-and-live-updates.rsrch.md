# When does a departure happen, according to GTFS and GTFS-Realtime?

## Problem statement

Two unknowns stand between the tram departures task and its spec. Which moment a timetable time of a service date stands for, and so which dates' trips can leave within the next hour (gap G1, question U6 of the triage note). And what a live trip update means for a departure when it skips a stop or gives times for only some stops of a trip (gap G3, question U7).

## Sources consulted

| Source | Type | Where |
|---|---|---|
| GTFS Schedule reference | docs | https://raw.githubusercontent.com/google/transit/master/gtfs/spec/en/reference.md, rendered at https://gtfs.org/documentation/schedule/reference/ |
| GTFS-Realtime, Trip Updates | docs | https://raw.githubusercontent.com/google/transit/master/gtfs-realtime/spec/en/trip-updates.md |
| GTFS-Realtime reference | docs | https://raw.githubusercontent.com/google/transit/master/gtfs-realtime/spec/en/reference.md |
| Facts read from ZTP Kraków's feeds on 2026-12-22 | other | `docs/tasks/m2-tram-departures.task.md` (lines 5-11) |

## Key findings

### F1 A time is counted from noon minus 12 hours of the service day `supported`

Schedule reference, field type Time: "The time is measured from "noon minus 12h" of the service day (effectively midnight except for days on which daylight savings time changes occur)." After midnight: "enter the time as a value greater than 24:00:00", so `25:35:00` is 1:35 AM on the next day. Service days "often do not correspond with calendar days".

### F2 A skipped stop is not served, and the delay passes over it `confirmed`

Reference, `SKIPPED`: "The stop is skipped, i.e., the vehicle will not stop at this stop." Trip Updates: an update marked `SKIPPED` does not stop delay propagation.

### F3 A delay carries to later stops, also when the update gives only a time `supported`

Trip Updates: "If one or more stops are missing along the trip the `delay` from the update (or, if only `time` is provided in the update, a delay computed by comparing the `time` against the GTFS schedule time) is propagated to all subsequent stops." A later update marked `SCHEDULED` (the default) or `NO_DATA` ends it.

### F4 Nothing is known before the first update, or from a `NO_DATA` stop on `confirmed`

Trip Updates, worked example: stops before the first update have an unknown delay, and so do a `NO_DATA` stop and the stops after it. Reference, `NO_DATA`: "No real-time data is given for this stop. It indicates that there is no realtime timing information available."

### F5 A trip with no update is not known to be on time `supported`

Trip Updates: "The data consumer should **not** assume that the trip is running on time."

### F6 A cancelled or deleted trip does not run `supported`

Reference, trip schedule relationship: `CANCELED` is "A trip that existed in the schedule but was removed."; `DELETED` adds "that must not be shown to users."

### F7 An absolute time wins over a delay `supported`

Reference, stop time event: "If both time and delay are specified, time will take precedence." A `SCHEDULED` stop time update carries an arrival, a departure or both.

### F8 The feed says when its content was made `supported`

Reference, feed header `timestamp`, a required POSIX time: "This timestamp identifies the moment when the content of this feed has been created (in server time)."

### F9 ZTP's live feed gives absolute times only `supported`

The task's facts: absolute times, no delays, by `trip_id` and `stop_id`, no start date (`docs/tasks/m2-tram-departures.task.md`, line 10).

## Conclusions

1. A departure of service date D at time T leaves T after D's noon minus 12 hours, so a T of 24:00:00 or more falls on the following date (F1).
2. From 1, the next 60 minutes can hold trips of the previous date's service and, across midnight, of the next date's. This is reasoned from F1; no source says which dates a departure board takes.
3. A trip update reaches further than the stops it names: the delay at a named stop holds for the later ones, worked out against the timetable where only a time is given, until another update or a `NO_DATA` stop (F3, F4, F9).
4. A skipped stop gives no departure (F2). A cancelled or deleted trip gives none anywhere (F6).
5. Where no update reaches a departure, only its timetable time is known (F4, F5).

## Open questions

- Which of these ZTP's feed uses (`SKIPPED`, `NO_DATA`, cancelled trips, updates for only some stops): the binary feed was not decoded.
- What departure time follows from an update that gives only an arrival: not looked up.
